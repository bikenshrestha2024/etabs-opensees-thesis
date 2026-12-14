"""Run and publish the four native Export 5 ULS Kobe pilot cases.

[REF docs/source/components/nonlinear_time_history/taylor_uls_pilot.py.md]
"""

import argparse
import csv
from contextlib import contextmanager, ExitStack
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import time
import traceback

from components.gravity.solver_stack import run_gravity_stage
from components.inputs.export_mirror import require_unlinked_export_path
from components.inputs.output_contract import atomic_json, record_gui_analysis_outputs, write_table
from components.model.support_case_contract import solver_reaction_support_tags
from components.nonlinear_time_history.device_recording import prepare_device_sampler
from components.nonlinear_time_history.runner_and_gui import _advance_nonlinear_interval, _configure_nonlinear_transient
from components.nonlinear_time_history.taylor_case import demand_rows
from components.nonlinear_time_history.taylor_native_research import _attach_devices, _build_trial_domain, _trial_inputs
from components.shared.file_hashing import sha256_file
from components.ui.opensees_studio_case import load_case
from components.ui.opensees_studio_inputs import linked_gui_pairs


PILOT_STATE = "TAYLOR_PILOT_ULS"
PILOT_RESULT = "Taylor_Pilot_Result.json"
CASES = ("BRACED_XY", "BRACED_YX", "FVD40_XY", "FVD40_YX")
RUNNING = "RUNNING"
COMPLETE = "COMPLETE_FULL_RECORD"


@contextmanager
def _case_lock(folder):
    with (folder / "worker.lock").open("a+b") as stream:
        if os.name == "nt":
            import msvcrt
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def _pause(folder, case_folder, status, streams=()):
    if not ((folder / "PAUSE").exists() or (case_folder / "PAUSE").exists()):
        return
    for stream in streams:
        stream.flush()
    state = case_folder / "Progress.json"
    atomic_json(state, dict(status, status="PAUSED_LIVE"))
    while (folder / "PAUSE").exists() or (case_folder / "PAUSE").exists():
        time.sleep(0.4)
    atomic_json(state, status)


def _writer(stack, directory, filename, fields):
    stream = stack.enter_context((directory / filename).open("w", encoding="utf-8", newline=""))
    writer = csv.DictWriter(stream, fieldnames=fields)
    writer.writeheader()
    return stream, writer


