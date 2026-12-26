"""Optional pause at a caller-provided safe boundary in a single live worker.

[REF docs/source/components/nonlinear_time_history/pilot_control.py.md]
"""
import errno
import json
import os
import time
import uuid

from components.inputs.export_mirror import require_unlinked_export_path as _safe
from components.inputs.output_contract import atomic_json


_LIVE = {"RUNNING", "PAUSED_LIVE"}
_SCHEMA = "pilot-control-v1"


def _lock(stream):
    """Try the same nonblocking OS lock as taylor_uls_pilot._case_lock."""
    if os.name == "nt":
        import msvcrt
        stream.seek(0)
        msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl
        fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)


def _active(folder):
    """Check the actual lock. A stale PID or retained lock filename proves nothing."""
    try:
        with _safe(folder / "worker.lock").open("r+b") as stream:
            try:
                _lock(stream)
            except OSError as exc:
                if exc.errno in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
                    return True
                raise
    except FileNotFoundError:
        return False
    return False


def read_status(folder):
    """Read a progress snapshot, classifying a dead worker as interrupted.

    [REF docs/source/components/nonlinear_time_history/pilot_control.py.md]
    """
    if folder is None:
        return {}
    folder = _safe(folder)
    try:
        record = json.loads(_safe(folder / "Progress.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    if not isinstance(record, dict) or record.get("schema") != _SCHEMA or not record.get("run_id"):
        return {}
    if record["status"] in _LIVE and not _active(folder):
        record["status"] = "INTERRUPTED"
    record["live"] = record["status"] in _LIVE
    record["pause_requested"] = record["live"] and _safe(folder / "PAUSE").exists()
    return record


def request_pause(folder, paused=True, *, run_id=None):
    """Request a pause or release a live pause for this specific worker only.

    [REF docs/source/components/nonlinear_time_history/pilot_control.py.md]
    """
    record = read_status(folder)
    if not record.get("live") or (run_id is not None and run_id != record["run_id"]):
        raise ValueError("Select the exact live worker. An exited process cannot resume.")
    flag = _safe(_safe(folder) / "PAUSE")
    if paused:
        flag.touch()
    else:
        flag.unlink(missing_ok=True)
    return read_status(folder)


class PilotControl:
    """One fresh control folder per invocation. None disables the controller.

    [REF docs/source/components/nonlinear_time_history/pilot_control.py.md]
    """

    def __init__(self, folder, **identity):
        self.folder = _safe(folder) if folder is not None else None
        self.identity = dict(identity, schema=_SCHEMA, run_id=uuid.uuid4().hex, pid=os.getpid())
        self.progress = {"stage": "STARTING", "time_s": None}
        self.worker = None

    def __enter__(self):
        if self.folder is not None:
            self.folder.mkdir(parents=True, exist_ok=True)
            self.flag = _safe(self.folder / "PAUSE")
            self.state = _safe(self.folder / "Progress.json")
            if self.state.exists() or self.flag.exists():
                raise FileExistsError("Use a fresh control folder for each new attempt.")
            self.worker = _safe(self.folder / "worker.lock").open("x+b")
            try:
                _lock(self.worker)
                self._publish("RUNNING")
            except BaseException:
                self.worker.close()
                raise
        return self

    def _publish(self, status):
        payload = {**self.progress, **self.identity, "status": status, "updated": time.time()}
        atomic_json(self.state, payload)
        self.last_update = time.monotonic()

    def boundary(self, stage, *, streams=(), **progress):
        """Call at case transitions or immediately after recording an accepted step.

        [REF docs/source/components/nonlinear_time_history/pilot_control.py.md]
        """
        if self.folder is None:
            return
        if self.worker is None or self.worker.closed:
            raise RuntimeError("The pilot worker is not active.")
        changed = self.progress["stage"] != stage
        self.progress.update(progress, stage=stage)
        if self.flag.exists():
            for stream in streams:
                stream.flush()
            self._publish("PAUSED_LIVE")
            while self.flag.exists():
                time.sleep(0.4)
            self._publish("RUNNING")
        elif changed or stage != "STEP" or time.monotonic() - self.last_update >= 1.0:
            self._publish("RUNNING")

    def finish(self, status="COMPLETED", **details):
        """Publish terminal process status only. This never certifies a solver result.

        [REF docs/source/components/nonlinear_time_history/pilot_control.py.md]
        """
        if self.worker is None or self.worker.closed:
            return
        if status in _LIVE:
            raise ValueError("Terminal status required.")
        self.progress.update(details)
        try:
            self._publish(status)
        finally:
            self.worker.close()

    def __exit__(self, kind, error, traceback):
        if kind is None:
            self.finish()
        elif issubclass(kind, (KeyboardInterrupt, SystemExit)):
            self.finish("INTERRUPTED")
        else:
            self.finish("FAILED", error_type=kind.__name__)
