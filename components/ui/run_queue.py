"""The run list of the final sizes: every earthquake in XY and YX, the order, the pauses and the data of each run.

The tab reads the files of the queue and writes only its choices (``run_order``). It starts no solver itself.

[REF docs/source/components/ui/run_queue.py.md]
"""
from __future__ import annotations

import csv
import json
import re
import time
from functools import lru_cache
from hashlib import sha256
from math import isfinite
from pathlib import Path

from components.nonlinear_time_history import bar_pack, peak_window
from components.nonlinear_time_history.soil_c_nltha_suite import register_rows
from components.ui import run_order, size_results, trial_runs
from components.ui.trial_runs import QUEUE
from components.validation import check_sources

FINAL = Path(__file__).resolve().parents[2] / "docs/validation/20261231_FINAL_RUNS"
RECORDS = Path(__file__).resolve().parents[2] / "Input_Records_V141"
PAGES = "docs/validation/20261231_FINAL_RUNS/QuickResults/Runs"
EARLIER = trial_runs.T3_CRITICAL                                              # the seven XY runs with these sizes from before the queue
PACE_H = .73                                                                  # hours for one second of shaking, six together: mean of the 12 finished runs, 0.65 to 0.81
STATES = ("RUNNING", "STOPPED", "WAITING", "REMOVED", "DONE")
SHOW = {"All runs": STATES, "Remaining": ("RUNNING", "STOPPED", "WAITING"), "Running": ("RUNNING",), "Waiting": ("WAITING",), "Finished": ("DONE",),
        "Ended early": ("STOPPED",), "Removed": ("REMOVED",)}
WORDS = dict(RUNNING="Running", STOPPED="Ended early", WAITING="Waiting", REMOVED="Removed", DONE="Finished")
COLUMNS = {"Order": 48, "Layout": 52, "Earthquake": 96, "Direction": 66, "Part": 42, "Seconds of the record": 142, "State": 92, "Bars": 88, "Time s": 86, "Left h": 52,
           "Highest use": 82, "Deciding check": 180, "Drift X %": 66, "Drift Y %": 66, "GitHub": 84}
BUILD_S = 1800                                                                # a run that builds its model writes to its log within this time
PROOF_WORDS = "This interval is solved again with the paired bars, beside the queue. The run in the queue keeps its own result. See docs/validation/20270102_PAIR_BARS."
GROUPS = ("All data", "Earthquake", "Analysis", "Concrete", "Walls", "Coupling beams", "Braces", "Dampers", "Recorders", "Sizes", "Results", "Files")


def board(root):
    """The runs with state and place: working ones, lost ones, the waiting ones in their order, removed and finished ones. [REF docs/source/components/ui/run_queue.py.md]"""
    try:
        rows = json.loads((Path(root) / "Queue.json").read_bytes())["runs"]
        by_name = {r["name"]: dict(r, place="") for r in rows}
    except (OSError, ValueError, KeyError, TypeError):
        return []
    saved = run_order.read(root)
    rows = [by_name[n] for n in run_order.arranged(list(by_name), saved["order"])]
    for r in rows:
        if r["state"] in ("WAITING", "REMOVED"):                              # the choice counts at once, also before the queue program has read it
            r["state"] = "REMOVED" if r["name"] in saved["removed"] else "WAITING"
    for place, r in enumerate((r for r in rows if r["state"] == "WAITING"), 1):
        r["place"] = place
    return sorted(rows, key=lambda r: STATES.index(r["state"]))


_READ_ERRORS = (OSError, ValueError, KeyError, TypeError, AttributeError, OverflowError)


@lru_cache(maxsize=6)
def _setup(path, stamp):
    data = path.read_bytes()
    return sha256(data).hexdigest(), json.loads(data)


def _selection(root, row):
    """Bind this exact interval to the recorded setup. A prepared job is only a preview."""
    from components.ui.trial_sizes import _stamp

    root = Path(row.get("root", root))
    layout, event, axis, part = (row[k] for k in ("layout", "event", "orientation", "part"))
    run = f"{layout}_{event.replace(' ', '-')}_{axis}_ULS_{part}"
    name = "OutriggerBeamsT3_" + run
    planned = row["state"] in ("WAITING", "REMOVED")
    store = root.parent if row.get("proof") else root                         # the setups stand beside the folder of the proof runs
    if name != row["name"].removeprefix(run_order.PROOF) or Path(run).name != run or (planned and (root / "Runs" / name).exists()):
        raise ValueError("run name or state")
    top = root / ("Prepared" if planned else "Runs") / name
    raw = (top / "Identity.json").read_bytes()
    if row["state"] == "DONE":
        end = json.loads((top / "Finished.json").read_bytes())
        if end["run"] != run or end["identity_sha256"] != sha256(raw).hexdigest():
            raise ValueError("completion receipt")
    identity = json.loads(raw)
    job, bind = identity["job"], identity["binding"]
    plan = job["plan"]
    if not (job["id"] == bind["job"] == name and job["layout"] == layout
            and plan["limit_state"] == "ULS" and plan["level"] == "NONLINEAR_RC"
            and (plan["event"], plan["orientation"], plan["peak_part"], plan["duration_s"]) == (event, axis, part, row["length_s"])
            and bind["inputs_sha256"] == identity["inputs_sha256"]):
        raise ValueError("interval identity")
    places = [bar_pack.next_folder(root, event, layout, axis, part)] if planned else [store / bar_pack.PAIR_BARS, store / bar_pack.SECOND_BARS, store]
    for path in (p / "Setup.json" for p in places if (p / "Setup.json").is_file()):
        digest, setup = _setup(path, _stamp(path))
        if digest != identity["setup_sha256"]:
            continue
        if (setup["study"] != job["study"] or job["study"] != "OutriggerBeamsT3"
                or setup["frame_sha256"] != job["frame_sha256"] or setup["table_sha256"] != job["design_table_sha256"]
                or not all(setup["cases"][layout][k] == job[k] == bind[k] for k in ("model_sha256", "config_sha256"))):
            raise ValueError("setup model")
        return top / run, identity, bar_pack.NAMES[bar_pack.set_of(path.parent)]
    raise ValueError("unknown or stale setup")


def unprepared(root, r):
    """True for a run that has no files yet. The queue makes them just before the start. [REF docs/source/components/ui/run_queue.py.md]"""
    root = Path(r.get("root", root))
    return r["state"] in ("WAITING", "REMOVED") and not (root / "Prepared" / r["name"] / "Identity.json").is_file() and not (root / "Runs" / r["name"]).exists()


def bars(root, r):
    """Bar set of a verified identity. A run without files takes the set of ``nonlinear_run.bar_folder`` at its start. [REF docs/source/components/ui/run_queue.py.md]"""
    try:
        if unprepared(root, r):
            folder = bar_pack.next_folder(r.get("root", root), r["event"], r["layout"], r["orientation"], r["part"])
            return bar_pack.NAMES[bar_pack.set_of(folder)]
        return _selection(root, r)[2]
    except _READ_ERRORS:
        return "unverified"


