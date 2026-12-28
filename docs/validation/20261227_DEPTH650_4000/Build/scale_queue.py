"""Adopt the first two running jobs of the signed Depth650 batch, preserving the Studio queue.

Read-only by default. Standby cannot release work while the original dispatcher exists.
No solver or source files are modified here.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import time

import psutil
import quick_gui as study
import queue_audit as audit
from components.inputs.output_contract import atomic_json
from components.ui import studio_damped_nltha as gui
from components.nonlinear_time_history import depth650_cache

BATCH = "20261227_182601"
HASH = "868d3a954cbbe585e15b887e80cc28ec81acb1324e182a588402cec0543cead4"
FOLDER = audit.QUEUE / BATCH
STATUS = FOLDER / "Status.json"
LIMIT = FOLDER / "Parallel.json"
GIB = 2**30


class Existing:
    """A worker the previous dispatcher started. Completion requires a saved result."""

    def __init__(self, process, output):
        self.process = process
        self.pid = process.pid
        self.output = output
        self.returncode = None

    def poll(self):
        if self.returncode is None and not self.process.is_running():
            self.returncode = int(not (self.output / "Completed.json").is_file()
                                  or (self.output / "Failed.json").exists())
        return self.returncode

    def terminate(self):
        # Called only by the existing Studio Stop button for this batch.
        self.process.terminate()

    def wait(self, timeout=None):
        self.process.wait(timeout)
        return self.poll()


class Dispatch(gui.Queue):
    """An extra job is admitted only when the model-specific coupling demand checks out."""

    def __init__(self):
        super().__init__()
        self.validated = set()
        self.last_start = 0

    def _setup_need(self, job):
        # The ordinary setup guard is also applied before layout changes.
        label = job["name"]
        if (label not in self.validated and
                study.runner.coupling_demand_saved(job["root"], job["model_sha256"], "ULS") and
                depth650_cache.ready(job)):
            self.validated.add(label)
        if label not in self.validated:
            return gui.SETUP_MEMORY
        return gui.run_memory(job["plan"])

    def _room(self, job):
        try:
            data = study.read(LIMIT)
            if data["batch"] == BATCH and type(data["workers"]) is int and 1 <= data["workers"] <= 4:
                self.workers = data["workers"]
        except (KeyError, OSError, TypeError, ValueError):
            pass
        if len(self.active) >= self.workers or time.monotonic() - self.last_start < 60:
            return False
        # Preserve the existing free-disk, per-worker growth and desktop reserve tests.
        if not super()._room(job):
            return False
        # A failed or invalidated cache can force the large modal solution.
        if self.active:
            if job["name"] in self.validated and not depth650_cache.ready(job):
                self.validated.discard(job["name"])
            reserve = 2.5 * GIB
            need = self._setup_need(job)
            for active in self.active:
                try:
                    rss = psutil.Process(active["process"].pid).memory_info().rss
                except psutil.Error:
                    return False
                need += max(0, self._setup_need(active) - rss)
            if psutil.virtual_memory().available < reserve + need:
                return False
        return True

    def _start(self, job):
        # Keep a pending job if startup fails before it has a process.
        try:
            super()._start(job)
        except Exception:
            if "process" not in job:
                self.waiting.insert(0, job)
            raise
        self.last_start = time.monotonic()


def prepare(old):
    files = list(audit.QUEUE.glob("Jobs_" + BATCH + "_*.json"))
    audit.check(len(files) == 1 and hashlib.sha256(files[0].read_bytes()).hexdigest() == HASH, "manifest")
    jobs = study.read(files[0])
    for job in jobs:
        job["root"] = Path(job["root"])
    gui._verify_quick_jobs(jobs)
    cmd = old.cmdline()
    audit.check(Path(cmd[0]).resolve() == Path(sys.executable).resolve() and
                cmd[1:] == ["-u", "-m", gui.__name__, "--jobs", str(files[0]), "--workers", "2"],
                "different supervisor")
    state, ledger = audit.reconcile(BATCH)
    audit.check(state["status"] == "RUNNING" and 0 <= time.time() - state["updated"] < 45 and
                state["workers"] == 2 and not (FOLDER / "STOP").exists(), "inactive queue")
    rows = state["jobs"]
    audit.check([r["status"] for r in rows] == ["RUNNING"] * 2 + ["WAITING"] * 131, "different progress")
    children = old.children()
    audit.check(len(children) == 2, "worker count")
    queue = Dispatch()
    for job, row, proof in zip(jobs[:2], rows[:2], ledger[:2], strict=True):
        audit.check(proof["evidence"] == "Plan, inputs and schedule matched" and
                    0 < float(proof["reached_s"]) < float(proof["duration_s"]) - .2, "live plan mismatch")
        log = Path(row["log"])
        with log.open("rb") as stream:
            root, = [Path(line[9:].strip()) for line in stream.read(50000).decode("utf8").splitlines()
                     if line.startswith("[OUTPUT] ")]
        control = study.read(root / "Control" / "Progress.json")
        matches = [p for p in children if p.pid == control["pid"] and p.cmdline() == gui.job_command(job)]
        audit.check(len(matches) == 1 and matches[0].is_running() and
                    control["status"] == "RUNNING" and root.name.endswith("_" + str(control["pid"])),
                    "ownership mismatch")
        queue.active.append(dict(job, log=log, process=Existing(matches[0], root)))
    audit.check(len({j["process"].pid for j in queue.active}) == 2, "duplicate worker")
    queue.started = 2
    queue.add(jobs[2:], 3)
    audit.check(depth650_cache.ready(jobs[2]), "M2 setup needs full memory")
    return queue, state


def standby(old_pid, apply):
    old = psutil.Process(old_pid)
    queue, state = prepare(old)
    worker_ids = [job["process"].pid for job in queue.active]
    notice = dict(batch=BATCH, previous=old.pid, previous_created=old.create_time(),
                  supervisor=os.getpid(), active=worker_ids, waiting=len(queue.waiting))
    notice["can_grow"] = queue._room(queue.waiting[0])
    print("Ready", notice, flush=True)
    if not apply:
        return
    # Only one standby may own this transition. No worker starts on a timeout.
    ready = FOLDER / "Standby.json"
    with ready.open("x", encoding="utf8") as f:
        json.dump(notice, f)
    try:
        old.wait(timeout=240)
    except psutil.TimeoutExpired:
        print("Original scheduler remains active. Handoff cancelled.", flush=True)
        return
    fresh = study.read(STATUS)
    audit.check(fresh["jobs"] == state["jobs"] and fresh["status"] == "RUNNING"
                and not (FOLDER / "STOP").exists(), "queue changed")
    audit.check(all(j["process"].poll() is None for j in queue.active), "worker exited during handoff")
    atomic_json(LIMIT, dict(batch=BATCH, workers=3))
    print("Adopted", worker_ids, flush=True)
    final, _ = gui._drive_queue(FOLDER, queue, 3, 5., adopted=True)
    if final == "FINISHED":
        from after_windows import evaluate
        evaluate(BATCH)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("supervisor", type=int)
    parser.add_argument("--standby", action="store_true")
    args = parser.parse_args()
    standby(args.supervisor, args.standby)
