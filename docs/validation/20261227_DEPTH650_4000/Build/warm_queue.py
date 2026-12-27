"""One-time transition from four Depth650 workers. Read-only unless --standby.

Run from the matching repository in the existing Conda environment. Only the
operator may retire the verified previous dispatcher. This script never does.
Parallel.json controls the ceiling (1..6). Six also requires allow_six=true.
"""
import argparse
from contextlib import contextmanager
import ctypes
import hashlib
import math
import os
from pathlib import Path
import sys
import time

import psutil
from scale_queue import (BATCH, HASH, FOLDER, LIMIT, STATUS, GIB, Dispatch, Existing,
                         study, gui, audit, depth650_cache, atomic_json)

HERE = Path(__file__).resolve().parent
PREVIOUS = 33416
CREATED = 1798376959.8041515
WORKERS = (32524, 32924, 23368, 16884)
READY = FOLDER / "WarmStandby.json"


def commit_free():
    """Windows system commit headroom in bytes, independent of available RAM."""
    size = ctypes.c_size_t

    class Performance(ctypes.Structure):
        _fields_ = [("cb", ctypes.c_uint32), ("total", size), ("limit", size),
                    ("other_counts", size * 7), ("page", size), ("handles_processes_threads", ctypes.c_uint32 * 3)]

    info = Performance()
    info.cb = ctypes.sizeof(info)
    if not ctypes.windll.psapi.GetPerformanceInfo(ctypes.byref(info), info.cb) or not info.page:
        raise OSError("No Windows commit sample")
    return (info.limit - info.total) * info.page


def remaining(job, active):
    """Physical and commit GiB left after a warm launch and active worker growth."""
    try:
        need = gui.run_memory(job["plan"])
        # Designed runs have used more private bytes than resident memory.
        commit = 3 * GIB
        for item in active:
            memory = psutil.Process(item["process"].pid).memory_info()
            need += max(0, gui.run_memory(item["plan"]) - memory.rss)
            commit += max(0, 3 * GIB - memory.private)
        return ((psutil.virtual_memory().available - need) / GIB, (commit_free() - commit) / GIB)
    except (AttributeError, OSError, psutil.Error):
        return None


def output(job):
    with job["log"].open("rb") as stream:
        path, = [Path(s[9:].strip()) for s in stream.read(50000).decode("utf8", "replace").splitlines()
                 if s.startswith("[OUTPUT] ")]
    audit.check(path.resolve().parent == study.runner.runs_folder(job["root"]).resolve() and
                path.name.endswith("_" + str(job["process"].pid)), "worker output mismatch")
    return path


def live_time(job):
    folder = output(job)
    data = study.read(folder / "Control/Progress.json")
    plan = job["plan"]
    audit.check(data["pid"] == job["process"].pid and data["status"] == "RUNNING" and
                data["stage"] == "STEP" and data["event"] == plan["event"] and
                data["orientation"] == plan["orientation"] and 0 < data["time_s"] < data["target_s"] and
                0 <= time.time() - data["updated"] < 90 and not (folder / "Control/PAUSE").exists() and
                not (folder / "Failed.json").exists(), "worker is not in an active transient step")
    return data["time_s"]


def all_cached(first):
    return ([j["name"] for j in first] == [f"M{i}" for i in range(7)] and
            all(study.runner.coupling_demand_saved(j["root"], j["model_sha256"], "ULS") and
                depth650_cache.ready(j) for j in first))


def ceiling():
    try:
        limit = study.read(LIMIT)
        count = limit["workers"]
        if limit["batch"] == BATCH and type(count) is int and 1 <= count <= 6:
            return min(count, 6 if limit.get("allow_six") is True else 5)
    except (KeyError, OSError, TypeError, ValueError):
        pass
    return None


class WarmDispatch(Dispatch):
    """Keep the signed queue and original guards. Admit extra jobs one at a time."""

    def __init__(self, first):
        super().__init__()
        self.first = first
        self.sample = None

    def _room(self, job):
        count = len(self.active)
        limit = ceiling()
        if limit is None:
            self.sample = None
            self.workers = min(self.workers, 4)
            return False
        self.workers = min(limit, max(4, count))
        if count >= limit:
            self.sample = None
            return False
        if count < 4:
            self.sample = None
            return super()._room(job)
        if self.started < 7 or any(j["process"].returncode != 0 for j in self.finished):
            self.sample = None
            return False
        try:
            return self._grow(job, count)
        except (KeyError, TypeError, ValueError, OSError, psutil.Error):
            # Unreadable, paused, stale, or still in setup. Leave the workers alone.
            self.sample = None
            self.workers = count
            return False

    def _grow(self, job, count):
        now = time.monotonic()
        progress = {j["process"].pid: live_time(j) for j in self.active}
        free = remaining(job, self.active)
        if not free or not (free[0] >= 2.5 and free[1] >= 3):
            self.sample = None
            return False
        if not self.sample or now - self.sample["last"] > 20 or progress.keys() != self.sample["start"].keys():
            self.sample = None
            if len(progress) == count and all_cached(self.first):
                now = time.monotonic()
                self.sample = dict(last=now, since=now, start=progress)
            return False
        self.sample["last"] = now
        if now - self.sample["since"] < (120 if count == 4 else 300):
            return False
        start = self.sample["start"]
        self.sample = None
        if any(progress[pid] <= value for pid, value in start.items()) or not all_cached(self.first):
            return False
        # Re-evaluate the original disk, setup, RAM, and start-spacing guards.
        self.workers = count + 1
        if super()._room(job):
            free = remaining(job, self.active)
            if (free and free[0] >= 2.5 and free[1] >= 3 and (ceiling() or 0) > count
                    and not (FOLDER / "STOP").exists()):
                print("Admitting", count + 1, "projected RAM/commit left (GiB)", free, flush=True)
                return True
        self.workers = count
        return False


