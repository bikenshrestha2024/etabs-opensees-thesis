"""Isolated M5 B21 Gorkha XY trial. Default operation verifies inputs without starting OpenSees.

[REF docs/source/docs/validation/20261230_OUTRIGGER_BEAMS/brace21.py.md]
"""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from unittest.mock import patch

import nonlinear_run as runner
import nonlinear_setup as setup
from nonlinear_run import read, sha

HERE = Path(__file__).resolve().parent
STUDY, BASE = "OutriggerBeamsB21", "OutriggerBeams/B21"
JOB = STUDY + "_M5_Gorkha_XY_ULS_1"
MODEL = "5d52dca209503f73f5ff8f20e510065f00cc3ffe87cb03da9346dbb63222b8b9"
CONFIG = "bf711390a3fab04f43e93810acf04ef829ed36c5ca5b1068377a474e4a0cadbf"
TABLE = "ed82f5b1d3daaa2df5a14a8b35141e2ae0b21262de6c74ae5bb18cca0b4b605f"
FRAME = "4b1b49dcb266c4155d420e26791e736ace0d9fc3bc2424d3eb349a04b06845e1"
COMMON = "OutriggerBeams/T1/Nonlinear_M0_M6"
MODAL = dict(runner.FREE, ram=6.)
SETTINGS = dict(study=STUDY, model_sha256=MODEL, config_sha256=CONFIG, table_sha256=TABLE,
                frame_sha256=FRAME, changed_zones=74, changed_beams=26, approved=False)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def build(outputs):
    """Optional fresh build only. The builder loads a private engine and changes directory."""
    import brace21_links
    import build_trials
    base = outputs / BASE
    require(not base.exists(), "B21 already exists")
    build_trials.TRIALS["B21"] = (950, (406.4, 21))
    build_trials.build(outputs, base.parent, "B21")
    brace21_links.build(outputs / COMMON / "Adapter/Tables", base / "Nonlinear/Adapter/Tables")


def control(outputs):
    return read(outputs / COMMON / "Prepared" / JOB.replace(STUDY, "OutriggerBeamsT1") / "Identity.json")


def header(base):
    return base / "Cases/M5/07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER/Coupling_Beam_Demand" / (
        f"ULS_TBI_{MODEL[:12]}_{CONFIG[:12]}.json")


def adapter(base, folder, demand_hash):
    """Materialize B21 bindings. A missing header is allowed only in the disposable geometry audit."""
    present = read(base.parents[1] / "Study42/Adapter/Pins.json")["L5R40"]
    pins = {STUDY: dict(cases=dict(M5=dict(model=MODEL, config=CONFIG, header=demand_hash)),
                        engine=setup.engine_pins(present["engine"], base / "Engine"))}
    text = json.dumps(pins, indent=1, sort_keys=True) + "\n"
    here = folder / "Adapter"
    with (here / "Pins.json").open("x", encoding="utf8", newline="\n") as f:
        f.write(text)
    with patch.object(setup, "STUDY", STUDY), patch.object(setup, "BASE", BASE):
        setup.common_files(folder, here, text, TABLE, FRAME)
    script = folder / "nonlinear_run.py"
    old = 'STUDY, BASE = "OutriggerBeamsT1", "OutriggerBeams/T1"'
    source = setup.swap(script.read_text("utf8"), [(old, f'STUDY, BASE = "{STUDY}", "{BASE}"')])
    script.write_text(source, encoding="utf8", newline="\n")
    if demand_hash:
        runner.write(folder / "Setup.json", dict(SETTINGS, header_sha256=demand_hash))


