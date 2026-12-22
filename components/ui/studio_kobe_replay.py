"""Reproduce the registered, supplemental inverted-V Kobe SLS study.

[REF docs/source/components/ui/studio_kobe_replay.py.md]
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
from pathlib import Path
import time
import traceback

from components.inputs.export_mirror import require_unlinked_export_path
from components.inputs.output_contract import atomic_json, record_gui_analysis_outputs
from components.nbc105.clause_05_dynamic_characteristics import DRIFT_LIMITS
from components.shared.file_hashing import sha256_file
from components.ui.opensees_studio_case import load_case
from components.ui.opensees_studio_inputs import _linked_motions

STATE = "KOBE_SLS_FVD_REPLAY"


def screen(row, orientation, model):
    """Screen only complete 10 ms runs against the user's strict NBC §5.5.3 SLS target.

    [REF docs/source/components/ui/studio_kobe_replay.py.md]
    """
    if row["orientation"] != orientation or row.get("model_sha256", model) != model:
        raise ValueError("Different model or orientation.")
    peak = row["peak_edge"]
    ratio = float((peak[1] if isinstance(peak, list) else peak["Y"])["drift_ratio"])
    if not math.isfinite(ratio) or ratio < 0:
        raise ValueError("Invalid Y drift.")
    if row["status"] != "COMPLETE_RESEARCH_HISTORY":
        return "PARTIAL", ratio
    if (row.get("model_sha256") != model or row["accepted_steps"] != 4094 or row["dt_s"] != .01
            or not math.isclose(row["accepted_s"], 40.94, abs_tol=1e-8)):
        raise ValueError("Incomplete Kobe clock or inconsistent receipt.")
    return ("BELOW" if ratio < DRIFT_LIMITS["SLS"] else "AT OR ABOVE"), ratio


def link_path(case):
    """[REF docs/source/components/ui/studio_kobe_replay.py.md]"""
    return require_unlinked_export_path(case.root / "09_SOFTWARE_DIAGNOSTICS" / "OpenSees_Studio"
                                        / "Kobe_SLS_Study.json")


def _read(path):
    return json.loads(require_unlinked_export_path(path).read_bytes())


def bind(case, paths):
    """Link an existing trial without importing model data. [REF docs/source/components/ui/studio_kobe_replay.py.md]"""
    link = dict(model_sha256=case.model_sha256, config_sha256=case.config_sha256,
                source_edb_sha256=case.source_edb_sha256)
    for key in ("XY", "YX", "modal"):
        path = require_unlinked_export_path(Path(paths[key]).absolute())
        link[key] = dict(path=str(path), sha256=sha256_file(path))
    _validate(case, link)
    atomic_json(link_path(case), link)


def study(case):
    """Check both archived input cards and modal evidence before displaying either direction.

    [REF docs/source/components/ui/studio_kobe_replay.py.md]
    """
    return _validate(case, _read(link_path(case)))


def _validate(case, link):
    if (link["model_sha256"], link["config_sha256"], link["source_edb_sha256"]) != (
            case.model_sha256, case.config_sha256, case.source_edb_sha256):
        raise ValueError("Kobe study belongs to another export.")
    data = {}
    for key in ("XY", "YX", "modal"):
        path = require_unlinked_export_path(Path(link[key]["path"]))
        if sha256_file(path) != link[key]["sha256"]:
            raise ValueError(f"Changed {key} inputs.")
        data[key] = _read(path)
        if data[key]["model_sha256"] != case.model_sha256:
            raise ValueError("Changed Kobe assembly.")
    if (data["modal"]["source_edb_sha256"] != case.source_edb_sha256
            or data["XY"]["devices"] != data["YX"]["devices"] or len(data["XY"]["devices"]) != 48
            or data["XY"]["source_schedule_sha256"] != data["YX"]["source_schedule_sha256"]):
        raise ValueError("Modal source or common damper schedule differs.")
    for key in ("XY", "YX"):
        card = data[key]
        if (card["orientation"] != key or card["duration_s"] != 40.94 or card["dt_s"] != .01
                or len(card["motion"]) != 2
                or card["wall_edges"] != data["modal"]["wall_edges"]):
            raise ValueError("Kobe trial clock, direction or wall transfer differs.")
    if [r["sha256"] for r in data["XY"]["motion"]] != [r["sha256"] for r in reversed(data["YX"]["motion"])]:
        raise ValueError("YX does not reverse the XY pair.")
    return link, data


def _recorded_y(path):
    """Recompute the envelope at both edges of all floors and verify every timestamp."""
    columns = [f"S{i}_Y_edge{j}_drift" for i in range(1, 26) for j in (1, 2)]
    peak = count = 0
    with require_unlinked_export_path(path).open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.DictReader(stream)
        if not rows.fieldnames or len(set(rows.fieldnames)) != len(rows.fieldnames):
            raise ValueError("Missing or duplicate recorder headers.")
        for count, row in enumerate(rows, 1):
            if not math.isclose(float(row["time_s"]), count * .01, rel_tol=0, abs_tol=1e-8):
                raise ValueError("Discontinuous Kobe recorder.")
            for column in columns:
                value = abs(float(row[column]))
                if not math.isfinite(value):
                    raise ValueError("Nonfinite Kobe drift.")
                peak = max(peak, value)
    if count != 4094:
        raise ValueError("Incomplete Kobe recorder.")
    return peak


def progress(case, link):
    """[REF docs/source/components/ui/studio_kobe_replay.py.md]"""
    if study(case)[0] != link:
        raise ValueError("Reopen the changed study.")
    lines = []
    for key in ("XY", "YX"):
        folder = Path(link[key]["path"]).parent
        row = _read(folder / "Progress.json")
        state, drift = screen(row, key, case.model_sha256)
        if state != "PARTIAL":
            if row != _read(folder / "Completed.json"):
                raise ValueError("Kobe completion and progress receipts disagree.")
            if _recorded_y(folder / "Kobe_Story_and_Base_History.csv") != drift:
                raise ValueError("Recorded Y drift differs from the reported peak.")
        lines.append(f"{key}   {row['accepted_s']:.2f} / 40.94 s     Y edge {drift:.4%}   {state}")
    return "\n".join(lines)


def _algorithm(method, duration):
    if method == "Newton":
        return ("Newton",)
    if method == "KrylovNewton" and duration == .1:
        return ("KrylovNewton", "-maxDim", 5)
    raise ValueError("KrylovNewton is limited to the 0.10 s benchmark.")


def _solve(case, inputs, periods, out, duration, method="Newton"):
    algorithm = _algorithm(method, duration)
    import numpy as np
    import openseespy.opensees as ops
    from OpenSees_Step13_Analysis_Basis_V115 import rayleigh_coefficients
    from components.gravity.solver_stack import run_gravity_stage
    from components.model.assembly import build_complete_model
    from components.model.support_case_contract import PROJECT_PRIMARY_32
    from components.nbc105.constants import GRAVITY_M_S2
    from components.nonlinear_time_history.full_record_gate import verify_committed_transient_increment
    from components.sections.devices import add_fvd_link, define_fvd_material
    from components.shared.response_recorders import append_base_shear, support_resultants
    from components.shared.runtime_utilities import add_path_excitation

    orientation = inputs["orientation"]
    rows = inputs["devices"]
    dt = inputs["dt_s"]
    status = out / "Progress.json"
    registered = [row for row in _linked_motions(case) if row["event"] == "Kobe"]
    if len(registered) != 2 or len(inputs["motion"]) != 2:
        raise ValueError("Link the two registered Kobe components first.")
    paths = []
    for row, source in zip(inputs["motion"], registered if orientation == "XY" else registered[::-1], strict=True):
        path = require_unlinked_export_path(Path(row["path"]))
        samples = np.loadtxt(path)
        if (sha256_file(path) != row["sha256"] or samples.shape != (4095,)
                or not np.array_equal(samples, np.loadtxt(source["samples_path"]))):
            raise ValueError("Kobe history does not match the registered samples.")
        paths.append(path)
    if len(case.payload["diaphragms"]) != 25 or case.payload["etabs_beam_weight_policy"] != "ETABS_BEAM_CLEAR_LENGTH":
        raise ValueError("This study requires the 25-storey clear-beam SLS export.")
    os.environ.update(OPENSEES_SUPPORT_CASE="PHYSICAL_32", OPENSEES_SEISMIC_MASS_POLICY="SOURCE_DISTRIBUTED",
                      OPENSEES_GRAVITY_PROFILE="SEISMIC_SOURCE")
    atomic_json(status, dict(status="BUILDING", orientation=orientation, duration_s=duration))
    wall_clock = time.perf_counter()
    native = build_complete_model(case.root, limit_state="SLS", preload=False,
                                  element_map_output=out / "Native_Element_Map.json")
    if (native["elastic_wall_edges"] != inputs["wall_edges"] or native["model_config_sha256"] != case.config_sha256
            or native["geometric_transformation"] != "PDelta" or native["wall_stiffness_factor"] != .70
            or native["fvd_parameters"]):
        raise ValueError("Changed wall edges, stiffness, transformation, devices or model settings.")
    for i, row in enumerate(rows, 1):
        row["solver_id"] = 710000 + i
        p = row["parameters"]
        define_fvd_material(ops, material_tag=row["solver_id"], K=p["K"], Cd=p["Cd"],
                            alpha=p["alpha"], gap_length=p.get("LGap", 0.0))
        add_fvd_link(ops, element_tag=row["solver_id"], i_node=row["node_i"],
                     j_node=row["node_j"], material_tag=row["solver_id"])
    motion = [{"path": str(p), "sha256": sha256_file(p)} for p in paths]

    atomic_json(out / "Inputs.json", dict(model_sha256=case.model_sha256, wall_edges=native["elastic_wall_edges"],
                source_schedule_sha256=inputs["source_schedule_sha256"], devices=rows, motion=motion,
                duration_s=duration, dt_s=dt, orientation=orientation, algorithm=algorithm,
                scope="Native elastic PDelta tower with supplemental nonlinear Maxwell links. "
                      "Research geometry and joint forces only. Existing braces and weight are retained."))
    supports = sorted(PROJECT_PRIMARY_32)
    gravity = run_gravity_stage(ops, supports, native["applied_vertical_load_kN"], model_nodes=ops.getNodeTags(),
                                nsteps=20, system="UmfPack")
    if not gravity["gravity_frozen"]:
        raise RuntimeError("Gravity did not freeze.")
    atomic_json(out / "Gravity.json", gravity)
    def device_force(row):
        return float(ops.eleResponse(row["solver_id"], "basicForce")[0])
    def device_deformation(row):
        return float(ops.eleResponse(row["solver_id"], "basicDeformation")[0])
    starting_forces = np.array([device_force(r) for r in rows])
    starting_lengths = np.array([device_deformation(r) for r in rows])
    if not np.all(np.isfinite(starting_forces)) or max(abs(starting_forces)) >= 0.001:
        raise RuntimeError("Damper has unintended force after gravity.")
    base_ref = support_resultants(ops, supports)
    floors = sorted(case.payload["diaphragms"], key=lambda f:f["master_xyz"][2])
    tags = [f["master_tag"] for f in floors]
    floor_xyz = np.array([f["master_xyz"] for f in floors])
    heights = np.diff(floor_xyz[:,2], prepend=case.payload["base_z_m"])
    coords = [np.array([case.payload["nodes"][str(n)] for n in f["slave_node_tags"]
                        if str(n) in case.payload["nodes"]]) for f in floors]
    bounds = np.array([[xy[:, :2].min(0), xy[:, :2].max(0)] for xy in coords])
    initial = np.array([ops.nodeDisp(n) for n in tags])
    am, bkc = rayleigh_coefficients(*periods["rayleigh_periods_s"], 0.05)
    ops.rayleigh(am, 0., 0., bkc)
    sample_times = np.arange(4095) * .01
    acceleration = np.column_stack([np.loadtxt(path) for path in paths]) * GRAVITY_M_S2
    for j, path in enumerate(paths, 1):
        add_path_excitation(ops, direction=j, dt=0.01, file_path=path, factor=GRAVITY_M_S2)
    ops.wipeAnalysis()
    ops.constraints("Transformation")
    ops.numberer("RCM")
    ops.system("UmfPack")
    ops.test("NormDispIncr", 1e-7, 24)
    ops.algorithm(*algorithm)
    ops.integrator("Newmark", 0.5, 0.25)
    ops.analysis("Transient")
    drift = np.zeros((2, 25, 2))
    point = [{}, {}]
    force_peak = np.zeros(len(rows))
    stroke_peak = np.zeros(len(rows))
    reaction_repeat_change = 0.
    nsteps = round(duration / dt)

    started = time.perf_counter()
    solver_seconds = 0.
    iterations = 0
    with (out / "Kobe_Story_and_Base_History.csv").open("w", newline="", encoding="utf-8") as g, \
         (out / "Kobe_Device_History.csv").open("w", newline="", encoding="utf-8") as d:
        history, devices = None, None
        for step in range(1, nsteps + 1):
            before = float(ops.getTime())
            tick = time.perf_counter()
            code = ops.analyze(1, dt)
            solver_seconds += time.perf_counter() - tick
            if code != 0:
                atomic_json(status, dict(status="FAILED_STEP", orientation=orientation, accepted_steps=step-1,
                            accepted_s=before, analysis_return=code, duration_s=duration))
                raise RuntimeError(f"OpenSees return {code} at target {step*dt:g} s")
            t = verify_committed_transient_increment(before, ops.getTime(), dt)["end_time_s"]
            iterations += ops.testIter()
            u = np.array([ops.nodeDisp(n) for n in tags]) - initial
            a = np.array([ops.nodeAccel(n) for n in tags])
            forces = np.array([device_force(r) for r in rows])
            response = dict(time_s=t)
            append_base_shear(response, ops, supports, base_ref)
            reaction_repeat_change = max(reaction_repeat_change,
                                         float(np.max(abs(forces - [device_force(r) for r in rows]))))
            extension = np.array([device_deformation(r) for r in rows]) - starting_lengths
            spring = (forces - starting_forces) / [r["parameters"]["K"] for r in rows]
            stroke = extension - spring
            force_peak = np.maximum(force_peak, abs(forces))
            stroke_peak = np.maximum(stroke_peak, abs(stroke))
            for axis, dirn in enumerate("XY"):
                perp = 1-axis
                positions = bounds[:, :, perp]
                rotation_sign = -1 if axis == 0 else 1
                upper = u[:, axis, None] + rotation_sign * (positions-floor_xyz[:, perp, None]) * u[:, 5, None]
                lower = np.zeros_like(upper)
                lower[1:] = (u[:-1, axis, None] + rotation_sign *
                             (positions[1:]-floor_xyz[:-1, perp, None])*u[:-1, 5, None])
                val = (upper - lower) / heights[:, None]
                k, e = np.unravel_index(np.argmax(abs(val)), val.shape)
                if not point[axis] or abs(val[k,e]) > point[axis]["drift_ratio"]:
                    point[axis] = dict(drift_ratio=float(abs(val[k,e])), signed_ratio=float(val[k,e]),
                                       time_s=t, storey=int(k)+1, edge=int(e)+1)
                drift[axis] = np.maximum(drift[axis], abs(val))
                ground = np.interp(t, sample_times, acceleration[:, axis])
                for k in range(len(tags)):
                    response.update({f"S{k+1}_{dirn}_disp_m": u[k, axis],
                                     f"S{k+1}_{dirn}_absolute_accel_m_s2": a[k, axis] + ground,
                                     f"S{k+1}_{dirn}_relative_accel_m_s2": a[k, axis],
                                     f"S{k+1}_{dirn}_edge1_drift": val[k, 0],
                                     f"S{k+1}_{dirn}_edge2_drift": val[k, 1]})
                response[f"roof_U{dirn}_m"] = u[-1, axis]
            if not all(math.isfinite(v) for v in response.values()) or not np.all(np.isfinite(stroke)):
                raise RuntimeError(f"Nonfinite recorder at {t:g} s")
            dev = dict(time_s=t)
            for j, row in enumerate(rows):
                tag = row["solver_id"]
                dev.update({f"{tag}_force_kN": forces[j], f"{tag}_piston_stroke_m": stroke[j]})
            if history is None:
                history = csv.DictWriter(g, list(response))
                devices = csv.DictWriter(d, list(dev))
                history.writeheader()
                devices.writeheader()
            history.writerow(response)
            devices.writerow(dev)
            if step % 10 == 0 or step == nsteps:
                g.flush()
                d.flush()
                atomic_json(status, dict(status="RUNNING", orientation=orientation, accepted_steps=step,
                            accepted_s=t, duration_s=duration, peak_edge=point, iterations=iterations,
                            solver_seconds=solver_seconds, elapsed_s=time.perf_counter()-started))
                print(orientation, f"{t:.3f} / {duration:g} s", point, flush=True)
    verdict = dict(status="COMPLETE_RESEARCH_HISTORY" if duration == 40.94 else "COMPLETE_PREFIX_ONLY",
                   algorithm=algorithm,
                   orientation=orientation, accepted_s=float(ops.getTime()), accepted_steps=nsteps,
                   dt_s=dt, model_sha256=case.model_sha256, peak_edge=dict(zip("XY", point)), drift_by_storey=drift.tolist(),
                   peak_force_kN=float(max(force_peak)), peak_piston_stroke_mm=float(1000*max(stroke_peak)),
                   peak_initial_force_kN=float(max(abs(starting_forces))),
                   peak_force_reaction_repeat_change_kN=reaction_repeat_change,
                   elapsed_s=time.perf_counter()-wall_clock, solver_seconds=solver_seconds,
                   test_iterations=iterations)
    if duration == 40.94 and _recorded_y(out / "Kobe_Story_and_Base_History.csv") != point[1]["drift_ratio"]:
        raise RuntimeError("Y drift recorder check failed.")
    atomic_json(out / "Completed.json", verdict)
    atomic_json(status, verdict)


def main(argv=None):
    """[REF docs/source/components/ui/studio_kobe_replay.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("export", type=Path)
    parser.add_argument("study_sha256")
    parser.add_argument("orientation", choices=["XY", "YX"])
    parser.add_argument("--duration", type=float, choices=[.1, 40.94], default=.1)
    parser.add_argument("--method", choices=["Newton", "KrylovNewton"], default="Newton")
    args = parser.parse_args(argv)
    _algorithm(args.method, args.duration)
    case = load_case(args.export)
    if not case.can_launch_analyses or sha256_file(link_path(case)) != args.study_sha256:
        raise ValueError("Reopen the saved Kobe study before replay.")
    _, data = study(case)
    out = require_unlinked_export_path(case.root / "07_NONLINEAR_TIME_HISTORY" / STATE /
                                       f"{args.orientation}_{time.time_ns()}")
    out.mkdir(parents=True)
    status = "FAILED"
    try:
        _solve(case, data[args.orientation], data["modal"], out, args.duration, args.method)
        status = "COMPLETED_SOLVER_ONLY"
    except Exception:
        (out / "Failure.log").write_text(traceback.format_exc(), encoding="utf-8")
        raise
    finally:
        current = load_case(args.export)
        if (current.model_sha256, current.config_sha256, current.source_edb_sha256) == (
                case.model_sha256, case.config_sha256, case.source_edb_sha256):
            record_gui_analysis_outputs(case.root, "NLTHA", f"Kobe_{args.orientation}_{args.duration:g}s_{args.method}", STATE,
                                        model_sha256=case.model_sha256, status=status, files=list(out.glob("*")),
                                        snapshot=True)


if __name__ == "__main__":
    main()
