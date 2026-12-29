"""Finite serial batch for the selected M5 plate diagnostic, with a fresh subprocess per solve."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
MATRIX = "067e2de8c9a6e249dd4a89571ccc2c4f6efe8a156db53f3d83ea4ccb7bfee1ea"
RUNNER = "37fce75f2f2dc746a4660cfeb6fbb8c444749a97b05cc091c3fc51d513434f05"

def digest(f):
    with f.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def check_files():
    assert HERE == Path.cwd().parent / "outputs/Study42/Trials"
    assert digest(HERE / "runner.py") == RUNNER
    assert digest(HERE / "Matrix.json") == MATRIX
    assert Path(sys.executable).resolve() == Path("D:/condaenvs/etabs_env312/python.exe").resolve()
    for folder in (HERE, HERE.parent / "Kocaeli", HERE.parents[1] / "Study40/Studio"):
        assert not any((folder / name).exists() for name in ("Pause", "STOP", "PAUSE_STARTS"))

def finished(target, job):
    # A diagnostic completes only after signed force readback. Never infer a member pass.
    info = json.loads((target / "Finished.json").read_bytes())
    gate = info["gate"]
    assert gate["status"] == "TRUNCATED_DIAGNOSTIC" and not gate["full_record_completed"]
    assert gate["time_monotonic"] and gate["accepted_channels_finite"]
    assert abs(gate["achieved_time_s"] - job["plan"]["duration_s"]) <= 1e-8
    assert info["signed"]["states"] == gate["accepted_states"] and info["signed"]["peak_matches"] == 375
    folder = target / info["run"]
    assert folder.resolve().parent == target
    assert digest(folder / "Completed.json") == info["completed_sha256"]
    assert json.loads((target / "Identity.json").read_bytes())["job"] == job

def run(args):
    import msvcrt
    import psutil
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
    check_files()
    jobs = [j for j in json.loads((HERE / "Matrix.json").read_bytes()) if j["layout"] == "M5"]
    assert len(jobs) == len({j["id"] for j in jobs}) == 19
    assert len({j["plan"]["event"] for j in jobs}) == 8
    assert all(j["study"] == "L5R40" and j["enable"] is False for j in jobs)
    with (HERE / "M5Batch.lock").open("a+b") as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        for j in jobs:
            check_files()
            name = j["id"]
            target = HERE / "Runs" / name
            assert target.resolve() == target
            if target.exists():
                finished(target, j)
                print("Verified previous diagnostic", name, flush=True)
                continue
            command = [sys.executable, "-B", "-u", "-X", "utf8", str(HERE / "runner.py"), name]
            subprocess.run(command, check=True)
            if not args.start:
                continue
            check_files()
            logs = HERE / "Logs"
            assert logs.resolve() == logs
            logs.mkdir(exist_ok=True)
            for attempt in range(61):
                check_files()
                log = logs / f"{name}_{time.time_ns()}.log"
                print("Validating resources before", name, log.name, flush=True)
                with log.open("xb") as stream:
                    result = subprocess.run(command + ["--run-one"], stdout=stream, stderr=subprocess.STDOUT)
                if result.returncode == 0:
                    break
                if result.returncode != 2 or target.exists() or attempt == 60:
                    raise SystemExit(f"Check {log.name} before proceeding")
                print("Resource check deferred. No solve started.", flush=True)
                time.sleep(90)
            finished(target, j)
            print("Checked accepted states", name, flush=True)
    print("Batch complete" if args.start else "Inspection complete", flush=True)

if __name__ == "__main__":
    if not __debug__ or os.name != "nt":
        raise RuntimeError("Windows and enabled checks are required")
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--start", action="store_true", help="Run outstanding M5 trial windows in order")
    run(parser.parse_args())
