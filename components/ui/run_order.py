"""Order, places and pauses of the short nonlinear runs. The form writes them, and the queue program reads them before every start.

The files lie in the folder of the queue. ``Order.json`` keeps the order, the removed runs and the number of parallel runs.
``PAUSE_STARTS`` holds new runs, and ``PAUSE_RUNS`` also pauses the working ones. No file of a result is ever deleted.

[REF docs/source/components/ui/run_order.py.md]
"""
from __future__ import annotations

import json
from pathlib import Path

from components.inputs.output_contract import atomic_json
from components.nonlinear_time_history.pilot_control import read_status
from components.ui import queue_control

ORDER, HOLD, ALL = "Order.json", "PAUSE_STARTS", "PAUSE_RUNS"
MOST = 6                                                                      # parallel runs


PROOF = "Proof_"                                                              # start of the name of a run that is solved again beside the queue


def read(root):
    """The saved choices. A missing or damaged file counts as no choice. [REF docs/source/components/ui/run_order.py.md]"""
    try:
        saved = json.loads((Path(root) / ORDER).read_bytes())
    except (OSError, ValueError):
        saved = {}
    saved = saved if isinstance(saved, dict) else {}
    names = {k: saved.get(k) if isinstance(saved.get(k), list) and all(isinstance(v, str) for v in saved[k]) else [] for k in ("order", "removed")}
    workers = saved.get("workers")
    return dict(names, workers=workers if type(workers) is int and 1 <= workers <= MOST else None)


def change(root, **new):
    """Save one or more choices and keep the others. [REF docs/source/components/ui/run_order.py.md]"""
    if "workers" in new and not (type(new["workers"]) is int and 1 <= new["workers"] <= MOST):
        raise ValueError(f"Choose 1 to {MOST} parallel runs.")
    atomic_json(Path(root) / ORDER, {**read(root), **new})


def arranged(names, order):
    """All names in the saved order. Names without a place follow at the end. [REF docs/source/components/ui/run_order.py.md]"""
    first = [n for n in order if n in names]
    return first + [n for n in names if n not in first]


def moved(names, chosen, move):
    """The names with the chosen ones moved first, up, down or last. They keep their own order. [REF docs/source/components/ui/run_order.py.md]"""
    mine, rest = [n for n in names if n in chosen], [n for n in names if n not in chosen]
    if move in ("first", "last"):
        return mine + rest if move == "first" else rest + mine
    out = list(names) if move == "up" else list(names)[::-1]
    for k in range(1, len(out)):
        if out[k] in mine and out[k - 1] not in mine:
            out[k - 1], out[k] = out[k], out[k - 1]
    return out if move == "up" else out[::-1]


def place(root, name):
    """Folder of a run. A run that is solved again beside the queue has ``Proof_`` before its name and stands in ``Proof/Runs``. [REF docs/source/components/ui/run_order.py.md]"""
    return Path(root, "Proof/Runs", name[len(PROOF):]) if name.startswith(PROOF) else Path(root, "Runs", name)


def control(root, name):
    """The folder with the pause file of a run, or None before the run made it. [REF docs/source/components/ui/run_order.py.md]"""
    return next((p for p in sorted(place(root, name).glob("M?_*/Control")) if p.is_dir()), None)


def _ask(root, name, paused):
    """Pause or resume one run at its next step. False while the run has no steps yet."""
    folder = control(root, name)
    state = read_status(folder) if folder else {}
    if not state.get("live"):
        return False
    if bool(state.get("pause_requested")) != paused:
        queue_control.request_pause(folder, paused, run_id=state["run_id"])
    return True


def pause(root, name, paused):
    """Pause or resume one run. Its program stays open and goes on where it was. [REF docs/source/components/ui/run_order.py.md]"""
    if not paused and (Path(root) / ALL).exists():
        raise ValueError("All runs are paused. Press Resume all.")
    if not _ask(root, name, paused):
        raise ValueError("This run still builds its model or applies gravity. It can pause from its first step.")


def pause_all(root, names, paused):
    """Hold or release the new starts and all working runs. Returns the runs that pause at their first step. [REF docs/source/components/ui/run_order.py.md]"""
    for flag in (HOLD, ALL):
        if paused:
            (Path(root) / flag).write_text("Paused from the run form. Press Resume all to go on.\n", encoding="utf-8")
        else:
            (Path(root) / flag).unlink(missing_ok=True)
    return [n for n in names if not _ask(root, n, paused)]


def keep_paused(root, names):
    """While all runs are paused, also pause a run that reaches its first step now. [REF docs/source/components/ui/run_order.py.md]"""
    return [n for n in names if not _ask(root, n, True)] if (Path(root) / ALL).exists() else []


def solvers(root):
    """The working solver programs of this queue by the name of their run, also of a queue program that ended. [REF docs/source/components/ui/run_order.py.md]"""
    import psutil

    script, logs, found = Path(root, "nonlinear_run.py"), Path(root, "Logs"), {}
    for process in psutil.process_iter(["name"]):
        if not (process.info["name"] or "").lower().startswith("python"):
            continue
        try:
            args = process.cmdline()
        except psutil.Error:
            continue
        if "--run" in args and "--log" in args[:-1] and any(Path(a) == script for a in args):
            log = Path(args[args.index("--log") + 1])
            if log.parent == logs:
                found[log.stem] = process
    return found


class Adopted:
    """A solver that another queue program started. [REF docs/source/components/ui/run_order.py.md]"""

    def __init__(self, process):
        self.process = process

    def poll(self):
        """None while the solver works, like a child process. [REF docs/source/components/ui/run_order.py.md]"""
        return None if self.process.is_running() else 0


def set_aside(root, name):
    """Move the folder of a lost run to ``Interrupted``, so that it can start again. Nothing is deleted. [REF docs/source/components/ui/run_order.py.md]"""
    folder = Path(root, "Runs", name)
    if (folder / "Finished.json").exists():
        raise ValueError("This run has a result.")
    if name in solvers(root):
        raise ValueError("This run still works.")
    place = Path(root, "Interrupted")
    place.mkdir(exist_ok=True)
    number = next(k for k in range(1, 1000) if not (place / f"{name}_{k}").exists())
    if folder.exists():
        folder.rename(place / f"{name}_{number}")


def start_next(root, names, chosen, states):
    """Put the chosen runs at the front of the queue. Removed runs come back, and lost runs start again. [REF docs/source/components/ui/run_order.py.md]"""
    for name in chosen:
        if states[name] == "DONE":
            raise ValueError("A finished run is not repeated.")
        if states[name] == "RUNNING":
            raise ValueError("This run works already.")
    for name in chosen:
        if states[name] == "STOPPED":
            set_aside(root, name)
    saved = read(root)
    change(root, order=moved(arranged(names, saved["order"]), chosen, "first"), removed=[n for n in saved["removed"] if n not in chosen])