def manifest():
    path, = audit.QUEUE.glob("Jobs_" + BATCH + "_*.json")
    audit.check(hashlib.sha256(path.read_bytes()).hexdigest() == HASH, "manifest changed")
    return path


def prepare(old):
    """Match the exact supervisor, its two adopted jobs and its two own children."""
    initial = study.read(FOLDER / "Standby.json")
    cmd = old.cmdline()
    pythonw = Path(sys.executable).with_name("pythonw.exe").resolve()
    audit.check(initial["batch"] == BATCH and initial["previous"] == 24500 and
                initial["supervisor"] == old.pid == PREVIOUS and initial["active"] == list(WORKERS[:2]) and
                math.isclose(old.create_time(), CREATED, rel_tol=0, abs_tol=.001) and
                Path(old.cwd()).resolve() == Path.cwd().resolve() and Path(cmd[0]).resolve() == pythonw and
                cmd[1:3] == ["-B", "-u"] and Path(cmd[3]).resolve() == HERE / "scale_queue.py" and
                cmd[4:] == ["24500", "--standby"], "unexpected supervisor")
    jobs = study.read(manifest())
    state, ledger = audit.reconcile(BATCH)
    rows = state["jobs"]
    audit.check(state["status"] == "RUNNING" and 0 <= time.time() - state["updated"] < 45 and
                state["workers"] == 4 and not (FOLDER / "STOP").exists() and
                [row["status"] for row in rows] == ["RUNNING"] * 4 + ["WAITING"] * 129 and
                {child.pid for child in old.children()} == set(WORKERS[2:]), "queue changed")
    queue = WarmDispatch(jobs[:7])
    for i, (job, row) in enumerate(zip(jobs, rows, strict=True)):
        job["root"] = Path(job["root"])
        plan = job["plan"]
        audit.check((row["layout"], row["pair"], row["direction"], row["part"]) ==
                    (job["name"], plan["event"], plan["orientation"], plan["peak_part"]), "queue order")
        if i >= 4:
            continue
        process = psutil.Process(WORKERS[i])
        job.update(log=Path(row["log"]), process=process)
        path = output(job)
        command = gui.job_command(job)
        command[0] = str(pythonw)
        audit.check(ledger[i]["evidence"] == "Plan, inputs and schedule matched" and
                    live_time(job) < float(ledger[i]["duration_s"]) - .2 and
                    process.ppid() == (24500 if i < 2 else PREVIOUS) and process.cmdline() == command and
                    abs(process.create_time() - job["log"].stat().st_ctime) < 30 and process.is_running(),
                    "unexpected worker or pending completion")
        job["process"] = Existing(process, path)
        queue.active.append(job)
    queue.started = 4
    queue.add(jobs[4:], 4)
    return queue, state


@contextmanager
def exclusive():
    """Hold a Windows byte lock until exit, including during the transition."""
    import msvcrt
    with (FOLDER / "WarmStandby.lock").open("a+b") as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        yield


def confirm(old, queue, state):
    fresh = study.read(STATUS)
    audit.check(not old.is_running() and fresh["status"] == "RUNNING" and fresh["jobs"] == state["jobs"] and
                fresh["workers"] == 4 and not (FOLDER / "STOP").exists(), "transition cancelled")
    manifest()
    audit.check(all(j["process"].poll() is None and j["process"].process.cmdline() == gui.job_command(j)
                    for j in queue.active), "worker changed during transition")


def standby(pid, apply):
    old = psutil.Process(pid)
    queue, state = prepare(old)
    notice = dict(batch=BATCH, previous=pid, previous_created=CREATED, supervisor=os.getpid(),
                  active=[j["process"].pid for j in queue.active], manifest=HASH)
    print("Verified", notice, flush=True)
    if not apply:
        return
    with exclusive():
        audit.check(old.is_running() and not (FOLDER / "STOP").exists(), "supervisor gone or stopped")
        atomic_json(READY, dict(notice, status="READY", expires=time.time() + 240))
        try:
            old.wait(timeout=240)
        except psutil.TimeoutExpired:
            atomic_json(READY, dict(notice, status="CANCELLED"))
            return
        confirm(old, queue, state)
        try:
            atomic_json(READY, dict(notice, status="ADOPTED", updated=time.time()))
        except OSError as exc:
            print("Handoff notice unavailable", exc, flush=True)
        print("Adopted", notice["active"], flush=True)
        final, _ = gui._drive_queue(FOLDER, queue, 4, 5., adopted=True)
        if final == "FINISHED":
            from after_windows import evaluate
            evaluate(BATCH)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("supervisor", type=int)
    parser.add_argument("--standby", action="store_true")
    args = parser.parse_args()
    if args.standby and Path(sys.executable).name.lower() != "pythonw.exe":
        parser.error("Use the running supervisor's pythonw.exe for --standby")
    standby(args.supervisor, args.standby)
