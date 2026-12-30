"""Private T3 controller. Only --run dispatches the exact seven staged jobs.
[REF docs/source/docs/validation/20261230_REVIEW57/dispatch57.py.md]
"""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path


def read(p):
    return json.loads(p.read_bytes())


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def header_ready(root, job):
    m = job["layout"]
    case = read(root / "Setup.json")["cases"][m]
    path = (
        root.parent
        / "Cases"
        / m
        / "07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER/Coupling_Beam_Demand"
        / (
            "ULS_TBI_"
            + case["model_sha256"][:12]
            + "_"
            + case["config_sha256"][:12]
            + ".json"
        )
    )
    try:
        return read(path)["nmodes"] == 96
    except (OSError, json.JSONDecodeError):
        return False


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run", action="store_true")
    p.add_argument("--workers", type=int, default=4, choices=range(1, 5))
    p.add_argument("--check", choices=[f"M{i}" for i in range(7)])
    a = p.parse_args()
    if not __debug__ or a.run and a.check:
        raise ValueError("Check and dispatch are separate")
    root = Path(__file__).resolve().parent
    outputs = root.parents[2]
    source = Path(read(root / "Paths.json")["repository"])
    scripts = source / "docs/validation/20261230_REVIEW57"
    tools = scripts.parent / "20261230_OUTRIGGER_BEAMS"
    assert root == outputs / "OutriggerBeams/T3/Critical"
    assert sha(scripts / "dispatch57.py") == sha(Path(__file__))
    sys.path[:0] = [str(tools), str(source)]
    import nonlinear_queue as queue
    import nonlinear_run as nr
    import nonlinear_setup as ns

    nr.STUDY, nr.BASE, ns.ALL = "OutriggerBeamsT3", "OutriggerBeams/T3", "Critical"
    setup = read(root / "Setup.json")
    jobs = setup["plan"]
    assert len(jobs) == 7 and setup["study"] == nr.STUDY
    assert {r["layout"] for r in jobs} == {f"M{i}" for i in range(7)}
    assert all(r["orientation"] == "XY" and r["part"] == 1 for r in jobs)
    if not a.check and not a.run:
        for job in jobs:
            print(queue.run_name(job), queue.state(root / "Runs", job, set()))
        return
    if a.run:
        nr.to_log(root / "Logs/Controller.log")

    def prepare(job):
        m = job["layout"]
        name = queue.run_name(job)
        log = root / "Logs" / f"{name}_bind.log"
        with log.open("ab") as f:
            subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(scripts / "batch57.py"),
                    str(outputs),
                    "--bind",
                    m,
                ],
                stdout=f,
                stderr=f,
                check=True,
                creationflags=queue.NO_WINDOW,
                timeout=700,
            )
        file = root / "Prepared" / name / "Identity.json"
        if not file.exists():
            call, kw = queue.command(outputs, root, job, name + "_prepare.log")
            subprocess.run(call, check=True, timeout=900, **kw)
        result = read(file)
        assert result["setup_sha256"] == sha(root / "Setup.json") and result[
            "script_sha256"
        ] == sha(root / "nonlinear_run.py")
        assert result["bars_sha256"] == sha(root / "Bars" / m / "Verified.json")
        assert result["job"]["id"] == name
        assert (
            result["config"]["duration_s"] == job["length_s"]
            and result["config"]["record_start_s"] == job["start_s"]
        )
        assert sha(root / "Linear" / f"T3_{m}_AISC.json") == setup["design_sha256"][m]
        print("Prepared", name, flush=True)

    if a.check:
        prepare(next(r for r in jobs if r["layout"] == a.check))
        return
    live = {}
    ends = []
    last = -queue.GAP_S
    lock = root / "Queue.lock"
    queue.take(lock)
    try:
        while True:
            for name in list(live):
                if live[name].poll() is None:
                    continue
                del live[name]
                target = root / "Runs" / name
                finished = (target / "Finished.json").exists()
                ends.append(finished)
                print(
                    time.ctime(),
                    name,
                    "finished" if finished else "did not finish",
                    flush=True,
                )
                if finished:
                    m = read(target / "Identity.json")["job"]["layout"]
                    folder = target / read(target / "Finished.json")["run"]
                    design = root / "Linear" / f"T3_{m}_AISC.json"
                    try:
                        assert sha(design) == setup["design_sha256"][m]
                        from components.nonlinear_time_history.bar_pack import (
                            keep_linear,
                        )

                        keep_linear(read(design), target)
                        with (root / "Logs" / (name + "_report.log")).open("ab") as f:
                            subprocess.run(
                                [
                                    sys.executable,
                                    "-B",
                                    str(tools / "nonlinear_report.py"),
                                    "report",
                                    str(folder),
                                    str(root / "Reports" / name),
                                ],
                                stdout=f,
                                stderr=f,
                                check=True,
                                cwd=source,
                                timeout=1800,
                                creationflags=queue.NO_WINDOW,
                            )
                    except Exception as ex:
                        print("Report requires review", name, str(ex), flush=True)
                elif not target.exists():
                    (root / "PAUSE_STARTS").touch()
                queue.hold(root, ends)
            states = queue.note(root, jobs, root / "Runs", set(live))
            pending = [r for r in states if r["state"] == "WAITING"]
            running = sum(r["state"] == "RUNNING" for r in states)
            if not running and not pending:
                return
            if running:
                queue.stay_awake()
            pause = root / "PAUSE_STARTS"
            if pending and queue.may_start(
                running, a.workers, nr.free(), pause.exists(), time.monotonic() - last
            ):
                row = next((j for j in jobs if j["layout"] == pending[0]["layout"]))
                if header_ready(root, row):
                    name = queue.run_name(row)
                    try:
                        prepare(row)
                        if queue.may_start(
                            running,
                            a.workers,
                            nr.free(),
                            pause.exists(),
                            time.monotonic() - last,
                        ):
                            live[name] = queue.start(outputs, root, row)
                            last = time.monotonic()
                            queue.note(root, jobs, root / "Runs", set(live))
                            print(
                                time.ctime(),
                                "started",
                                name,
                                live[name].pid,
                                flush=True,
                            )
                    except Exception as ex:
                        pause.touch()
                        print(
                            time.ctime(),
                            "Preparation blocked",
                            name,
                            repr(ex),
                            flush=True,
                        )
            before = time.time()
            time.sleep(queue.LOOK_S)
            if queue.slept(before, time.time()):
                last = time.monotonic()
                print(time.ctime(), "woke, stagger next start", flush=True)
    finally:
        if lock.read_text() == str(os.getpid()):
            lock.unlink()


if __name__ == "__main__":
    main()