def audit(outputs):
    """Verify the exact model and all assignments in a temporary copy before using solver memory."""
    base = outputs / BASE
    built = read(base / "Built.json")
    expected = dict(study=STUDY, trial="B21", layout="M5", steel_legs=112, dampers=0, beams=56,
                    width_mm=950, depth_mm=1150, brace_mm=[406.4, 21], model_sha256=MODEL, config_sha256=CONFIG)
    require(all(built[k] == v for k, v in expected.items()), "Unexpected B21 building")
    require(tuple(sha(base / "Cases/M5" / k) for k in setup.PINNED) == (MODEL, CONFIG), "Building changed")
    tables = base / "Nonlinear/Adapter/Tables"
    require(sha(tables / "Digest.json") == TABLE, "Unexpected B21 schedule")
    old = control(outputs)["job"]
    job, = (j for j in read(outputs / "Study42/Trials/Matrix.json") if j["id"] == JOB.replace(STUDY, "L5R40"))
    require(job["plan"] == old["plan"] and job["plate_schedule_mm"] == [55] * 5 + [36] * 20,
            "Gorkha interval or plate schedule differs")
    runner.motions(outputs, job)
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        shutil.copytree(tables, root / "Adapter/Tables")
        adapter(base, root, None)
        module = setup.load("b21_input", root / "Adapter/matched_sections.py")
        arm = module._arm(outputs, STUDY, "M5")
        require(arm.header == header(base) and len(arm.diagonal) == 100 and len(arm.thickness) == 3200,
                "Wall or coupling beam inventory differs")
        from components.model import common_sections
        require(not common_sections.case_differences(arm.case), "Installed sizes differ")
        compile((root / "nonlinear_run.py").read_bytes(), "nonlinear_run.py", "exec")
    return expected


def verify_prepared(outputs, prepared):
    ref = control(outputs)
    identity = read(prepared / "Identity.json")
    job = identity["job"]
    expected = dict(ref["job"], id=JOB, study=STUDY, model_sha256=MODEL, config_sha256=CONFIG,
                    frame_sha256=FRAME, design_table_sha256=TABLE)
    require(job == expected, "Job differs from common T1 beyond building identity")
    require(identity["cuts"] == 375 and identity["actions_per_cut"] == 24 and
            not runner.differences(identity["config"], ref["config"]), "Recorder or solver settings differ")


def verify_finished(run):
    done = read(run / "Finished.json")
    folder = run / "M5_Gorkha_XY_ULS_1"
    require(done["run"] == folder.name and done["cuts"]["peak_matches"] == 375 and
            done["identity_sha256"] == sha(run / "Identity.json") and
            done["completed_sha256"] == sha(folder / "Completed.json"), "Missing completion evidence")
    legs = read(folder / "NONLINEAR_RC/XY/Buckling_Braces.json")["braces"]
    require(len(legs) == len({r["tag"] for r in legs}) == 112 and
            all(r["round"] and abs(r["width_m"] - .4064) < 1e-9 and abs(r["wall_m"] - .021) < 1e-9
                for r in legs), "Installed brace inventory differs")


@contextmanager
def exclusive(base):
    import msvcrt
    with (base / "Supervisor.lock").open("a+b") as f:
        f.seek(0)
        msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        try:
            yield
        finally:
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)


def guard(outputs):
    base = outputs / BASE
    require((outputs / "Study42/Trials/PAUSE_STARTS").is_file(), "L5R40 hold is missing")
    require(not (base / "PAUSE_STARTS").exists(), "B21 new starts held")
    require(not (base / "Nonlinear/Runs" / JOB).exists(), "B21 run already exists")


def progress(base, status, message, **more):
    data = dict(status=status, message=message, utc=datetime.now(timezone.utc).isoformat(),
                pid=os.getpid(), job=JOB, **more)
    tmp = base / f"Progress.{os.getpid()}.tmp"
    tmp.write_text(json.dumps(data, indent=2) + "\n", "utf8")
    for i in range(10):
        try:
            tmp.replace(base / "Progress.json")
            return
        except PermissionError:
            if i == 9:
                raise
            time.sleep(.2)


def wait_free(outputs, stage, limits):
    count = 0
    while count < 3:
        guard(outputs)
        room = runner.free()
        room["disk"] = shutil.disk_usage(outputs).free / 2**30
        count = count + 1 if all(room[k] > v for k, v in limits.items()) else 0
        message = (f"{stage} · RAM {room['ram']:.2f}/{limits['ram']:g}, commit {room['commit']:.2f}/"
                   f"{limits['commit']:g}, disk {room['disk']:.1f}/{limits['disk']:g} GiB free/needed · {count}/3 checks")
        progress(outputs / BASE, "Waiting for resources", message, available=room, required=limits, samples=count)
        if count < 3:
            time.sleep(15)
    guard(outputs)


