"""Admit fresh Newton fallback diagnostics only after verified M6 nonconvergence."""

import argparse
import csv
import ctypes
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import time
from collections import deque
from pathlib import Path

import psutil

if __package__:
    from .m6_joint_checks import verify_revision
    from .m6_live import check_wall, read, read_pair, worker_matches, write
else:
    from m6_joint_checks import verify_revision
    from m6_live import check_wall, read, read_pair, worker_matches, write


PAIR = {"XY": "XY", "YX": "YX"}
HOME = Path("M6_Edge_Kobe/Load_Path/FallbackPair")
MODEL = "Layouts/M6/OpenSees_Complete_Model_Data_V118.json"
SCREEN = "Sizing/Selected/Sizing.json"
DEMAND = "Modal_96/Demand.json"
CONTROLS = {
    "../Reversal829_recovery/History.csv",
    "../Reversal829_recovery_smooth/History.csv",
}
REQUIRED = {
    "history.py",
    "modal.py",
    "m6_checks.py",
    "m6_joint_checks.py",
    "m6_newton_probe.py",
    "m6_opening_history.py",
    "m6_live.py",
    "m6_fallback_queue.py",
}
END = {"FAILED", "FULL SOLVER COMPLETE"}
ERRORS = (ValueError, OSError, KeyError, TypeError, AttributeError, csv.Error)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def controls(home):
    index = read(home / "Controls.json")
    histories = index["histories"]
    if (
        index["eligible"] is not True
        or set(histories) != CONTROLS
        or any(sha(home / name) != histories[name] for name in CONTROLS)
    ):
        raise ValueError("Incomplete or changed aperture 829 controls")


def verify(here, repo):
    home = here / HOME
    driver = here / "FallbackDriver"
    shared = home.parent / "SharedPair"
    if (
        home.resolve() != home
        or driver.resolve() != driver
        or read_pair(home) != PAIR
        or read(home / "Queued.json") != PAIR
    ):
        raise ValueError("Expected direct FallbackPair and FallbackDriver paths")
    controls(home)
    studio = read(home / "Studio.json")
    check_wall(home, studio)
    projects = studio["projects"]
    model = studio["model"]
    if (
        set(projects) != {".ospj", ".osmodel"}
        or model != sha(home / MODEL)
        or model != sha(home.parents[1] / MODEL)
        or studio["screen"] != sha(home / SCREEN)
    ):
        raise ValueError("Wrong Studio projects, M6 model or screen")
    for suffix, row in projects.items():
        path = Path(row["file"])
        if (
            path.suffix != suffix
            or not path.resolve().is_relative_to(home / "Layouts/M6")
            or sha(path) != row["sha256"]
        ):
            raise ValueError("Changed or external Studio project")
    for root in (home, shared):
        verify_revision(root / DEMAND, model)
    inputs = {
        key: sha(home / key)
        for key in (DEMAND, SCREEN, "Sizing/Plan.json", "Maxwell_Check.json")
    }
    if any(sha(shared / key) != value for key, value in inputs.items()):
        raise ValueError("Fallback inputs differ from SharedPair")
    scripts = {p.name: sha(p) for p in driver.glob("*.py")}
    if not REQUIRED <= scripts.keys() or any(
        sha(repo / "tools/kobe_recovery" / name) != value
        for name, value in scripts.items()
    ):
        raise ValueError("Missing or modified staged driver")
    native = repo / "components/nonlinear_time_history"
    detail = here.parents[2] / "Export5_RC_Detailing"
    files = [
        home / "Studio.json",
        home / "Controls.json",
        here / "paths.py",
        here / "edge_report.py",
        here / "Layouts/M6_Direct_Verified.json",
        here.parent / "Build_Regular.py",
        here.parent / "Regular_M0_History.py",
        here.parent / "Run_Core.py",
        native / "runner_and_gui.py",
        native / "energy_balance.py",
        detail / "Run_M6_Graded_Kobe_Diagnostic.py",
        detail / "Run_Storey13_Coupling_Demand_OpenSeesPy.py",
    ]
    return {**scripts, **inputs, **{p.name: sha(p) for p in files}, "model": model}


