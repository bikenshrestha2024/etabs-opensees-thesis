"""Damped-outrigger NLTHA form shared by the main GUI and both Studio editions.

[REF docs/source/components/ui/studio_damped_nltha.py.md]
"""
from __future__ import annotations

import argparse
from functools import lru_cache
import hashlib
import json
import math
import os
import shutil
from pathlib import Path
import subprocess
import sys
import time

from components.inputs.output_contract import atomic_json
from components.model import beam_axial_release
from components.model.outrigger_layout import PRESETS
from components.nonlinear_time_history import damped_outrigger as runner, peak_window, run_health
from components.nonlinear_time_history.device_recording import saved_fvd_peaks
from components.ui import queue_control
from components.validation import report_folder

TITLE = "4   Run damped NLTHA"
# A tower worker held about 0.5 GB on the 11,000-node cases. Nonlinear RC runs held 4.9 GB.
# Bytes to keep free per run. Measured peaks: 2.0 GiB with designed steel, 6.1 GiB with the finer template sections.
MEMORY_BUDGET = {"ELASTIC_TOWER": int(1.5 * 2**30), "NONLINEAR_RC": 6 * 2**30, "DESIGNED": int(2.5 * 2**30)}
# The coupling-beam solution in the first nonlinear run of a layout held 7.0 GiB for a moment. It is saved, so later runs
# of the layout stay below their own budget. Gravity steps come after it.
SETUP_MEMORY, SETUP_DONE = int(7.5 * 2**30), b"[GRAVITY PROGRESS]"
ACTIVE = ("BUILDING", "GRAVITY", "MODAL", "RUNNING", "STARTING")
STALE_S = 900
WORKERS = (1, 2, 3, 4, 5, 6, 7)
QUEUE_FOLDER = "Nonlinear_Queue"
START_HOLD = "PAUSE_STARTS"
START_MESSAGE = "New runs paused for section verification. Active runs may finish. Resume all does not release new starts."


def starts_paused(parent):
    """Read the case-group dispatch flag without sending controls to active solvers.

    [REF docs/source/components/ui/studio_damped_nltha.py.md]
    """
    try:
        (Path(parent) / QUEUE_FOLDER / START_HOLD).lstat()
    except FileNotFoundError:
        return False
    return True


def _check_starts(jobs):
    if any(starts_paused(Path(job["root"]).parent) for job in jobs):
        raise ValueError(START_MESSAGE)

LEVEL_TEXT = {"Elastic tower + nonlinear FVDs (fast)": "ELASTIC_TOWER",
              "Nonlinear RC frames and walls + FVDs (slow)": "NONLINEAR_RC"}
SLOW = next(text for text, level in LEVEL_TEXT.items() if level == "NONLINEAR_RC")
# Every beam, column, wall, coupling beam, steel brace and FVD nonlinear, over the full record. An empty Cd keeps each layout's own size.
PEAK = "largest demands"        # short trials over the seconds with the largest member demands instead of a number of seconds
ALL_NONLINEAR = {"Model": SLOW, "Direction": "XY + YX", "Seconds (0 = full)": "0", "Solver": "AUTO", "Host braces": "REPLACE",
                 "Cd kN/(m/s)^α": "", "Cd factor": "1.0", "Column core": "CONFINED", "Beam core": "CONFINED", "Coupling beams": "HINGE",
                 "Wall ends": "ALL_ENDS", "Steel": "DESIGNED", "Steel braces": "BUCKLING", "Hinge start × beam": f"{runner.HINGE_START:g}", "Hinge pinching": runner.PINCHING[0],
                 "Beam axial × EA": f"{beam_axial_release.START:g}",
                 "Tolerance m": f"{runner.TOLERANCE['NONLINEAR_RC']:g}", "Time step s": f"{runner.STEP_S['NONLINEAR_RC']:g}"}
# The standard quick check of the project: the same model over the seconds in which the members are loaded most.
QUICK_CHECK = ALL_NONLINEAR | {"Seconds (0 = full)": PEAK}
# The top storey movement is the largest value of the recorded X and Y histories of the top floor.
SECTIONS = ("1   Earthquake", "2   Concrete model", "3   Braces and dampers", "4   Solver and workers")
# Widths at which no number is cut. A narrow window scrolls sideways.
COLUMNS = {"Case": 66, "Pair": 78, "Dir": 34, "State": 40, "Status": 118, "Time s": 86, "Drift X %": 58,
           "Drift Y %": 58, "Limit %": 50, "Vx kN": 54, "Vy kN": 54, "FVD kN": 54, "Stroke mm": 64, "Wall/pier": 66, "Hinge rad": 62,
           "Top X mm": 62, "Top Y mm": 62, "Pace": 102, "Left h": 46, "Remark": 190}
FINISHED, OPEN_ENDS = ("Interval done", "Full record", "Trial (partial)"), ("STOP", "FAILED", "Ended early", "Check output", "REMOVED")
SHOW = ("All runs", "Finished", "Remaining", "Running", "Waiting", "Stopped")        # remaining: running and waiting


def make_jobs(cases, events, orientations, options):
    """List one process per case, pair and direction after checking every choice. Short trials start with the piece that shows most.

    [REF docs/source/components/ui/studio_damped_nltha.py.md]
    """
    if not cases or not events:
        raise ValueError("Select at least one case and one ground-motion pair.")
    short = options.get("peak_window")
    wanted = [(event, orientation, dict(peak_part=n + 1) if short else {}) for event in events for orientation in orientations
              for n in range(peak_window.parts(event, orientation) if short else 1)]
    if short:
        wanted.sort(key=lambda x: peak_window.rank(x[0], x[1], x[2]["peak_part"]))
    return [dict(name=name, root=Path(root), model_sha256=digest, plan=runner.make_plan(event=event, orientation=orientation, **options, **piece))
            for event, orientation, piece in wanted for name, root, digest in cases]


def job_command(job):
    """The same command a terminal user would run. [REF docs/source/components/ui/studio_damped_nltha.py.md]"""
    p = job["plan"]
    command = [sys.executable, "-u", "-m", runner.__name__, str(job["root"]), "--model-sha256", job["model_sha256"],
               "--event", p["event"], "--orientation", p["orientation"], "--limit-state", p["limit_state"],
               "--duration", repr(p["duration_s"]), "--method", p["method"], "--hosts", p["host_policy"],
               "--level", p["level"], "--damping", repr(p["damping_percent"]), "--tolerance", repr(p["tolerance"]),
               "--cd-factor", repr(p["cd_factor"]), "--column-core", p["column_core"], "--beam-core", p["beam_core"],
               "--coupling-beams", p["coupling_beams"], "--wall-boundaries", p["wall_boundaries"],
               "--reinforcement", p["reinforcement"], "--braces", p["braces"], "--recovery", p["recovery"],
               "--hinge-stiffness", repr(p["hinge_stiffness"]), "--hinge-pinching", p.get("hinge_pinching", "NONE"), "--beam-axial", repr(p["beam_axial"])]
    if p.get("start_s"):
        command += ["--start", repr(p["start_s"])]
    if p.get("peak_window"):
        command += ["--peak-window", "--peak-part", str(p.get("peak_part") or 1)]
    for name in ("cd", "dt_s"):
        if p[name] is not None:
            command += ["--" + name.removesuffix("_s"), repr(p[name])]
    return command


def report_command(folder, member=None):
    """Command that writes the Excel and Word report of a run, or the history of one member such as "beam 742".

    [REF docs/source/components/ui/studio_damped_nltha.py.md]
    """
    command = [sys.executable, "-u", "-m", "components.nonlinear_time_history.run_report", str(folder)]
    if member is not None:
        kind, _, name = member.strip().rpartition(" ")
        if not kind:
            raise ValueError("Type the kind and the name, for example: beam 742, column 60 or coupling beam 844.")
        command += ["--member", kind, name]
    return command


def records_command(case):
    """Command that checks the members of M0 to M6 over all finished earthquake records.

    [REF docs/source/components/ui/studio_damped_nltha.py.md]
    """
    folder = report_folder.study(case)
    if folder == Path(case).resolve():
        raise ValueError("Open a case that stands in a folder with M0 to M6.")
    return [sys.executable, "-u", "-m", "components.nonlinear_time_history.record_demands", str(folder)]


def common_command(case):
    """Command that gives M0 to M6 the same bars in every beam, column, wall and coupling beam, checks every layout and writes the report.

    [REF docs/source/components/nbc105/common_design.py.md]
    """
    return [*records_command(case)[:3], "components.nbc105.common_design", str(report_folder.study(case)), "--report"]


def elastic_command(case):
    """Command that checks every member of this layout under all linked records, elastic and with P-Delta.

    [REF docs/source/components/linear_time_history/member_check.py.md]
    """
    return [sys.executable, "-u", "-m", "components.linear_time_history.member_check", str(case)]


def peak_times_folder():
    """Folder with the peak times of all member types and the intervals of the quick check. [REF docs/source/components/ui/studio_damped_nltha.py.md]"""
    return Path(__file__).resolve().parents[2] / peak_window.STUDY


def dampers_command(case):
    """Command that sizes the dampers of M2, M4 and M6 over the full linked earthquakes and writes Excel and Word.

    [REF docs/source/components/sections/fvd_building_sizing.py.md]
    """
    return [*records_command(case)[:3], "components.sections.fvd_building_sizing", str(report_folder.study(case))]


def _current_inputs(model, plan, cache):
    """Read each model, registered pair catalog and sizing receipt once per queue scan."""
    from components.nbc105.reinforcement_design import latest_design
    from components.shared.file_hashing import sha256_file
    from components.ui.opensees_studio_case import load_case
    from components.ui.opensees_studio_inputs import _linked_motions
    from components.ui.studio_device_workflow import _receipt

    if model not in cache:
        root, digest = model
        case = load_case(root)
        if case.model_sha256 != digest:
            raise ValueError("The model changed. Reopen the linked case.")
        layout = json.loads(case.config_path.read_bytes()).get("outrigger_layout") or {}
        sizing = sha256_file(_receipt(case)) if layout.get("damped") else None
        from components.sections import retained_fvd
        if layout and retained_fvd.selection(case):
            cache["retained", model] = case
        cache[model] = case.config_sha256, sizing, _linked_motions(case)
    config, sizing, motions = cache[model]
    if plan["reinforcement"] == "DESIGNED" and ("design", model) not in cache:
        design = latest_design(*model)
        cache["design", model] = sha256_file(design) if design else None
    records = [{k: r[k] for k in ("event", "component", "dt", "duration", "source_sha256")}
               for r in motions if r["event"] == plan["event"]]
    if len(records) != 2:
        raise ValueError(f"Link the {plan['event']} motion pair first.")
    extra = {}
    if ("retained", model) in cache:
        from components.model.r90_workflow import retained_history
        key = ("linear_reference", model, plan["limit_state"])
        if key not in cache:
            cache[key] = retained_history(cache["retained", model], plan["limit_state"])
        extra["linear_reference"] = cache[key]
    return dict(config_sha256=config, sizing_sha256=sizing, **extra,
                records=records if plan["orientation"] == "XY" else records[::-1], design_hash=cache.get(("design", model)))


def _asked(plan):
    """The plan as it was asked for. A peak trial saves the start and length that its records gave; older runs have neither key and no pinching."""
    plan = dict(dict(start_s=0.0, peak_window=False, hinge_pinching="NONE", peak_part=int(bool(plan.get("peak_window")))), **plan)
    return dict(plan, start_s=0.0, duration_s=0.0) if plan["peak_window"] else plan


def _same_piece(plan):
    """A finished trial counts only when it covers the seconds that its pair has now."""
    pieces = peak_window.pieces(plan["event"], plan["orientation"])
    return not pieces or (plan["start_s"], plan["duration_s"]) == pieces[int(plan.get("peak_part") or 1) - 1]