def _solve(ops, root, slot, attempt, case, plan, pair, values, steps, status):
    variant = status["variant"]
    report, _ = _build_trial_domain(case, plan, attempt / "model")
    supports = sorted(solver_reaction_support_tags(report, "PHYSICAL_32"))
    mesh = report["support_case_evidence"]["excluded_mesh_point_tags"]
    if len(supports) != 32 or len(mesh) != 44:
        raise ValueError("The pilot requires 32 physical supports and 44 additional wall mesh points.")
    fixed = set(ops.getFixedNodes())
    if set(mesh) & fixed:
        raise ValueError("An excluded wall mesh node has a native ground restraint.")
    element_tags = set(ops.getEleTags())
    devices = _attach_devices(ops, plan) if variant == "FVD40" else []
    if set(ops.getEleTags()) != element_tags:
        raise ValueError("The pilot changed the element tag inventory.")
    status.update(phase="GRAVITY", physical_supports=supports, wall_mesh_points=mesh,
                  stiffness_basis=report["stiffness_basis"], native_opensees=ops.version())
    atomic_json(slot / "Progress.json", status)
    gravity = run_gravity_stage(ops, report["gravity_base_support_tags"], report["applied_vertical_load_kN"],
                                model_nodes=ops.getNodeTags(), nsteps=5, system="UmfPack",
                                diagnostic_path=attempt / "Gravity_Failure.json")
    atomic_json(attempt / "Gravity.json", gravity)

    dt = pair["runtime_dt_s"]
    for axis, record in enumerate(values, 1):
        tag = 31000 + axis
        ops.timeSeries("Path", tag, "-dt", dt, "-values", *record,
                       "-factor", pair["opensees_path_unit_factor"], "-useLast")
        ops.pattern("UniformExcitation", tag, axis, "-accel", tag)
    _configure_nonlinear_transient(ops, tolerance=1e-8, max_iterations=16, linear_solver="UmfPack")
    recovery = dict(efficient_recovery=True, early_algorithm_fallback=True, krylov_before_line_search=True,
                    convergence_tolerance=1e-8, convergence_max_iterations=16, report_recovery=True)
    samplers = [prepare_device_sampler(ops, d, case.payload["nodes"]) for d in devices]
    initial = [sample() for sample in samplers]
    baseline = {d["element_tag"]: d["signed_force_kN"] for d in initial}
    masters = [(int(row["master_tag"]), float(row["master_xyz"][2]))
               for row in sorted(case.payload["diaphragms"], key=lambda item: item["master_xyz"][2])]
    peak_drifts = [0.0, 0.0]
    peak_base = [0.0, 0.0, 0.0]
    peak_roof = [0.0, 0.0]
    status.update(phase="DYNAMIC", accepted_steps=0, reached_time_s=0.0, pid=os.getpid())
    components = ("Fx_kN", "Fy_kN", "Fz_kN", "Mx_kNm", "My_kNm", "Mz_kNm")
    with ExitStack() as stack:
        streams = []
        stream, building = _writer(stack, attempt, "Building_History.csv",
                                   ("time_s", "roof_X_m", "roof_Y_m", "max_drift_X", "max_drift_Y",
                                    "base_Fx_kN", "base_Fy_kN", "base_Fz_kN"))
        streams.append(stream)
        stream, reactions = _writer(stack, attempt, "Physical_32_Reactions.csv",
                                    ("time_s", "support_tag", *components))
        streams.append(stream)
        if devices:
            stream, device_history = _writer(stack, attempt, "Native_Device_History.csv", initial[0])
            streams.append(stream)
            device_history.writerows(initial)

        def write_accepted(sample_time):
            ops.reactions("-dynamic")
            total = [0., 0., 0.]
            for node in supports:
                force = ops.nodeReaction(node)
                if len(force) != 6 or not all(map(math.isfinite, force)):
                    raise RuntimeError(f"Invalid physical-support reaction at {node} and {sample_time:g} s.")
                reactions.writerow(dict(time_s=sample_time, support_tag=node, **dict(zip(components, force))))
                for i in range(3):
                    total[i] += force[i]
            for i in range(3):
                peak_base[i] = max(peak_base[i], abs(total[i]))
            lower = (0., 0.)
            elevation = 0.
            max_drift = [0., 0.]
            for node, height in masters:
                upper = ops.nodeDisp(node)[:2]
                if not all(map(math.isfinite, upper)) or height <= elevation:
                    raise RuntimeError("Invalid floor displacement or diaphragm height.")
                for i in range(2):
                    max_drift[i] = max(max_drift[i], abs(upper[i]-lower[i])/(height-elevation))
                lower, elevation = upper, height
            for i in range(2):
                peak_roof[i] = max(peak_roof[i], abs(lower[i]))
                peak_drifts[i] = max(peak_drifts[i], max_drift[i])
            building.writerow(dict(zip(("time_s", "roof_X_m", "roof_Y_m", "max_drift_X", "max_drift_Y",
                                        "base_Fx_kN", "base_Fy_kN", "base_Fz_kN"),
                                       (sample_time, *lower, *max_drift, *total))))
            if devices and sample_time:
                device_history.writerows(sample() for sample in samplers)

        atomic_json(slot / "Progress.json", status)
        write_accepted(0.0)
        for n in range(1, steps + 1):
            _pause(root, slot, status, streams)
            start = float(ops.getTime())
            if not _advance_nonlinear_interval(ops, n * dt - start, max_depth=4, diagnostics=recovery,
                                               on_accept=lambda: write_accepted(float(ops.getTime()))):
                raise RuntimeError(f"All recovery attempts failed in interval {n} starting at {start:.9f} s.")
            actual = float(ops.getTime())
            if not math.isclose(actual, n * dt, rel_tol=0., abs_tol=1e-8):
                raise RuntimeError(f"Committed solver clock {actual:.12g} differs from target {n * dt:.12g}.")
            status.update(accepted_steps=n, reached_time_s=actual)
            if n == 1 or n % 25 == 0 or n == steps:
                for stream in streams:
                    stream.flush()
                atomic_json(slot / "Progress.json", status)
                print(f"{variant} {status['orientation']} {n}/{steps} accepted, t={actual:.2f} s", flush=True)
    if devices:
        with (attempt / "Native_Device_History.csv").open(encoding="utf-8", newline="") as stream:
            demands = demand_rows(plan, (dict(element_tag=int(row["element_tag"]),
                                              signed_force_kN=float(row["signed_force_kN"]),
                                              relative_displacement_m=float(row["relative_displacement_m"]))
                                         for row in csv.DictReader(stream)), baseline)
        if len(demands) != 40 or any(row["peak_group_force_kN"] <= 0 for row in demands):
            raise RuntimeError("Expected active force in all 40 FVDs.")
        write_table(attempt / "Native_Link_Demands.csv", demands, columns=tuple(demands[0]))
        status["device_peaks"] = dict(force_kN=max(r["peak_group_force_kN"] for r in demands),
                                      piston_speed_m_s=max(r["implied_piston_speed_m_s"] for r in demands),
                                      travel_mm=max(r["piston_change_mm"] for r in demands))
    status.update(status=COMPLETE, phase="RESULTS", peak_roof_m=peak_roof, peak_drift=peak_drifts,
                  peak_base_kN=peak_base, recovery=recovery, devices=len(devices))