def nonconvergence(folder, p, source):
    """Match the committed clock and the final four native -3 returns."""
    axis, t = p["orientation"], p["accepted_s"]
    s = p.get("scope", {})
    if not (
        p["status"] == "FAILED"
        and 0 < t < 40.94
        and not s.get("diagnostic_only")
        and s["layout"] == "M6"
        and s["orientation"] == axis
        and s["header_attachment"] == "SHARED_NODES"
        and not s.get("wall_control")
        and s["model_sha256"] == source["model"]
        and s["input_sha256"] == source[DEMAND]
        and sha(folder / "FVD_Sizing.json") == source[SCREEN]
    ):
        return False
    pattern = (
        rf"Rejected M6 {axis} increment toward ([0-9.]+) s\. Nonlinear step failed "
        r"at t=([\de.+-]+)s, dt=([\de.+-]+)s after ([57]) subdivision levels: (.+)"
    )
    failure = re.fullmatch(pattern, p.get("failure", ""))
    names = ["NewtonLineSearch", "Newton", "KrylovNewton", "ModifiedNewton"]
    if not failure or failure[5] != "; ".join(
        f"{name}: return code -3" for name in names
    ):
        return False
    scan = read(folder / "Last_Rejected_Step.json")
    dt = scan["attempt_dt_s"]
    with (folder / "Rejected_Iterations.csv").open(newline="") as stream:
        rows = deque(csv.DictReader(stream), maxlen=4)
    return (
        t < float(failure[1]) <= 40.94
        and failure[2] == f"{t:.6g}"
        and dt > 0
        and failure[3] == f"{dt:.6g}"
        and scan["algorithm"] == names[-1]
        and scan["return_code"] == -3
        and scan["analysis_time_s"] == t
        and scan["scan_scope"] == "FULL_DOMAIN"
        and not scan["query_errors"]
        and not scan["nonfinite_nodes"]
        and [r["algorithm"] for r in rows] == names
        and all(
            int(r["code"]) == -3
            and int(r["iterations"]) >= 48
            and float(r["committed_s"]) == t
            and float(r["dt_s"]) == dt
            for r in rows
        )
    )


def admission(home, axis, source, running=()):
    """Both prior queues must have consumed their slots before a fresh launch."""
    active = set(running)
    waiting = []
    for study in ("SharedPair", "PeakPair"):
        root = home.parent / study
        for orient, name in read_pair(root).items():
            folder = root / name
            path = folder / "Progress.json"
            label = f"{study} {orient}"
            if not path.is_file():
                dispatch = root / "Dispatch.json"
                d = read(dispatch) if dispatch.is_file() else {}
                job = (
                    d if d.get("axis") == orient else d.get("cases", {}).get(orient, {})
                )
                if job.get("status") == "Exited":
                    return "Blocked", label + " exited without a startup receipt"
                waiting.append(label + " has not started")
                continue
            p = read(path)
            pid, status, t = p["worker_pid"], p["status"], p["accepted_s"]
            if (
                p["layout"] != "M6"
                or p["orientation"] != orient
                or p["target_s"] != 40.94
                or not 0 <= t <= 40.94 + 1e-8
                or type(pid) is not int
                or pid <= 0
            ):
                raise ValueError("Invalid predecessor " + label)
            if status in END:
                if psutil.pid_exists(pid):
                    waiting.append(label + " PID still present")
                elif study == "SharedPair" and orient == axis:
                    if status == "FULL SOLVER COMPLETE":
                        if p.get("full_record") is not True or abs(t - 40.94) > 1e-8:
                            return (
                                "Blocked",
                                label + " has an inconsistent completion receipt",
                            )
                        return "Skipped", label + " already completed"
                    if not t > 0:
                        return (
                            "Blocked",
                            label + " failed before its first accepted step",
                        )
                    if not nonconvergence(folder, p, source):
                        return (
                            "Blocked",
                            label + " lacks verified terminal nonconvergence",
                        )
            elif worker_matches(pid, folder) is not True:
                if read(path)["status"] in END:
                    waiting.append(label + " just reached a terminal state")
                    continue
                return "Blocked", label + " has no verified live or terminal worker"
            elif study == "SharedPair" or status != "DYNAMIC" or t <= 0:
                waiting.append(label + " still running or starting")
            else:
                active.add(pid)
    if waiting:
        return "Waiting", waiting[0]
    return capacity(active)


def memory():
    """Windows MEMORYSTATUSEX, available physical memory and commit in GiB."""

    class Status(ctypes.Structure):
        _fields_ = [("size", ctypes.c_uint32), ("load", ctypes.c_uint32)] + [
            (field, ctypes.c_uint64)
            for field in (
                "ram",
                "free_ram",
                "commit",
                "free_commit",
                "virtual",
                "free_virtual",
                "extended",
            )
        ]

    status = Status(size=ctypes.sizeof(Status))
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        raise OSError("Windows memory status unavailable")
    return status.free_ram / 2**30, status.free_commit / 2**30


def capacity(active):
    for proc in psutil.process_iter(["name"]):
        if not (proc.info["name"] or "").lower().startswith("python"):
            continue
        try:
            args = proc.cmdline()
        except psutil.NoSuchProcess:
            continue
        except psutil.AccessDenied:
            return "Waiting", "Cannot count Python workers"
        if any(Path(a).name in {"history.py", "edge_history.py"} for a in args):
            active.add(proc.pid)
    if len(active) >= 2:
        return "Waiting", "Two history workers already active"
    if not all(math.isfinite(x) and x >= 10 for x in memory()):
        return "Waiting", "Require 10 GiB available RAM and commit"
    return "READY", "Shared-node nonconvergence confirmed"


