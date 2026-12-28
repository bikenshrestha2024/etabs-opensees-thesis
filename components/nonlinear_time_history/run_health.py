"""Say in plain words where every saved damped NLTHA run stands: finished, advancing, stuck or stopped.

[REF docs/source/components/nonlinear_time_history/run_health.py.md]

Only files are read. No model is built and no run is changed.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
import functools
import json
from pathlib import Path
import time

from components.nonlinear_time_history import active_timing, rejected_steps, step_performance
from components.nonlinear_time_history.damped_outrigger import outcome

PLATE_FORCES = 6        # shear, axial force and moment in the plane of the wall, shear and moment out of it, torsion

RUNS = Path("07_NONLINEAR_TIME_HISTORY") / "DAMPED_OUTRIGGER"
FIELDS = ("layout", "event", "direction", "model", "state", "reached_s", "target_s", "rejected", "minutes_since_update", "pace",
          "energy_error_percent", "peak_drift_x_percent", "peak_drift_y_percent", "meaning", "folder",
          "accepted_steps", "s_per_interval", "solver_hours", "capture_hours", "capture_percent", "remaining_hours")
QUIET_FACTOR, QUIET_MIN_S = 20, 900


def _load(path):
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}


def _find(data, key):
    """First value of a key anywhere in nested results."""
    if isinstance(data, dict):
        if key in data:
            return data[key]
        data = list(data.values())
    for item in data if isinstance(data, list) else ():
        value = _find(item, key)
        if value is not None:
            return value
    return None


def plate_forces(groups):
    """How many of the six forces of a steel plate a run saves for its wall piers. [REF docs/source/components/nonlinear_time_history/run_health.py.md]"""
    return sum("PLATE" in name for group in groups if group["category"] == "PIER" for name in group["channels"])


def repeat_remark(count):
    """Short remark on a run that saved only a part of the plate forces, or nothing. [REF docs/source/components/nonlinear_time_history/run_health.py.md]"""
    return "" if count in (0, PLATE_FORCES) else "Repeat last: plate shear only" if count == 1 else f"Repeat last: {count} of {PLATE_FORCES} plate forces"


@functools.lru_cache(maxsize=None)
def _groups(path):
    return tuple(dict(category=g["category"], channels=tuple(g["channels"])) for g in json.loads(path.read_bytes())["groups"])


def saved_plate_forces(folder):
    """``plate_forces`` of a run folder, 0 before the run has started its histories. [REF docs/source/components/nonlinear_time_history/run_health.py.md]"""
    path = next(Path(folder).glob("NONLINEAR_RC/*/Member_History_Index.json"), None)
    try:
        return plate_forces(_groups(path)) if path else 0
    except (OSError, ValueError, KeyError):                     # the file is being written
        return 0


def process_alive(folder):
    """True or False from the process number in the folder name. None when it cannot be known.

    [REF docs/source/components/nonlinear_time_history/run_health.py.md]
    """
    tail = Path(folder).name.rsplit("_", 1)[-1]
    try:
        import psutil
    except ImportError:
        return None
    if not tail.isdigit() or len(tail) > 9:  # older folders end with a time stamp
        return None
    try:
        process = psutil.Process(int(tail))
        # Windows reuses process numbers. The run's process is older than its folder.
        return "python" in process.name().lower() and process.create_time() <= Path(folder, "Inputs.json").stat().st_mtime + 1
    except (psutil.Error, OSError):
        return False


def moving(rows):
    """Where the rejected attempts of the last failing interval point, or an empty text.

    [REF docs/source/components/nonlinear_time_history/run_health.py.md]
    """
    rows = [r for r in rows if r.get("joint")][-20:]
    if not rows:
        return ""
    (joint, z), count = Counter((r["joint"], r["z_m"]) for r in rows).most_common(1)[0]
    last = next(r for r in reversed(rows) if r["joint"] == joint)
    kinds = [text for key, text in (("wall_members", "wall"), ("frame_members", "beam, column or brace"), ("other_members", "other"))
             if last.get(key)]
    return (f"Joint {joint} at height {z} m moved most in {count} of the last {len(rows)} rejected attempts "
            f"({', '.join(kinds) or 'no'} members there).")


def describe(folder, now=None, alive=process_alive):
    """One table row for one run folder. [REF docs/source/components/nonlinear_time_history/run_health.py.md]"""
    folder, now = Path(folder), now or time.time()
    card = _load(folder / "Inputs.json")
    plan = card.get("plan") or {}
    done, failed, progress = (_load(folder / n) for n in ("Completed.json", "Failed.json", "Progress.json"))
    pace_file = next(iter(sorted(folder.glob("NONLINEAR_RC/*/Transient_Performance.json"))), None)
    pace = _load(pace_file) if pace_file else {}
    rows = rejected_steps.read(pace_file.with_name(rejected_steps.NAME)) if pace_file else []
    result = outcome(done) if done else failed or progress
    reached = next((v for v in (result.get("accepted_s"), _find(done, "achieved_time_s"), pace.get("physical_time_s")) if v is not None), None)
    full = plan.get("duration_s") == 0 and result.get("status") != "COMPLETED_TRUNCATED_TRIAL"
    if done and done.get("status") == "NONLINEAR_RC_PROCESS_FINISHED":
        full = result.get("status") == "COMPLETED_FULL_RECORD"
    target = result.get("target_s") or pace.get("target_time_s") or (None if full else plan.get("duration_s"))
    energy = _find(done, "max_relative_error")
    drift = result.get("peak_drift") or {k: v["ratio"] for k, v in (result.get("drift_screen") or {}).items()}
    changed = [p.stat().st_mtime for p in (pace_file, folder / "Progress.json", folder / "Inputs.json") if p and p.is_file()]
    quiet = now - max(changed) if changed else 0.0
    steps = step_performance.read(pace_file.parent) if pace_file else []
    measured_clock = active_timing.measure(pace_file.parent, pace, steps) if pace_file else None
    if done:
        state = "FULL RECORD" if full else "SHORT TRIAL"
        meaning = "Reached its end. Check energy, reactions and drift before use." if full else "Only part of the record. Not an earthquake result."
    elif failed:
        state, meaning = "STOPPED", str(failed.get("reason") or failed.get("status") or "No reason saved.")[:200]
    else:
        running = alive(folder)
        usual = (pace.get("solver_and_recovery_s", 0) + pace.get("capture_s", 0)) / max(1, pace.get("intervals", 1))
        if measured_clock and measured_clock['ready']:
            usual = measured_clock['elapsed_s'] / max(1, pace.get('intervals', 1))
        if running is False:
            state, meaning = "ENDED EARLY", "The process is gone and no result was saved. Its accepted steps stay in the folder."
        elif measured_clock and measured_clock['paused']:
            state, meaning = "PAUSED LIVE", "Pause requested or acknowledged. Remaining time is hidden."
        elif quiet > max(QUIET_MIN_S, QUIET_FACTOR * usual):
            state = "STUCK ON ONE STEP"
            meaning = f"No accepted step for {quiet / 60:.0f} min. A step usually took {usual:.0f} s."
        elif running is None:
            state, meaning = "UNKNOWN", "Recent files, but the process cannot be checked."
        else:
            state, meaning = "ADVANCING", (
                f"About {usual:.0f} s per step so far." if usual else "Steps are being accepted." if reached
                else "Building the model or applying gravity.")
    if rows and not done:
        meaning = f"{meaning} {moving(rows)}".strip()
    if measured_clock and measured_clock.get('reason'):
        meaning += " " + measured_clock["reason"] + "."
    if pace_file and not measured_clock:
        meaning = f"{meaning} {step_performance.sentence(pace_file.parent)}".strip()
    show = lambda value, digits: "" if value is None else round(value, digits)
    speed = {}
    if measured_clock and measured_clock['ready']:
        sample = steps[-measured_clock['sample_steps']:]
        speed = dict(seconds=measured_clock['seconds'])
        if sample:
            speed['iterations'] = sum(r['iterations'] for r in sample)/len(sample)
        if target:
            speed['hours_left'] = max(0., target-measured_clock['accepted_s'])/measured_clock['rate']/3600
    elif pace_file and not measured_clock:
        speed = step_performance.pace(pace_file.parent, target)
    # One interval may require multiple committed substeps. The initial gravity
    # snapshot adds one row, but advances no physical time.
    intervals = pace.get("intervals", 0)
    solver = pace.get("solver_and_recovery_s", 0.)
    capture = pace.get("capture_s", 0.) + pace.get("csv_s", 0.)
    if measured_clock:
        solver = measured_clock.get('solver_s', 0.)
        capture = measured_clock.get('recording_s', 0.)
    total = solver + capture
    measured = intervals > 0 and total > 0
    hours = speed.get("hours_left", 0. if measured_clock else (pace.get("estimated_remaining_s") or 0.) / 3600)
    return dict(layout=card.get("layout") or folder.parents[2].name, event=plan.get("event", ""), direction=plan.get("orientation", ""),
                accepted_steps=pace["accepted_rows"] - 1 if pace.get("accepted_rows") else "",
                s_per_interval=round(total / intervals, 4) if measured else "",
                solver_hours=round(solver / 3600, 5) if measured else "",
                capture_hours=round(capture / 3600, 5) if measured else "",
                capture_percent=round(100 * capture / total, 2) if measured else "",
                remaining_hours=round(hours, 2) if state == "ADVANCING" and hours > 0 else "",
                model={"NONLINEAR_RC": "Fully nonlinear", "ELASTIC_TOWER": "Elastic tower"}.get(plan.get("level"), ""),
                state=state, reached_s=show(reached, 3), target_s=show(target, 2) if target else "full record",
                rejected=len(rows) if rows else "", minutes_since_update="" if done or failed else show(quiet / 60, 0),
                pace=((f"{speed['iterations']:.1f} iter, " if "iterations" in speed else "") + f"{speed['seconds']:.1f} s"
                      if speed and state != "PAUSED LIVE" else ""),
                energy_error_percent="" if energy is None else round(100 * energy, 3),
                peak_drift_x_percent=show(None if "X" not in drift else 100 * drift["X"], 3),
                peak_drift_y_percent=show(None if "Y" not in drift else 100 * drift["Y"], 3), meaning=meaning, folder=str(folder))


def scan(exports, alive=process_alive):
    """Rows for every run of the given exports, newest first in each. [REF docs/source/components/nonlinear_time_history/run_health.py.md]"""
    out = []
    for export in exports:
        folders = [p.parent for p in (Path(export) / RUNS).glob("*/Inputs.json")]
        out += [describe(f, alive=alive) for f in sorted(folders, key=lambda f: (f / "Inputs.json").stat().st_mtime, reverse=True)]
    return out


def coverage(layouts, rows):
    """Best fully nonlinear run of every layout in both directions, so that a missing layout is visible.

    [REF docs/source/components/nonlinear_time_history/run_health.py.md]
    """
    out = []
    for layout in layouts:
        for direction in ("XY", "YX"):
            found = [r for r in rows if (r["layout"], r["direction"], r["model"]) == (layout, direction, "Fully nonlinear")]
            best = max(found, default=None, key=lambda r: (r["state"] == "FULL RECORD", r["state"] == "ADVANCING", r["reached_s"] or 0))
            out.append(dict(layout=layout, direction=direction, state=best["state"] if best else "NO RUN",
                            reached_s=(best["reached_s"] or 0) if best else 0))
    return out


def coverage_text(table):
    """The coverage in one line. [REF docs/source/components/nonlinear_time_history/run_health.py.md]"""
    done = sum(r["state"] == "FULL RECORD" for r in table)
    rest = [f"{r['layout']} {r['direction']} " + ("no run" if r["state"] == "NO RUN" else f"{r['reached_s']:.2f} s"
            + (" running" if r["state"] == "ADVANCING" else "")) for r in table if r["state"] != "FULL RECORD"]
    layouts = {r["layout"] for r in table}
    one = {r["layout"] for r in table if r["state"] == "FULL RECORD"}
    text = f"Fully nonlinear full records: {done} of {len(table)}. Layouts with one direction finished: {len(one)} of {len(layouts)}."
    # One direction is the project check, because each run is long.
    return text + (" NBC 105:2025 §9.3.2.3(c) asks for XY and YX. Open: " + ", ".join(rest) if rest else "")


def main(argv=None):
    """Command line entry. [REF docs/source/components/nonlinear_time_history/run_health.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("export", type=Path, nargs="+")
    parser.add_argument("--out", type=Path, help="Also write the table as CSV")
    args = parser.parse_args(argv)
    rows = scan(args.export)
    for r in rows:
        pace = f"  {r['s_per_interval']} s/interval, recording {r['capture_percent']}%" if r["s_per_interval"] != "" else ""
        print(f"{r['layout']:<4}{r['event']:<8}{r['direction']:<3} {r['model']:<16}{r['state']:<18}{r['reached_s']} of {r['target_s']} s"
              f"  {r['meaning']}{pace}")
    layouts = list(dict.fromkeys(next((r["layout"] for r in rows if Path(r["folder"]).parents[2] == Path(e)), Path(e).name)
                                 for e in args.export))
    print(coverage_text(coverage(layouts, rows)))
    counts = Counter(r["state"] for r in rows)
    print("[RESULT]", ", ".join(f"{n} {state.lower()}" for state, n in counts.most_common()) or "No saved runs")
    if args.out:
        with args.out.open("w", newline="", encoding="utf-8-sig") as stream:
            writer = csv.DictWriter(stream, FIELDS)
            writer.writeheader()
            writer.writerows(rows)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