def still_needed(jobs, alive=run_health.process_alive):
    """Leave out jobs whose exact plan has a finished full record, a finished peak trial or a run that is still going.

    [REF docs/source/components/ui/studio_damped_nltha.py.md]
    """
    scans, inputs, seen, pending = {}, {}, set(), []
    for job in jobs:
        if job["plan"]["duration_s"]:  # deliberate repeat trials are useful for benchmarking
            pending.append(job)
            continue
        model = (Path(job["root"]), job["model_sha256"])
        key = model + (json.dumps(job["plan"], sort_keys=True),)
        if key in seen:
            continue
        seen.add(key)
        if model not in scans:
            scans[model] = runner.saved_runs(*model)
        done = ("COMPLETED_FULL_RECORD", *(["COMPLETED_TRUNCATED_TRIAL"] if job["plan"].get("peak_window") else []))
        for saved in scans[model]:
            if _asked(saved["card"]["plan"]) != _asked(job["plan"]):
                continue
            if job["plan"].get("peak_window") and not _same_piece(saved["card"]["plan"]):
                continue
            if not saved["card"].get("config_sha256"):
                continue  # historical review only, no input binding
            current = _current_inputs(model, job["plan"], inputs)
            design = current.pop("design_hash", None)
            if any(saved["card"].get(k) != v for k, v in current.items()):
                continue
            if job["plan"]["reinforcement"] == "DESIGNED":
                config = saved["folder"] / "Nonlinear_RC_Config.json"
                if config.is_file():
                    if not design or json.loads(config.read_bytes()).get("expected_reinforcement_sha256") != design:
                        continue
                elif saved["result"].get("status") in done:
                    continue
            ended = any((saved["folder"] / n).is_file() for n in ("Completed.json", "Failed.json"))
            if saved["result"].get("status") in done or not ended and alive(saved["folder"]):
                break
        else:
            pending.append(job)
    return pending


def coverage_line(cases, saved, alive=run_health.process_alive):
    """How far the fully nonlinear runs of each listed layout got. ``saved`` holds (layout, run) pairs.

    [REF docs/source/components/ui/studio_damped_nltha.py.md]
    """
    rows = [dict(run_health.describe(run["folder"], alive=alive), layout=name) for name, run in saved
            if run["card"]["plan"]["level"] == "NONLINEAR_RC"]
    return run_health.coverage_text(run_health.coverage(cases, rows))


def plan_key(plan):
    """Short name of one exact set of choices. [REF docs/source/components/ui/studio_damped_nltha.py.md]"""
    return hashlib.sha256(json.dumps(_asked(plan), sort_keys=True).encode()).hexdigest()[:12]


def not_listed(jobs, queues):
    """Leave out jobs that a working queue already runs or keeps waiting, so a second Start repeats nothing.

    [REF docs/source/components/ui/studio_damped_nltha.py.md]
    """
    name = lambda j: (j["name"], j["plan"]["event"], j["plan"]["orientation"], j["plan"].get("peak_part", 0), j["model_sha256"])
    listed = {(r["layout"], r["pair"], r["direction"], r.get("part", 0), r.get("model_sha256")): r.get("asked")
              for q in queues for r in q["jobs"] if r["status"] in ("RUNNING", "WAITING")}
    # Queues of older versions did not save the exact choices. Their jobs count as the same.
    return [j for j in jobs if name(j) not in listed or listed[name(j)] not in (None, plan_key(j["plan"]))]


def _live_control(folder, control, alive):
    """Require the control PID to belong to this run before testing the folder. A trial folder holds no PID, but its worker holds the lock."""
    from components.ui.trial_runs import is_trial
    return bool(control.get("live") and (is_trial(folder) or Path(folder).name.rsplit("_", 1)[-1] == str(control.get("pid")))
                and alive(folder))


@lru_cache(None)
def _record_lengths():
    """Length of every registered earthquake in seconds."""
    from components.nonlinear_time_history.soil_c_nltha_suite import register_rows

    found = {}
    for (event, _), row in register_rows().items():
        found[event] = max(found.get(event, 0.), float(row["matched_end_time_s"]))
    return found


def record_span(plan, records=()):
    """(first second, last second, length of the whole earthquake) of a run, or None for an unknown earthquake.

    [REF docs/source/components/ui/studio_damped_nltha.py.md]
    """
    total = max((float(r.get("duration", 0.)) for r in records), default=0.) or _record_lengths().get(plan["event"], 0.)
    if not total:
        return None
    start, length = plan.get("start_s"), plan.get("duration_s")
    if start is None and plan.get("peak_part"):                 # a waiting run gets its seconds when it starts
        start, length = next(iter(peak_window.pieces(plan["event"], plan["orientation"])[plan["peak_part"] - 1:]), (None, None))
    start = float(start or 0.)
    return start, min(start + float(length), total) if length else total, total


def interval_text(event, orientation):
    """Studied seconds of one earthquake in one direction. [REF docs/source/components/ui/studio_damped_nltha.py.md]"""
    return ", ".join(f"{start:.1f}–{start + length:.1f}" for start, length in peak_window.pieces(event, orientation))


def row_span(row):
    """``record_span`` of a waiting run from its table row. [REF docs/source/components/ui/studio_damped_nltha.py.md]"""
    part = row[4].rpartition("part ")[2] if "part " in row[4] else 0
    return record_span(dict(event=row[1], orientation=row[2], peak_part=int(part)))


_EVENT_ORDER = tuple(dict.fromkeys(event for event, _, _ in peak_window.RUN_ORDER))


def _display_order(entry):
    """Keep unfinished rows stable. Compare finished layouts within each earthquake window."""
    row, _, span = entry
    name, event, axis, _, status = row[:5]
    if status not in FINISHED:
        return (0,)
    event_index = _EVENT_ORDER.index(event) if event in _EVENT_ORDER else len(_EVENT_ORDER)
    return (1, event_index, event, axis, span[0] if span else 0., name)


def row_shown(row, *, event="", direction="", layout="", show=""):
    """True when a table row belongs to the chosen earthquake, direction, layout and state. An empty choice, or one that is no such value, keeps every row.

    [REF docs/source/components/ui/studio_damped_nltha.py.md]
    """
    status = row[4]
    state = ("Finished" if status in FINISHED else "Waiting" if status.startswith("WAITING")
             else "Stopped" if any(word in status for word in OPEN_ENDS) else "Running")
    return ((not event or row[1] == event) and (not direction or row[2] == direction) and (not layout or row[0].partition(" ")[0] == layout)
            and (show in ("", SHOW[0], state) or show == "Remaining" and state in ("Running", "Waiting")))