def companion_ready(home, workers, source):
    for axis, proc in workers.items():
        path = home / axis / "Progress.json"
        if not path.is_file():
            return False
        p = read(path)
        if p["worker_pid"] != proc.pid or p["orientation"] != axis:
            raise ValueError("Wrong fallback worker")
        if not p.get("accepted_s", 0) > 0:
            return False
        scope = p["scope"]
        check_wall(home, scope)
        for key, file in (
            ("recovery", "runner_and_gui.py"),
            ("builder", "history.py"),
            ("energy", "energy_balance.py"),
            ("model", "model"),
            ("driver", "Run_M6_Graded_Kobe_Diagnostic.py"),
            ("input", DEMAND),
        ):
            if scope[key + "_sha256"] != source[file]:
                raise ValueError("Wrong fallback " + key)
    return True


def launch(here, repo, axis):
    home = here / HOME
    args = [
        sys.executable,
        "-u",
        str(here / "FallbackDriver/history.py"),
        "M6",
        axis,
        str(home / axis),
        "96",
        "--edge",
        "--shared",
        "--reversal-fallback",
    ]
    env = dict(
        os.environ,
        PYTHONPATH=str(here),
        KOBE_WORKER_REPO=str(repo),
        KOBE_REVIEW_WORKER="1",
        OMP_NUM_THREADS="1",
        MKL_NUM_THREADS="1",
        OPENBLAS_NUM_THREADS="1",
        PYTHONDONTWRITEBYTECODE="1",
    )
    with (
        (home / f"{axis}.out").open("xb") as out,
        (home / f"{axis}.err").open("xb") as err,
    ):
        return subprocess.Popen(
            args,
            cwd=here,
            env=env,
            stdout=out,
            stderr=err,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )


def queue(here, repo, check=False):
    home = here / HOME
    state = home / "Dispatch.json"
    if state.exists() or any(
        (home / (a + ext)).exists() for a in PAIR for ext in ("", ".out", ".err")
    ):
        raise FileExistsError("Preserve the previous fallback attempt")
    jobs = {a: {"status": "Waiting"} for a in PAIR}
    workers = {}
    pending = list(PAIR)
    source = verify(here, repo)
    while pending or workers:
        for axis, proc in list(workers.items()):
            code = proc.poll()
            if code is not None:
                del workers[axis]
                path = home / axis / "Progress.json"
                try:
                    receipt = read(path) if path.is_file() else {}
                except ERRORS:
                    receipt = {}
                jobs[axis].update(
                    code=code, status="Exited", reason=receipt.get("status", "")
                )
                if not receipt.get("accepted_s", 0) > 0:
                    jobs[axis].update(
                        status="Startup failed",
                        reason="No accepted step. Check stderr.",
                    )
                elif receipt.get("status") not in END:
                    jobs[axis].update(
                        status="Blocked",
                        reason="Worker exited without a terminal receipt",
                    )
        for axis in pending[:]:
            job = jobs[axis]
            try:
                running = {proc.pid for proc in workers.values()}
                status, reason = admission(home, axis, source, running)
                if status == "READY" and not companion_ready(home, workers, source):
                    status, reason = "Waiting", "Companion still starting"
                if status == "READY" and not check:
                    if verify(here, repo) != source:
                        raise ValueError("Frozen inputs or driver changed during wait")
                    status, reason = admission(home, axis, source, running)
            except ERRORS as exc:
                status, reason = "Blocked", str(exc)
            job.update(status=status, reason=reason)
            if status in {"Blocked", "Skipped"}:
                pending.remove(axis)
            if status != "READY" or check:
                continue
            pending.remove(axis)
            try:
                proc = launch(here, repo, axis)
            except OSError as exc:
                job.update(status="Startup failed", reason=str(exc))
            else:
                workers[axis] = proc
                job.update(status="Launched", pid=proc.pid)
            break
        if check:
            return jobs
        write(
            state,
            json.dumps(
                {"cases": jobs, "source": source, "updated": time.time()}, indent=2
            ),
        )
        if pending or workers:
            time.sleep(30)
    return jobs


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    here = Path(__file__).resolve().parents[1]
    if Path(__file__).resolve().parent != here / "FallbackDriver":
        raise ValueError("Run the staged FallbackDriver queue")
    repo = Path(os.environ["KOBE_WORKER_REPO"]).resolve(strict=True)
    if args.check:
        print(json.dumps(queue(here, repo, True), indent=2))
    else:
        import msvcrt

        with (here / HOME / "Admission.lock").open("a+b") as lock:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            queue(here, repo)
