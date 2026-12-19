"""Admit one shared-node M6 history when the matching worker has released its slot."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time

if __package__:
    from .m6_joint_checks import digest, read, verify_revision
    from .m6_live import read_pair, worker_matches, write
else:
    from m6_joint_checks import digest, read, verify_revision
    from m6_live import read_pair, worker_matches, write


def available(home, axis, ram):
    if (home / axis).exists():
        raise FileExistsError("Preserve the previous attempt")
    if (
        read_pair(home).get(axis) != axis
        or read(home / "Queued.json").get(axis) != axis
    ):
        raise ValueError("Queue changed")
    original = home.parents[1]
    before = original / read_pair(original)[axis]
    p = read(before / "Progress.json")
    if p["orientation"] != axis or p["layout"] != "M6":
        raise ValueError("Invalid baseline")
    if (
        p["status"] not in {"FAILED", "FULL SOLVER COMPLETE"}
        or worker_matches(p["worker_pid"], before) is not False
    ):
        return "Original history still owns this slot"
    if ram < 10:
        return "Waiting for 10 GiB available RAM"
    return "READY"


def validate(home, driver, axis):
    other = "XY" if axis == "YX" else "YX"
    started = read(home / read_pair(home)[other] / "Native_Assembly_And_Gravity.json")[
        "scope"
    ]
    profile = read(home / "Studio.json")
    verify_revision(home / "Modal_96/Demand.json", profile["model"])
    if (
        started["builder_sha256"] != digest(driver)
        or started["header_attachment"] != "SHARED_NODES"
        or started["input_sha256"] != digest(home / "Modal_96/Demand.json")
        or started["orientation"] != other
        or started["model_sha256"] != profile["model"]
        or profile["screen"] != digest(home / "Sizing/Selected/Sizing.json")
        or not all(
            digest(Path(r["file"])) == r["sha256"] for r in profile["projects"].values()
        )
    ):
        raise ValueError("M6 history, model, demand or device screen changed")


def main():
    import msvcrt
    import psutil

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("axis", choices=["XY", "YX"])
    parser.add_argument("--cpus", type=int, nargs="+")
    parser.add_argument("--check", action="store_true")
    a = parser.parse_args()
    here = Path(__file__).resolve().parent
    home = here / "M6_Edge_Kobe/Load_Path/SharedPair"
    driver = here / "RevisionDriver/history.py"
    validate(home, driver, a.axis)
    with (home / (a.axis + ".dispatch.lock")).open("a+b") as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        while True:
            reason = available(home, a.axis, psutil.virtual_memory().available / 2**30)
            if a.check:
                print(reason)
                return
            write(
                home / "Dispatch.json",
                json.dumps(dict(axis=a.axis, status=reason, updated=time.time())),
            )
            if reason == "READY":
                break
            time.sleep(30)
        validate(home, driver, a.axis)
        env = dict(
            os.environ,
            OMP_NUM_THREADS="1",
            OPENBLAS_NUM_THREADS="1",
            MKL_NUM_THREADS="1",
            KOBE_REVIEW_WORKER="1",
            PYTHONPATH=str(here),
        )
        with (
            (home / (a.axis + ".out")).open("xb") as so,
            (home / (a.axis + ".err")).open("xb") as se,
        ):
            child = subprocess.Popen(
                [
                    sys.executable,
                    "-u",
                    str(driver),
                    "M6",
                    a.axis,
                    str(home / a.axis),
                    "96",
                    "--edge",
                    "--shared",
                ],
                env=env,
                stdout=so,
                stderr=se,
                cwd=here,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            write(
                home / "Dispatch.json",
                json.dumps(
                    dict(
                        axis=a.axis,
                        status="Launched",
                        pid=child.pid,
                        updated=time.time(),
                    )
                ),
            )
            if a.cpus:
                psutil.Process(child.pid).cpu_affinity(a.cpus)
            print("Worker", child.pid, flush=True)
            rc = child.wait()
            write(
                home / "Dispatch.json",
                json.dumps(
                    dict(
                        axis=a.axis,
                        status="Exited",
                        code=rc,
                        pid=child.pid,
                        updated=time.time(),
                    )
                ),
            )
            sys.exit(rc)


if __name__ == "__main__":
    main()