def finished_before(outputs):
    """The finished runs with the same sizes from before the queue. They are not repeated. [REF docs/source/components/ui/run_queue.py.md]"""
    root, rows = Path(outputs, EARLIER), []
    for file in sorted(root.glob("Runs/*/Finished.json")):
        try:
            job = json.loads((file.parent / "Identity.json").read_bytes())["job"]
            plan = job["plan"]
            rows.append(dict(name=file.parent.name, layout=job["layout"], event=plan["event"], orientation=plan["orientation"], part=plan["peak_part"], length_s=plan["duration_s"],
                             state="DONE", place="", root=root))
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return rows


def proof_runs(root):
    """Intervals of the queue that are solved again with other bars, in the folder ``Proof``. They take no place in the queue and give no result of it.
    [REF docs/source/components/ui/run_queue.py.md] [REF docs/validation/20270102_PAIR_BARS/README.md]"""
    store, rows = Path(root) / "Proof", []
    for file in sorted(store.glob("Runs/*/Identity.json")):
        try:
            job = json.loads(file.read_bytes())["job"]
            plan = job["plan"]
            name, case = run_order.PROOF + file.parent.name, next(file.parent.glob("M?_*"))
            log = Path(root) / f"Logs/{name}.log"
            works = trial_runs.alive(case) or log.is_file() and time.time() - log.stat().st_mtime < BUILD_S
            rows.append(dict(name=name, layout=job["layout"], event=plan["event"], orientation=plan["orientation"], part=plan["peak_part"], length_s=plan["duration_s"],
                             state="DONE" if (file.parent / "Finished.json").is_file() else "RUNNING" if works else "STOPPED", place="", root=store, proof=True))
        except (OSError, ValueError, KeyError, TypeError, StopIteration):
            continue
    return rows


