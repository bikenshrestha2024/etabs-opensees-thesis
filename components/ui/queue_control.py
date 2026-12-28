"""Hold, resume and widen a working NLTHA queue without closing a solver.

A hold is an empty file in the queue folder. The queue then starts nothing new, and each open run stops at its next
accepted step with its full state in memory. No solver setting changes, so a held run gives the same numbers.

[REF docs/source/components/ui/queue_control.py.md]
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from components.inputs.output_contract import atomic_json
from components.nonlinear_time_history.pilot_control import read_status, request_pause as _request_pause
from components.inputs.export_mirror import require_unlinked_export_path

HOLD, LIMIT, FIRST, MOST = "HOLD", "Workers.json", "First_*.json", 7
AGAIN = "OpenSees keeps its state in memory only, so a closed run cannot continue. It starts again from 0 s."


def request_pause(folder, paused=True, *, run_id=None):
    """Record an acknowledged hold on release so sleep during a hold is counted only once.

    [REF docs/source/components/ui/queue_control.py.md]
    """
    state = {} if paused else read_status(folder)
    result = _request_pause(folder, paused=paused, run_id=run_id)
    if (state.get("status") == "PAUSED_LIVE" and state.get("pause_requested")
            and state.get("run_id") == result.get("run_id")):
        try:
            receipt = require_unlinked_export_path(Path(folder) / "StudioPauses.jsonl")
            row = [state["run_id"], state["updated"], time.time()]
            with receipt.open("a", encoding="utf8") as stream:
                stream.write(json.dumps(row) + "\n")
        except (OSError, ValueError, KeyError):
            pass  # A display receipt cannot prevent a worker from resuming.
    return result


def held(folder):
    """True while the queue in this folder is on hold. [REF docs/source/components/ui/queue_control.py.md]"""
    return (Path(folder) / HOLD).is_file()


def apply(runs, paused):
    """Pause or release each open run. Runs that still build the model or apply gravity are listed as ``setup``.

    [REF docs/source/components/ui/queue_control.py.md]
    """
    found = dict(held=[], setup=[])
    for folder in map(Path, runs):
        if any((folder / name).is_file() for name in ("Completed.json", "Failed.json")):
            continue
        state = read_status(folder / "Control")
        if not state:
            if paused:
                found["setup"].append(folder)
            continue
        if not state["live"] or folder.name.rsplit("_", 1)[-1] != str(state.get("pid")):
            continue
        try:
            if state["pause_requested"] != paused:
                request_pause(folder / "Control", paused, run_id=state["run_id"])
        except ValueError:                                                    # it ended in between
            continue
        if paused:
            found["held"].append(folder)
    return found


def hold(queues, runs, paused):
    """Put all queues and runs on hold, or release them. [REF docs/source/components/ui/queue_control.py.md]"""
    for folder in queues:
        flag = Path(folder) / HOLD
        flag.touch() if paused else flag.unlink(missing_ok=True)
    return apply(runs, paused)


def limit(folder, present):
    """Runs allowed at the same time. A missing or wrong file keeps the present number.

    [REF docs/source/components/ui/queue_control.py.md]
    """
    try:
        wanted = json.loads((Path(folder) / LIMIT).read_bytes())["workers"]
    except (OSError, ValueError, KeyError, TypeError):
        return present
    return wanted if type(wanted) is int and 1 <= wanted <= MOST else present


def set_limit(folder, workers):
    """Change the limit of a working queue. Free memory still decides about each start.

    [REF docs/source/components/ui/queue_control.py.md]
    """
    if type(workers) is not int or not 1 <= workers <= MOST:
        raise ValueError(f"Choose 1 to {MOST} parallel runs.")
    atomic_json(Path(folder) / LIMIT, dict(workers=workers))


def ask_first(folder, request):
    """Ask a working queue to run one job next. [REF docs/source/components/ui/queue_control.py.md]"""
    number = time.time_ns()
    while (path := Path(folder) / FIRST.replace("*", str(number))).exists():     # the Windows clock can stand still between two calls
        number += 1
    atomic_json(path, request)


def asked_first(folder):
    """Requests for the next place, oldest first. Each one is read once. [REF docs/source/components/ui/queue_control.py.md]"""
    found = []
    for path in sorted(Path(folder).glob(FIRST)):
        try:
            found.append(json.loads(path.read_bytes()))
        except (OSError, ValueError):
            pass
        path.unlink(missing_ok=True)
    return found


def _reached(reached, target):
    return "in setup" if not reached else f"at {reached:.2f} of {target:.2f} s" if target else f"at {reached:.2f} s"


def stop_text(name, runs, waiting):
    """What a stop closes, as (layout, pair, direction, reached, target, hours) rows. [REF docs/source/components/ui/queue_control.py.md]"""
    lines = [f"{layout} {pair} {way} {_reached(reached, target)}" + (f" after {hours:.1f} h" if hours else "")
             for layout, pair, way, reached, target, hours in runs]
    return "\n".join([f"Stop queue {name}?", "", f"This closes {len(lines)} run(s):", *lines, "",
                      f"{waiting} waiting run(s) are cancelled. {AGAIN}", "",
                      "To continue later, choose No and press Pause all."])


def remove_text(waiting, runs):
    """What leaves the queue, as titles of waiting runs and (layout, pair, direction, reached, target, hours) rows of working ones.

    [REF docs/source/components/ui/queue_control.py.md]
    """
    lines = [f"Take {len(waiting)} waiting run(s) out of the queue?", "", *waiting, "", "Start selected puts a removed run back."] if waiting else []
    if runs:
        lines += [""] * bool(lines) + [f"This closes {len(runs)} working run(s):", *(f"{a} {b} {c} {_reached(r, t)}" for a, b, c, r, t, _ in runs), "", AGAIN,
                                      "To keep a run, choose No and press Pause selected."]
    return "\n".join(lines)


def closed_text(layout, pair, way, reached, target, *, running):
    """Why a closed run has no resume and what to do. [REF docs/source/components/ui/queue_control.py.md]"""
    then = "The same run is already running again." if running else "Press Start selected to run it again."
    return f"{layout} {pair} {way} stopped {_reached(reached, target)}. {AGAIN}\n\n{then}\n\nUse Pause all next time. A paused run continues where it was."
