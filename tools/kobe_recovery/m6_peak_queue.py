"""Start only the separate M6 peak-fit research pair when predecessor solvers release memory."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import time

if __package__:
    from .m6_joint_checks import verify_revision
    from .m6_peak_basis import basis
    from .m6_live import read_pair, read, write, sha, worker_matches
else:
    from m6_joint_checks import verify_revision
    from m6_peak_basis import basis
    from m6_live import read_pair, read, write, sha, worker_matches


def ready(home, axis, ram):
    if (
        home.name != "PeakPair"
        or read_pair(home).get(axis) != axis
        or read(home / "Queued.json").get(axis) != axis
    ):
        raise ValueError("Invalid peak queue")
    if (home / axis).exists():
        raise FileExistsError("Preserve the previous attempt")
    original = home.parents[1]
    revised = home.parent / "SharedPair"
    for path in (original, revised):
        for orientation, name in read_pair(path).items():
            d = path / name
            p = d / "Progress.json"
            if not p.is_file():
                return "Waiting for earlier " + orientation + " attempt"
            prior = read(p)
            if (
                prior["layout"] != "M6"
                or prior["orientation"] != orientation
                or prior["target_s"] != 40.94
            ):
                raise ValueError("Different predecessor")
            terminal = prior["status"] in ("FULL SOLVER COMPLETE", "FAILED")
            if not terminal and (orientation == axis or path == original):
                return "Prior " + orientation + " still active"
            if terminal and worker_matches(prior["worker_pid"], d) is not False:
                return "Confirming worker exit"
            if not terminal and not prior.get("accepted_s", 0) > 0:
                return "Other orientation starting"
    if ram < 10:
        return "Waiting for 10 GiB available RAM"
    return "READY"


def verify(home, driver):
    m = basis(home.parents[1])
    if m != read(home / "Wall_Fit.json"):
        raise ValueError("Changed fit")
    verify_revision(home / "Modal_96/Demand.json", m["model"])
    studio = read(home / "Studio.json")
    if (
        studio["model"] != m["model"]
        or studio["screen"] != sha(home / "Sizing/Selected/Sizing.json")
        or len(studio["projects"]) != 2
        or any(sha(Path(p["file"])) != p["sha256"] for p in studio["projects"].values())
    ):
        raise ValueError("Studio evidence changed")
    source = {p.name: sha(p) for p in driver.parent.glob("*.py")}
    if not {
        "history.py",
        "modal.py",
        "m6_peak_control.py",
        "m6_peak_basis.py",
        "m6_live.py",
    } <= set(source):
        raise ValueError("Missing peak driver")
    return source


def queue(here, check=False):
    import psutil

    home = here / "M6_Edge_Kobe/Load_Path/PeakPair"
    driver = here / "PeakDriver/history.py"
    state = home / "Dispatch.json"
    source = verify(home, driver)
    jobs = {}
    workers = {}
    for axis in read_pair(home):
        if (home / axis).exists() or (home / (axis + ".out")).exists():
            raise FileExistsError("Previous peak attempt")
        jobs[axis] = {"status": "Waiting"}

    def publish():
        write(
            state,
            json.dumps(dict(cases=jobs, source=source, updated=time.time()), indent=2),
        )

    pending = list(jobs)
    while pending or workers:
        for axis, proc in list(workers.items()):
            rc = proc.poll()
            if rc is not None:
                jobs[axis].update(status="Exited", code=rc)
                del workers[axis]
        for axis in pending[:]:
            status = ready(home, axis, psutil.virtual_memory().available / 2**30)
            if any(
                not (home / other / "Native_Assembly_And_Gravity.json").is_file()
                for other in workers
            ):
                status = "Companion in assembly"
            jobs[axis]["status"] = status
            if status != "READY" or check:
                continue
            if verify(home, driver) != source:
                raise ValueError("Driver changed during wait")
            env = dict(
                os.environ,
                PYTHONPATH=str(here),
                KOBE_REVIEW_WORKER="1",
                OMP_NUM_THREADS="1",
                MKL_NUM_THREADS="1",
                OPENBLAS_NUM_THREADS="1",
            )
            with (
                (home / (axis + ".out")).open("xb") as so,
                (home / (axis + ".err")).open("xb") as se,
            ):
                proc = subprocess.Popen(
                    [
                        sys.executable,
                        "-u",
                        str(driver),
                        "M6",
                        axis,
                        str(home / axis),
                        "96",
                        "--edge",
                        "--shared",
                        "--peak",
                    ],
                    cwd=here,
                    env=env,
                    stdout=so,
                    stderr=se,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                )
            workers[axis] = proc
            pending.remove(axis)
            jobs[axis].update(status="Launched", pid=proc.pid)
            break
        if check:
            print(jobs)
            return
        publish()
        if pending or workers:
            time.sleep(30)


if __name__ == "__main__":
    import msvcrt

    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    here = Path(__file__).resolve().parents[1]
    path = here / "M6_Edge_Kobe/Load_Path/PeakPair"
    with (path / "Admission.lock").open("a+b") as f:
        msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        queue(here, args.check)