def dispatch(outputs):
    """Run only the B21 job. The original queue, its controls and the control cases are read-only."""
    base = outputs / BASE
    root = base / "Nonlinear"
    runner_file = root / "nonlinear_run.py"
    bars = root / "Bars"
    prepared = root / "Prepared" / JOB
    run = root / "Runs" / JOB
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH" and not k.startswith("OPENSEES_")}
    env.update(PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1", OPENSEES_LINTEL_FY_MPA="550",
               MKL_THREADING_LAYER="SEQUENTIAL", OMP_NUM_THREADS="1", MKL_NUM_THREADS="1",
               OPENBLAS_NUM_THREADS="1", NUMEXPR_NUM_THREADS="1")

    def child(label, *args, reporting=False):
        if not reporting:
            guard(outputs)
        cmd = [Path(sys.executable).with_name("python.exe"), "-B", "-u", "-X", "utf8", *args]
        with (base / "B21.log").open("ab", buffering=0) as log:
            proc = subprocess.Popen(cmd, cwd=base / "Engine", env=env, stdin=subprocess.DEVNULL,
                                    stdout=log, stderr=log, creationflags=subprocess.CREATE_NO_WINDOW)
            progress(base, label, "M5 Gorkha XY · B21", child_pid=proc.pid)
            result = proc.wait()
        if result:
            with (base / "B21.log").open("rb") as log:
                log.seek(max(0, os.fstat(log.fileno()).st_size - 1200))
                tail = log.read().decode("utf8", "replace").strip()
            if tail.endswith("Too little free memory or disk space.") and not run.exists():
                return False
            raise RuntimeError(f"{label} exited with {result}. See B21.log")
        return True

    guard(outputs)
    require(child("Checking inputs", Path(__file__).resolve(), outputs), "Input audit incomplete")
    while True:
        if not header(base).exists():
            wait_free(outputs, "96 modes", MODAL)
        if child("96-mode coupling demand", HERE / "nonlinear_demand.py", base, "M5"):
            break
    guard(outputs)
    digest = sha(header(base))
    if not (root / "Setup.json").exists():
        adapter(base, root, digest)
    require(read(root / "Setup.json") == dict(SETTINGS, header_sha256=digest), "B21 setup changed")
    if not bars.exists():
        require(child("Verifying members", root / "Adapter/check_adapter.py", STUDY, "M5", bars,
                      "--outputs", outputs), "Adapter verification incomplete")
    checked = read(bars / "Verified.json")
    require(checked["verified_commands"] and checked["model_sha256"] == MODEL and
            checked["header_sha256"] == digest and checked["mechanical_frame_sha256"] == FRAME,
            "Assignment receipt differs")
    if not prepared.exists():
        require(child("Preparing interval", runner_file, outputs, "Gorkha", "XY"), "Preparation incomplete")
    verify_prepared(outputs, prepared)
    while True:
        wait_free(outputs, "NLTHA", runner.FREE)
        if child("NLTHA worker", runner_file, outputs, "Gorkha", "XY", "--run"):
            break
    verify_finished(run)
    try:
        child("Interval complete", HERE / "nonlinear_report.py", "report", run / "M5_Gorkha_XY_ULS_1",
              base / "Report", reporting=True)
    except Exception:
        with (base / "B21.log").open("a", encoding="utf8") as log:
            traceback.print_exc(file=log)
        progress(base, "Interval complete", "375 wall cuts verified. Check report error in B21.log.")
        return
    progress(base, "Interval complete", "375 wall cuts verified. See Report for member checks.")


def main():
    import psutil
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("outputs", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--build", action="store_true")
    mode.add_argument("--run", action="store_true")
    options = parser.parse_args()
    outputs = options.outputs.resolve()
    if options.build:
        return build(outputs)
    if not options.run:
        return print(json.dumps(audit(outputs)))
    base = outputs / BASE
    with exclusive(base):
        guard(outputs)
        try:
            dispatch(outputs)
        except Exception as exc:
            with (base / "B21.log").open("a", encoding="utf8") as log:
                traceback.print_exc(file=log)
            progress(base, "Stopped", str(exc))
            raise


if __name__ == "__main__":
    main()