def column_widths(natural, available):
    """Widths of the table columns: their own width, or more when the window has room. [REF docs/source/components/ui/studio_damped_nltha.py.md]"""
    total = sum(natural)
    if available <= total:
        return list(natural)
    wide = [w * available // total for w in natural]
    wide[-1] += available - sum(wide)
    return wide


def marker_places(width, span, reached=0.):
    """Pixels of the whole earthquake, of the studied seconds and of the part that is calculated.

    [REF docs/source/components/ui/studio_damped_nltha.py.md]
    """
    start, end, total = span
    at = lambda second: round(width * second / total)
    return dict(whole=(0, width), studied=(at(start), at(end)), done=(at(start), at(min(start + reached, end))))


def draw_marker(canvas, title, span, reached=0.):
    """Draw one run on the length of its whole earthquake. [REF docs/source/components/ui/studio_damped_nltha.py.md]"""
    canvas.delete("all")
    if span is None:
        return
    left, width = 6, max(canvas.winfo_width() - 12, 200)
    for key, colour in (("whole", "#d5dbe0"), ("studied", "#8fb8d8"), ("done", "#15576b")):
        first, last = marker_places(width, span, reached)[key]
        canvas.create_rectangle(left + first, 20, left + max(last, first + 1), 30, fill=colour, outline="")
    canvas.create_text(left, 9, anchor="w", fill="#15576b", text=f"{title}   ·   studied {span[0]:.1f} to {span[1]:.1f} s of the {span[2]:.1f} s earthquake"
                       + (f"   ·   calculated to {span[0] + reached:.1f} s" if reached else ""))


def result_row(name, saved, now=None, alive=run_health.process_alive, *, live=None):
    """Format one saved run without turning a screen result into an acceptance.

    [REF docs/source/components/ui/studio_damped_nltha.py.md]
    """
    plan, r = saved["card"]["plan"], saved["result"]
    status = r.get("status", "STARTING")
    active = status in ACTIVE
    progress = saved["folder"] / "Progress.json"
    left, pace = r.get("remaining_hours"), ""
    closed = not active and "accepted_s" not in r and plan["level"] == "NONLINEAR_RC"
    if closed:                                                  # a stopped run still shows how far it came
        health = run_health.describe(saved["folder"], now=now, alive=alive)
        if health["reached_s"] != "":
            r = dict(r, accepted_s=health["reached_s"], **({"target_s": health["target_s"]} if isinstance(health["target_s"], (int, float)) else {}))
    if active:
        # A nonlinear RC run keeps its own progress file, and a stopped process leaves no final status.
        health = run_health.describe(saved["folder"], now=now, alive=alive)
        if health["reached_s"] != "" and "accepted_s" not in r:
            target = health["target_s"] if isinstance(health["target_s"], (int, float)) else r.get("record_s", 0)
            r = dict(r, accepted_s=health["reached_s"], target_s=target)
            status = "RUNNING"
        pace = health["pace"]
        if plan["level"] == "NONLINEAR_RC" or left is None:
            left = health["remaining_hours"] if health["remaining_hours"] != "" else None
        if health["state"] == "ENDED EARLY":
            status = "Ended early"
        elif plan["level"] == "NONLINEAR_RC":
            if health["state"] in ("STUCK ON ONE STEP", "UNKNOWN"):
                status = health["state"]
    if status in ACTIVE and progress.is_file() and (now or time.time()) - progress.stat().st_mtime > STALE_S:
        status = "NO RECENT UPDATE"
    if active and status != "Ended early":
        from components.nonlinear_time_history.pilot_control import read_status
        control = read_status(saved["folder"] / "Control")
        if _live_control(saved["folder"], control, alive):
            if control.get("status") == "PAUSED_LIVE":
                status, left, pace = "PAUSED LIVE", None, ""
            elif control.get("pause_requested"):
                status, left, pace = "PAUSE REQUESTED", None, ""
    preview = live is not None and active and status != "Ended early" and plan["level"] == "NONLINEAR_RC"
    if preview or closed and live:
        r = {**live, **r}
    drift = {n: v["ratio"] for n, v in (r.get("drift_screen") or {}).items()} or r.get("peak_drift") or {}
    shear, legs = r.get("base_shear_peak_kN") or {}, r.get("device_peaks")
    top = r.get("peak_top_displacement_m") or {}
    if legs is None and plan["level"] == "NONLINEAR_RC":        # the nonlinear runs keep the damper peaks in their own folder
        legs = saved_fvd_peaks(saved["folder"] / "NONLINEAR_RC" / plan["orientation"])
    no_fvd = r.get("devices") == 0 or not PRESETS.get(name.partition(" ")[0], (0, 0, True))[2]
    end = r.get("target_s", r.get("record_s", 0))
    if plan.get("peak_window") and status == "COMPLETED_TRUNCATED_TRIAL":
        status, end = "Interval done", (r.get("completion_gate") or {}).get("requested_duration_s", end)
    walls = r.get("wall_checks") or {}
    number = lambda value, form: "" if value is None else format(value, form)
    pending = "Reading" if preview and "accepted_s" in r else "Setup" if preview else ""
    use = walls.get("aci_wall_shear_use") or {}
    ratios = "/".join(number(use[k], ".2f") for k in ("STOREY", "PIER") if k in use)
    rotation = "N/A" if preview and plan.get("coupling_beams") != "HINGE" else pending
    return (name, plan["event"], plan["orientation"], plan["limit_state"],
            {"COMPLETED_FULL_RECORD": "Full record", "COMPLETED_TRUNCATED_TRIAL": "Trial (partial)"}.get(status, status),
            f"{r['accepted_s']:.2f} / {end:.2f}" if "accepted_s" in r else "",
            *(number(100 * drift[n] if n in drift else None, ".4f") or pending for n in "XY"),
            f"{100 * runner.DRIFT_LIMITS[plan['limit_state']]:.1f}",
            *(number(shear.get(n), ",.0f") or pending for n in "XY"),
            *("no FVD" if no_fvd else number(max((d[key] for d in legs or ()), default=None), form)
              for key, form in (("force_kN", ",.0f"), ("stroke_mm", ".2f"))),
            # Shear over the ACI 318-25 rule: all walls of a direction, then the single piers. Runs of earlier versions saved the NBC design limit only.
            ratios or "/".join(number(walls[k], ".2f") + " NBC" for k in ("highest_plane_stress_ratio", "highest_pier_stress_ratio") if walls.get(k) is not None) or pending,
            number(walls.get("highest_beam_rotation_rad"), ".5f") or rotation,
            *(number(1e3 * top[n] if n in top else None, ",.1f") or pending for n in "XY"),
            pace, number(left, ".2f") if active else "",
            run_health.repeat_remark(run_health.saved_plate_forces(saved["folder"])) if plan["level"] == "NONLINEAR_RC" else "")


def _pending_rows(queues, roots, seen):
    """Show queued plans before they have a solver folder, without duplicating a live row."""
    started = set()
    for name, saved in seen:
        plan = saved["card"]["plan"]
        if saved["result"].get("status", "STARTING") in ACTIVE:
            started.add((name, plan["event"], plan["orientation"], plan.get("peak_part", 0)))
    for other in queues:
        for job in other["jobs"]:
            name, status = job["layout"], job["status"]
            if name not in roots or status not in ("WAITING", "RUNNING", "REMOVED") or status == "REMOVED" and job.get("log"):
                continue                                        # a removed run that had started is listed with its folder
            if job.get("model_sha256") and job["model_sha256"] != roots[name][1]:
                continue
            part = job.get("part", 0)
            key = (name, job["pair"], job["direction"], part)
            if status == "RUNNING":
                if key in started or ("part" not in job and any(k[:3] == key[:3] for k in started)):
                    continue
                status = "STARTING"
            yield (name, job["pair"], job["direction"], "", status + (f" · part {part}" if part else ""))


def replaced_attempts(seen, queues):
    """Folders of closed attempts whose run is finished, works or waits again, or has a later closed attempt. Their files stay.

    [REF docs/source/components/ui/studio_damped_nltha.py.md]
    """
    row = lambda name, plan: (name, plan["event"], plan["orientation"], plan.get("peak_part", 0))
    waiting = {(j["layout"], j["pair"], j["direction"], j.get("part", 0)) for q in queues for j in q["jobs"] if j["status"] in ("WAITING", "RUNNING")}
    groups, hidden = {}, set()
    for name, saved in seen:
        plan, status = saved["card"].get("plan") or {}, saved["result"].get("status", "STARTING")
        if plan.get("event"):
            groups.setdefault((name, plan_key(plan)), []).append((saved["folder"], status in ACTIVE or status.startswith("COMPLETED"), row(name, plan)))

    def stamp(folder):
        parts = folder.name.split("_")
        return int(parts[-2]) if len(parts) > 2 and parts[-2].isdigit() else 0

    for runs in groups.values():
        closed = sorted((folder for folder, good, _ in runs if not good), key=stamp)
        again = any(good for _, good, _ in runs) or runs[0][2] in waiting
        hidden.update(closed if again else closed[:-1])
    return hidden


def run_memory(plan):
    """Memory one run needs. [REF docs/source/components/ui/studio_damped_nltha.py.md]"""
    designed = plan["level"] == "NONLINEAR_RC" and plan.get("reinforcement") == "DESIGNED"
    return MEMORY_BUDGET["DESIGNED" if designed else plan["level"]]


def run_folders(job):
    """Folders that a started job named in its log. [REF docs/source/components/ui/studio_damped_nltha.py.md]"""
    lines = Path(job["log"]).read_text(encoding="utf-8", errors="replace").splitlines()
    return [Path(line[9:].strip()) for line in lines if line.startswith("[OUTPUT] ")]


class Queue:
    """Start jobs in order while memory allows, and stop only the processes it started.

    [REF docs/source/components/ui/studio_damped_nltha.py.md]
    """

    def __init__(self, popen=subprocess.Popen):
        self.popen, self.waiting, self.active, self.finished, self.removed = popen, [], [], [], []
        self.started = 0
        self.low_space = self.on_hold = self.beside = False

    def add(self, jobs, workers):
        self.workers = workers
        self.waiting.extend(jobs)

    def put_first(self, request):
        """Run one job next: a waiting one moves up, a closed or removed one is added. A job that works already stays as it is.

        With ``last`` a new job goes behind the waiting ones and a waiting job keeps its place. ``move`` shifts a waiting job by one place
        ("up", "down"), to an end ("first", "last"), or takes it out ("remove"). Removing a working job closes only that run.

        [REF docs/source/components/ui/studio_damped_nltha.py.md]
        """
        wanted = (request.get("layout"), request.get("model_sha256"), request.get("asked"))
        same = lambda job: (job["name"], job["model_sha256"], plan_key(job["plan"])) == wanted
        place = next((n for n, job in enumerate(self.waiting) if same(job)), None)
        move = request.get("move", "keep" if request.get("last") else "first")
        if move == "remove":
            for job in [job for job in self.active if same(job)]:
                self._close(job)
                self.active.remove(job)
                self.removed.append(job)
            if place is not None:
                self.removed.append(self.waiting.pop(place))
        elif place is not None:
            spot = dict(first=0, up=max(place - 1, 0), down=place + 1, last=len(self.waiting)).get(move, place)
            self.waiting.insert(spot, self.waiting.pop(place))
        elif move in ("first", "last", "keep") and not any(same(job) for job in self.active):
            job = request.get("job") or next((job for job in self.removed if same(job)), None)
            if job:
                fresh = {k: job[k] for k in ("name", "model_sha256", "plan")}
                self.waiting.insert(0 if move == "first" else len(self.waiting), dict(fresh, root=Path(job["root"])) if job.get("root") else fresh)
                self.removed = [job for job in self.removed if not same(job)]

    def _room(self, job):
        from components.nonlinear_time_history.batch_execution import _DESKTOP_RESERVE_BYTES, _can_start_parallel_worker, _memory_sample

        # Keep all accepted-state recorders. Pause dispatch before filling the study disk.
        root = job.get("root")
        self.low_space = bool(root and Path(root).is_dir() and shutil.disk_usage(root).free < 12 * 2**30)
        if self.low_space:
            return False
        if not self.active and not self.beside:                 # beside the runs of another queue the memory decides from the first run on
            return True
        if len(self.active) >= self.workers:
            return False
        budget = max(run_memory(j["plan"]) for j in (job, *self.active))
        available, resident = _memory_sample([j["process"].pid for j in self.active])
        if not _can_start_parallel_worker(available, resident, budget):
            return False
        need = self._setup_need(job) + sum(max(0, self._setup_need(j) - used) for j, used in zip(self.active, resident))
        return available >= _DESKTOP_RESERVE_BYTES + need

    @staticmethod
    def _setup_need(job):
        """Memory a run may still reach: more while it sets up than while it follows the earthquake."""
        log = job.get("log")
        plan, root = job["plan"], job.get("root")
        settled = (plan["level"] != "NONLINEAR_RC"
                   or (root and runner.coupling_demand_saved(root, job["model_sha256"], plan["limit_state"]))
                   or (log and Path(log).is_file() and SETUP_DONE in Path(log).read_bytes()[:200_000]))
        return run_memory(plan) if settled else SETUP_MEMORY

    def pump(self):
        """Collect finished workers and start at most one more. A held queue starts none.

        [REF docs/source/components/ui/studio_damped_nltha.py.md]
        """
        for job in [j for j in self.active if j["process"].poll() is not None]:
            self.active.remove(job)
            self.finished.append(job)
        if self.on_hold or not self.waiting or self.active and len(self.active) >= self.workers:
            return
        if any(starts_paused(parent) for parent in {Path(j["root"]).parent for j in self.waiting if "root" in j}):
            return
        first = self.waiting[0]
        if self._room(first):
            self._start(self.waiting.pop(0))
        elif self._setup_need(first) > run_memory(first["plan"]) and not first.get("passed"):
            # A first run of a layout needs much memory once. One smaller run may pass it, then the memory of the finished runs is kept for it.
            small = next((job for job in self.waiting[1:] if self._setup_need(job) < self._setup_need(first)), None)
            if small and self._room(small):
                first["passed"] = True
                self.waiting.remove(small)
                self._start(small)

    def _start(self, job):
        from components.nonlinear_time_history.batch_execution import _native_worker_environment, use_fast_cores
        from components.ui.studio_device_workflow import _receipt
        from components.ui.opensees_studio_case import load_case

        folder = _receipt(load_case(job["root"])).parent
        folder.mkdir(parents=True, exist_ok=True)
        self.started += 1
        job["log"] = folder / f"Damped_NLTHA_{time.time_ns()}_{self.started}.log"
        with job["log"].open("xb") as stream:
            job["process"] = self.popen(
                job_command(job), cwd=Path(__file__).resolve().parents[2], env=_native_worker_environment(),
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), stdout=stream, stderr=subprocess.STDOUT)
        use_fast_cores(job["process"].pid)
        self.active.append(job)

    def stop(self):
        """Cancel waiting jobs and end active ones. Accepted steps stay on disk.

        [REF docs/source/components/ui/studio_damped_nltha.py.md]
        """
        self.waiting.clear()
        for job in self.active:
            self._close(job)
        self.finished.extend(self.active)
        self.active.clear()

    @staticmethod
    def _close(job):
        """End one run. Its accepted steps stay on disk."""
        if job["process"].poll() is None:
            job["process"].terminate()
            job["process"].wait(timeout=30)
        for out in run_folders(job):
            if not (out / "Completed.json").is_file() and not (out / "Failed.json").is_file():
                old = json.loads((out / "Progress.json").read_bytes()) if (out / "Progress.json").is_file() else {}
                atomic_json(out / "Failed.json", dict(old, status="STOPPED BY USER", scope=runner.SCOPE))


class Adopted:
    """A solver that another queue process started. Its saved end gives the return code.

    [REF docs/source/components/ui/studio_damped_nltha.py.md]
    """

    def __init__(self, process, job):
        self.process, self.pid, self.job, self.returncode = process, process.pid, job, None

    def poll(self):
        """None while the solver works. [REF docs/source/components/ui/studio_damped_nltha.py.md]"""
        if self.returncode is None and not self.process.is_running():
            self.returncode = int(not any((out / "Completed.json").is_file() and not (out / "Failed.json").is_file() for out in run_folders(self.job)))
        return self.returncode

    def terminate(self):
        """End this solver only. [REF docs/source/components/ui/studio_damped_nltha.py.md]"""
        self.process.terminate()

    def wait(self, timeout=None):
        """Wait for its end. [REF docs/source/components/ui/studio_damped_nltha.py.md]"""
        self.process.wait(timeout)
        return self.poll()


def queue_process(folder):
    """The process that works on the queue in ``folder`` and its job list, found by the folder that its log names.

    [REF docs/source/components/ui/studio_damped_nltha.py.md]
    """
    import psutil

    folder = Path(folder)

    def belongs(listed):
        """The log beside a job list names the folder of its queue."""
        log = listed.with_name(listed.stem.replace("Jobs_", "Queue_", 1) + ".log")
        return log.is_file() and any(line.startswith("[QUEUE] ") and Path(line[8:].strip()) == folder
                                     for line in log.read_text(encoding="utf-8", errors="replace").splitlines())

    for process in psutil.process_iter():
        try:
            command = process.cmdline()
        except psutil.Error:
            continue
        if __spec__.name not in command or process.pid == os.getpid():      # the process that takes over has the same command
            continue
        if "--jobs" in command:
            lists = [Path(command[command.index("--jobs") + 1])]
        elif "--take-over" in command and Path(command[command.index("--take-over") + 1]) == folder:
            lists = sorted(folder.parent.glob("Jobs_*.json"))    # a process that took over keeps the list of the first one
        else:
            continue
        for listed in filter(belongs, lists):
            return process, [dict(job, root=Path(job["root"])) for job in json.loads(listed.read_bytes())]
    raise ValueError(f"The process of queue {folder.name} was not found.")


def adopt(folder, process, jobs, wait_s=60.0):
    """End the queue process of an older version and return a queue with its open solvers, waiting jobs and ended jobs, and its worker limit.

    Everything is checked before the old process ends. It ends right after it has written its table, because it starts a run only before
    that. The solvers are processes of their own and go on without a break.
    [REF docs/source/components/ui/studio_damped_nltha.py.md]
    """
    import psutil

    table = Path(folder) / "Status.json"
    key = lambda row: (row["layout"], row["pair"], row["direction"], row.get("part", 0), row["model_sha256"])
    listed = {(j["name"], j["plan"]["event"], j["plan"]["orientation"], j["plan"].get("peak_part", 0), j["model_sha256"]): j for j in jobs}

    def read():
        for _ in range(20):                                     # the table is replaced while it is read
            try:
                return json.loads(table.read_bytes())
            except (OSError, ValueError):
                time.sleep(.05)
        raise ValueError(f"Queue {Path(folder).name} has no readable table.")

    def solver(row):
        """The solver of a working row. Its run folder ends with its process number. One that was taken over before has another parent."""
        for out in run_folders(row):
            number = out.name.rsplit("_", 1)[-1]
            if number.isdigit() and psutil.pid_exists(int(number)):
                found = psutil.Process(int(number))
                own = found.ppid() == process.pid and found.create_time() >= process.create_time()
                if own or out.is_dir() and 0 <= out.stat().st_ctime - found.create_time() < 600:
                    return found
        return None

    first, end = read(), time.monotonic() + wait_s
    if len(listed) != len(jobs) or {key(row) for row in first["jobs"]} != set(listed) or len(first["jobs"]) != len(jobs):
        raise ValueError("The table of this queue does not match its job list.")
    while True:
        now = read()
        working = [row for row in now["jobs"] if row["status"] == "RUNNING"]
        if now["updated"] != first["updated"] and all(solver(row) for row in working):
            break
        if time.monotonic() > end:
            raise ValueError("The queue did not answer in time, or a run still starts. Nothing was changed. Try again in a minute.")
        time.sleep(.02)
    process.terminate()
    process.wait(30)
    queue = Queue()
    for row in read()["jobs"]:
        job = dict(listed[key(row)], **({"log": Path(row["log"])} if row["log"] else {}))
        if row["status"] == "RUNNING":
            number = int(run_folders(job)[-1].name.rsplit("_", 1)[-1])
            job["process"] = Adopted(psutil.Process(number), job) if psutil.pid_exists(number) else Ended(job)
            queue.active.append(job)
        elif row["status"] == "WAITING":
            queue.waiting.append(job)
        else:
            job["process"] = Ended(job, int(row["status"] == "FAILED"))
            queue.finished.append(job)
    queue.started = len(queue.active)
    return queue, now["workers"]


