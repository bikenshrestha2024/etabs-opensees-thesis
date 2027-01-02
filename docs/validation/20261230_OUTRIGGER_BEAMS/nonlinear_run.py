"""One short nonlinear run of a trial building in the studied interval of one earthquake pair. Nothing else is started and no queue is touched.

    python -B docs/validation/20261230_OUTRIGGER_BEAMS/nonlinear_run.py <outputs folder> Gorkha XY            prepares and compares, no solution
    python -B docs/validation/20261230_OUTRIGGER_BEAMS/nonlinear_run.py <outputs folder> Gorkha XY --run      the same checks, then the run

``--layout M2 --place Nonlinear_M0_M6`` takes another layout from the folder that holds one set of bars for M0 to M6.
Every solver setting is compared with the last run of the present M5 building, so only the sizes, the bars, the coupling-beam demand and the earthquake can differ.
The runner follows docs/validation/20261229_REVIEW42/Trials/runner.py. All recorders are on: every member, the six forces of the steel plates, 375 wall cuts, the roof in X and Y.
[REF NBC105-2025 9.3, printed pp. 45-48; docs/source/components/nonlinear_time_history/damped_outrigger.py.md; README.md beside this file]
"""
import argparse
from contextlib import ExitStack
import csv
import ctypes
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sys
from unittest.mock import patch

if not __debug__:
    raise RuntimeError("Assertions must be on.")
STUDY, BASE = "OutriggerBeamsT1", "OutriggerBeams/T1"
DAMPERS = {"M2": 20, "M4": 20, "M6": 40}
GIB = 2 ** 30
FREE = dict(ram=5., commit=7., disk=25.)                 # GiB that must be free before the start
PATHS = {"output_dir", "live_control_folder", "wall_boundary_manifest", "reinforcement_design", "x_path", "y_path", "model_folder"}
OWN = {"expected_model_sha256", "expected_reinforcement_sha256", "expected_boundary_sha256", "coupling_beam_demand_sha256"}
MOTION = {"pair_id", "orientations", "record_start_s", "duration_s"}      # checked against the job
SECOND_BARS = "Line_Bars"                               # new bars of the same building beside the first set, see nonlinear_setup.setup_second
PAIR_BARS = "Pair_Bars"                                 # third set, see nonlinear_setup.setup_pairs and the T3 cutover below
PRESENT = "Study42/Trials/Runs/L5R40_M5_Kocaeli_YX_ULS_1/Identity.json"    # settings of the present M5 building


class Prepared(BaseException):
    """Ends a preparation at the door of the solver."""


def bar_folder(root, event=None, layout=None, orientation=None, part=None):
    """The folder with the adapter, the bars and the setup file of new runs. A later set counts once its Setup.json is written.

    M0 to M3 of Hector Mine XY part 2 were already running with line bars at the cutover.
    Only the three unstarted jobs join the paired set. Keep the original setup files immutable.
    """
    third = Path(root) / PAIR_BARS / "Setup.json"
    if (STUDY == "OutriggerBeamsT3" and Path(root).name == "Nonlinear_M0_M6"
            and (event, orientation, part) == ("Hector Mine", "XY", 2) and layout in ("M4", "M5", "M6")):
        if sha(third) != "d297cacc9e64395b02fe961b3b040a48a672a1980139588ddf61b4f3b4cecb31":
            raise ValueError("Hector Mine XY part 2 requires the verified T3 paired setup")
        return third.parent
    if third.is_file() and (event is None or event in read(third)["events"]):
        return third.parent
    second = Path(root) / SECOND_BARS
    return second if (second / "Setup.json").is_file() else Path(root)


def store(root, proof):
    """Where a run and its preparation lie. A proof run repeats a finished interval with the third set of bars and stays apart from the queue."""
    return Path(root) / "Proof" if proof else Path(root)


