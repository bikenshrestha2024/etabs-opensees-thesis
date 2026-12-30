"""Nonlinear runs of trial buildings. Their folders lie outside the case folders of M0 to M6, so the run form lists them from here.

The form shows them in the same table as the other runs. The command line prints the same list:

    python -m components.ui.trial_runs <outputs folder>

[REF docs/source/components/ui/trial_runs.py.md]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from components.nonlinear_time_history import damped_outrigger as runner, run_health
from components.nonlinear_time_history.pilot_control import read_status

# Place of the runs below the outputs folder, and the word that follows the layout in the table.
PLACES = (("OutriggerBeams/T1/Nonlinear/Runs", "Trial 1"), ("OutriggerBeams/T1/Nonlinear_M0_M6/Runs", "Trial 1"), ("OutriggerBeams/T2/Nonlinear/Runs", "Trial 2"), ("Study42/Trials/Runs", "present"))
ENDS = ("Completed.json", "Failed.json", "Progress.json")


def outputs_of(root):
    """The outputs folder above one case folder, or None. [REF docs/source/components/ui/trial_runs.py.md]"""
    return next((p for p in Path(root).resolve().parents if p.name == "outputs"), None)


def is_trial(folder):
    """A trial keeps the identity of its run beside the run folder. [REF docs/source/components/ui/trial_runs.py.md]"""
    return (Path(folder).parent / "Identity.json").is_file()


def alive(folder):
    """True while the worker of a run holds its lock. The name of a trial folder holds no process number.

    [REF docs/source/components/ui/trial_runs.py.md]
    """
    if not is_trial(folder):
        return run_health.process_alive(folder)
    control = read_status(Path(folder) / "Control")
    return bool(control["live"]) if control else None


def runs(outputs):
    """(name, saved run) of every trial, the newest first. [REF docs/source/components/ui/trial_runs.py.md]"""
    found = []
    for place, word in PLACES if outputs else ():
        for card_file in Path(outputs, place).glob("*/*/Inputs.json"):
            folder = card_file.parent
            try:
                card = json.loads(card_file.read_bytes())
                end = next((folder / n for n in ENDS if (folder / n).is_file()), None)
                saved = dict(folder=folder, card=card, result=runner.outcome(json.loads(end.read_bytes())) if end else {})
                if is_trial(folder) and card["plan"]["event"]:
                    found.append((card_file.stat().st_mtime_ns, f"{card['layout']} {word}", saved))
            except (OSError, ValueError, KeyError, TypeError):      # a card that is being written is read at the next look
                continue
    return [(name, saved) for _, name, saved in sorted(found, key=lambda r: -r[0])]


def main(argv=None):
    """Print every trial with its progress. [REF docs/source/components/ui/trial_runs.py.md]"""
    from components.ui.live_nltha import LivePeaks
    from components.ui.studio_damped_nltha import COLUMNS, result_row

    parser = argparse.ArgumentParser(description="Progress of the trial runs outside the M0 to M6 folders. It only reads.")
    parser.add_argument("outputs", type=Path)
    shown = ("Case", "Pair", "Dir", "Status", "Time s", "Drift X %", "Drift Y %", "Vx kN", "Vy kN", "Top X mm", "Top Y mm", "Left h")
    rows, peaks = [shown], LivePeaks()
    for name, saved in runs(parser.parse_args(argv).outputs):
        row = dict(zip(COLUMNS, result_row(name, saved, alive=alive, live=peaks.sample(saved, wait=True))))
        rows.append([str(row.get(k, "")) for k in shown])
    for row in rows:
        print("  ".join(v.ljust(max(len(r[k]) for r in rows)) for k, v in enumerate(row)).rstrip())


if __name__ == "__main__":
    main()