class Ended:
    """A run that ended before the handover. [REF docs/source/components/ui/studio_damped_nltha.py.md]"""

    def __init__(self, job, code=None):
        self.pid = 0
        self.returncode = code if code is not None else int(not any((out / "Completed.json").is_file() for out in run_folders(job)))

    def poll(self):
        """Its saved return code. [REF docs/source/components/ui/studio_damped_nltha.py.md]"""
        return self.returncode


def take_over(folder, popen=subprocess.Popen):
    """Start the windowless process that continues the queue of an older version. [REF docs/source/components/ui/studio_damped_nltha.py.md]"""
    folder = Path(folder)
    with (folder.parent / f"Queue_{folder.name}_{time.time_ns() % 10**6}_taken_over.log").open("xb") as stream:
        return popen([sys.executable, "-u", "-m", __spec__.name, "--take-over", str(folder)], cwd=Path(__file__).resolve().parents[2], stdout=stream,
                     stderr=subprocess.STDOUT, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def layout_cases(folder):
    """The M0 to M6 exports inside ``folder`` as (name, path, model fingerprint).

    [REF docs/source/components/ui/studio_damped_nltha.py.md]
    """
    from components.model.outrigger_layout import MODEL, PRESETS
    from components.ui.opensees_studio_case import load_case

    rows = [(name, Path(folder) / name) for name in PRESETS if (Path(folder) / name / MODEL).is_file()]
    if not rows:
        raise ValueError(f"No M0 to M6 export lies in {folder}.")
    return [(name, root, load_case(root).model_sha256) for name, root in rows]


def queue_folder(jobs):
    """Queue records lie next to the layouts. [REF docs/source/components/ui/studio_damped_nltha.py.md]"""
    return Path(jobs[0]["root"]).parent / QUEUE_FOLDER


def live_queues(parent, now=None):
    """Status of each queue below ``parent`` that wrote its table in the last minute.

    [REF docs/source/components/ui/studio_damped_nltha.py.md]
    """
    rows = []
    for path in sorted((Path(parent) / QUEUE_FOLDER).glob("*/Status.json")):
        try:
            status = json.loads(path.read_bytes())
        except (OSError, ValueError):
            continue
        if status["status"] in ("RUNNING", "LOW_SPACE") and (now or time.time()) - status["updated"] < 60:
            rows.append(dict(status, folder=path.parent))
    return rows


def run_queue(jobs, workers, *, folder=None, queue=None, pause=5.0):
    """Run every job with one status table. In its folder an empty file named STOP ends it and one named HOLD pauses it.

    [REF docs/source/components/ui/studio_damped_nltha.py.md]
    """
    _check_starts(jobs)
    folder = Path(folder or queue_folder(jobs) / time.strftime("%Y%m%d_%H%M%S"))
    folder.mkdir(parents=True)
    queue = queue or Queue()
    queue.add(jobs, workers)
    return _drive_queue(folder, queue, workers, pause)


def _drive_queue(folder, queue, workers, pause, *, adopted=False):
    """Run a prepared Studio queue. A handoff keeps its original folder and workers."""
    print("[QUEUE]", folder, flush=True)
    queue.workers, held = workers, False

    def save(state):
        rows = []
        for status, group in (("RUNNING", queue.active), ("WAITING", queue.waiting), ("ENDED", queue.finished), ("REMOVED", queue.removed)):
            for job in group:
                code = job["process"].returncode if status == "ENDED" else None
                rows.append(dict(layout=job["name"], pair=job["plan"]["event"], direction=job["plan"]["orientation"],
                                 part=job["plan"].get("peak_part", 0), model_sha256=job.get("model_sha256"), asked=plan_key(job["plan"]),
                                 status="FAILED" if code else "DONE" if code == 0 else status, log=str(job.get("log", ""))))
        atomic_json(folder / "Status.json", dict(status=state, updated=time.time(), workers=queue.workers, held=held, jobs=rows,
                                                 scope=runner.SCOPE))

    seen, final = 0, "FINISHED"
    try:
        while queue.waiting or queue.active:
            if (folder / "STOP").is_file():
                final = "STOPPED"
                break
            for request in queue_control.asked_first(folder):
                queue.put_first(request)
            queue.beside = any(row["status"] == "RUNNING" for other in live_queues(folder.parent.parent) if other["folder"] != folder
                               for row in other["jobs"])
            started, held = queue.started, queue_control.held(folder)
            queue.on_hold = held
            queue.workers = queue_control.limit(folder, queue.workers)
            queue.pump()
            if held:                                            # again each time, because a run in setup can be held later only
                queue_control.apply([out for job in queue.active for out in run_folders(job)], True)
            if queue.started > started:
                job = queue.active[-1]
                print("[START]", job["name"], job["plan"]["event"], job["plan"]["orientation"], job["log"], flush=True)
            for job in queue.finished[seen:]:
                print("[ENDED]", job["name"], job["plan"]["orientation"], "code", job["process"].returncode, flush=True)
            seen = len(queue.finished)
            save("LOW_SPACE" if getattr(queue, "low_space", False) else "RUNNING")
            time.sleep(pause)
    except BaseException:
        # A dashboard or scheduler fault must not kill already adopted analyses.
        final = "DISPATCH_ERROR" if adopted else "STOPPED"
        raise
    finally:
        if final == "STOPPED":
            queue.stop()
        save(final)
    return final, folder


def start_queue(jobs, workers, popen=subprocess.Popen):
    """Start the windowless queue with these jobs. [REF docs/source/components/ui/studio_damped_nltha.py.md]"""
    _check_starts(jobs)
    parent = queue_folder(jobs)
    parent.mkdir(exist_ok=True)
    stamp = time.strftime("%Y%m%d_%H%M%S") + f"_{time.time_ns() % 10**6}"
    listed = parent / f"Jobs_{stamp}.json"
    atomic_json(listed, [dict(name=j["name"], root=str(j["root"]), model_sha256=j["model_sha256"], plan=j["plan"]) for j in jobs])
    with (parent / f"Queue_{stamp}.log").open("xb") as stream:
        return popen([sys.executable, "-u", "-m", "components.ui.studio_damped_nltha", "--jobs", str(listed), "--workers", str(workers)],
                     cwd=Path(__file__).resolve().parents[2], stdout=stream, stderr=subprocess.STDOUT,
                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def main(argv=None):
    """Run the fully nonlinear M0 to M6 set, or a job list saved by the form, without a window.

    [REF docs/source/components/ui/studio_damped_nltha.py.md]
    """
    parser = argparse.ArgumentParser(description=main.__doc__.splitlines()[0])
    parser.add_argument("layouts", type=Path, nargs="?", help="Folder that holds M0 to M6")
    parser.add_argument("--jobs", type=Path, help="Job list written by the form")
    parser.add_argument("--take-over", type=Path, help="Folder of a working queue of an older version. Its open runs go on.")
    parser.add_argument("--only", nargs="+", help="Layouts to run, in this order (default M0 to M6)")
    parser.add_argument("--event", action="append", help="Registered pair. A quick check defaults to all eight pairs.")
    parser.add_argument("--orientation", choices=("XY", "YX", "BOTH"), default="BOTH")
    parser.add_argument("--limit-state", choices=tuple(runner.DRIFT_LIMITS), default="ULS")
    parser.add_argument("--duration", type=float, default=0.0, help="Seconds; 0 runs the full record")
    parser.add_argument("--peak-window", action="store_true", help="Short trials over the seconds with the largest member demands of each pair")
    parser.add_argument("--tolerance", type=float, default=runner.TOLERANCE["NONLINEAR_RC"])
    parser.add_argument("--dt", type=float)
    parser.add_argument("--hinge-stiffness", type=float, choices=runner.HINGE_STIFFNESS, default=runner.HINGE_START)
    parser.add_argument("--hinge-pinching", choices=runner.PINCHING, default=runner.PINCHING[0],
                        help="Pinched loops of the coupling beams as tested; NONE repeats older runs, TRIAL is illustrative, D80_FIT uses D80-1.5")
    parser.add_argument("--beam-axial", type=float, choices=beam_axial_release.RATIOS, default=beam_axial_release.START,
                        help="Axial stiffness share at the soft point of each beam; 1 holds the beams as in older runs")
    parser.add_argument("--workers", type=int, choices=WORKERS, default=2)
    parser.add_argument("--dry-run", action="store_true", help="List the runs and stop")
    args = parser.parse_args(argv)
    if args.take_over:
        if starts_paused(args.take_over.parent.parent):
            parser.error(START_MESSAGE)
        queue, workers = adopt(args.take_over, *queue_process(args.take_over))
        final, folder = _drive_queue(args.take_over, queue, queue_control.limit(args.take_over, workers), 5.0, adopted=True)
        print(f"[{final}]", folder / "Status.json", flush=True)
        return 0 if final == "FINISHED" else 1
    if bool(args.jobs) == bool(args.layouts):
        parser.error("Give the folder with M0 to M6, or --jobs.")
    if args.jobs:
        jobs = [dict(job, root=Path(job["root"])) for job in json.loads(args.jobs.read_bytes())]
    else:
        cases = layout_cases(args.layouts)
        if args.only:
            known = {row[0]: row for row in cases}
            if set(args.only) - set(known):
                parser.error("Not found: " + ", ".join(sorted(set(args.only) - set(known))))
            cases = [known[name] for name in args.only]
        options = dict(limit_state=args.limit_state, peak_window=args.peak_window, duration_s=args.duration, level="NONLINEAR_RC", reinforcement="DESIGNED",
                       tolerance=args.tolerance, dt_s=args.dt, hinge_stiffness=args.hinge_stiffness, hinge_pinching=args.hinge_pinching, beam_axial=args.beam_axial)
        directions = ("XY", "YX") if args.orientation == "BOTH" else (args.orientation,)
        # One direction of every layout first, so the layouts can be compared early.
        from components.nbc105.slab550_setup import preferred_event
        if args.peak_window:
            jobs = make_jobs(cases, args.event or list(peak_window.STUDIED), directions, options)
        else:
            events = args.event or [preferred_event(args.layouts)]
            jobs = [job for d in directions for job in make_jobs(cases, events, (d,), options)]
    jobs = still_needed(jobs)
    for job in jobs:
        print(job["name"], job["plan"]["event"], job["plan"]["orientation"], flush=True)
    if args.dry_run or not jobs:
        print(f"{len(jobs)} run(s) needed.", flush=True)
        return 0
    final, folder = run_queue(jobs, args.workers)
    print(f"[{final}]", folder / "Status.json", flush=True)
    bad = any(row["status"] == "FAILED" for row in json.loads((folder / "Status.json").read_bytes())["jobs"])
    return 1 if bad or final != "FINISHED" else 0


def _linked_cd(entries):
    """Display saved coefficients, keeping the solver's per-layout selection intact."""
    from types import SimpleNamespace
    from components.ui.studio_device_workflow import _receipt
    counts = {"M2": 20, "M4": 20, "M6": 40}
    active = sorted(set(entries) & set(counts))
    if not active:
        return "No FVD", "No viscous dampers in this selection."
    pairs = set()
    for name in active:
        entry = entries[name]
        identity = entry["identity"]
        case = SimpleNamespace(root=Path(entry["root"]), model_sha256=identity["model_sha256"])
        review = json.loads(_receipt(case).read_bytes())
        if (review["layout"] != name or review["identity"] != identity
                or len(review["proposed"]) != counts[name]):
            raise ValueError("Recheck the current FVD nomination in " + name)
        pairs.update((leg["parameters"]["Cd"], leg["parameters"]["alpha"]) for leg in review["proposed"])
    if len(pairs) != 1:
        return "By layout", "Review the different saved damper coefficients before starting."
    cd, alpha = pairs.pop()
    return f"{cd:g}", f"Cd {cd:,.0f} per damper  ·  α {alpha:g}  ·  " + ", ".join(active) + " only. Other layouts have no FVD."


def _verify_quick_jobs(jobs):
    """Verify the entire GUI selection before deduplication on an explicit batch start."""
    expected = [(event, axis, part, f"M{i}") for event, axis, part in peak_window.RUN_ORDER for i in range(7)]
    keys = [(j["plan"]["event"], j["plan"]["orientation"], j["plan"]["peak_part"], j["name"]) for j in jobs]
    if keys != expected or len(expected) != 133:
        raise ValueError("The GUI must cover the 19 published pieces for all seven layouts in rank order.")
    for job in jobs:
        p = job["plan"]
        requested = runner.make_plan(event=p["event"], orientation=p["orientation"], peak_part=p["peak_part"],
                                     peak_window=True, level="NONLINEAR_RC", reinforcement="DESIGNED", limit_state="ULS",
                                     tolerance=1e-7, dt_s=.0025, damping_percent=2.5, hinge_pinching="TESTED",
                                     beam_axial=1.e-5, braces="BUCKLING")
        if requested != p:
            raise ValueError(f"Changed numerical settings for {job['name']} {p['event']}")


def wrap_rows(widths, available):
    """Indices of the parts on each row, in order, so that no row is wider than the window unless one part alone is.

    [REF docs/source/components/ui/studio_damped_nltha.py.md]
    """
    rows, used = [[]], 0
    for i, width in enumerate(widths):
        if rows[-1] and used + width > available:
            rows.append([])
            used = 0
        rows[-1].append(i)
        used += width
    return rows


def _flow(parent, parts, gap=4, start=1000):
    """Place the parts side by side and break the row where the window ends. Every row has its own widths."""
    from tkinter import ttk

    placed, lines = None, []

    def place(width):
        nonlocal placed
        rows = wrap_rows([w.winfo_reqwidth() + 2 * gap for w in parts], width)
        if rows == placed:
            return
        placed = rows
        while len(lines) < len(rows):
            lines.append(ttk.Frame(parent))
        for line in lines:
            line.pack_forget()
        for line, members in zip(lines, rows):
            line.pack(fill="x")
            for i in members:
                parts[i].pack_forget()
                parts[i].pack(in_=line, side="left", fill="y", padx=gap, pady=gap // 2)
                parts[i].lift()

    parent.update_idletasks()
    place(start)
    parent.bind("<Configure>", lambda event: place(event.width) if event.widget is parent else None, add="+")


def build_tab(tab, case, linked_cases, guarded, *, launch_verified_quick=False, monitor_quick=False):
    """Lay out the run form. ``linked_cases`` returns the verified M0 to M6 folders.

    [REF docs/source/components/ui/studio_damped_nltha.py.md]
    """
    import tkinter as tk
    from tkinter import messagebox, simpledialog, ttk
    from components.nonlinear_time_history import result_book
    from components.ui import opensees_studio_inputs as inputs, size_strengths, trial_runs
    from components.ui.output_folder import open_folder
    from components.ui.studio_device_workflow import _receipt

    win = tab.winfo_toplevel()
    config = json.loads(case.config_path.read_bytes())
    layout = config.get("outrigger_layout") or {}
    own_name = layout.get("variant") or "Source"
    study = config.get("member_scope", {}).get("study")
    depth650 = study == "Depth650_4000"
    trial_root = trial_runs.outputs_of(case.root) if trial_runs.monitor_study(study) else None
    from components.ui.live_nltha import LivePeaks
    peaks = LivePeaks()
    queue, folders, waits, spans, listed, timer = Queue(), {}, {}, {}, [], None
    if depth650 or trial_root:
        from components.ui import queue_pace
        from components.ui.studio_hibernate import add_hibernate_button
        timing = ttk.Frame(tab, name="timing")
        timing.pack(fill="x")
        add_hibernate_button(timing).pack(side="right", padx=6)
        if trial_root:
            def show_trial_sizes():
                selected = folders.get(next(iter(table.selection()), None))
                trial = selected if selected and trial_runs.is_trial(selected) else None
                trial_runs.monitor(win, trial_root, selected=trial)

            ttk.Button(timing, text="Live trials & sizes", command=show_trial_sizes).pack(side="right")
        pace = ttk.Label(timing, name="pace", foreground="#09576b", wraplength=1080)
        pace.pack(side="left", anchor="w", fill="x", expand=True)
        timing.bind("<Configure>", lambda event: pace.configure(wraplength=max(250, event.width - 285)))
    sizes, nominal = [], None
    if _receipt(case).is_file():
        review = json.loads(_receipt(case).read_bytes())
        sizes, nominal = sorted({r["cd"] for r in review["grid"] if r["eligible"]}), (review.get("selected") or {}).get("Cd")
        legs = len(review["proposed"])
    else:
        legs = 0
    ttk.Label(tab, wraplength=960, justify="left", text=(
        f"Base tab {own_name}   ·   32 physical supports, wall-base points kept as mesh   ·   gravity first, P-Delta on   ·   "
        + ((f"{legs} FVD legs for numerical screening only" if depth650 and not sizes else f"{legs} FVD legs from the saved sizing review") if layout.get("damped") else "conventional case, no FVDs")
        + "\nRunning rows show partial peaks from saved steps. Wall/pier shows storey and pier ratios. Checkpoints can lag. Research screening only.")).pack(anchor="w")
    form = ttk.Frame(tab)
    form.pack(fill="x", pady=2)
    quake, concrete, steelwork, solver = sections = [ttk.LabelFrame(form, text=title, padding=(6, 2)) for title in SECTIONS]
    ttk.Style(win).configure("Compact.Treeview", rowheight=18)
    quakes = {"Earthquake": 74, "XY studied s": 104, "YX studied s": 108, "Whole s": 54}
    pairs = ttk.Treeview(quake, selectmode="extended", show="headings", columns=list(quakes), height=8 if depth650 else 6, style="Compact.Treeview")
    for name, width in quakes.items():
        pairs.heading(name, text=name)
        pairs.column(name, width=width, stretch=False, anchor="w" if name == "Earthquake" else "center")
    pairs.grid(row=0, column=0, rowspan=5, padx=(0, 6), sticky="ns")
    picked_pairs = lambda: [pairs.set(i, "Earthquake") for i in pairs.selection()]

    def reload_pairs():
        pairs.delete(*pairs.get_children())
        names = list(dict.fromkeys(r["event"] for r in inputs._linked_motions(case)))
        from components.nbc105.slab550_setup import preferred_event
        primary = preferred_event(case.root.parent)
        lengths = _record_lengths()
        for event in names:
            item = pairs.insert("", "end", values=(event, interval_text(event, "XY") or "–", interval_text(event, "YX") or "–",
                                                   f"{lengths[event]:.1f}" if event in lengths else "–"))
            if event == primary:
                pairs.selection_set(item)

    values = {}

    def choice(section, row, column, label, options, start, width, span=1):
        ttk.Label(section, text=label).grid(row=row, column=2 * column + 1, sticky="e", padx=3, pady=2)
        values[label] = tk.StringVar(win, value=start)
        box = ttk.Combobox(section, textvariable=values[label], values=options, width=width,
                           state="normal" if label == "Seconds (0 = full)" else "readonly")
        box.grid(row=row, column=2 * column + 2, columnspan=span, sticky="w", pady=2)
        return box

    choice(quake, 0, 0, "Direction", ["XY + YX", "XY", "YX"], "XY + YX", 12)
    choice(quake, 1, 0, "Limit state", list(runner.DRIFT_LIMITS), "ULS", 12)
    choice(quake, 2, 0, "Seconds (0 = full)", [PEAK, "0.3", "1", "5", "10", "0"], "0.3", 12)
    choice(quake, 3, 0, "Damping %", ["2.5", "2", "1", "5"], "2.5", 12)
    every = tk.BooleanVar(win, value=False)
    ttk.Checkbutton(quake, text="All linked M0–M6", variable=every).grid(row=4, column=1, columnspan=2, sticky="w")

    choice(concrete, 0, 0, "Model", list(LEVEL_TEXT), next(iter(LEVEL_TEXT)), 42, span=3)
    choice(concrete, 1, 0, "Steel", list(runner.REINFORCEMENT), "DESIGNED", 12)
    choice(concrete, 2, 0, "Column core", list(runner.CORES), "CONFINED", 12)
    choice(concrete, 3, 0, "Beam core", list(runner.BEAM_CORES), "CONFINED", 12)
    choice(concrete, 4, 0, "Wall ends", list(runner.BOUNDARIES), "ALL_ENDS", 12)
    choice(concrete, 1, 1, "Coupling beams", list(runner.COUPLING), "HINGE", 14)
    choice(concrete, 2, 1, "Hinge start × beam", [f"{v:g}" for v in sorted(runner.HINGE_STIFFNESS)], f"{runner.HINGE_START:g}", 14)
    choice(concrete, 3, 1, "Hinge pinching", list(runner.PINCHING), runner.PINCHING[0], 14)
    choice(concrete, 4, 1, "Beam axial × EA", [f"{v:g}" for v in beam_axial_release.RATIOS], f"{beam_axial_release.START:g}", 14)

    choice(steelwork, 0, 0, "Steel braces", list(runner.BRACES), "BUCKLING", 12)
    choice(steelwork, 1, 0, "Host braces", ["REPLACE", "RETAIN"], "REPLACE", 12)
    cd_box = choice(steelwork, 2, 0, "Cd kN/(m/s)^α", [f"{v:g}" for v in sizes], f"{nominal:g}" if nominal else "", 12)
    choice(steelwork, 3, 0, "Cd factor", ["1.0", "0.85", "1.15"], "1.0", 12)

    choice(solver, 0, 0, "Solver", ["AUTO", *runner.METHODS], "AUTO", 9)
    choice(solver, 1, 0, "Tolerance m", [f"{v:g}" for v in runner.TOLERANCES], f"{runner.TOLERANCE['ELASTIC_TOWER']:g}", 9)
    choice(solver, 2, 0, "Time step s", ["", "0.01", "0.005", "0.0025"], "", 9)
    initial_workers = 2
    if monitor_quick or depth650:
        current = live_queues(case.root.parent)
        if len(current) == 1 and current[0].get("workers") in WORKERS:
            initial_workers = current[0]["workers"]
    worker_box = choice(solver, 3, 0, "Parallel runs", [str(n) for n in WORKERS], str(initial_workers), 9)
    keep = tk.BooleanVar(win, value=True)
    ttk.Checkbutton(solver, text="Keep new queue running on close", variable=keep).grid(row=4, column=1, columnspan=2, sticky="w")

    def follow_model(*_):
        level = LEVEL_TEXT[values["Model"].get()]
        values["Tolerance m"].set(f"{runner.TOLERANCE[level]:g}")
        values["Time step s"].set(f"{runner.STEP_S[level]:g}" if runner.STEP_S[level] else "")
        seconds = values["Seconds (0 = full)"]
        if seconds.get().strip() in ("0.3", PEAK):              # the quick check of each model, unless other seconds were typed
            seconds.set(PEAK if level == "NONLINEAR_RC" else "0.3")

    cd_note = tk.StringVar(win)
    def show_cd(*_):
        if not depth650:
            return
        try:
            linked = linked_cases() if every.get() else {own_name: dict(root=case.root, identity=inputs._identity(case))}
            text, note = _linked_cd(linked)
        except (OSError, KeyError, TypeError, ValueError) as exc:
            text, note = "Check inputs", str(exc)
        cd_note.set(note)
        cd_box.configure(values=[text])
        values["Cd kN/(m/s)^α"].set(text)

    if depth650:
        every.trace_add("write", show_cd)
        show_cd()
        ttk.Label(steelwork, textvariable=cd_note, foreground="#15576b", wraplength=230).grid(row=4, column=1, columnspan=2, sticky="w")
    values["Model"].trace_add("write", follow_model)
    _flow(form, sections)
    strip = ttk.Frame(tab)
    strip.pack(fill="x", pady=2)
    book = ttk.Notebook(tab)
    book.pack(fill="both", expand=True, pady=2)
    progress, detail = ttk.Frame(book, padding=(6, 2)), ttk.Frame(book, padding=(6, 2))
    book.add(progress, text="  5   Progress and peaks  ")
    book.add(detail, text="  11   Sizes and strengths, unconfined and confined  ")
    strengths = size_strengths.Panel(detail)
    ttk.Label(detail, foreground="#555555", wraplength=960, justify="left", text="Section 2 and the brace model apply to the nonlinear RC model. "
              "DESIGNED uses the NBC 105 Annex A bars of every member. TEMPLATE uses one bar layout per section size. "
              "A small beam axial share lets cracked beams grow longer under the rigid floor. 1 holds them.").pack(side="bottom", anchor="w", before=strengths.box)

    filters = ttk.Frame(progress)
    filters.pack(fill="x")
    wanted = {}
    for label, options, width in (("Show", SHOW, 11), ("Earthquake", ("All earthquakes", *peak_window.STUDIED), 15), ("Direction", ("Both", "XY", "YX"), 6),
                                  ("Layout", ("All", *(f"M{k}" for k in range(7))), 5)):
        ttk.Label(filters, text=label).pack(side="left", padx=(8, 3))
        wanted[label] = tk.StringVar(win, value=options[0])
        ttk.Combobox(filters, textvariable=wanted[label], values=options, width=width, state="readonly").pack(side="left")
        wanted[label].trace_add("write", lambda *_: fill_table())
    ttk.Button(filters, text="Show all", width=9, command=lambda: [v.set(o) for v, o in zip(wanted.values(), (SHOW[0], "All earthquakes", "Both", "All"))]).pack(side="left", padx=8)
    counted = tk.StringVar(win)
    ttk.Label(filters, textvariable=counted, foreground="#15576b").pack(side="left", padx=4)

    def jump_to_finished():
        """Scroll to the first highlighted row without changing the selection or dispatch order."""
        finished = table.tag_has("finished")
        if finished:
            table.yview_moveto(table.index(finished[0]) / len(table.get_children()))

    jump = ttk.Button(filters, name="jump_finished", command=jump_to_finished)
    jump.pack(side="left", padx=4)
    if depth650:
        from components.ui import assignment_tabs, member_checks
        check_tab = ttk.Frame(book, padding=(6, 2))
        book.add(check_tab, text="  12   Member checks and locations  ")
        checks = member_checks.Panel(check_tab, lambda: cases())

        def show_member_checks():
            selected = folders.get(next(iter(table.selection()), None))
            if not selected:
                messagebox.showinfo(TITLE, "Choose a completed run first.", parent=win)
                return
            if trial_root and trial_runs.is_trial(selected):
                from components.ui import trial_review
                for name, saved in trial_runs.runs(trial_root):
                    if saved["folder"] == Path(selected):
                        return trial_review.show(win, name, saved)
                messagebox.showinfo(TITLE, "The selected trial is unavailable. Refresh the list.", parent=win)
                return
            checks.load(Path(selected).name)
            book.select(check_tab)

        def show_index(event):
            if book.select() == str(check_tab):
                checks.load(checks.source)

        book.bind("<<NotebookTabChanged>>", show_index, add="+")
        assignment_tabs.add_assignment_tabs(book, case.root, own_name, model_sha256=case.model_sha256)
        assignment_tabs.add_sizing_tab(book, case.root, own_name, model_sha256=case.model_sha256)
        ttk.Button(filters, text="Check selected run", command=show_member_checks).pack(side="left")
    older, show_older = tk.StringVar(win), tk.BooleanVar(win, value=False)
    sideways = [ttk.Button(filters, text=text, width=3, command=lambda step=step: table.xview_scroll(step * 160, "units")) for text, step in (("▶", 1), ("◀", -1))]
    for button in sideways:
        button.pack(side="right", padx=1)
    ttk.Label(filters, text="Move columns").pack(side="right", padx=3)
    ttk.Checkbutton(filters, textvariable=older, variable=show_older, command=lambda: refresh(False)).pack(side="right", padx=(4, 12))
    box = ttk.Frame(progress, width=1000, height=170)
    box.pack(fill="both", expand=True, pady=2)
    box.pack_propagate(False)
    table = ttk.Treeview(box, show="headings", columns=list(COLUMNS), height=6, style="Compact.Treeview")
    table.tag_configure("finished", background="#d9f2eb", foreground="#0c5147")
    for name, width in COLUMNS.items():
        table.heading(name, text=name)
        table.column(name, width=width, minwidth=30, stretch=False, anchor="center")

    def fit_columns(event):
        for name, width in zip(COLUMNS, column_widths(list(COLUMNS.values()), event.width - 2)):
            table.column(name, width=width)

    table.bind("<Configure>", fit_columns)
    bar, across = ttk.Scrollbar(box, command=table.yview), ttk.Scrollbar(box, orient="horizontal", command=table.xview)
    bar.pack(side="right", fill="y")
    across.pack(side="bottom", fill="x")

    def moved(first, last):
        """The arrows are grey at the end of the columns, and both when every column is in view."""
        across.set(first, last)
        for button, end in zip(sideways, (float(last) >= 1, float(first) <= 0)):
            button.state(["disabled" if end else "!disabled"])

    table.configure(yscrollcommand=bar.set, xscrollcommand=moved)
    table.pack(fill="both", expand=True)
    marker = tk.Canvas(progress, height=34, highlightthickness=0)
    marker.pack(fill="x", pady=(2, 0))
    cost = tk.StringVar(win)
    ttk.Label(progress, textvariable=cost, wraplength=1000).pack(anchor="w")

    def show_marker(*_):
        """The chosen run on its whole earthquake, or the first working one."""
        shown = {item: dict(zip(COLUMNS, table.item(item, "values"))) for item in (*table.selection()[:1], *table.get_children())}
        item = next(iter([*table.selection()[:1], *(i for i, r in shown.items() if r.get("Status") == "RUNNING")]), None)
        row, span = shown.get(item), spans.get(item)
        reached = float(row["Time s"].split("/")[0]) if row and row.get("Time s") else 0.
        draw_marker(marker, f"{row['Case']} {row['Pair']} {row['Dir']}" if row else "", span, reached)

    marker.bind("<Configure>", show_marker)

    def show_cost(*_):
        show_marker()
        folder = folders.get(next(iter(table.selection()), None))
        if folder is None:
            cost.set("Select a nonlinear run to see its measured solver and recording times.")
            return
        info = run_health.describe(folder)
        if info["s_per_interval"] == "":
            cost.set("Transient timing is unavailable for this run.")
            return
        cost.set(f"{info['accepted_steps']} accepted steps   ·   {info['s_per_interval']} s per interval   ·   "
                 f"Solver and retries {info['solver_hours']} h   ·   Recording {info['capture_hours']} h "
                 f"({info['capture_percent']}%)   ·   Active time excludes pauses, sleep, setup and reports.")

    table.bind("<<TreeviewSelect>>", show_cost)
    show_cost()
    line = tk.StringVar(win, value="Press Quick check M0–M6 for the short nonlinear runs, or pick pairs and press Start all. 0 s runs the full record.")
    ttk.Label(progress, textvariable=line, wraplength=960).pack(anchor="w")
    covered = tk.StringVar(win)
    ttk.Label(progress, textvariable=covered, wraplength=960, justify="left").pack(anchor="w")

    def cases():
        if not every.get():
            return [(own_name, case.root, case.model_sha256)]
        rows = [(name, entry["root"], entry["identity"]["model_sha256"]) for name, entry in linked_cases().items()
                if name != "Source study"]
        if not rows:
            raise ValueError("Link the M0–M6 folder at the top of this window first.")
        return rows

    def fill(choice):
        for label, value in choice.items():
            values[label].set(value)
        every.set(True)
        refresh(False)

    def quick_check():
        pairs.selection_set(pairs.get_children())
        if depth650:
            fill(QUICK_CHECK | {"Limit state": "ULS", "Tolerance m": "1e-07", "Time step s": "0.0025",
                                "Damping %": "2.5", "Hinge pinching": "TESTED", "Beam axial × EA": "1e-05"})
        else:
            fill(QUICK_CHECK)
        line.set("Quick check selected for M0 to M6: all pairs, XY and YX, only the seconds with the largest demands. The most useful interval runs first. "
                 "Review connections and reinforcement, then press Start all. It is a sizing trial and no full record.")

    def all_nonlinear():
        fill(ALL_NONLINEAR)
        line.set("Full nonlinear record selected for M0 to M6, XY and YX. "
                 "Review connections, reinforcement and short tests before starting.")

    def asked_for(job, **more):
        return dict(layout=job["name"], model_sha256=job["model_sha256"], asked=plan_key(job["plan"]), job=dict(job, root=str(job["root"])), **more)

    def start(*, authorized_queue=False):
        if starts_paused(case.root.parent):
            raise ValueError(START_MESSAGE)
        if queue.on_hold or any(queue_control.held(q["folder"]) for q in live_queues(case.root.parent)):
            return hold_all(False)
        near_peak = values["Seconds (0 = full)"].get().strip() == PEAK
        seconds = 0.0 if near_peak else float(values["Seconds (0 = full)"].get())
        if not math.isfinite(seconds) or seconds < 0:
            raise ValueError("Seconds must be 0 or a positive number.")
        direction = values["Direction"].get()
        cd = values["Cd kN/(m/s)^α"].get()
        if depth650:
            show_cd()
            if values["Cd kN/(m/s)^α"].get() == "Check inputs":
                raise ValueError(cd_note.get())
            # Numeric readout means use the values from the validated leg receipts.
            # Sending a global override would change the plan key and duplicate a run.
            cd = None
        jobs = make_jobs(cases(), picked_pairs(),
                         ("XY", "YX") if "+" in direction else (direction,),
                         dict(limit_state=values["Limit state"].get(), duration_s=seconds, peak_window=near_peak, method=values["Solver"].get(),
                              host_policy=values["Host braces"].get(), level=LEVEL_TEXT[values["Model"].get()],
                              damping_percent=float(values["Damping %"].get()), cd=float(cd) if cd else None,
                              cd_factor=float(values["Cd factor"].get()), column_core=values["Column core"].get(),
                              beam_core=values["Beam core"].get(), braces=values["Steel braces"].get(),
                              coupling_beams=values["Coupling beams"].get(), wall_boundaries=values["Wall ends"].get(),
                              hinge_stiffness=float(values["Hinge start × beam"].get()), hinge_pinching=values["Hinge pinching"].get(),
                              beam_axial=float(values["Beam axial × EA"].get()),
                              tolerance=float(values["Tolerance m"].get()),
                              dt_s=float(values["Time step s"].get()) if values["Time step s"].get() else None,
                              reinforcement=values["Steel"].get() if values["Model"].get() == SLOW else "TEMPLATE"))
        if authorized_queue:
            if not depth650 or not near_peak or not keep.get():
                raise ValueError("Automatic start is limited to the verified Depth650 quick queue.")
            if live_queues(case.root.parent):
                raise ValueError("A queue is already working on these layouts.")
            _verify_quick_jobs(jobs)
        queues = live_queues(case.root.parent)
        listed, jobs = len(jobs), still_needed(not_listed(jobs, queues))
        joined = next((q for q in queues if "held" in q), None)
        if not jobs:
            raise ValueError("Nothing to add. Every selected run is finished, running or already waiting in the queue. The waiting runs start by themselves.")
        left_out = f" {listed - len(jobs)} already finished, running or waiting are left out." if listed > len(jobs) else ""
        length = "the seconds with the largest demands, a sizing trial" if near_peak else "full records, which can take hours each" if seconds == 0 else f"the first {seconds:g} s"
        if authorized_queue or messagebox.askyesno("Run damped NLTHA", f"Start {len(jobs)} run(s) over {length}?{left_out}"
                                                   + (" They are added behind the waiting runs of the working queue." if joined else " The working queue is of an older version, so these get a queue "
                                                      "of their own. It waits for free memory." if queues else ""), parent=win):
            if joined:
                for job in jobs:
                    queue_control.ask_first(joined["folder"], asked_for(job, last=True))
                line.set(f"{len(jobs)} run(s) added to queue {joined['folder'].name}.")
            elif keep.get():
                start_queue(jobs, int(values["Parallel runs"].get()))
                line.set("Queue started. It keeps running when this window closes. Pause all holds it, Stop all closes its runs.")
            else:
                queue.add(jobs, int(values["Parallel runs"].get()))
                refresh(False)

    def start_selected():
        """Run the selected rows next: continue a paused run, repeat a closed one from 0 s, or move a waiting one to the front.

        [REF docs/source/components/ui/studio_damped_nltha.py.md]
        """
        from components.nonlinear_time_history.pilot_control import read_status
        if starts_paused(case.root.parent):
            raise ValueError(START_MESSAGE)
        chosen, queues = table.selection(), live_queues(case.root.parent)
        if not chosen:
            raise ValueError("Select a run in the table first.")
        trial_runs.check_queue_selection(folders[item] for item in chosen if item in folders)
        roots, going, notes, again = {name: (Path(root), digest) for name, root, digest in cases()}, list(open_runs()), [], []
        queued = [(other, row) for other in queues for row in other["jobs"] if row["status"] in ("WAITING", "REMOVED")]

        def next_in(other, title, request):
            if "held" not in other:
                notes.append(f"{title} waits in a queue of an older version, which keeps its order.")
                return
            queue_control.ask_first(other["folder"], request)
            notes.append(f"{title} runs next, as soon as a place and enough memory are free."
                         + (" All runs are on hold. Press Resume all first." if queue_control.held(other["folder"]) else ""))

        for item in chosen:
            if item in waits:
                other, row = next((other, row) for other, row in queued if waits[item] in _pending_rows([dict(jobs=[row])], roots, []))
                next_in(other, f"{row['layout']} {row['pair']} {row['direction']}", {k: row.get(k) for k in ("layout", "model_sha256", "asked")})
                continue
            if item not in folders:
                continue
            name, saved = next((name, saved) for name, (root, digest) in roots.items() for saved in runner.saved_runs(root, digest)
                               if saved["folder"] == folders[item])
            plan = _asked(saved["card"]["plan"])
            title = f"{name} {plan['event']} {plan['orientation']}"
            twin = next((run for run in going if run[0] == name and _asked(run[1]["card"]["plan"]) == plan), None)
            if twin:
                control = read_status(twin[1]["folder"] / "Control") or {}
                if twin[1]["folder"] == saved["folder"] and _live_control(saved["folder"], control, run_health.process_alive) and control["pause_requested"]:
                    queue_control.request_pause(saved["folder"] / "Control", paused=False, run_id=control["run_id"])
                    notes.append(f"{title} continues.")
                    continue
                reached, target = described(*twin)[3:5]
                notes.append(f"{title} already runs{'' if twin[1]['folder'] == saved['folder'] else ' again'}"
                             + (f", now at {reached:.2f} of {target:.2f} s." if reached and target else "."))
                continue
            root, digest = roots[name]
            job = dict(name=name, root=root, model_sha256=digest, plan=plan)
            row = next(((other, row) for other, row in queued if not not_listed([job], [dict(jobs=[row])])), None)
            if not still_needed([job]):
                notes.append(f"{title} is finished. Its results are saved.")
            elif row:
                next_in(row[0], title, dict(layout=name, model_sha256=digest, asked=plan_key(plan)))
            elif job not in again:
                again.append(job)
        names = "\n".join(f"{j['name']} {j['plan']['event']} {j['plan']['orientation']}" for j in again)
        if again and messagebox.askyesno("Start selected", f"Start again from 0 s?\n\n{names}", parent=win):
            other = next((q for q in queues if "held" in q), None)
            if other:
                for job in reversed(again):
                    next_in(other, f"{job['name']} {job['plan']['event']} {job['plan']['orientation']}", asked_for(job))
            elif keep.get():
                start_queue(again, int(values["Parallel runs"].get()))
                notes.append(f"{len(again)} run(s) started." + (" They wait until enough memory is free beside the other queue." if queues else ""))
            else:
                queue.add([], int(values["Parallel runs"].get()))
                queue.waiting[:0] = again
                refresh(False)
        if notes:
            messagebox.showinfo("Start selected", "\n".join(notes), parent=win)

    def newer(other):
        """Offer to hand a queue of an older version to this one."""
        if "held" in other:
            return True
        working = sum(j["status"] == "RUNNING" for j in other["jobs"])
        if not messagebox.askyesno("Queue of an older version", f"Queue {other['folder'].name} was started by an older version. It keeps its order and its "
                                   f"{other['workers']} parallel runs.\n\nHand it to this version now? The {working} open run(s) go on without a break and nothing "
                                   "starts again from 0 s.", parent=win):
            return False
        take_over(other["folder"])
        return True

    def shift(move):
        """Change the place of the selected waiting runs, or take the selected runs out of the queue.

        [REF docs/source/components/ui/studio_damped_nltha.py.md]
        """
        queues, chosen = live_queues(case.root.parent), table.selection()
        if not chosen:
            raise ValueError("Select one or more runs in the table first.")
        trial_runs.check_queue_selection(folders[item] for item in chosen if item in folders)
        roots = {name: (Path(root), digest) for name, root, digest in cases()}
        going = {saved["folder"]: described(name, saved) for name, saved in open_runs()} if move == "remove" else {}
        found, closing = [], []
        for item in chosen:
            for other in queues:
                for row in other["jobs"]:
                    if item in waits and row["status"] == "WAITING" and waits[item] in _pending_rows([dict(jobs=[row])], roots, []):
                        found.append((other, row))
                    elif folders.get(item) in going and row["status"] == "RUNNING" and folders[item] in run_folders(row):
                        found.append((other, row))
                        closing.append(going[folders[item]])
        if not found:
            raise ValueError("Select runs that wait in the queue" + (" or work now. Ended runs are in no queue, and their results stay saved." if move == "remove" else "."))
        title = lambda row: f"{row['layout']} {row['pair']} {row['direction']}" + (f" part {row['part']}" if row.get("part") else "")
        if move == "remove" and not messagebox.askyesno("Remove from queue", queue_control.remove_text(
                [title(row) for _, row in found if row["status"] == "WAITING"], closing), parent=win, icon="warning", default="no" if closing else "yes"):
            return
        for other in {id(other): other for other, _ in found}.values():
            choices = {}
            if any(not row.get("asked") for owner, row in found if owner is other):          # older versions kept the choices in the job list only
                choices = {(j["name"], j["plan"]["event"], j["plan"]["orientation"], j["plan"].get("peak_part", 0)): plan_key(j["plan"])
                           for j in queue_process(other["folder"])[1]}
            if not newer(other):
                continue
            order = [id(row) for row in other["jobs"] if row["status"] == "WAITING"]
            mine = [row for owner, row in found if owner is other]
            if move in ("up", "down"):                          # a block that already stands at the end stays in its order
                ends = order if move == "up" else order[::-1]
                mine.sort(key=lambda row: ends.index(id(row)))
                mine = [row for k, row in enumerate(mine) if ends.index(id(row)) != k]
            for row in reversed(mine) if move == "first" else mine:
                queue_control.ask_first(other["folder"], dict({k: row.get(k) for k in ("layout", "model_sha256")}, move=move,
                                                              asked=row.get("asked") or choices[row["layout"], row["pair"], row["direction"], row.get("part", 0)]))
        line.set("Asked the queue. The table shows the new order within a few seconds.")

    def fill_table():
        """Show the rows that the filters keep. The selection and the place in the table stay."""
        picked = {folders.get(item) or waits.get(item) for item in table.selection()}
        choice = {key: "" if wanted[label].get() == start else wanted[label].get() for key, label, start in (
            ("show", "Show", SHOW[0]), ("event", "Earthquake", "All earthquakes"), ("direction", "Direction", "Both"), ("layout", "Layout", "All"))}
        kept = [entry for entry in listed if row_shown(entry[0], **choice)]
        kept.sort(key=_display_order)
        finished = sum(row[4] in FINISHED for row, _, _ in kept)
        jump.configure(text=f"↓ {finished} finished", state="normal" if 0 < finished < len(kept) else "disabled")
        counted.set(f"{len(kept)} of {len(listed)} runs")
        down = table.yview()[0]
        table.delete(*table.get_children())
        folders.clear()
        waits.clear()
        spans.clear()
        for row, folder, span in kept:
            item = table.insert("", "end", values=row, tags=("finished",) if row[4] in FINISHED else ())
            spans[item] = span
            if folder is not None:
                folders[item] = folder
            else:
                waits[item] = row
            if (folder or row) in picked:
                table.selection_add(item)
        table.yview_moveto(down)
        show_marker()

    def refresh(again=True):
        nonlocal timer
        try:
            # The external supervisor owns its jobs. A newly attached tab only reads them.
            if queue.active or queue.waiting:
                queue.pump()
            roots = {name: (Path(root), digest) for name, root, digest in cases()}
            queues = live_queues(case.root.parent)
            queue.beside = any(j["status"] == "RUNNING" for q in queues for j in q["jobs"])
            if (monitor_quick or depth650) and len(queues) == 1 and queues[0].get("workers") in WORKERS:
                current_limit = str(queues[0]["workers"])
                if values["Parallel runs"].get() != current_limit:
                    values["Parallel runs"].set(current_limit)
            seen, rows, warnings, reading = [], [], [], set()
            trials = trial_runs.runs(trial_root) if trial_root else []
            if depth650 or trial_root:
                banner = queue_pace.banner(case.root.parent) if depth650 else "NLTHA trials"
                notice = trial_runs.close_notice(trials)
                pace.configure(text=banner + ("   ·   " + notice if trials and ("Keep" in notice or not depth650) else ""))
            own = [(name, saved) for name, (root, digest) in roots.items() for saved in runner.saved_runs(root, digest)]
            for group in (trials, own):
                for name, saved in group:
                    try:
                        live = None
                        if (saved["card"]["plan"]["level"] == "NONLINEAR_RC" and
                                saved["result"].get("status", "STARTING") in (*ACTIVE, "STOPPED BY USER")):
                            reading.add(saved["folder"])
                            live = peaks.sample(saved)
                        row = result_row(name, saved, alive=trial_runs.alive, live=live)
                    except (OSError, ValueError, KeyError, TypeError) as exc:
                        warnings.append(f"{name} · {exc}")
                        plan = saved["card"].get("plan", {})
                        row = (name, plan.get("event", ""), plan.get("orientation", ""),
                               plan.get("limit_state", ""), "Check output")
                    rows.append((row, saved["folder"]))
            seen.extend(own)
            peaks.retain(reading)
            hidden = replaced_attempts(seen, queues)
            older.set(f"{len(hidden)} closed attempt(s)" if hidden else "Closed attempts")
            if not show_older.get():
                rows = [(row, folder) for row, folder in rows if folder not in hidden]
            rows.extend((row, None) for row in _pending_rows(queues, roots, seen))
            whole = {saved["folder"]: record_span(saved["card"]["plan"], saved["card"].get("records") or ()) for _, saved in (*trials, *own)
                     if saved["card"].get("plan", {}).get("event")}
            listed[:] = [(row, folder, whole.get(folder) if folder else row_span(row)) for row, folder in rows]
            fill_table()
            chosen = picked_pairs()
            if len(chosen) == 1:
                state, axial = values["Limit state"].get(), float(values["Beam axial × EA"].get())
                matching = [(name, run) for name, run in seen
                            if run["card"]["plan"].get("event") == chosen[0]
                            and run["card"]["plan"].get("limit_state") == state
                            and run["card"]["plan"].get("beam_axial", beam_axial_release.HELD) == axial]
                covered.set(f"History for {chosen[0]}, {state}, beam EA × {axial:g} across settings. "
                            + coverage_line(list(roots), matching))
            else:
                covered.set("Select one motion for its XY and YX history. Start checks each selected plan separately.")
            hold = queue.on_hold or any(queue_control.held(q["folder"]) for q in queues)
            paused = queue_control.apply([saved["folder"] for _, saved in open_runs()], True) if queue.on_hold and queue.active else None
            bad = [j for j in queue.finished if j["process"].returncode]
            for other in queues:
                if depth650 and other["status"] == "RUNNING":
                    line.set(f"Queue {other['folder'].name}   ·   Left h and queue estimates exclude sleep and pauses.")
                    continue
                count = {s: sum(j["status"] == s for j in other["jobs"]) for s in ("RUNNING", "WAITING", "DONE", "FAILED")}
                line.set(("Low disk space · dispatch paused · " if other["status"] == "LOW_SPACE" else "Queue ") + other["folder"].name + ": " + " · ".join(f"{n} {s.lower()}" for s, n in count.items()))
            if queue.active or queue.waiting or queue.finished:
                line.set(f"{len(queue.active)} running · {len(queue.waiting)} waiting · {len(queue.finished)} ended"
                         + (f" · {len(bad)} with errors, see {bad[-1]['log'].name}" if bad else "")
                         + (" · waiting runs start only while this window is open" if queue.waiting else ""))
            if hold and paused is None:
                line.set("Queue on hold. Press Resume all to continue.")
            elif hold:
                line.set(f"All runs on hold. {len(paused['held'])} stop at their next step"
                         + (f", {len(paused['setup'])} still in setup are held as soon as they can" if paused["setup"] else "")
                         + ". Nothing new starts. Keep the PC on or hibernate it. Press Resume all to continue.")
            if starts_paused(case.root.parent):
                line.set(START_MESSAGE)
            if warnings:
                covered.set("Check this run's output. " + warnings[0])
        except (OSError, ValueError, KeyError, TypeError) as exc:
            line.set(f"Check the run list. {exc}")
        if again:
            timer = win.after(5000, refresh)

    def open_runs(keys=None):
        """Saved runs without an end, of one queue or of all."""
        for name, root, digest in cases():
            for saved in runner.saved_runs(root, digest):
                plan = saved["card"]["plan"]
                if (saved["result"].get("status", "STARTING") in ACTIVE and run_health.process_alive(saved["folder"]) is not False
                        and (keys is None or (name, plan["event"], plan["orientation"], plan.get("peak_part", 0)) in keys)):
                    yield name, saved

    def described(name, saved):
        plan, health = saved["card"]["plan"], run_health.describe(saved["folder"])
        number = lambda key: health[key] if isinstance(health[key], (int, float)) else None
        return (name, plan["event"], plan["orientation"], number("reached_s"), number("target_s"),
                (number("solver_hours") or 0) + (number("capture_hours") or 0))

    def sure(name, rows, waiting):
        return messagebox.askyesno("Stop runs", queue_control.stop_text(name, rows, waiting), parent=win, icon="warning", default="no")

    def stop():
        for other in live_queues(case.root.parent):
            keys = {(j["layout"], j["pair"], j["direction"], j.get("part", 0)) for j in other["jobs"] if j["status"] == "RUNNING"}
            if sure(other["folder"].name, [described(*run) for run in open_runs(keys)], sum(j["status"] == "WAITING" for j in other["jobs"])):
                (other["folder"] / "STOP").touch()
        if queue.active or queue.waiting:
            keys = {(j["name"], j["plan"]["event"], j["plan"]["orientation"], j["plan"].get("peak_part", 0)) for j in queue.active}
            if sure("of this window", [described(*run) for run in open_runs(keys)], len(queue.waiting)):
                queue.stop()
                refresh(False)

    def hold_all(paused):
        """Pause or resume every open run and hold the waiting ones. Nothing is closed."""
        runs = [saved["folder"] for _, saved in open_runs()]
        queues = live_queues(case.root.parent)
        if not runs and not queues and not queue.waiting:
            raise ValueError("No run is open.")
        queue.on_hold = paused
        queue_control.hold([q["folder"] for q in queues], runs, paused)
        refresh(False)

    def change_limit(_event=None):
        """Use a new number of parallel runs in the queue that works now."""
        wanted = int(values["Parallel runs"].get())
        for other in live_queues(case.root.parent):
            queue_control.set_limit(other["folder"], wanted)
            line.set(f"Up to {wanted} parallel runs. The next one starts when enough memory is free." if newer(other) else
                     f"This queue was started by an older version and keeps {other['workers']} runs until it ends.")

    worker_box.bind("<<ComboboxSelected>>", change_limit)

    def live_control(paused):
        """Pause or resume one selected transient worker without closing OpenSees.

        [REF docs/source/components/ui/studio_damped_nltha.py.md]
        """
        from components.nonlinear_time_history.pilot_control import read_status
        ids = table.selection()
        if len(ids) != 1 or ids[0] not in folders:
            raise ValueError("Select one live run.")
        path = folders[ids[0]] / "Control"
        state = read_status(path)
        trial = trial_runs.is_trial(folders[ids[0]])
        listed_runs = trial_runs.runs(trial_runs.outputs_of(case.root)) if trial else [(name, saved) for name, root, digest in cases() for saved in runner.saved_runs(root, digest)]
        found, = [run for run in listed_runs if run[1]["folder"] == folders[ids[0]]]
        if (folders[ids[0]] / "Completed.json").is_file():
            raise ValueError("This run is finished.")
        if (folders[ids[0]] / "Failed.json").is_file() or trial_runs.alive(folders[ids[0]]) is False:
            layout, pair, way, reached, target, _ = described(*found)
            again = any(name == found[0] and _asked(saved["card"]["plan"]) == _asked(found[1]["card"]["plan"]) for name, saved in open_runs())
            messagebox.showinfo("Closed run", queue_control.closed_text(layout, pair, way, reached, target, running=again), parent=win)
            return
        if not paused and not trial and any(queue_control.held(q["folder"]) for q in live_queues(case.root.parent)):
            raise ValueError("All runs are paused. Press Resume all.")
        if not _live_control(folders[ids[0]], state, trial_runs.alive):
            raise ValueError("This run still builds the model or applies gravity. Pause all also holds it as soon as it can.")
        queue_control.request_pause(path, paused=paused, run_id=state["run_id"])
        cost.set("Pause requested. Wait for PAUSED LIVE before hibernating. Keep the worker open."
                 if paused else "Resume requested for the selected live worker.")

    def show_folder():
        picked = next(iter(table.selection()), None)
        target = folders.get(picked) or runner.runs_folder(case.root)
        if not target.is_dir():
            raise ValueError("No runs are saved for this case yet.")
        open_folder(target, parent=win, title=TITLE)

    def figures():
        picked = folders.get(next(iter(table.selection()), None))
        if picked is None or not (Path(picked) / "Inputs.json").is_file():
            raise ValueError("Select a run first.")
        # A running or stopped run is drawn again each time, because it may have saved more steps.
        done = (Path(picked) / "Completed.json").is_file()
        open_folder(done and result_book.latest_book(picked) or result_book.build(picked), parent=win, title=TITLE)

    def in_background(command, waiting, folder_of=Path):
        """Run a report writer while the form stays usable, then open what it made."""
        process = subprocess.Popen(command, cwd=Path(__file__).resolve().parents[2], stdout=subprocess.PIPE,
                                   stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                                   env=dict(os.environ, PYTHONIOENCODING="utf-8"), creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        line.set(waiting)

        def finished():
            if process.poll() is None:
                win.after(500, finished)
                return
            said = process.stdout.read().strip().splitlines() or ["No message."]
            made = next((s.removeprefix("[OUTPUT] ") for s in said if s.startswith("[OUTPUT] ")), None)
            line.set(f"Saved {Path(made).name}." if made else said[-1])
            if made:
                open_folder(folder_of(made), parent=win, title=TITLE)

        finished()

    def write_report(member=None):
        picked = folders.get(next(iter(table.selection()), None))
        if picked is None or not (Path(picked) / "Inputs.json").is_file():
            raise ValueError("Select a run first.")
        in_background(report_command(picked, member), "Saving the member history." if member else "Writing the Excel and Word report. This takes about a minute.",
                      (lambda made: Path(made).parent) if member else Path)

    def member_history():
        asked = simpledialog.askstring("Member history", "Kind and name, for example beam 742, column 60, wall 12,\ncoupling beam 844 or pier X6_Z0-2.3_X6-8@0", parent=win)
        if asked:
            write_report(asked)

    def compare():
        if any(i not in folders for i in table.selection()):
            raise ValueError("Waiting jobs do not have results yet. Select finished runs.")
        picked = [folders[i] for i in table.selection()]
        runs = {json.loads((Path(p) / "Inputs.json").read_bytes())["layout"] or Path(p).parents[2].name: p for p in picked}
        if len(picked) < 2 or len(runs) != len(picked):
            raise ValueError("Tick All linked M0–M6, then select one finished run of each layout with Ctrl.")
        made = result_book.compare(dict(sorted(runs.items())), report_folder.comparison(case.root))
        report_folder.write_index(report_folder.reports_root(case.root))
        open_folder(made, parent=win, title=TITLE)

    def records():
        in_background(records_command(case.root), "Checking every member over all finished records. This takes a minute or two.")

    def same_bars():
        in_background(common_command(case.root), "Designing one set of bars that carries M0 to M6. All checks and the Excel and Word report follow. This takes about ten minutes.")

    def elastic():
        in_background(elastic_command(case.root), "Checking every member under the linked records on the elastic building. This takes one to three minutes.")

    def peak_times():
        open_folder(peak_times_folder(), parent=win, title="Peak times and intervals")

    def dampers():
        in_background(dampers_command(case.root), "Sizing the dampers of M2, M4 and M6 over the full earthquakes. This takes about ten minutes.")

    def read_sizes(layouts):
        """(design with the braces of every layout, layouts with braces, dampers per layout, strength rows) from the saved files, or None."""
        from types import SimpleNamespace

        from components.nbc105.reinforcement_design import latest_design

        saved = latest_design(case.root, case.model_sha256)
        design = json.loads(saved.read_bytes()) if saved else {}
        if not (design.get("steel_fy_MPa") and design.get("cover_mm")):
            return None
        braces, dampers = {}, {}
        for name, root, digest in layouts:
            own = latest_design(root, digest)
            braces[name] = json.loads(own.read_bytes()).get("braces") or [] if own else []
            receipt = _receipt(SimpleNamespace(root=Path(root), model_sha256=digest))
            dampers[name] = len(json.loads(receipt.read_bytes())["proposed"]) if receipt.is_file() else 0
        design = dict(design, braces=[b for found in braces.values() for b in found])
        return design, [name for name, found in braces.items() if found], dampers, size_strengths.strength_rows(design)

    def show_sizes(reading=None):
        """Sizes in the strip and strengths in tab 11. A thread reads the designs, so the window stays free."""
        from concurrent.futures import ThreadPoolExecutor

        try:
            if reading is None:
                pool = ThreadPoolExecutor(1)
                reading = pool.submit(read_sizes, cases())
                pool.shutdown(wait=False)
            if not reading.done():
                win.after(200, show_sizes, reading)
                return
            if reading.result() is None:
                strengths.show(None)
                return
            design, braces, dampers, rows = reading.result()
            cells = []
            for name, size, note in size_strengths.size_cells(design, braces=braces, dampers=dampers):
                cell = ttk.LabelFrame(strip, text=name, padding=(6, 0))
                ttk.Label(cell, text=size, font=("Segoe UI", 10, "bold"), foreground="#15576b").pack(anchor="w")
                ttk.Label(cell, text=note, foreground="#555555", wraplength=320 if name == "Beams" else 170, justify="left").pack(anchor="w")
                cells.append(cell)
            _flow(strip, cells, start=max(strip.winfo_width(), 1000))
            strengths.show(design, rows)
        except (OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
            strengths.note.set(f"Check the saved design. {exc}")

    def steel():
        from components.nbc105.reinforcement_design import latest_design

        saved = latest_design(case.root, case.model_sha256)
        if saved is None:
            raise ValueError("No steel design is saved for this case. Use Run all checks with the design stage.")
        open_folder(saved.parent, parent=win, title="Reinforcement design")

    actions = ttk.Frame(tab)
    actions.pack(fill="x")
    groups = (("6   Choose", (("Quick check M0–M6", quick_check), ("Full records M0–M6", all_nonlinear), ("Reload pairs", reload_pairs), ("Peak times", peak_times))),
              ("7   Run", (("Start all", start), ("Pause all", lambda: hold_all(True)), ("Resume all", lambda: hold_all(False)), ("Stop all", stop))),
              ("8   Selected run", (("Start selected", start_selected), ("Pause selected", lambda: live_control(True)), ("Resume selected", lambda: live_control(False)),
                                    ("Open run folder", show_folder), ("Result figures", figures),
                                    ("Excel and Word", write_report), ("Member history", member_history))),
              ("9   Queue order", (("Move to front", lambda: shift("first")), ("Move up", lambda: shift("up")), ("Move down", lambda: shift("down")),
                                   ("Move last", lambda: shift("last")), ("Remove", lambda: shift("remove")))),
              ("10   All layouts", (("Same bars M0–M6", same_bars), ("Steel design", steel), ("Elastic member check", elastic),
                                   ("Size dampers", dampers), ("Compare layouts", compare), ("Check all records", records))))
    frames = []
    for title, buttons in groups:
        frames.append(ttk.LabelFrame(actions, text=title, padding=(4, 1)))
        for column, (text, fn) in enumerate(buttons):
            ttk.Button(frames[-1], text=text, command=guarded(fn)).grid(row=0, column=column, padx=2)
    if frames:
        _flow(actions, frames)
    try:
        reload_pairs()
    except (OSError, ValueError, KeyError, TypeError) as exc:
        line.set(f"Link the eight registered pairs in tab 2 first. {exc}")
    refresh()
    win.after(400, show_sizes)
    if launch_verified_quick or monitor_quick:
        quick_check()
    if launch_verified_quick:
        start(authorized_queue=True)
    def release_reader(event):
        if event.widget is win:
            if timer:
                win.after_cancel(timer)
            peaks.close()
    win.bind("<Destroy>", release_reader, add="+")
    return queue


if __name__ == "__main__":
    raise SystemExit(main())