def own_recorders(root):
    """Use the recorder module beside the runs instead of the one in the locked program, and return its hash for the identity of the run.

    The locked one loses every result file after the 509th. The new bars need about 560. Recorders do not change the solution.
    [REF docs/source/components/nonlinear_time_history/full_recorders.py.md]
    """
    path = Path(root) / "Recorders/full_recorders.py"
    if not path.is_file():
        return {}
    import components.nonlinear_time_history as package

    spec = importlib.util.spec_from_file_location(package.__name__ + ".full_recorders", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = package.full_recorders = module
    spec.loader.exec_module(module)
    return dict(peak_recorders_sha256=sha(path))


def sha(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def read(path):
    return json.loads(Path(path).read_bytes())


def write(path, data):
    with Path(path).open("x", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, sort_keys=True, indent=2, allow_nan=False)
        f.write("\n")


def free():
    """Free physical memory, free commit and free disk space of the drive with the results, in GiB."""
    class Memory(ctypes.Structure):
        _fields_ = [("size", ctypes.c_uint32), ("load", ctypes.c_uint32)] + [(k, ctypes.c_uint64) for k in "phys ram page commit virt vfree extended".split()]
    m = Memory()
    m.size = ctypes.sizeof(m)
    assert ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return dict(ram=m.ram / GIB, commit=m.commit / GIB, disk=shutil.disk_usage(Path(__file__).anchor).free / GIB)


def differences(config, present):
    """Settings that differ from the present building, without paths, the earthquake and the hashes of the model and its bars."""
    skip = PATHS | OWN | MOTION
    return sorted(k for k in (set(config) | set(present)) - skip if config.get(k) != present.get(k))


def trial_job(job, setup, layout="M5"):
    """The job of the present building with the identity of the trial. Earthquake, interval and settings stay."""
    if job["study"] != "L5R40" or job["layout"] != layout or job["plan"]["level"] != "NONLINEAR_RC":
        raise ValueError(f"Not the nonlinear {layout} job of the present building.")
    own = setup.get("cases", {}).get(layout, setup)
    return dict(job, study=STUDY, id=job["id"].replace("L5R40_", STUDY + "_", 1), model_sha256=own["model_sha256"], config_sha256=own["config_sha256"],
                frame_sha256=setup["frame_sha256"], design_table_sha256=setup["table_sha256"], enable=False)


def damper_list(review, layout, hosts, first_tag):
    """The dampers of one layout as the solver takes them. Each replaces its own brace leg and has the fixed size of the study."""
    legs, size = review["proposed"], dict(Cd=5200, alpha=.4, K=362478.46104403114)
    if review["layout"] != layout or sorted(r["source_frame"] for r in legs) != sorted(hosts) or any(abs(r["parameters"][k] / v - 1) > 1e-9 for r in legs for k, v in size.items()):
        raise ValueError(f"{layout}: the dampers are not those of the study.")
    return [dict(r, kind="FVD", tag=first_tag + n, nominal_cd=5200., cd_factor=1.) for n, r in enumerate(legs, 1)]


def dampers(engine, case, layout, count):
    from components.model import damper_hosts

    if not count:
        return []
    review = read(damper_hosts.review_path(case.root, case.model_sha256))
    hosts = damper_hosts.trial_hosts(case.root, case.model_sha256, case.config_sha256, read(case.config_path))
    devices = damper_list(review, layout, [str(h) for h in hosts], engine.DEVICE_TAG_BASE)
    assert len(devices) == len(set(engine.host_element_tags(case.payload, devices))) == count
    return devices


def motions(outputs, job):
    """The two scaled components of the pair, checked against the job."""
    index, = (outputs / "Depth650_4000/Cases/M5").rglob("Linked_Motions.json")
    pair = [r for r in read(index)["records"] if r["event"] == job["plan"]["event"]]
    assert [r["component"] for r in pair] == ["A", "B"]
    for r, axis in zip(pair, "xy" if job["plan"]["orientation"] == "XY" else "yx", strict=True):
        assert r["content_hash"] == job[f"motion_{axis}_sha256"] == sha(index.parent / (r["content_hash"] + ".txt"))
        assert r["source_sha256"] == job[f"source_{axis}_sha256"] == sha(r["source"])
    return pair


def execute(outputs, job, pair, target, dry, place="Nonlinear", held=None):
    root, name = outputs / BASE / place, job["layout"]
    from matched_sections import runtime
    from wall_cuts import step_cuts

    held = held or bar_folder(root, job["plan"]["event"], name, job["plan"]["orientation"], job["plan"]["peak_part"])
    plan, bars = job["plan"], held / "Bars" / (name if place != "Nonlinear" else "")
    axis = plan["orientation"]
    prepared = read(outputs / PRESENT)
    with runtime(STUDY, name, bars, outputs=outputs) as ctx:
        recorders = own_recorders(root)              # before the solver asks for them
        from components.model import common_sections, lintel_demand_opensees as header
        from components.nonlinear_time_history import batch_execution, building_exploratory as building, peak_window, wall_coupling_checks as wall
        from components.ui.opensees_studio_case import load_case

        engine, case = ctx.runner, load_case(ctx.arm.case)
        assert case.can_launch_analyses and (case.model_sha256, case.config_sha256) == (job["model_sha256"], job["config_sha256"])
        layout = ctx.arm.cfg["outrigger_layout"]
        assert layout["variant"] == name and layout["damped"] == (name in DAMPERS) and ctx.arm.cfg["core_trial"]["plate_schedule_mm"] == job["plate_schedule_mm"]
        assert not common_sections.case_differences(case.root)              # the engine of the trial holds only the sizes of the trial
        assert engine.coupling_demand(case, "ULS") == ctx.arm.header and sha(ctx.arm.header) == read(bars / "Verified.json")["header_sha256"]
        assert sha(root / "Intervals/Intervals.json") == job["intervals_sha256"]
        with patch.object(peak_window, "STUDY", str(root / "Intervals")):
            piece = peak_window.published_piece(plan["event"], axis, plan["peak_part"], pair)
        assert all(piece[k] == plan[k] for k in ("start_s", "duration_s"))
        records, devices = pair if axis == "XY" else pair[::-1], dampers(engine, case, name, DAMPERS.get(name, 0))
        folder = target / f"{name}_{plan['event'].replace(' ', '-')}_{axis}_ULS_{plan['peak_part']}"
        folder.mkdir(parents=True)
        print("[OUTPUT]", folder, flush=True)
        write(folder / "Inputs.json", dict(numerical_sizing_sha256=None, device_basis="NUMERICAL_NOMINATION_ONLY" if devices else "NO_DEVICES", other_sections=[], linear_reference=None, plan=plan, scope=engine.SCOPE, layout=name,
              storeys=layout.get("storeys"), devices=devices, model_sha256=case.model_sha256, config_sha256=case.config_sha256, source_edb_sha256=case.source_edb_sha256, sizing_sha256=None,
              records=[{k: r[k] for k in ("event", "component", "dt", "duration", "source_sha256")} for r in records]))
        inputs = sha(folder / "Inputs.json")
        bound, solve, sample, recorder = step_cuts._identity(job, inputs), building.run, wall.PierForces.sample, None

        def gate(cfg):
            nonlocal recorder
            assert Path(cfg["output_dir"]) == folder / "NONLINEAR_RC" and Path(cfg["model_folder"]).resolve() == ctx.arm.case
            assert cfg["expected_model_sha256"] == job["model_sha256"] and cfg["pair_id"] == plan["event"] and cfg["orientations"] == [axis]
            assert (cfg["record_start_s"], cfg["duration_s"]) == (plan["start_s"], plan["duration_s"]) and cfg["supplemental_fvd"] == dict(devices=devices, host_policy="REPLACE")
            assert [sha(cfg[k]) for k in ("x_path", "y_path")] == [r["source_sha256"] for r in pair]      # always A and B. The solver turns them for YX
            for field, key in (("reinforcement_design", "expected_reinforcement_sha256"), ("wall_boundary_manifest", "expected_boundary_sha256")):
                path = Path(cfg[field])
                assert path.parent == folder and sha(path) == cfg[key] and read(path) == read(bars / path.name)
            strength = folder / "Coupling_Beam_Strength.json"
            assert cfg["expected_reinforcement_sha256"] == ctx.schedule_sha256 and sha(strength) == cfg["coupling_beam_demand_sha256"] and read(strength) == ctx.strength
            other = differences(dict(cfg, supplemental_fvd=dict(devices=[], host_policy="REPLACE")), prepared["config"])      # the dampers were compared above
            assert not other, f"Settings differ from the present building: {other}"
            assert all(cfg[k] for k in ("base_motion_audit", "all_members_nonlinear", "member_histories", "full_recorders", "energy_balance", "wall_coupling_checks"))
            assert [os.environ.get(k) for k in ("OPENSEES_SUPPORT_CASE", "OPENSEES_SEISMIC_MASS_POLICY", "OPENSEES_GRAVITY_PROFILE")] == ["PHYSICAL_32", "SOURCE_DISTRIBUTED", "SEISMIC_SOURCE"]
            identity = dict(binding=bound, job=job, inputs_sha256=inputs, engine_sha256=sha(engine.__file__), solver_sha256=sha(building.__file__), recorder_sha256=sha(step_cuts.__file__),
                            script_sha256=sha(__file__), bars_sha256=sha(bars / "Verified.json"), setup_sha256=sha(held / "Setup.json"), cuts=375, actions_per_cut=24, **recorders,
                            config={k: v for k, v in cfg.items() if k not in PATHS}, scope="Short diagnostic run of one trial. No approval of any member.")
            write(target / "Identity.json", identity)
            print("Every setting equals the present building.", job["id"], flush=True)
            if dry:
                raise Prepared
            assert identity == read(target.parents[1] / "Prepared" / job["id"] / "Identity.json")
            batch_execution.use_fast_cores(os.getpid())                 # as the queue does
            with ExitStack() as stack:
                def capture(piers, t, *, shared=None):
                    nonlocal recorder
                    assert shared is not None and not shared
                    if recorder is None:
                        recorder = stack.enter_context(step_cuts.Recorder(folder / "SignedCuts", job, inputs, piers))
                    assert recorder.p is piers
                    result = sample(piers, t, shared=shared)
                    recorder.capture(t, shared)
                    return result

                stack.enter_context(patch.object(wall.PierForces, "sample", capture))
                summary = solve(cfg)
            assert recorder is not None and recorder.receipt_sha256
            write(target / "Capture.json", dict(receipt_sha256=recorder.receipt_sha256, states=recorder.states, binding=bound))
            return summary

        with patch.object(building, "run", gate), patch.object(header, "run_lintel_demand", side_effect=RuntimeError("The demand is solved already.")):
            try:
                result = engine.run_nonlinear_rc(case, plan, devices, records, folder)
            except Prepared:
                return
        write(folder / "Completed.json", result)
        data = folder / "NONLINEAR_RC" / axis
        summary, index = read(data / "Case_Summary.json"), read(data / "Full_Recorder_Index.json")
        done = summary["completion_gate"]
        assert result["status"] == "NONLINEAR_RC_PROCESS_FINISHED" and done["accepted_states"] == recorder.states and done["time_monotonic"] and done["accepted_channels_finite"]
        assert summary["diagnostics"]["accepted_test_tolerance"] <= 1e-7 and not summary["diagnostics"].get("relaxed_tolerance_steps") and read(data / "Energy_Balance.json")["status"] == "PASS"
        assert index["status"] == "COMPLETE" and index["samples"] == recorder.states and not index["unread_elements"] and not index["unavailable_responses"]
        with (data / f"BaseShear_RoofDisplacement_{axis}.csv").open(encoding="utf-8-sig", newline="") as f:
            clock = [float(r["time_s"]) for r in csv.DictReader(f)]
        cuts = step_cuts.verify(folder / "SignedCuts", job, inputs, clock, read(data / "Wall_Pier_Section_Forces.json"), recorder.receipt_sha256)
        assert cuts["states"] == recorder.states and cuts["peak_matches"] == 375
        write(target / "Finished.json", dict(run=folder.name, gate=done, cuts=cuts, completed_sha256=sha(folder / "Completed.json"), member_sha256=sha(data / "Member_History.f32"),
                                             identity_sha256=sha(target / "Identity.json"), scope="Finished short run. The member checks follow."))
        print("Finished", job["id"], flush=True)


def to_log(path):
    """Send all output to a file. A run without a window has no other place for it, and the solver writes to the same two channels."""
    with open(path, "ab", buffering=0) as log:
        os.dup2(log.fileno(), 1)
        os.dup2(log.fileno(), 2)
    sys.stdout, sys.stderr = (open(k, "w", encoding="utf-8", buffering=1, closefd=False) for k in (1, 2))


def launcher(outputs, event, orientation, layout="M5", place="Nonlinear", part=1):
    """Write the file that starts one run without a command window. The run form shows the run, and the log lies beside this file."""
    root = Path(outputs) / BASE / place
    name = f"Run_{'' if place == 'Nonlinear' else layout + '_'}{event.replace(' ', '-')}_{orientation}{f'_{part}' if part > 1 else ''}"
    more = (f" --part {part}" if part > 1 else "") + ("" if place == "Nonlinear" else f" --layout {layout} --place {place}")
    settings = ("PYTHONUTF8=1", "PYTHONDONTWRITEBYTECODE=1", "MKL_THREADING_LAYER=SEQUENTIAL", "MKL_NUM_THREADS=1", "OMP_NUM_THREADS=1", "OPENBLAS_NUM_THREADS=1", "OPENSEES_LINTEL_FY_MPA=550")
    lines = ("@echo off", f"rem One short nonlinear run of a trial: {layout} {event} {orientation}. Progress: 02 NLTHA runs M0-M6.cmd", 'cd /d "%~dp0..\\Engine"', *(f"set {s}" for s in settings),
             f'start "" "{Path(sys.executable).with_name("pythonw.exe")}" -B "%~dp0nonlinear_run.py" "%~dp0..\\..\\.." "{event}" {orientation}{more} --run --log "%~dp0{name}.log"')
    path = root / f"{name}.cmd"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\r\n")
    return path


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("outputs", type=Path)
    p.add_argument("event")
    p.add_argument("orientation", choices=("XY", "YX"))
    p.add_argument("--part", type=int, default=1)
    p.add_argument("--layout", default="M5", choices=[f"M{i}" for i in range(7)])
    p.add_argument("--place", default="Nonlinear", choices=("Nonlinear", "Nonlinear_M0_M6"))
    p.add_argument("--run", action="store_true")
    p.add_argument("--proof", action="store_true", help="repeat a finished interval with the third set of bars, in the folder Proof")
    p.add_argument("--log", type=Path, help="file for all output, for a run without a window")
    p.add_argument("--launcher", action="store_true", help="only write the file that starts the run without a command window")
    a = p.parse_args()
    if a.launcher:
        return print(launcher(a.outputs, a.event, a.orientation, a.layout, a.place, a.part).name)
    if a.log:
        to_log(a.log)
    import psutil

    outputs = a.outputs.resolve()
    root = outputs / BASE / a.place
    scratch = root / "Scratch"
    scratch.mkdir(exist_ok=True)
    os.environ.update({k: "1" for k in ("MKL_NUM_THREADS", "OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS")}, MKL_THREADING_LAYER="SEQUENTIAL", OPENSEES_LINTEL_FY_MPA="550",
                      **{k: str(scratch) for k in ("MPLCONFIGDIR", "TEMP", "TMP", "TMPDIR")})
    psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS if a.run else psutil.IDLE_PRIORITY_CLASS)
    held = root / PAIR_BARS if a.proof else bar_folder(root, a.event, a.layout, a.orientation, a.part)
    sys.path[:0] = [str(held / "Adapter"), str(root)]
    name = f"L5R40_{a.layout}_{a.event.replace(' ', '-')}_{a.orientation}_ULS_{a.part}"
    job = trial_job(next(j for j in read(outputs / "Study42/Trials/Matrix.json") if j["id"] == name), read(held / "Setup.json"), a.layout)
    target = store(root, a.proof) / ("Runs" if a.run else "Prepared") / job["id"]
    assert not target.exists(), f"{target.name} exists already."
    room = free()
    print("Free GiB", {k: round(v, 1) for k, v in room.items()}, flush=True)
    if a.run and any(room[k] < v for k, v in FREE.items()):
        raise SystemExit("Too little free memory or disk space. Nothing was started.")
    execute(outputs, job, motions(outputs, job), target, not a.run, a.place, held)


if __name__ == "__main__":
    main()