def checks(path):
    """Highest use of all members in each run, the checks over the limit, and the drift from the table of the response beside it. [REF docs/validation/20261231_FINAL_RUNS/check_runs.py]"""
    found, incomplete = {}, set()
    try:
        with Path(path).open(encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                key = r["layout"], r["event"], r["direction"], int(r["part"])
                run = found.setdefault(key, dict(highest_use=None, highest_check="", deciding="", above=[]))
                use, title = size_results._ratio(r), f"{r['member']}: {size_results.PLAIN.get(r.get('check'), r['compared'])}"
                if use is None:
                    incomplete.add(key)
                    continue
                if run["highest_use"] is None or use > run["highest_use"]:
                    run.update(highest_use=use, highest_check=title, deciding=r.get("check", ""))
                if use > 1:
                    run["above"].append(title)
    except (OSError, KeyError, TypeError, ValueError, csv.Error):
        return {}
    for key, run in found.items():
        use = run["highest_use"]
        if key in incomplete and not run["above"]:
            run.update(highest_use="", highest_check="Incomplete checks", deciding="")
        elif use is not None:
            run["highest_use"] = round(use, 5 if abs(use - 1) < .005 else 2)
    responses = size_results.read(Path(path).parent)
    unique = size_results._unique_responses(responses)
    for r in responses["Response"]:
        try:
            run = found.get((r["layout"], r["event"], r["direction"], int(r["part"])))
        except (TypeError, ValueError, KeyError):
            continue
        if run:
            if r.get("run") in unique:
                run["_response"] = r
                run["_review_folder"] = Path(path).parent
            for field in ("drift_X_percent", "drift_Y_percent"):
                drift = size_results.number(r.get(field))
                if drift is not None:
                    run[field] = drift
    return found


def explained(done):
    """Result of the deciding check of one run and what it compares, in plain words. [REF docs/source/components/validation/check_sources.py.md]"""
    words, use = check_sources.meaning(done.get("deciding")), done.get("highest_use")
    if not words or not isinstance(use, float):
        return ""
    near = abs(use - 1) < .005                                                # 1.00004 is a failure and must not read as 1.00
    return f"{done['highest_check']} = {use:.{5 if near else 2}f}. {'FAIL' if use > 1 else 'PASS'}, because {100 * use:.{3 if near else 0}f} % of the limit is reached. {words}"


def _queue_meaning(row, done, bars):
    """The governing screen and a separate review notice for the exact finished selection."""
    if not row or row["state"] != "DONE":
        return "", "#0b5563"
    if size_results.number(done.get("highest_use")) is None:
        return "Interval finished. Awaiting the member review for this interval and schedule.", "#865600"
    response = done.get("_response", {})
    if (response.get("run") == row["name"] and size_results.bar_name(response.get("bars")) == bars
            and (response.get("layout"), response.get("event"), response.get("direction"), response.get("part")) ==
            (row["layout"], row["event"], row["orientation"], str(row["part"]))
            and size_results.number(response.get("length_s")) == row.get("length_s")):
        stamp = size_results._review_stamp(done.get("_review_folder"))
        warning = size_results._review_notice([response], size_results._review_index(stamp))
    else:
        warning = "Cover and references unverified for this interval and schedule"
    text = explained(done)
    if warning:
        text = f"Review {warning}. {text}"
    failed = done.get("above") or (size_results.number(done.get("highest_use")) or 0) > 1
    return text, size_results.RED if failed else "#865600" if warning else "#0b5563"


def shown(row, event="", direction="", layout="", show="", bars="", have=""):
    """True for a run that fits the filters. ``All`` or an empty choice keeps every run. [REF docs/source/components/ui/run_queue.py.md]"""
    fits = lambda wanted, value: wanted in ("", "All", value)
    return (fits(event, row["event"]) and fits(direction, row["orientation"]) and fits(layout, row["layout"])
            and fits(bar_pack.display_name(bars), bar_pack.display_name(have)) and row["state"] in SHOW.get(show, STATES))


def hours_left(rows, workers):
    """Hours until the working and waiting runs are finished. A waiting run takes the mean pace of the finished ones, because the last steps of a working run can be slow.
    [REF docs/source/components/ui/run_queue.py.md]"""
    hours = sum(r["left_h"] if r.get("left_h") is not None else PACE_H * r["length_s"] for r in rows if r["state"] in ("RUNNING", "WAITING"))
    return hours / workers


STEP = re.compile(r"t=([0-9.]+)/[0-9.]+s \| wall=([0-9.]+)s")
SLEEP_S = 600                                                                 # a longer gap between two progress lines is sleep or a pause


def work(log):
    """Second of the run and computing hours to that second, from the progress lines of its log. Sleep and pauses are left out. [REF docs/source/components/ui/run_queue.py.md]"""
    try:
        stat = Path(log).stat()
    except OSError:
        return ()
    return _work(str(log), stat.st_size, stat.st_mtime_ns)


@lru_cache(maxsize=64)
def _work(log, size, changed):
    points, busy, before = [(0., 0.)], 0., 0.
    for second, clock in STEP.findall(Path(log).read_text(encoding="utf-8", errors="replace")):
        busy += max(float(clock) - before, 0.) if float(clock) - before < SLEEP_S else 0.
        before = float(clock)
        points.append((float(second), busy / 3600))
    return tuple(points) if len(points) > 1 else ()


def _hours_to(points, second):
    """Computing hours to one second of the run, between two progress lines."""
    for (t0, h0), (t1, h1) in zip(points, points[1:]):
        if t1 >= second:
            return h0 + (h1 - h0) * (second - t0) / max(t1 - t0, 1e-9)
    return points[-1][1]


def _with_same_earthquake(root, name):
    """The run and the work of the finished runs with the same seconds of the same earthquake. [REF docs/source/components/ui/run_queue.py.md]"""
    rows = board(root)
    run = next((r for r in rows + proof_runs(root) if r["name"] == name), None)
    if not run:
        return None, []
    key = lambda r: (r["event"], r["orientation"], r["part"])
    same = [r for r in rows + finished_before(Path(root).parents[2]) if r["state"] == "DONE" and key(r) == key(run) and r["name"] != name]
    return run, [w for w in (work(Path(r.get("root", root)) / f"Logs/{r['name']}.log") for r in same) if w]


def _speed(own, others):
    """Mean hours of the other runs to the same second, and the time of this run against it."""
    mean = sum(_hours_to(w, own[-1][0]) for w in others) / len(others)
    return mean, own[-1][1] / mean if own[-1][0] >= .5 and mean else 1.       # the first half second is too short to judge the speed


def time_left(root, name):
    """Hours a working run still needs. The finished runs of the same earthquake show how slow the coming seconds are; the speed of this run so far scales them.
    Without such a run the mean pace of all finished runs counts. [REF docs/source/components/ui/run_queue.py.md]"""
    run, others = _with_same_earthquake(root, name)
    own = work(Path(root) / f"Logs/{name}.log") if run and run["state"] == "RUNNING" else ()
    if not own:
        return None
    second, used = own[-1]
    if not others:
        return max(PACE_H * run["length_s"] - used, used / second * (run["length_s"] - second))
    mean, speed = _speed(own, others)
    return speed * (sum(w[-1][1] for w in others) / len(others) - mean)


def work_rows(root, name):
    """Computing time of one run, and its speed against the finished runs of the same earthquake. [REF docs/source/components/ui/run_queue.py.md]"""
    run, others = _with_same_earthquake(root, name)
    own = work(Path(root) / f"Logs/{name}.log") if run else ()
    if not own:
        return []
    if run["state"] != "RUNNING" or not others:
        return [("Analysis", "Computing time", f"{own[-1][1]:.2f} h" + (f" to second {own[-1][0]:.2f}" if run["state"] == "RUNNING" else ""))]
    mean, speed = _speed(own, others)
    count, change = f"{len(others)} finished run{'s' * (len(others) > 1)}", round(100 * (speed - 1))
    return [("Analysis", "Computing time", f"{own[-1][1]:.2f} h to second {own[-1][0]:.2f}. {count} of this earthquake needed {mean:.2f} h"),
            ("Analysis", "Speed against them", f"{abs(change)} % {'slower' if change > 0 else 'faster'}" if abs(change) > 2 else "the same")]


def _pair(event, way):
    """The registered records in X and in Y. In YX the second component acts in X."""
    records = register_rows()
    return [records[event, c] for c in ("AB" if way == "XY" else "BA")]


def earthquake_rows(event, way, part, *, planned=False):
    """Record, scale and calculated seconds of one run. [REF docs/source/components/ui/run_queue.py.md]"""
    from components.ui import response_curves

    x, y = _pair(event, way)
    pieces = peak_window.pieces(event, way)
    start, length = pieces[part - 1]
    name = lambda r: f"component {r['component']}, {Path(r['source_filename']).stem.removeprefix('Matched_')}"
    fit = lambda r: f"mean difference {r['mean_abs_conditional_psa_error_percent']} %, largest {r['max_abs_conditional_psa_error_percent']} %"
    rows = [("Event", event), ("Direction", f"{way} (one direction pair, NBC 105:2025 main code §9.3.2.3(c), p. 47)"),
            ("Record in X", name(x)), ("Record in Y", name(y)),
            ("Largest acceleration in X", f"{float(x['matched_pga_g']):.3f} g"), ("Largest acceleration in Y", f"{float(y['matched_pga_g']):.3f} g"),
            *((item, value + (", the records are already matched to C(T) / Ωu, NBC 105:2025 main code §9.3.2.2, pp. 46–47" if item.startswith("Scale") else ""))
              for _, item, value, _ in response_curves.scale_rows(event, way) if item.startswith(("Scale", "Mean"))),
            ("Fit of X to the NBC spectrum", fit(x)), ("Fit of Y to the NBC spectrum", fit(y)),
            ("Whole record", f"{max(float(r['matched_end_time_s']) for r in (x, y)):.2f} s, step {x['matched_dt_s']} s"),
            ("Planned interval" if planned else "Calculated seconds", f"{start:g} to {start + length:g} s ({length:g} s, part {part} of {len(pieces)})"),
            ("Site", "soil C, Z = 0.35, I = 1.0 (NBC 105:2025 main code §4.1, pp. 22–24)")]
    return [("Earthquake", item, value) for item, value in rows]


@lru_cache(maxsize=7)
def braces(layout):
    """Number of steel braces in a layout, from the member check before the first run. [REF docs/validation/20261231_FINAL_RUNS/verify_members.py]"""
    with (FINAL / "Members.csv").open(encoding="utf-8-sig", newline="") as f:
        return next(int(r["braces"]) for r in csv.DictReader(f) if r["layout"] == layout)


def model_rows(folder):
    """Settings of one run from its own files: analysis, concrete, walls, coupling beams, braces, dampers, recorders. [REF docs/source/components/ui/run_queue.py.md]"""
    card = json.loads((Path(folder) / "Inputs.json").read_bytes())
    run = json.loads((Path(folder) / "Nonlinear_RC_Config.json").read_bytes())
    plan, legs = card["plan"], [d for d in card["devices"] if d["kind"] == "FVD"]
    yes = lambda value: "yes" if value else "no"
    confined = lambda core: "nonlinear fibre sections, confined core" if core == "CONFINED" else f"core {core}"
    rows = [("Analysis", "Limit state", plan["limit_state"]), ("Analysis", "Time step", f"{run['dt_s']:g} s"), ("Analysis", "Convergence tolerance", f"{run['convergence_tolerance']:g}"),
            ("Analysis", "Inherent damping", f"{100 * run['inherent_damping_ratio']:g} %"), ("Analysis", "Modes", str(plan["modes"])), ("Analysis", "Scale of the record", f"{plan.get('scale', 1):g}"),
            ("Analysis", "Solution strategy", str(run.get("recovery_strategy", ""))), ("Analysis", "Gravity and P-Delta", "1.0 D + 1.0 L first, P-Delta included"),
            ("Concrete", "Beams and columns", f"beams: {confined(plan['beam_core'])}; columns: {confined(plan['column_core'])}"),
            ("Concrete", "Material", str(run.get("column_core_model", ""))),
            ("Walls", "Walls", "nonlinear, confined ends" if run.get("nonlinear_walls") else "linear"), ("Walls", "Confined ends", "all wall ends" if plan.get("wall_boundaries") == "ALL_ENDS" else str(plan.get("wall_boundaries", ""))),
            ("Coupling beams", "Model", f"one midspan shear hinge per beam, pinching option {run['coupling_beam_hinge_pinching']}"),
            ("Coupling beams", "Hinge stiffness factor", f"{run['coupling_beam_hinge_stiffness_factor']:g}"),
            ("Braces", "Number", str(braces(card["layout"])) if braces(card["layout"]) else f"none in {card['layout']}"),
            ("Recorders", "All member forces and deformations", yes(run["full_recorders"])), ("Recorders", "Member histories", yes(run["member_histories"])), ("Recorders", "Energy balance", yes(run["energy_balance"])),
            ("Files", "Model", run["expected_model_sha256"][:12]), ("Files", "Bars", run["expected_reinforcement_sha256"][:12])]
    if braces(card["layout"]):
        rows.append(("Braces", "Model", "buckling and yielding" if run["brace_model"] == "BUCKLING" else run["brace_model"]))
    if legs:
        p = legs[0]["parameters"]
        rows += [("Dampers", "Number", str(len(legs))), ("Dampers", "Damping constant Cd", f"{p['Cd']:,g} kN/(m/s)^α"), ("Dampers", "Exponent", f"α = {p['alpha']:g}"),
                 ("Dampers", "Stiffness", f"{p['K']:,.0f} kN/m"), ("Dampers", "Rated", "3,000 kN and ±125 mm")]
    else:
        rows.append(("Dampers", "Number", f"none in {card['layout']}"))
    return rows


def strength_rows(path=FINAL / "Strengths.csv"):
    """Reference schedule only. A selected run has its own ledger. [REF docs/source/components/ui/run_queue.py.md]"""
    with Path(path).open(encoding="utf-8-sig", newline="") as f:
        return [("Concrete", r["element"], f"M{r['cube_MPa']}: {r['unconfined_cylinder_MPa']} MPa plain, {r['confined_low_MPa']} to {r['confined_high_MPa']} MPa confined, "
                                           f"limit strain {r['limit_strain_low']} to {r['limit_strain_high']}") for r in csv.DictReader(f)]


def planned_rows():
    """What a run without files will use. [REF docs/source/components/ui/run_queue.py.md]"""
    return strength_rows() + [("Sizes", "All members", "the final sizes, the same in M0 to M6. The tab Members shows them with their bars"),
                              ("Files", "Source", "not prepared yet. The files are made just before the start, with the bars named in the list")]


def recorded_strengths(folder, row):
    """Read the sections installed by this solver from its own design ledger. [REF docs/source/components/ui/run_queue.py.md]"""
    from components.ui.trial_sizes import _stamp

    if row["state"] in ("WAITING", "REMOVED"):
        return [("Concrete", "Strengths", "Planned inputs only. No installed material ledger yet.")]
    try:
        config = json.loads((folder.parent / "Identity.json").read_bytes())["config"]
        path = folder / "NONLINEAR_RC" / row["orientation"] / "Designed_Reinforcement_In_Model.json"
        digest = config["expected_reinforcement_sha256"]
        source = ("Concrete", "Source", f"Installed sections · {row['orientation']} · bars {digest[:12]}")
        return [source, *_installed_rows(path, digest, _stamp(path))]
    except FileNotFoundError:
        return [("Concrete", "Strengths", "unverified · installed section ledger unavailable")]
    except _READ_ERRORS as error:
        return [("Concrete", "Strengths", f"unverified · {error}")]


@lru_cache(maxsize=8)
def _installed_rows(path, digest, stamp):
    """Retain only the compact ranges across monitor refreshes."""
    report = json.loads(path.read_bytes())
    if not re.fullmatch("[0-9a-f]{64}", digest) or report["design_sha256"] != digest:
        raise ValueError("reinforcement identity")
    groups = {}
    names = {"BEAM": "Beams", "COLUMN": "Columns", "WALL_END_ZONE": "Wall ends"}
    kinds = set()
    for section in report["layouts"]:
        kind = section["kind"]
        kinds.add(kind)
        if kind == "WALL_WEB":
            continue
        name, plain = names[kind], ""
        strength, peak, limit = section["fcc_MPa"], section["eps_cc"], section["eps_cu"]
        if not (isfinite(strength) and strength > 0 and isfinite(limit) and 0 < peak < limit):
            raise ValueError("core strength or strain limits")
        if kind in ("BEAM", "COLUMN"):
            name += f" {section['width_mm']:g} × {section['depth_mm']:g}"
            cube, cylinder = section["fck_MPa"], section["fco_MPa"]
            if not (section["core_confined"] is True and isfinite(cube) and 0 < cylinder <= cube and cylinder < strength):
                raise ValueError("core or grade")
            plain = f"M{cube:g} cube, {cylinder:g} MPa unconfined cylinder, "
        groups.setdefault((name, plain), []).append((strength, limit))
    if kinds != set(names) | {"WALL_WEB"}:
        raise ValueError("incomplete section ledger")
    rows = []
    for (name, plain), values in sorted(groups.items()):
        fc, ecu = zip(*values)
        rows.append(("Concrete", name, f"{plain}{min(fc):.1f} to {max(fc):.1f} MPa confined, limit strain {min(ecu):.4f} to {max(ecu):.4f}"))
    return rows + [("Concrete", "Wall webs", "unconfined")]


def published(folder):
    """The values of the finished runs by layout, earthquake, direction and part. [REF docs/source/components/ui/run_queue.py.md]"""
    found = {}
    for path in sorted(Path(folder).glob("*/Values.json")):
        try:
            v = json.loads(path.read_bytes())
            found[v["layout"], v["event"], v["direction"], v["part"]] = v
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return found


def result_rows(values):
    """The saved peaks of a finished run. [REF docs/source/components/ui/run_queue.py.md]"""
    words = lambda key: key.replace("_", " ").replace(" percent", " in %").replace(" kN", " in kN").replace(" mm", " in mm").replace(" rad", " in rad")
    return [("Results", words(k)[:1].upper() + words(k)[1:], f"{v:,}" if isinstance(v, (int, float)) and not isinstance(v, bool) else str(v)) for k, v in values.items()
            if isinstance(v, (int, float, str)) and k not in ("edition", "layout", "event", "direction", "part", "full_record", "model_sha256", "deciding")]


def envelope(values, columns):
    """Lowest and highest value of each column of a drawing. [REF docs/source/components/ui/run_queue.py.md]"""
    size = max(1, -(-len(values) // columns))
    return [(min(values[k:k + size]), max(values[k:k + size])) for k in range(0, len(values), size)]


@lru_cache(maxsize=16)
def _verified_acceleration(path, metadata):
    from tools.verify_matched_waveforms import read_checked_matched

    checked, values = read_checked_matched(path, dict(metadata))
    if checked["status"] != "SOURCE_REGISTER_MATCH":
        raise ValueError("Registered waveform mismatch")
    return tuple(values)


def acceleration(path, record=None):
    """Acceleration in g. Verify the bytes before reusing a registered trace. [REF docs/source/components/ui/run_queue.py.md]"""

    path = Path(path)
    if record is None:
        record, = (r for r in register_rows().values() if r["source_filename"] == path.name)
    if sha256(path.read_bytes()).hexdigest() != record["matched_sha256"]:
        raise ValueError("Registered waveform mismatch")
    return _verified_acceleration(path, tuple(record.items()))


def _waveforms(outputs, row, pair):
    """Use a registered preview until preparation. Once prepared, only the selected configuration can supply records."""
    from tools.verify_matched_waveforms import CHECKOUT_COMPONENT_FILENAMES, CHECKOUT_EVENT_FOLDERS

    root = outputs / QUEUE
    event, way, part = row["event"], row["orientation"], row["part"]
    waiting = unprepared(root, row)
    if waiting:
        # The Trial 3 launcher takes the interval and motion hashes from this matrix.
        # [REF docs/validation/20261230_OUTRIGGER_BEAMS/nonlinear_run.py]
        suffix = f"{row['layout']}_{event.replace(' ', '-')}_{way}_ULS_{part}"
        if row["name"] != "OutriggerBeamsT3_" + suffix:
            raise ValueError("Unexpected planned job")
        matrix = outputs / "Study42/Trials/Matrix.json"
        # Different editions of a plan can have the same size and Windows timestamp.
        jobs = json.loads(matrix.read_bytes())
        job, = (j for j in jobs if j["id"] == "L5R40_" + suffix)
        if job["study"] != "L5R40":
            raise ValueError("Unexpected motion study")
        folder = RECORDS / CHECKOUT_EVENT_FOLDERS[event]
        paths = [folder / CHECKOUT_COMPONENT_FILENAMES[r["component"]] for r in pair]
    else:
        folder = data_folder(root, row)
        if not folder:
            raise ValueError("No verified configuration")
        job = json.loads((folder.parent / "Identity.json").read_bytes())["job"]
        config = json.loads((folder / "Nonlinear_RC_Config.json").read_bytes())
        # Config paths are A then B. The job digests and the plot are in building X,Y order.
        paths = [config[k + "_path"] for k in way.lower()]
    plan = job["plan"]
    if (plan["level"] != "NONLINEAR_RC" or plan["limit_state"] != "ULS"
            or (job["layout"], plan["event"], plan["orientation"], plan["peak_part"]) != (row["layout"], event, way, part)
            or (plan["start_s"], plan["duration_s"]) != peak_window.pieces(event, way)[part - 1]
            or plan["duration_s"] != row["length_s"]
            or any(job[f"source_{axis}_sha256"] != r["matched_sha256"] for axis, r in zip("xy", pair, strict=True))):
        raise ValueError("Motion or interval mismatch")
    if waiting and not all(p.is_file() for p in paths):
        paths = record_files(root, row, pair)
        if not paths:
            raise FileNotFoundError("Missing registered pair")
    return [acceleration(path, record) for path, record in zip(paths, pair, strict=True)]


def record_files(root, row, pair):
    """The two matched records of a run, or None. A waiting run has no files yet, so the other runs of its queue name the folder.
    Only a file with the registered sha256 is used. [REF docs/source/components/ui/run_queue.py.md]"""
    root, seen = Path(root), set()
    own = data_folder(row.get("root", root), row)
    places = ([own / "Nonlinear_RC_Config.json"] if own else []) + [x for top in ("Prepared", "Runs") for x in sorted(root.glob(top + "/*/*/Nonlinear_RC_Config.json"))]
    for place in places:
        try:
            folder = Path(json.loads(place.read_bytes())["x_path"]).parent
            if folder in seen:
                continue
            seen.add(folder)
            files = [folder / x["source_filename"] for x in pair]
            if all(sha256(f.read_bytes()).hexdigest() == x["matched_sha256"] for f, x in zip(files, pair)):
                return files
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return None


def data_folder(root, row):
    """Only this run's verified inputs, or its current preparation before launch. [REF docs/source/components/ui/run_queue.py.md]"""
    from components.ui.trial_sizes import _read

    try:
        folder, identity, _ = _selection(root, row)
        job, config = identity["job"], identity["config"]
        card = _read(folder / "Inputs.json", identity["inputs_sha256"])
        actual = json.loads((folder / "Nonlinear_RC_Config.json").read_bytes())
        if (all(job[k] == card[k] for k in ("plan", "layout", "model_sha256", "config_sha256"))
                and config["expected_model_sha256"] == job["model_sha256"]
                and re.fullmatch("[0-9a-f]{64}", config["expected_reinforcement_sha256"])
                and all(actual[k] == v for k, v in config.items())):
            return folder
    except _READ_ERRORS:
        return None
    return None


def _size_summary(folder, outputs):
    from components.ui import trial_sizes

    return tuple(trial_sizes._summary(trial_sizes._schedule(folder, outputs)[1]))


class RunQueue:
    """Table, buttons and data of the queue in the run form. [REF docs/source/components/ui/run_queue.py.md]"""

    def __init__(self, book, outputs, pool=None):
        import tkinter as tk
        from tkinter import ttk

        self.outputs, self.root, self.pool = Path(outputs), Path(outputs, QUEUE), pool
        self.rows, self.live, self.values, self.sizes, self.pages, self.left, self.bar_sets = [], {}, {}, {}, {}, "", {}
        self.box = box = ttk.Frame(book, name="run_queue", padding=(0, 6))
        self.note = ttk.Label(box, foreground="#8d4100", wraplength=1300, text="Select a run to see its data. Hold Ctrl or Shift to select more than one.")
        self.note.pack(fill="x", pady=(2, 4))
        tools = ttk.Frame(box)
        tools.pack(fill="x")

        def section(title, *buttons):
            frame = ttk.LabelFrame(tools, text=title, padding=(5, 2))
            frame.pack(side="left", padx=(0, 6), pady=(0, 4), fill="y")
            made = [ttk.Button(frame, text=name, width=max(6, len(name) + (4 if name == "Start queue" else 1)), command=lambda c=call: self.do(c)) for name, call in buttons]
            for button in made:
                button.pack(side="left", padx=1)
            return frame, made

        first, (self.main,) = section("1  Queue", ("Start queue", self.press))
        ttk.Label(first, text="together").pack(side="left", padx=(6, 2))
        self.workers = ttk.Combobox(first, state="readonly", width=3, values=[str(k) for k in range(1, run_order.MOST + 1)])
        self.workers.pack(side="left")
        self.workers.bind("<<ComboboxSelected>>", lambda e: self.do(self.set_workers))
        section("2  All runs", ("Pause all", lambda: self.pause_all(True)), ("Resume all", lambda: self.pause_all(False)))
        section("3  Selected run", ("Start next", self.start_selected), ("Pause", lambda: self.pause(True)), ("Resume", lambda: self.pause(False)))
        section("4  Order", ("First", lambda: self.shift("first")), ("Up", lambda: self.shift("up")), ("Down", lambda: self.shift("down")), ("Last", lambda: self.shift("last")),
                ("Remove", self.remove), ("Put back", self.put_back))
        section("5  Files", ("Run folder", self.folder))
        filters = ttk.Frame(box)
        filters.pack(fill="x", pady=(2, 4))
        for name, options in (("Earthquake", ("All", *dict.fromkeys(e for e, _, _ in peak_window.RUN_ORDER))), ("Direction", ("All", "YX", "XY")),
                              ("Layout", ("All", *(f"M{k}" for k in range(7)))),
                              ("Bars", ("All", *(bar_pack.display_name(tag) for tag in reversed(bar_pack.NAMES.values())), "unverified")),
                              ("Show", tuple(SHOW))):
            ttk.Label(filters, text=name).pack(side="left", padx=(0, 3))
            self.values[name] = tk.StringVar(box, options[0])
            choice = ttk.Combobox(filters, textvariable=self.values[name], values=options, state="readonly", width=12)
            choice.pack(side="left", padx=(0, 10))
            choice.bind("<<ComboboxSelected>>", lambda e: self.fill())
        self.count = ttk.Label(filters, foreground="#435a66")
        self.count.pack(side="left")
        halves = ttk.Panedwindow(box, orient="vertical")
        halves.pack(fill="both", expand=True)

        def tree(parent, columns, height, **more):
            frame = ttk.Frame(parent)
            made = ttk.Treeview(frame, columns=tuple(columns), show="headings", height=height, **more)
            for name, width in columns.items():
                made.heading(name, text=name)
                made.column(name, width=width, minwidth=width, anchor="center" if len(columns) > 4 else "w", stretch=name in ("Deciding check", "Value"))
            for way, side, fill, view in (("horizontal", "bottom", "x", made.xview), ("vertical", "right", "y", made.yview)):
                bar = ttk.Scrollbar(frame, orient=way, command=view)
                bar.pack(side=side, fill=fill)
                made.configure(**{fill + "scrollcommand": bar.set})
            made.pack(fill="both", expand=True)
            return frame, made

        top, self.table = tree(halves, COLUMNS, 12, selectmode="extended")
        halves.add(top, weight=3)
        for tag, back, front in (("RUNNING", "#dbf2ec", "#00594f"), ("PAUSED", "#fff0cb", "#7e3800"), ("STOPPED", "#fff0cb", "#7e3800"), ("PENDING", "#fff5d8", "#724706"), ("DONE", "#edf5f8", "#1d3a46"), ("REMOVED", "#f2f2f2", "#777777"), ("OVER", "#fde4e1", "#8c1d18")):
            self.table.tag_configure(tag, background=back, foreground=front)
        self.table.bind("<<TreeviewSelect>>", lambda e: self.show())
        self.meaning = ttk.Label(top, foreground="#0b5563", wraplength=1300)
        self.meaning.pack(side="bottom", fill="x", pady=(3, 2), before=top.pack_slaves()[0])
        low = ttk.Panedwindow(halves, orient="horizontal")
        halves.add(low, weight=2)
        self.canvas = tk.Canvas(low, background="white", highlightthickness=1, highlightbackground="#c9d6dc", width=620, height=210)
        low.add(self.canvas, weight=3)
        self.canvas.bind("<Configure>", lambda e: self.draw())
        right = ttk.Frame(low)
        low.add(right, weight=2)
        pick = ttk.Frame(right)
        pick.pack(fill="x")
        ttk.Label(pick, text="Data used for this run").pack(side="left", padx=(6, 4))
        self.group = ttk.Combobox(pick, state="readonly", values=GROUPS, width=16)
        self.group.set(GROUPS[0])
        self.group.pack(side="left")
        self.group.bind("<<ComboboxSelected>>", lambda e: self.show())
        frame, self.data = tree(right, {"Group": 96, "Item": 190, "Value": 330}, 8)
        frame.pack(fill="both", expand=True, padx=(6, 0))

    def do(self, action):
        """Run a button and show what it could not do. [REF docs/source/components/ui/run_queue.py.md]"""
        try:
            self.say(action() or "")
        except (ValueError, OSError) as error:
            self.say(str(error))
        self.reload()

    def say(self, text):
        """Show one line above the buttons. [REF docs/source/components/ui/run_queue.py.md]"""
        self.note.configure(text=text)

    def chosen(self):
        """The selected runs in the order of the table. [REF docs/source/components/ui/run_queue.py.md]"""
        names = self.table.selection()
        if not names:
            raise ValueError("Select one or more runs in the table first.")
        return [r for r in self.rows if r["name"] in names]

    def press(self):
        """Start, hold or continue the queue. [REF docs/source/components/ui/run_queue.py.md]"""
        return trial_runs.press_queue(self.outputs, self.main.cget("text"))

    def set_workers(self):
        """Change the number of runs at the same time. [REF docs/source/components/ui/run_queue.py.md]"""
        run_order.change(self.root, workers=int(self.workers.get()))
        return f"Up to {self.workers.get()} runs together. A new one starts only when enough memory is free."

    def pause_all(self, paused):
        """Pause or resume everything. No program is closed. [REF docs/source/components/ui/run_queue.py.md]"""
        setup = run_order.pause_all(self.root, [r["name"] for r in self.rows if r["state"] == "RUNNING"], paused)
        if not paused:
            return "All runs go on."
        return "All runs pause at their next step, and nothing new starts. Keep the PC on or hibernate it." + (f" {len(setup)} run(s) still build the model and pause at their first step." if setup else "")

    def pause(self, paused):
        """Pause or resume the selected runs. [REF docs/source/components/ui/run_queue.py.md]"""
        rows = self.chosen()
        if any(r["state"] != "RUNNING" for r in rows):
            raise ValueError("Select runs that work now.")
        for r in rows:
            run_order.pause(self.root, r["name"], paused)
        return "The run pauses at its next step and keeps its place." if paused else "The run goes on."

    def start_selected(self):
        """Put the selected runs at the front. [REF docs/source/components/ui/run_queue.py.md]"""
        try:
            rows = self.chosen()
            if any(r.get("proof") for r in rows):
                raise ValueError("A proof run stands beside the queue. Its own program starts it.")
            run_order.start_next(self.root, [r["name"] for r in self._queued()], [r["name"] for r in rows], {r["name"]: r["state"] for r in rows})
        except ValueError as error:
            self.say(str(error))
            return str(error)
        self.reload()
        return "These runs start next, as soon as a place and enough memory are free."

    def _queued(self):
        """The runs in the order of the queue."""
        by_name = {r["name"]: r for r in self.rows if not r.get("proof")}
        return [by_name[n] for n in run_order.arranged(list(by_name), run_order.read(self.root)["order"])]

    def _waiting(self):
        rows = self.chosen()
        if any(r["state"] != "WAITING" for r in rows):
            raise ValueError("Select waiting runs. Working runs keep their place, and you can pause them.")
        return [r["name"] for r in rows]

    def shift(self, move):
        """Move the selected waiting runs. [REF docs/source/components/ui/run_queue.py.md]"""
        chosen = self._waiting()
        run_order.change(self.root, order=run_order.moved([r["name"] for r in self._queued() if r["state"] == "WAITING"], chosen, move))
        self.reload()

    def remove(self, sure=None):
        """Take waiting runs out of the queue. [REF docs/source/components/ui/run_queue.py.md]"""
        from tkinter import messagebox

        chosen = self._waiting()
        ask = sure or (lambda text: messagebox.askyesno("Remove from queue", text, parent=self.box))
        if not ask(f"Take {len(chosen)} waiting run(s) out of the queue?\n\nNothing is deleted. Put back returns them."):
            return None
        run_order.change(self.root, removed=[*run_order.read(self.root)["removed"], *chosen])
        self.reload()
        return "Removed. Put back returns them to their place."

    def put_back(self):
        """Return removed runs to their place. [REF docs/source/components/ui/run_queue.py.md]"""
        chosen = {r["name"] for r in self.chosen()}
        saved = run_order.read(self.root)["removed"]
        if not chosen & set(saved):
            raise ValueError("Select removed runs. Choose Removed in the Show list to see them.")
        run_order.change(self.root, removed=[n for n in saved if n not in chosen])
        return "Back in the queue."

    def folder(self):
        """Open the folder of the selected run. [REF docs/source/components/ui/run_queue.py.md]"""
        from components.ui.output_folder import open_folder

        r = self.chosen()[0]
        folder = run_order.place(self.root, r["name"]) if r.get("proof") else r.get("root", self.root) / "Runs" / r["name"]
        if not folder.is_dir():
            raise ValueError("This run has not started yet, so it has no folder.")
        open_folder(folder, parent=self.box.winfo_toplevel(), title="Run folder")

    def update(self, live):
        """Take the progress of the working runs, by name of the run. [REF docs/source/components/ui/run_queue.py.md]"""
        self.live = live
        self.reload()

    def reload(self):
        """Read the queue again. [REF docs/source/components/ui/run_queue.py.md]"""
        self.rows = board(self.root)
        listed = {r["name"] for r in self.rows}
        self.rows += [r for r in finished_before(self.outputs) if r["name"] not in listed]
        proof = proof_runs(self.root)
        self.rows = [r for r in proof if r["state"] != "DONE"] + self.rows + [r for r in proof if r["state"] == "DONE"]
        self.pages = {**published(FINAL / "QuickResults/Runs"), **published(self.root / "Site" / PAGES)}
        self.members = checks(size_results.folder(self.outputs) / "Checks.csv")                           # the full member check goes before the page of the run
        for key, found in self.members.items():
            self.pages[key] = {**self.pages.get(key, {}), **found}
        for r in self.rows:
            now = self.live.get(r["name"], {}) if r["state"] == "RUNNING" else {}
            try:
                r["left_h"] = float(now["Left h"])
            except (KeyError, ValueError):
                r["left_h"] = time_left(self.root, r["name"]) if r.get("proof") else None
        self.bar_sets = {r["name"]: bars(self.root, r) for r in self.rows}
        state = trial_runs.queue_state(self.outputs)
        places = run_order.read(self.root)["workers"] or 4
        self.workers.set(str(places))
        hours = hours_left(self.rows, places)
        self.left = f"about {hours / 24:.1f} days left with {places} together" if hours > 48 else f"about {hours:.0f} h left with {places} together" if hours else ""
        self.main.configure(text=state and state[1] or "Hold new runs")
        self.main.state(["!disabled" if state and state[1] else "disabled"])
        self.fill()

    def _publication(self, row):
        if row["state"] != "DONE" or row.get("proof"):
            return ""
        # Earlier critical cases predate this publisher. A local result alone
        # cannot establish a GitHub upload for one of those cases.
        if row.get("root"):
            return "Unknown"
        return "yes" if (self.root / "Published" / trial_runs._publication_key(row)).is_file() else "Pending"

    def cells(self, r):
        """The table row and the colour of one run. [REF docs/source/components/ui/run_queue.py.md]"""
        start, length = peak_window.pieces(r["event"], r["orientation"])[r["part"] - 1]
        now = self.live.get(r["name"], {}) if r["state"] == "RUNNING" else {}
        if r.get("proof"):
            return self._proof_cells(r, start, length)
        done = self.pages.get((r["layout"], r["event"], r["orientation"], r["part"]), {}) if r["state"] == "DONE" else {}
        word, tag = WORDS[r["state"]], "OVER" if done.get("above") else r["state"]
        if "PAUSE" in now.get("Status", ""):
            word, tag = "Paused" if now["Status"] == "PAUSED LIVE" else "Pausing", "PAUSED"
        elif r["state"] == "RUNNING" and not now.get("Time s"):
            word = "Building"
        check = ("above: " + ", ".join(map(str, done["above"])) if done.get("above") else str(done.get("highest_check", ""))).replace("_", " ")
        use = done.get("highest_use", "")
        if r["state"] == "DONE" and size_results.number(use) is None:
            use, check = "Pending", check or "Awaiting member review"
            if tag != "OVER":
                tag = "PENDING"
        return (r["place"], r["layout"], r["event"], r["orientation"], r["part"], f"{start:g} to {start + length:g}", word, bar_pack.display_name(self.bar_sets.get(r["name"], "")),
                now.get("Time s") or (f"{length:g} / {length:g}" if r["state"] == "DONE" else f"0 / {length:g}"), now.get("Left h", ""),
                use, check, done.get("drift_X_percent", now.get("Drift X %", "")), done.get("drift_Y_percent", now.get("Drift Y %", "")),
                self._publication(r)), tag

    def _proof_cells(self, r, start, length):
        """A run beside the queue. Its time comes from its log, and it shows no result of the run in the queue."""
        points = work(self.root / f"Logs/{r['name']}.log")
        second = length if r["state"] == "DONE" else points[-1][0] if points else 0
        left = "" if r.get("left_h") is None else f"{r['left_h']:.2f}"
        word = "Proof run" if r["state"] == "RUNNING" else "Proof done" if r["state"] == "DONE" else WORDS[r["state"]]
        return ("", r["layout"], r["event"], r["orientation"], r["part"], f"{start:g} to {start + length:g}", word, bar_pack.display_name(self.bar_sets.get(r["name"], "")),
                f"{second:.2f} / {length:g}", left, "", "solved again with Paired bars, beside the queue", "", "", ""), r["state"]

    def fill(self):
        """Show the runs that fit the filters. [REF docs/source/components/ui/run_queue.py.md]"""
        v = {k: s.get() for k, s in self.values.items()}
        rows = [r for r in self.rows if shown(r, v["Earthquake"], v["Direction"], v["Layout"], v["Show"], v["Bars"], self.bar_sets.get(r["name"], ""))]
        names = {r["name"] for r in rows}
        for key in self.table.get_children():
            if key not in names:
                self.table.delete(key)
        for index, r in enumerate(rows):
            values, tag = self.cells(r)
            if self.table.exists(r["name"]):
                self.table.item(r["name"], values=values, tags=(tag,))
                self.table.move(r["name"], "", index)
            else:
                self.table.insert("", index, iid=r["name"], values=values, tags=(tag,))
        proof = sum(bool(r.get("proof")) for r in rows)
        listed = [r for r in rows if not r.get("proof")]
        self.count.configure(text=f"{len(listed)} of {sum(not r.get('proof') for r in self.rows)} runs shown, {sum(r['length_s'] for r in listed):.1f} s of shaking"
                             + (f", and {proof} proof run{'s' * (proof > 1)}" if proof else "")
                             + (f"   ·   whole queue: {self.left}" if self.left else ""))
        if rows and not self.table.selection():
            self.table.selection_set(rows[0]["name"])
        self.show()

    def focus(self):
        """The run whose data are shown. [REF docs/source/components/ui/run_queue.py.md]"""
        picked = self.table.selection()
        return next((r for r in self.rows if picked and r["name"] == picked[0]), None)

    def size_rows(self, r, folder):
        """Sizes of all members, cached only for the same selected input files. [REF docs/source/components/ui/run_queue.py.md]"""
        from components.ui import trial_sizes

        if self.pool is None:
            return []
        try:
            files = ("../Identity.json", "Inputs.json", "Nonlinear_RC_Config.json", "Reinforcement_Design.json", "Coupling_Beam_Strength.json")
            stamp = tuple(trial_sizes._stamp(folder / name) for name in files)
            saved, job = self.sizes.get(folder, (None, None))
            if stamp != saved:
                job = self.pool.submit(_size_summary, folder, self.outputs)
                self.sizes[folder] = stamp, job
            if not job.done():
                return [("Sizes", "All members", "being read")]
            return [("Sizes", family, f"{size}, storeys {floors} ({number})") for family, size, floors, number in job.result()]
        except _READ_ERRORS as error:
            return [("Sizes", "All members", f"not readable: {error}")]

    def show(self):
        """Fill the data list and the drawing for the selected run. [REF docs/source/components/ui/run_queue.py.md]"""
        r = self.focus()
        rows = []
        done = self.pages.get((r["layout"], r["event"], r["orientation"], r["part"]), {}) if r and not r.get("proof") else {}
        words, colour = (PROOF_WORDS, "#0b5563") if r and r.get("proof") else _queue_meaning(r, done, self.bar_sets.get(r["name"]) if r else None)
        if r and self._publication(r) == "Pending":
            words = f"GitHub publication pending. {words}"
        self.meaning.configure(text=words, foreground=colour)
        if r:
            rows = earthquake_rows(r["event"], r["orientation"], r["part"], planned=r["state"] in ("WAITING", "REMOVED")) + work_rows(self.root, r["name"])
            schedule = bar_pack.display_name(self.bar_sets.get(r["name"], "unverified"))
            rows.append(("Files", "Planned bars" if r["state"] in ("WAITING", "REMOVED") else "Installed bars", schedule))
            folder = data_folder(r.get("root", self.root), r)
            if folder:
                rows += recorded_strengths(folder, r)
                try:
                    rows += model_rows(folder)
                except _READ_ERRORS as error:
                    rows.append(("Files", "Settings", f"not readable: {error}"))
                rows += self.size_rows(r, folder)
                if r["state"] in ("WAITING", "REMOVED"):
                    rows.append(("Files", "Source", "Prepared inputs only. The run has not started."))
            elif unprepared(self.root, r):
                rows += planned_rows()
            else:
                rows += [("Concrete", "Strengths", "unverified · no matching inputs"),
                         ("Files", "Source", "Missing or mismatched run, setup, settings or completion receipt.")]
            if r["state"] == "DONE" and not r.get("proof"):
                rows += result_rows(self.pages.get((r["layout"], r["event"], r["orientation"], r["part"]), {}))
        wanted = self.group.get()
        rows = sorted((x for x in rows if wanted in (GROUPS[0], x[0])), key=lambda x: GROUPS.index(x[0]))
        if rows != getattr(self, "listed", None):                             # a refresh keeps the place in the list
            self.listed = rows
            self.data.delete(*self.data.get_children())
            for x in rows:
                self.data.insert("", "end", values=x)
        self.draw()

    def draw(self):
        """Both records over their whole length, with the calculated seconds marked. [REF docs/source/components/ui/run_queue.py.md]"""
        canvas, r = self.canvas, self.focus()
        canvas.delete("all")
        width, height = canvas.winfo_width(), canvas.winfo_height()
        if not r or width < 200 or height < 120:
            return
        pair = _pair(r["event"], r["orientation"])
        total = max(float(x["matched_end_time_s"]) for x in pair)
        start, length = peak_window.pieces(r["event"], r["orientation"])[r["part"] - 1]
        left, right, top, bottom = 58, width - 12, 26, height - 24
        at = lambda second: left + (right - left) * second / total
        try:
            reached = float(self.live.get(r["name"], {}).get("Time s", "").split("/")[0])
        except ValueError:
            reached = length if r["state"] == "DONE" else 0.
        planned = r["state"] in ("WAITING", "REMOVED")
        if planned:
            reached = 0.
        canvas.create_rectangle(at(start), top, max(at(start + length), at(start) + 2), bottom, fill="#d6e8f2", outline="")
        if reached:
            canvas.create_rectangle(at(start), top, max(at(start + reached), at(start) + 1), bottom, fill="#93c1d9", outline="")
        label = "Planned interval" if planned else "Interval"
        canvas.create_text(left, 13, anchor="w", fill="#15576b", text=f"{r['layout']} {r['event']} {r['orientation']} · Part {r['part']} · {label} {start:g} to {start + length:g} s of {total:.1f} s"
                           + (f", done to {start + reached:.2f} s" if reached else ""))
        records = None
        try:
            records = _waveforms(self.outputs, r, pair)
        except _READ_ERRORS as error:
            reason = "Missing input file" if isinstance(error, FileNotFoundError) else "Check the interval and record identities"
            canvas.create_text((left + right) / 2, (top + bottom) / 2, fill="#435a66", text=f"Preview unavailable · {reason}")
        lane = (bottom - top) / 2
        for k, (name, x) in enumerate(zip("XY", pair)):
            middle, peak = top + lane * (k + .5), float(x["matched_pga_g"])
            canvas.create_line(left, middle, right, middle, fill="#c9d6dc")
            canvas.create_text(6, middle - 7, anchor="w", fill="#1d3a46", text=name, font=("Segoe UI", 10, "bold"))
            canvas.create_text(6, middle + 8, anchor="w", fill="#435a66", text=f"±{peak:.2f} g", font=("Segoe UI", 8))
            if records and records[k]:
                step = float(x["matched_dt_s"])
                pieces = envelope(records[k], max(int(at(len(records[k]) * step) - left), 1))
                span = len(records[k]) * step / len(pieces)
                for i, (low, high) in enumerate(pieces):
                    place_x = at(i * span)
                    canvas.create_line(place_x, middle - high / peak * lane * .45, place_x, middle - low / peak * lane * .45 + 1, fill="#15576b")
        for k in range(6):
            canvas.create_text(at(total * k / 5), bottom + 11, fill="#435a66", text=f"{total * k / 5:.0f} s", font=("Segoe UI", 8), anchor="w" if k == 0 else "e" if k == 5 else "center")