def _worker(root, slot, case, plan, pair, values, steps, identity):
    import openseespy.opensees as ops

    slot.mkdir(exist_ok=True)
    with _case_lock(slot):
        if _completed(slot, identity) is not None:
            return
        attempt = slot / f"Attempt_{time.time_ns()}"
        attempt.mkdir()
        status = dict(identity, status=RUNNING, phase="ASSEMBLY", attempt=attempt.name,
                      accepted_steps=0, reached_time_s=0.0, pid=os.getpid())
        atomic_json(slot / "Progress.json", status)
        try:
            _pause(root, slot, status)
            _solve(ops, root, slot, attempt, case, plan, pair, values, steps, status)
            status["outputs"] = {path.name: sha256_file(path) for path in attempt.iterdir() if path.is_file()}
            atomic_json(attempt / PILOT_RESULT, status)
        except BaseException as error:
            status.update(status="INTERRUPTED" if isinstance(error, KeyboardInterrupt) else "FAILED",
                          failure=str(error))
            (attempt / "Error.log").write_text(traceback.format_exc(), encoding="utf-8")
            raise
        finally:
            atomic_json(slot / "Progress.json", status)
            ops.wipe()


def _completed(slot, identity):
    for attempt in sorted(slot.glob("Attempt_*"), reverse=True):
        path = attempt / PILOT_RESULT
        if not path.is_file():
            continue
        result = json.loads(path.read_bytes())
        if (result.get("status") != COMPLETE or result.get("accepted_steps") != identity["prescribed_steps"]
                or any(result.get(k) != v for k, v in identity.items())):
            continue
        manifest = result["outputs"]
        if all(sha256_file(attempt / name) == digest for name, digest in manifest.items()):
            return path, result
    return None


def _comparison(out, results):
    rows = []
    for axis in ("XY", "YX"):
        braced, damped = (results[f"{v}_{axis}"][1] for v in ("BRACED", "FVD40"))
        for tag, labels in (("peak_roof_m", ("X", "Y")), ("peak_drift", ("X", "Y")),
                            ("peak_base_kN", ("X", "Y", "Z"))):
            for j, direction in enumerate(labels):
                before, active = braced[tag][j], damped[tag][j]
                rows.append(dict(orientation=axis, response=tag, direction=direction,
                                 original_braced=before, active_40_fvd=active,
                                 change_percent=100 * (active / before - 1) if before else None))
    path = out / "Braced_vs_40_FVD_Comparison.csv"
    write_table(path, rows, columns=tuple(rows[0]))
    return path


def _publish(case, out, results, comparison):
    from components.ui.opensees_studio_runs import matching_saved_runs, native_run_artifacts

    previous = {r["case_id"]: r for r in matching_saved_runs(case) if r["state"] == PILOT_STATE}
    for name, (receipt, result) in results.items():
        target = f"EXP5_KOBE_{name}"
        paths = [receipt.parent / filename for filename in
                 ("Native_Link_Demands.csv", "Building_History.csv", "Physical_32_Reactions.csv",
                  "Native_Device_History.csv", "Gravity.json") if filename in result["outputs"]]
        paths = [*paths, comparison, receipt]
        row = previous.get(target)
        if row and {p.name: sha256_file(p) for p in paths}.items() <= {
                p.name: sha256_file(p) for p in native_run_artifacts(case, row)}.items():
            continue
        saved = record_gui_analysis_outputs(case.root, "NLTHA", target, PILOT_STATE,
                                            model_sha256=case.model_sha256, status="COMPLETED_SOLVER_ONLY",
                                            files=paths, snapshot=True)
        print(f"Saved {target} in {saved}", flush=True)


def main(argv=None):
    """Run, pause or reuse source-matched full-record ULS pilot cases.

    [REF docs/source/components/nonlinear_time_history/taylor_uls_pilot.py.md]
    """
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("export", type=Path)
    p.add_argument("workbook", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--workers", type=int, choices=(1, 2, 3, 4), default=2)
    p.add_argument("--publish", action="store_true")
    p.add_argument("--worker", choices=CASES, help=argparse.SUPPRESS)
    opts = p.parse_args(argv)
    case = load_case(opts.export)
    pair = next(row for row in linked_gui_pairs(case) if row["pair_id"] == "Kobe")
    out = require_unlinked_export_path(opts.output.absolute()).resolve()
    if out == case.root or case.root in out.parents:
        raise ValueError("Choose a working folder outside the source export.")
    if opts.worker:
        variant, orientation = opts.worker.split("_")
    else:
        variant, orientation = CASES[0].split("_")
    case, plan, pair, values, steps = _trial_inputs(case.root, opts.workbook, Path(pair["x_path"]),
                                                   Path(pair["y_path"]), None, orientation)
    identity = dict(model_sha256=case.model_sha256, config_sha256=case.config_sha256,
                    source_edb_sha256=case.source_edb_sha256, workbook_sha256=plan["workbook_sha256"],
                    source_files=plan["source_sha256"], solver_code_sha256=sha256_file(Path(__file__)),
                    motion=pair, prescribed_steps=steps, variant=variant, orientation=orientation,
                    stiffness_scope="Elastic 3D plus native Maxwell devices for the FVD variant",
                    engineering_acceptance="NOT_VERIFIED", limit_state="ULS",
                    signed_initial_earthquake_pdelta="NOT_RUN", inherent_damping="NONE_RESEARCH_CONTROL")
    out.mkdir(parents=True, exist_ok=True)
    if opts.worker:
        return _worker(out, out / opts.worker, case, plan, pair, values, steps, identity)
    identities = {key: dict(identity, variant=key.split("_")[0], orientation=key.split("_")[1]) for key in CASES}
    with _case_lock(out):
        queue = [key for key in CASES if _completed(out / key, identities[key]) is None]
        workers = {}
        env = dict(os.environ, OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", OMP_NUM_THREADS="1")
        while queue or workers:
            while queue and len(workers) < opts.workers and not (out / "PAUSE").exists():
                key = queue.pop(0)
                folder = out / key
                folder.mkdir(exist_ok=True)
                command = [sys.executable, "-m", __spec__.name, str(case.root), str(opts.workbook.absolute()),
                           str(out), "--worker", key]
                with (folder / "Worker.log").open("ab") as log:
                    workers[key] = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT, env=env)
            for key, process in list(workers.items()):
                if process.poll() is not None:
                    print(f"{key} stopped with exit {process.returncode}", flush=True)
                    del workers[key]
            if queue or workers:
                time.sleep(1)
        results = {key: _completed(out / key, identities[key]) for key in CASES}
        if any(result is None for result in results.values()):
            print("Incomplete pilot. Review Progress.json and Worker.log in the affected case.", flush=True)
            return 1
        comparison = _comparison(out, results)
        if opts.publish:
            _publish(case, out, results, comparison)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
