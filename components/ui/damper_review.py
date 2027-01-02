"""Damped layouts in the Live trials window. [REF docs/source/components/ui/damper_review.py.md]"""
import csv
import hashlib
import json
import math
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path
from tkinter import font, ttk

from components.ui import plate_comparison, size_results, table_filters, trial_review, trial_t3_reports as t3

_LEVELS = (("M2", "13"), ("M4", "13"), ("M6", "13"), ("M6", "25"))
_LAYOUTS = ("M2", "M4", "M6")
_FAMILIES = ("Beam", "Column", "Joint", "Shear wall", "Steel plate", "Coupling beam", "Brace", "FVD")
_VIEWS = {"Trial 1 · Sizes": "assignment", "Trial 1 · Elastic": "elastic",
          "Trial 1 · Governing": "governing", "P36 · NLTHA": "nonlinear"}
_ERRORS = (OSError, ValueError, KeyError, TypeError, csv.Error)


def _index(folder):
    reports = next(p for p in folder.parents if p.name == "REPORTS")
    entries = {}
    with (reports / "INDEX.csv").open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            path = reports / row["file"]
            if path.parent == folder:
                if path.name in entries:
                    raise ValueError(f"Duplicate report entry for {path.name}")
                entries[path.name] = row["sha256"]
    return entries


def _read(folder):
    entries = _index(folder)
    summary = {}
    for row in plate_comparison._verified(folder / "Summary.csv", entries["Summary.csv"]):
        key = row["layout"], (row["level"] or "").removeprefix("S")
        if key in summary or key not in _LEVELS:
            raise ValueError(f"Unexpected or duplicate damper level {key}")
        for field in ("cd", "alpha", "K_kN_m", "windows", "devices", "braces", "force_kN", "travel_mm",
                      "force_check_kN", "travel_check_mm", "speed_m_s", "work_kJ"):
            if row[field] == "" and field in ("speed_m_s", "work_kJ"):
                continue
            x = float(row[field])
            if (not math.isfinite(x) or x < 0 or
                    x == 0 and field in ("cd", "alpha", "K_kN_m", "windows", "devices") or
                    field in ("windows", "devices", "braces") and not x.is_integer()):
                raise ValueError(f"Invalid {field} for {key}")
        summary[key] = row
    if len(summary) != len(_LEVELS):
        raise ValueError("Expected M2 and M4 at 13 and M6 at both 13 and 25")
    if any(float(summary["M6", "13"][k]) != float(summary["M6", "25"][k]) for k in ("cd", "alpha")):
        raise ValueError("M6 requires the same Cd and α at both levels")
    if "Reduced.csv" in entries:
        reduced = {}
        for row in plate_comparison._verified(folder / "Reduced.csv", entries["Reduced.csv"]):
            m = row["layout"]
            if m not in _LAYOUTS or float(row["cd"]) != float(summary[m, "13"]["cd"]):
                continue
            if m in reduced or int(row["runs"]) != 48 or int(row["records"]) != 8:
                raise ValueError("Duplicate or incomplete reduced model results")
            reduced[m] = f"{row['event']} {row['orientation']}"
        if set(reduced) != set(_LAYOUTS):
            raise ValueError("Missing full-motion study")
        for (m, _), item in summary.items():
            item["reduced_driver"] = reduced[m]
    members = {family: {} for family in _FAMILIES}
    for row in plate_comparison._verified(folder / "Members.csv", entries["Members.csv"]):
        family, layout = row["family"], row["layout"]
        if family not in members or layout in members[family] or layout not in _LAYOUTS:
            raise ValueError(f"Unexpected or duplicate member entry for {layout} {family}")
        members[family][layout] = {k: row[k] or "Missing" for k in _VIEWS.values()}
    return [summary[key] for key in _LEVELS], members


def _demand_rows(summary):
    def factored(value, limit):
        x = float(value)
        if x > limit:
            return f"{x:,.2f}  OVER" if round(x, 2) > limit else f">{limit:,.0f}  OVER"
        return f"{x:,.2f}"

    def values(row):
        def peak(key, event, precision=2):
            if not row[key]:
                return "Missing"
            value = f"{float(row[key]):,.{precision}f}"
            return f"{value}  ·  {row[event] or 'Missing'}" if event in row else value

        yield f"{row['devices']} / {row['braces']}"
        yield f"{float(row['cd']):,g}  /  {float(row['alpha']):g}  /  {float(row['K_kN_m']):,.0f}"
        yield row["windows"]
        yield peak("force_kN", "force_event")
        yield factored(row["force_check_kN"], 3000)
        yield peak("travel_mm", "travel_event")
        yield factored(row["travel_check_mm"], 125)
        yield peak("speed_m_s", "speed_event", 4)
        yield peak("work_kJ", "work_event")
        yield row["trial_status"] or "Missing"

    labels = ("Devices / braces", "Cd / α / K (kN/m)", "P36 windows",
              "Peak force (kN) · event", "Factored vs 3,000 kN", "Peak travel (mm) · event",
              "Factored vs ±125 mm", "Terminal speed (m/s)", "Est. dashpot work (kJ)", "Trial at publication")
    yield from zip(labels, *(values(row) for row in summary), strict=True)
    if all("reduced_driver" in r for r in summary):
        yield ("Full record · peak piston speed¹", *(r["reduced_driver"] for r in summary))


def _member_rows(members, view):
    for family, group in members.items():
        yield (family, *(group.get(m, {}).get(view, "Missing") for m in _LAYOUTS))


def _trial_evidence(folder):
    """Read the isolated sweep and the completed M2 check separately."""
    entries = _index(folder)

    def load(name):
        return list(plate_comparison._verified(folder / name, entries[name]))

    sizing = load("Sizing.csv")
    by_key = {(r["layout"], r["level"], r["Cd"]): r for r in sizing}
    if len(sizing) != 12 or set(by_key) != {(*p, c) for p in _LEVELS for c in ("4800", "5200", "5800")}:
        raise ValueError("Expected one row per level and coefficient")
    refined = folder.parent / "REVIEW_51"
    if refined.is_dir():
        file = "DamperEnvelope.csv"
        records = [r for r in plate_comparison._verified(refined / file, _index(refined)[file])
                   if r["source"] == "T1 full"]
        keys = [(r["layout"], r["level"], r["cd"]) for r in records]
        if len(keys) != 4 or set(keys) != {(*p, "5200") for p in _LEVELS}:
            raise ValueError("Missing or repeated level in refined T1 results")
        for key, item in zip(keys, records, strict=True):
            # Preserve the source rows so a refined value cannot mask a bad original margin.
            row = by_key[key] = dict(by_key[key])
            for field, peak, event in (("force_kN", "force_kN", "force_event"),
                                       ("piston_mm", "stroke_mm", "stroke_event"),
                                       ("speed_m_s", "speed_m_s", "speed_event"),
                                       ("work_kJ", "work_kJ", "work_event")):
                if float(item[peak]) < float(row[field]) - 1e-7 or not item[event]:
                    raise ValueError("Refined envelope lost an original peak")
                row[field], row[field + "_motion"] = item[peak], item[event]
            for field in ("force_check_kN", "travel_check_mm"):
                row[field] = item[field]
    for r in [*sizing, *by_key.values()]:
        for k in ("force_kN", "piston_mm", "speed_m_s", "work_kJ", "force_check_kN", "travel_check_mm"):
            if not math.isfinite(float(r[k])) or float(r[k]) <= 0:
                raise ValueError("Invalid full-record peak")
        force = max(float(r["force_kN"]), 1.15 * float(r["Cd"]) * (1.30 * float(r["speed_m_s"])) ** .4)
        if not (math.isclose(force, float(r["force_check_kN"])) and
                math.isclose(10 + 1.30 * float(r["piston_mm"]), float(r["travel_check_mm"]))):
            raise ValueError("Inconsistent damper margins")
    actual, = load("Actual.csv")
    if (actual["layout"], actual["level"], actual["event"], actual["axis"], actual["legs"],
            actual["states"], float(actual["seconds"])) != ("M2", "13", "Loma Prieta", "XY", "20", "2249", 5.5):
        raise ValueError("Unexpected NLTHA evidence")
    checks = load("MemberChecks.csv")
    items = {r["key"]: r for r in checks}
    if len(items) != len(checks) or len(items) != 46:
        raise ValueError("Missing or duplicate M2 check")
    for k, c in (("force_check_kN", "damper_force"), ("travel_check_mm", "damper_stroke")):
        if not math.isclose(float(actual[k]), float(items[c]["demand"])):
            raise ValueError("Conflicting M2 peaks")
    return by_key, actual, items


def _t1_rows(evidence, cd):
    sizing, actual, _ = evidence
    def level(key):
        r = sizing[(*key, cd)]
        def checked(field, limit):
            return f"{float(r[field]):,.2f}" + (" OVER" if float(r[field]) > limit else "")
        def driver(k, digits):
            return f"{float(r[k]):,.{digits}f} · {r[k + '_motion']}"
        yield f"20 / {0 if key[0]=='M2' else 36}"
        yield f"{int(cd):,} / 0.4 / 362,478"
        yield driver("force_kN", 1)
        yield driver("speed_m_s", 4)
        yield checked("force_check_kN", 3000)
        yield driver("piston_mm", 2)
        yield checked("travel_check_mm", 125)
        yield driver("work_kJ", 1)
        yield f"{float(r['drift_pct']):.4f}%"
        if cd != "5200":
            yield "No NLTHA"
        elif key[0] == "M2":
            yield f"{float(actual['force_check_kN']):,.1f} kN / {float(actual['travel_check_mm']):.2f} mm"
        else:
            yield "Pending"
    labels = ("Devices / braces", "Cd / α / K (kN/m)", "Peak force (kN)", "Piston speed (m/s)",
              "Force check vs 3,000 kN", "Piston stroke (mm)", "Stroke check vs ±125 mm",
              "Peak leg work (kJ)", "Nominal drift · layout", "NLTHA · Loma XY · checks")
    yield from zip(labels, *(level(k) for k in _LEVELS), strict=True)


def _trial_members(items):
    specs = {
        "Beam": ("beam_shear_torsion", "V+T", "beam_yield", "yield"),
        "Column": ("column_shear", "Shear", "column_pmm_sample", "PMM*"),
        "Shear wall": ("wall_shear_pier", "Pier", "signed_net_RC_stress", "RC"),
        "Steel plate": ("signed_plate_shear", "Shear", "signed_plate_NMV", "N–M–V"),
        "Coupling beam": ("coupling_turn", "Rotation", "coupling_design_ref", "diagonal"),
        "FVD": ("damper_force", "Force", "damper_stroke", "travel"),
    }
    for family in _FAMILIES:
        if family in specs:
            key, label, other, desc = specs[family]
            a, b = items[key], items[other]
            ref = " ref" if b["role"] == "Comparison" else ""
            alert = " OVER" if "OVER" in (a["status"], b["status"]) else ""
            text = f"{label} {float(a['ratio']):.4f} · {desc}{ref} {float(b['ratio']):.4f}{alert}"
        else:
            text = "Absent" if family == "Brace" else "Missing"
        yield family, text, "Pending", "Pending"


def _activity(root, rows):
    # Take active status from Studio's existing worker checks. Queue.json can outlive its process.
    active = []
    for case, row in rows:
        state = row["Status"]
        if case not in _LAYOUTS or state in ("Interval done", "Full record"):
            continue
        trial = "T3 critical" if row.get("T3") else "T1 critical" if row.get("Critical") else "Final sizes" if row.get("Final") else "T1 common"
        label = f"{case} {trial} · {row['Pair']} {row['Dir']} · {state.lower()}"
        if state in ("RUNNING", "Ended early"):
            if row.get("Time s"):
                label += f" · {row['Time s']} s"
            if state == "Ended early":
                label += " · incomplete, excluded"
            elif row.get("FVD kN") and row.get("Stroke mm"):
                label += f" · partial peaks {row['FVD kN']} kN / {row['Stroke mm']} mm"
        active.append(label)
    try:
        jobs = json.loads((root / "Queue.json").read_bytes())["runs"]
        waiting = {r["layout"] for r in jobs if r["state"] == "WAITING"}
        pending = ", ".join(m for m in _LAYOUTS if m in waiting)
        if pending:
            status = "new starts held" if (root / "PAUSE_STARTS").is_file() else "waiting"
            active.append(f"{'Final sizes' if root.parent.name == 'T3' else 'T1 common'} · {status} · {pending}")
    except _ERRORS:
        active.append("Common queue unavailable")
    return "    |    ".join(active) or "No active damped interval"


def _table(box, headings, height):
    frame = ttk.Frame(box)
    grid = ttk.Treeview(frame, columns=headings, show="headings", height=height, selectmode="browse")
    for heading in headings:
        grid.heading(heading, text=heading)
    for tag, bg, fg in (("over", "#fbd9d4", "#782717"), ("missing", "#fff0cb", "#75400c"),
                        ("stripe", "#ecf4f8", "#163746"), ("plain", "#ffffff", "#163746")):
        grid.tag_configure(tag, background=bg, foreground=fg)
    for side, axis, view in (("bottom", "x", grid.xview), ("right", "y", grid.yview)):
        scroll = ttk.Scrollbar(frame, orient="horizontal" if axis == "x" else "vertical", command=view)
        scroll.pack(side=side, fill=axis)
        grid.configure(**{axis + "scrollcommand": scroll.set})
    grid.pack(fill="both", expand=True)
    return frame, grid


def _fill(grid, rows, keys=None):
    rows = list(rows)
    grid.delete(*grid.get_children())
    measure = font.nametofont("TkDefaultFont", root=grid).measure
    for i, heading in enumerate(grid["columns"]):
        width = max(measure(v) for v in [heading, *(row[i] for row in rows)]) + 26
        grid.column(heading, width=width, minwidth=width, anchor="center" if i and heading != "Code or source" else "w", stretch=bool(i))
    for n, row in enumerate(rows):
        tag = "stripe" if n % 2 else "plain"
        if "Missing" in row:
            tag = "missing"
        if any(str(v).endswith(" OVER") for v in row):
            tag = "over"
        grid.insert("", "end", iid=keys[n] if keys else None, values=row, tags=(tag,))
    grid.xview_moveto(0)


_FINISHED = ("Interval done", "Full record", "Trial (partial)")


def _review_rows(root, states, *, current=False):
    """Use the same indexed checks and local receipt matching as the individual review."""
    # The isolated T3 office files are generated locally, independently of the report index.
    for folder, state in states.items():
        if state not in _FINISHED or not t3.applies(folder):
            continue
        layout, _, suffix = folder.name.partition("_")
        motion = suffix.partition("_ULS_")[0].replace("_", " ").replace("-", " ")
        name = (f"{layout} {t3.PLACES[folder.parents[2].name]}", motion)
        try:
            local = t3.read(folder)
            plate = next((r["ratio"] for r in local["rows"] if r.get("key") == "plate_use"), "—")
            status = trial_review.short(local["rows"]) if local["screens"] else local["summary"]
            yield (*name, status, *(str(local[k]) for k in ("screens", "over", "refs", "gaps")), plate, "—")
        except t3.Pending as exc:
            yield (*name, str(exc), *("—",) * 6)
        except trial_review._ERRORS:
            yield (*name, "Check T3 report", *("—",) * 6)
    entries = (trial_review._current_sources(root) if current else trial_review._sources(root)).values()
    for item in sorted(entries, key=lambda r: ("closed" not in r, r["layout"], r["event"], r["axis"])):
        variant = item["variant"] if "closed" in item else item["study"]
        name = (f"{item['layout']} {variant}", f"{item['event']} {item['axis']}")
        local = [p for p in states if p.parent.name == item["job"] and p.name == item["run"]]
        status = "Indexed"
        if local:
            matches = [p for p in local if states[p] in _FINISHED and not (p / "Failed.json").exists()
                       and trial_review._matches({"folder": p}, item)]
            if len(matches) != 1:
                yield (*name, "Check receipt", *("—",) * 6)
                continue
            status = "Reviewed"
        checks, column = trial_review._checks(root, item)
        counts = Counter(row["status"] for row in checks)
        if column is None:
            plate, pmm, gaps = item["plate"], item["pmm"], item["gaps"]
        else:
            # The earlier Kocaeli inventory reports PMM separately and has no gap count.
            plate, = [r["ratio"] for r in checks if r["member"] == "Steel plate"
                      and r["check"] == "Concurrent N, M and V"]
            pmm, gaps = column["peak_PMM"], "—"
        if not all(math.isfinite(float(x)) and float(x) >= 0 for x in (plate, pmm)):
            raise ValueError("Invalid plate or column reference")
        yield (*name, status, str(counts["WITHIN"] + counts["OVER"]), str(counts["OVER"]),
               str(counts["REVIEW"]), gaps, f"{float(plate):.5f}", f"{float(pmm):.5f}")


def _review_status(rows, states):
    """Keep active critical tests separate from reviewed intervals and held queue starts."""
    from components.ui.studio_damped_nltha import ACTIVE

    reviewed = sum(row[2] == "Reviewed" for row in rows)
    indexed = sum(row[2] == "Indexed" for row in rows)
    local = sum(row[2].startswith("Local · rounded") for row in rows)
    complete = sum(s in _FINISHED for s in states.values())
    active = [p for p, s in states.items() if s in ACTIVE]
    critical = sum(p.parents[2].match("OutriggerBeams/T1/Critical") or
                   p.parents[2].match("OutriggerBeams/T3/Critical") for p in active)
    paused = sum(s in ("PAUSED LIVE", "PAUSE REQUESTED") for s in states.values())
    interrupted = sum(s == "Ended early" for s in states.values())
    other = len(states) - complete - len(active) - paused - interrupted
    parts = [f"{reviewed} of {complete} completed intervals reviewed", f"{len(active)} running"]
    if critical:
        parts[-1] += f" ({critical} critical test{'s' if critical != 1 else ''})"
    for count, label in ((local, "T3 local summaries"), (interrupted, "ended early · no review"), (paused, "paused or pausing"),
                         (other, "other states"), (indexed, "indexed only")):
        if count:
            parts.append(f"{count} {label}")
    return "   ·   ".join(parts)


def _interaction_rows(folder, states=None):
    """Compare alternatives and the available response without updating the installed schedule."""
    pins = _index(folder)

    def read(file):
        return list(plate_comparison._verified(folder / file, pins[file]))

    plates = read("WallOptions.csv")
    ends = read("CommonEnds.csv")
    inventory = read("Coverage.csv")
    cells = {(r["layout"], r["family"]): r for r in inventory}
    if len(inventory) != 24 or len(cells) != 24 or len(plates) != 24 or len(ends) != 48:
        raise ValueError("Incorrect member coverage")
    actions, levels = [], []
    for name, label in (("T1", "Installed 55 / 55 / 36"), ("75-60", "75 / 60 / 36"),
                        ("75-65-S6x40", "75 / 65 / 40")):
        matches = [p for p in plates if p["option"] == name]
        if len(matches) != 4 or {p["layout"] for p in matches} != {"M0", "M1", "M2", "M3"}:
            raise ValueError("Incomplete plate comparison")
        m2, = [p for p in matches if p["layout"] == "M2"]
        actions.append(("Plate · " + label, f"{float(m2['ref_345']):.5f}",
                        f"{max(float(p['ref_345']) for p in matches):.5f}",
                        f"{max(float(p['ref_335_plus5pct']) for p in matches):.5f}",
                        f"+{float(m2['net_added_kN']):.1f} kN"))
    for col in ("193", "199"):
        for count in ("20", "24", "28"):
            group = [r for r in ends if r["column"] == col and r["bars"] == count]
            if {(r["layout"], r["end"]) for r in group} != {(f"M{i}", e) for i in range(4) for e in "IJ"}:
                raise ValueError("Missing or duplicate column end")
            actions.append((f"Column {col} · {count}Ø36",
                            f"{max(float(x['sample_max']) for x in group if x['layout']=='M2'):.5f}",
                            f"{max(float(x['sample_max']) for x in group):.5f}", "—",
                            f"Bound {max(float(x['upper_bound']) for x in group):.5f}"))
    for family in _FAMILIES:
        row = [family]
        for layout in _LAYOUTS:
            item = cells[layout, family]
            elastic = f"{float(item['elastic_max']):.5f}" if item["elastic_max"] else "—"
            nl = f"{float(item['screen_max']):.5f}" if item["screen_max"] else "No NLTHA"
            if layout == "M2" and family == "Brace":
                row.append("Absent")
            else:
                row.append(f"{elastic}  /  {nl}" if family != "Joint" else f"{elastic}  /  No joint data")
        levels.append(row)
    evidence = list(_review_rows(folder.parent, states or {}, current=states is not None))
    if not evidence:
        raise ValueError("No verified intervals")
    return evidence, actions, levels


def _sizing52(folder):
    """Read only indexed results, including the nine fixed-action wall comparisons."""
    pins = _index(folder)

    def load(name, count):
        file = name + ".csv"
        items = list(plate_comparison._verified(folder / file, pins[file]))
        if len(items) != count:
            raise ValueError(f"Incomplete {name}")
        return items

    schedule = load("Sizing52", 10)
    beams = load("BeamLevels", 25)
    walls = load("WallLevels52", 25)
    if any([int(r["storey"]) for r in rows] != list(range(1, 26)) for rows in (beams, walls)):
        raise ValueError("Missing, duplicate or unordered storey")
    if sum(int(r["checks"]) for r in beams) != 12446:
        raise ValueError("Incomplete beam coverage")
    summary = [tuple(row[key] for key in ("member", "level", "assignment", "decision", "evidence"))
               for row in schedule]
    levels = [(b["storey"], b["sizes"], b["layout"] + " · " + b["beam"] + " " + b["zone"],
               b["governs"], f"{float(b['use']):.5f}", f"{float(w['installed_mm']):g}",
               f"{float(w['ref']):.5f}", f"{float(w['grid_mm']):g}",
               f"{float(w['grid_ref']):.5f}", f"{float(w['grid_stress']):.5f}")
              for b, w in zip(beams, walls, strict=True)]
    return summary, levels


def _decision_rows(folder, number):
    """Indexed alternatives only. Never load a schedule into an analysis model."""
    name = f"Decision{number}.csv"
    rows = list(plate_comparison._verified(folder / name, _index(folder)[name]))
    fields = ("member", "level", "option", "check", "status")
    if any(not (r[key] or "").strip() for r in rows for key in ("id", *fields)):
        raise ValueError("Missing size evidence")
    return tuple(r["id"].strip() for r in rows), [tuple(r[key] for key in fields) for r in rows]


def _limits53(folder):
    ids, rows = _decision_rows(folder, 53)
    expected = ("C1", "C2", "C3", "C4", "B1", "B2", "B3", "R1", "R2", "H1", "H2", "W1", "W2", "F1")
    if ids != expected:
        raise ValueError("Missing, duplicate or unordered size decision")
    return rows


def _limits54(folder):
    ids, rows = _decision_rows(folder, 54)
    if ids != ("C1", "C2", "C3", "C4", "B1", "R1", "R2", "H1", "H2", "W1", "W2", "F1"):
        raise ValueError("Missing, duplicate or unordered size decision")
    return rows


_TAGS55 = {"EXCEEDS": "over", "HOLD": "over", "OPEN": "missing", "LIMIT": "missing",
           "CONCEPT": "missing", "SCREEN": None}


def _saved_limits(folder, number):
    ids, rows = _decision_rows(folder, number)
    if ids != ("C1", "C2", "C3", "C4", "B1", "R1", "R2", "H1", "H2", "W1", "W2", "F1", "D1"):
        raise ValueError("Missing, duplicate or unordered size decision")
    if any(row[-1] not in _TAGS55 for row in rows):
        raise ValueError(f"Unknown Review {number} decision")
    return rows


def _limits55(folder):
    return _saved_limits(folder, 55)


def _limits56(folder):
    return _saved_limits(folder, 56)


def _limits57(folder):
    return _saved_limits(folder, 57)


_SIZING_READERS = {57: _limits57, 56: _limits56, 55: _limits55, 54: _limits54, 53: _limits53}
LATEST_SIZING_REVIEW = max(_SIZING_READERS)
_SIZING_NOTICE = (
    "Trial 3 uses M45 (36 MPa unconfined)   ·   Assumed conversion 0.80 × 45 MPa cube   ·   Cube strength limit is 50 MPa.\n"
    "M50 would give 40 MPa before confinement. Confined peaks apply inside effective hoops only. M65 and M70 estimates are superseded.\n"
    "Trial 3 elastic results are separate from checks using earlier nonlinear forces."
)


def _installed_peaks(folder):
    """Read the installed Trial 3 confinement ranges from the sealed review table."""
    name = "UniformGrade61.csv"
    rows = plate_comparison._verified(folder / name, _index(folder)[name])
    if sorted(r["layout"] for r in rows) != [f"M{i}" for i in range(7)]:
        raise ValueError("Incomplete Trial 3 layouts")
    for row in rows:
        if (row["cube_grade"] != "M45" or row["grade_exceptions"] != "0"
                or row["confined_beam_segments"] != row["beam_segments"] or row["confined_columns"] != row["columns"]
                or row["restrained_boundary_shells"] != "1150" or len(row["installed_XY_sha256"]) != 64):
            raise ValueError("Check installed Trial 3 cores")
    labels = ["Trial 3 M0–M6", "Confined peaks (MPa)"]
    for key, label in (("beam", "Beam core"), ("column", "Column core"), ("wall_end", "Wall end")):
        values = [(float(row[key+"_fcc_min_MPa"]), float(row[key+"_fcc_max_MPa"])) for row in rows]
        if not all(36 < lo <= hi < math.inf for lo, hi in values):
            raise ValueError("Invalid confined peak")
        labels.append(f"{label} {min(lo for lo, _ in values):.2f}–{max(hi for _, hi in values):.2f}")
    return "   ·   ".join(labels)


def _final_sizes(folder):
    """The final member list and all storeys side by side, from the indexed tables. [REF docs/source/components/ui/damper_review.py.md]"""
    pins = _index(folder)
    sizes, beams, columns, walls = (plate_comparison._verified(folder / f"{n}.csv", pins[f"{n}.csv"])
                                    for n in ("Final_Sizes", "Beams_By_Storey", "Columns_By_Storey", "Walls_By_Storey"))
    if any([int(r["storey"]) for r in rows] != list(range(1, 26)) for rows in (beams, columns, walls)):
        raise ValueError("Missing, duplicate or unordered storey")
    def use(v):
        if not v:
            return "—"
        number = float(v)
        return f"{number:.6f}" if abs(number - 1) <= 0.0005 else f"{number:.3f}"
    summary = []
    for row in sizes:
        r = row.copy()
        if r["member"] == "Beam, cap truss floor" and r["linear"].startswith("1.000 ("):
            roof = beams[-1]
            case = r["linear"][7:-1]
            if case not in {f"M{i}" for i in range(7)} or roof[case] != roof["largest"] or f"{float(roof[case]):.3f}" != "1.000":
                raise ValueError("Cap truss summary disagrees with storey 25")
            r["linear"] = f"{use(roof['largest'])} ({case})"
        if r["member"] == "Shear wall" and r["state"] == "Checked":
            r["state"] = "Sampled residual includes jamb links. See Review 61."
        summary.append(tuple(r[k] for k in ("member", "storeys", "size_mm", "number", "material", "linear", "nonlinear", "state")))
    levels = [(b["storey"], b["sizes"], f"{b['beam']} {b['zone']}, {b['governs']}", use(b["largest"]), use(b["nonlinear"]),
               b["nonlinear_run"], c["bars"], use(c["largest"]), use(c["joint"]), w["plate_mm"], f"{w['web']} / {w['horizontal']}", w["ends"], w["diagonals"], use(w["largest"]),
               use(w["plate_shear"]), use(w["plate_reference"]))
              for b, c, w in zip(beams, columns, walls, strict=True)]
    return summary, levels


def _final_model(outputs, layout, kind):
    """The file of one layout with the final sizes: a Studio model, or the IFC file for Revit. [REF docs/source/components/ui/damper_review.py.md]"""
    if not outputs:
        raise FileNotFoundError("The outputs folder is not known")
    base = Path(outputs, "OutriggerBeams", "T3")
    path = {"OpenSeesPy Studio": base / "Studios" / f"Beam_{layout}_OpenSeesPy.osmodel",
            "OpenSees Studio": base / "Studios" / f"Beam_{layout}_Tcl.ospj",
            "Revit": base / "Revit" / f"T3_{layout}.ifc",
            "Revit · member data": base / "Revit" / "Member_data" / f"T3_{layout}_data.ifc"}[kind]
    if not path.is_file():
        raise FileNotFoundError(f"{path.name} is missing")
    return path


class ReviewPanel:
    """PASS or FAIL of every finished run with the sizes of today, and the members of the chosen run. [REF docs/source/components/ui/damper_review.py.md]"""

    RUNS = ("Layout", "Earthquake", "Direction", "Result", "Highest D/C", "Governing member", "Storey", "Bars")
    MEMBERS = ("Member", "D/C", "Result", "What is checked", "Storey", "Code or source")
    FILTERS = "Layout", "Earthquake", "Direction", "Result", "Bars"
    COLOURS = {"PASS": "#157347", "FAIL": "#b42318", "": "#09576b"}
    NOTE = "D/C ≤ 1 applies to the stated check. Open NLTHA acceptance for transfer, cover, device and full-record requirements."

    def __init__(self, book, outputs=None):
        self.book, self.folder, self.outputs = book, trial_review._report_root() / "T1_INTERACTION", outputs
        self.box = ttk.Frame(book, padding=6)
        self.runs = self.version = self.data = None
        self.states, self.found = {}, []
        self.opener = None                                                     # the monitor opens every check of one run
        book.bind("<<NotebookTabChanged>>", lambda e: self.follow(self.states), add="+")

    def _build(self):
        self.verdict = ttk.Label(self.box, font=("Segoe UI", 13, "bold"), wraplength=1270)
        self.verdict.pack(anchor="w", pady=(2, 0))
        self.status = ttk.Label(self.box, foreground="#09576b", wraplength=1400)
        self.status.pack(anchor="w", pady=(0, 6))
        bar = ttk.Frame(self.box)
        bar.pack(fill="x", pady=(0, 6))
        for text, work in (("All checks of this run", self.checks), ("Excel", lambda: self._report("xlsx")), ("Word", lambda: self._report("docx")), ("Final sizes", self._final)):
            ttk.Button(bar, text=text, command=work).pack(side="left", padx=(0, 4))
        ttk.Button(bar, text="Earlier trials", command=self._earlier).pack(side="right")
        self.filters = table_filters.Filters(bar, self.FILTERS, self.fill)
        self.filters.box.pack(side="left", padx=(12, 0))
        self.note, self.awaited = ttk.Label(self.box, foreground="#8d4100", wraplength=1400), None
        halves = ttk.Panedwindow(self.box, orient="horizontal")
        halves.pack(fill="both", expand=True)
        self.halves = halves
        made = []
        for titles, text in ((self.RUNS, "1   Choose a finished run"), (self.MEMBERS, "")):
            side = ttk.Frame(halves)
            halves.add(side, weight=1)
            head = ttk.Label(side, text=text, font=("Segoe UI", 10, "bold"), foreground="#09576b")
            head.pack(anchor="w", pady=3)
            frame, grid = _table(side, titles, 18)
            frame.pack(fill="both", expand=True, padx=(0, 8))
            for tag, back, ink in (("pass", "#e7f6ec", "#14532d"), ("fail", "#fbd9d4", "#782717"), ("open", "#eef2f4", "#34505c")):
                grid.tag_configure(tag, background=back, foreground=ink)
            made += head, grid
        _, self.runs, self.chosen, self.members = made
        self.runs.bind("<<TreeviewSelect>>", lambda e: self.choose())
        self.runs.bind("<Double-1>", lambda e: self.runs.identify_row(e.y) and self.checks())

    @staticmethod
    def _show(grid, rows, results, keys=None):
        """Fill a table and colour each line by its result."""
        _fill(grid, rows, keys)
        for key, result in zip(grid.get_children(), results, strict=True):
            grid.item(key, tags=({"PASS": "pass", "FAIL": "fail"}.get(result, "open"),))

    def choose(self):
        """Show the members of the run that is marked. [REF docs/source/components/ui/damper_review.py.md]"""
        run = next(iter(self.runs.selection()), None)
        rows = size_results.members_of(self.data, run) if run else []
        name = " ".join(self.runs.item(run, "values")[:3]) if run else ""
        self.chosen.configure(text=f"2   Members in {name}" if run else "2   Members")
        self._show(self.members, rows, [r[2] for r in rows])

    def run(self):
        """The marked run, or None. [REF docs/source/components/ui/damper_review.py.md]"""
        return next(iter(self.runs.selection()), None) if self.runs else None

    def checks(self):
        """Open every check of the marked run. [REF docs/source/components/ui/damper_review.py.md]"""
        run = self.run()
        if run and self.opener:
            self.opener(run)

    def say(self, text):
        """One line above the tables, or none. [REF docs/source/components/ui/damper_review.py.md]"""
        self.note.configure(text=text)
        if text:
            self.note.pack(anchor="w", pady=(0, 4), before=self.halves)
        else:
            self.note.pack_forget()

    def show_earthquake(self, layout, event, direction, state, part=1):
        """Show the finished runs of one earthquake, for a run that has no checks yet. ``state`` is the rest of the sentence about that run. [REF docs/source/components/ui/damper_review.py.md]"""
        if self.runs is None:
            self.refresh(size_results.folder(self.outputs or ""))
        mine = [r for r in self.found if r["event"] == event]
        self.filters.choose(**dict.fromkeys(self.FILTERS, table_filters.ALL) | dict(Earthquake=event if mine else table_filters.ALL))
        best = max(mine, key=lambda r: (r["layout"] == layout, r["direction"] == direction), default=None)
        if best:
            self.runs.selection_set(best["run"])
            self.runs.see(best["run"])
        self.awaited = layout, event, direction, str(part)
        self.say(f"{layout} {event} {direction} {state} " + (f"Below are the reviewed {event} runs." if mine else f"No {event} review yet, so all reviews are shown."))

    def _report(self, kind):
        found = size_results.report_file(self.outputs, kind)
        if found:
            os.startfile(str(found))
        else:
            self.status.configure(text="The report is not written yet.")

    def _earlier(self):
        """The closed trials of other sizes, apart from the building of today."""
        from tkinter import Toplevel

        win = Toplevel(self.box)
        win.title("OpenSees Studio   |   Earlier trials")
        win.geometry(f"{min(1400, int(win.winfo_screenwidth()*.92))}x{min(900, int(win.winfo_screenheight()*.85))}")
        ttk.Label(win, text="Earlier trials, kept as a record. Not the building of today.", font=("Segoe UI", 12, "bold"), foreground="#8d4100", padding=6).pack(anchor="w")
        status = ttk.Label(win, foreground="#09576b", padding=(6, 0))
        status.pack(anchor="w")
        reports = ttk.Frame(win, padding=6)
        reports.pack(fill="x")
        ttk.Button(reports, text="Sizing by storey", command=self._sizes).pack(side="left")
        for ext, label in (("docx", "Word"), ("xlsx", "Excel")):
            ttk.Button(reports, text=f"Review 52 {label}", command=lambda k=ext: self._open(k, b21=True)).pack(side="right", padx=3)
            ttk.Button(reports, text=f"Review 51 {label}", command=lambda k=ext: self._open(k, True)).pack(side="right", padx=3)
            ttk.Button(reports, text=f"Interaction {label}", command=lambda k=ext: self._open(k)).pack(side="right", padx=3)
        from components.ui import trial_gorkha                                 # it reads this module itself
        ttk.Label(win, text=trial_gorkha.progress(Path(self.outputs or "")), foreground="#09576b", padding=(6, 0)).pack(anchor="w")
        states = {p: s for p, s in self.states.items() if not t3.applies(p)}
        try:
            tables = _interaction_rows(self.folder, states)
        except _ERRORS as exc:
            status.configure(text=f"Review unavailable · {exc}")
            return
        status.configure(text=_review_status(tables[0], states))
        panes = ttk.Panedwindow(win, orient="vertical")
        panes.pack(fill="both", expand=True, padx=6, pady=(0, 6))
        for (text, titles, height), rows in zip((
            ("Finished intervals of earlier trials. Only Over counts as a failure, and a comparison above 1 is none.",
             ("Trial", "Motion", "Review", "Screens", "Over", "Comparisons > 1", "No value", "Plate comparison", "PMM sample"), 9),
            ("Loma Prieta M0–M3 with other plates   ·   Plate mm at S1 / S2 / S6. Today: 55 mm in S1 to S5 and 36 mm above. Plate at 345 MPa, no revised building response.",
             ("Option at saved forces", "M2 ratio", "Max M0–M3", "Stress case", "Weight or PMM bound"), 9),
            ("Members of Trial 1   ·   Elastic / building NLTHA. Dash means no separate ratio.", ("Family", "M2", "M4", "M6"), 8)), tables, strict=True):
            panel = ttk.Frame(panes)
            panes.add(panel, weight=height)
            ttk.Label(panel, text=text, foreground="#09576b").pack(anchor="w", pady=3)
            frame, grid = _table(panel, titles, height)
            frame.pack(fill="both", expand=True)
            _fill(grid, rows)

    def _sizes(self):
        """Show common sizes and fixed-action options without touching any control files."""
        from tkinter import Toplevel

        win = Toplevel(self.box)
        win.title("OpenSees Studio   |   Sizing by storey")
        win.geometry(f"{min(1520, int(win.winfo_screenwidth()*.95))}x{min(920, int(win.winfo_screenheight()*.85))}")
        panes = ttk.Panedwindow(win, orient="vertical")
        panes.pack(fill="both", expand=True)
        reviews = ttk.Notebook(panes)
        panes.add(reviews, weight=1)
        for number, reader in _SIZING_READERS.items():
            box = ttk.Frame(reviews)
            reviews.add(box, text=f"  Review {number}  ")
            bar = ttk.Frame(box)
            bar.pack(fill="x")
            for ext, label in (("docx", "Word"), ("xlsx", "Excel")):
                ttk.Button(bar, text=f"Review {number} {label}",
                           command=lambda k=ext, n=number: self._open(k, limits=True, revision=n)).pack(
                    side="right", padx=3)
            ttk.Label(bar, text="Columns ≤ 1,400 mm   ·   Bars ≤ Ø40   ·   Saved forces only. No changes applied.",
                      foreground="#09576b", padding=6).pack(side="left")
            ttk.Label(box, text=_SIZING_NOTICE, foreground="#8d4100", padding=4).pack(anchor="w")
            try:
                rows = reader(self.folder.parent / f"REVIEW_{number}")
            except _ERRORS as exc:
                ttk.Label(box, text=f"Review {number} unavailable · {exc}", foreground="#8d4100").pack(anchor="w")
                continue
            if number >= 55 and rows[-1][-1] == "HOLD":
                ttk.Label(bar, text=f"HOLD   ·   {rows[-1][3]}", foreground="#782717",
                          padding=4).pack(side="left")
            legend = ("Red marks EXCEEDS or HOLD. Amber marks limits, open checks or concepts. "
                      "SCREEN is a comparison at saved forces only." if number >= 55 else
                      "Options in mm   ·   Amber marks unresolved checks. The options have no matched NLTHA.")
            ttk.Label(box, text=legend, padding=4).pack(anchor="w")
            columns = ("Member", "Storeys", "Section or setting", "Saved-force comparison", "Decision")
            frame, grid = _table(box, columns, len(rows))
            frame.pack(fill="both", expand=True)
            _fill(grid, rows)
            for key, row in zip(grid.get_children(), rows, strict=True):
                tag = _TAGS55[row[-1]] if number >= 55 else "missing" if row[-1].startswith("Open") else None
                if tag:
                    grid.item(key, tags=(tag,))

        baseline = ttk.Frame(panes)
        panes.add(baseline, weight=1)
        try:
            _, levels = _sizing52(self.folder.parent / "REVIEW_52")
        except _ERRORS as exc:
            ttk.Label(baseline, text=f"Review 52 unavailable · {exc}", foreground="#8d4100").pack(anchor="w")
            return
        ttk.Label(baseline, text="Review 52 baseline   ·   M0–M6 elastic beams   ·   Nine plate intervals   ·   "
                  "Stress uses 335 MPa and 5% higher actions", padding=4).pack(anchor="w")
        columns = ("Storey", "Beam sizes (count)", "Governing zone", "Check", "Beam use", "Plate mm",
                   "Plate ref.", "Option mm", "Option ref.", "Stress ref.")
        frame, grid = _table(baseline, columns, 10)
        frame.pack(fill="both", expand=True)
        _fill(grid, levels)
        for key, row in zip(grid.get_children(), levels, strict=True):
            if any(float(row[i]) > 1 for i in (4, 6, 8, 9)):
                grid.item(key, tags=("missing",))

    def _final(self):
        """Show the final member list with the use of every storey. It reads tables only."""
        from tkinter import Toplevel

        folder = self.folder.parent / "FINAL_SIZES"
        try:
            summary, levels = _final_sizes(folder)
        except _ERRORS as exc:
            self.status.configure(text=f"Final sizes unavailable · {exc}")
            return
        win = Toplevel(self.box)
        win.title("OpenSees Studio   |   Current sizes and Trial 3 evidence   •   M0 to M6")
        win.geometry(f"{min(1560, int(win.winfo_screenwidth()*.95))}x{min(920, int(win.winfo_screenheight()*.85))}")
        bar = ttk.Frame(win, padding=6)
        bar.pack(fill="x")
        for ext, label in (("docx", "Word"), ("xlsx", "Excel")):  # Buttons first, so a long text never pushes them out.
            ttk.Button(bar, text=label, command=lambda k=ext: self._open_file(folder / f"Final_Sizes_M0-M6.{k}")).pack(side="right", padx=3)
        ttk.Label(bar, text="Current schedule   ·   28 beams on storey 13 now have six Ø16 legs at 100 mm."
                  " All seven Trial 3 models used four legs.", foreground="#09576b", wraplength=920).pack(side="left")
        evidence = ttk.Frame(win, padding=(6, 0, 6, 6))
        evidence.pack(fill="x")
        ttk.Label(evidence, text="Review 61   ·   Five XY results   ·   Four-leg NLTHA").pack(side="left")
        for name, label in (("Trial3_Review61.xlsx", "Review Excel"), ("Trial3_Review61.docx", "Review Word"),
                            ("MemberChecks61.csv", "Full precision"), ("UniformGrade61.csv", "Installed cores"),
                            ("GradeEnvelope61.csv", "M45 and M50"),
                            ("BeamSupports61.html", "Hoop diagrams")):
            ttk.Button(evidence, text=label, command=lambda n=name: self._open_file(
                folder.parent / "REVIEW_61" / n)).pack(side="left", padx=3)
        try:
            peaks = _installed_peaks(folder.parent / "REVIEW_61")
        except _ERRORS:
            peaks = "Installed core verification unavailable. Check the Review 61 table and index."
        ttk.Label(win, text=peaks, foreground="#09576b",
                  padding=(6, 0, 6, 4)).pack(anchor="w")
        ttk.Label(win, text=_SIZING_NOTICE,
                  foreground="#8d4100", padding=(6, 0, 6, 6)).pack(anchor="w")
        models = ttk.Frame(win, padding=(6, 0, 6, 6))
        models.pack(fill="x")
        ttk.Label(models, text="Trial 3 layout").pack(side="left")
        layout = ttk.Combobox(models, values=[f"M{i}" for i in range(7)], state="readonly", width=5)
        layout.set("M5")
        layout.pack(side="left", padx=6)
        notice = ttk.Label(win, text="Studio and Revit geometry are review copies. Revit member data shows the current schedule and earlier bars for comparison.",
                           padding=(6, 0, 6, 4), foreground="#09576b")
        notice.pack(anchor="w")
        for kind in ("OpenSeesPy Studio", "OpenSees Studio", "Revit", "Revit · member data"):
            ttk.Button(models, text=kind, command=lambda k=kind: self._open_model(layout.get(), k, notice)).pack(side="left", padx=(0, 3))
        panes = ttk.Panedwindow(win, orient="vertical")
        panes.pack(fill="both", expand=True)
        for title, columns, rows, height in (
            ("Final sizes in mm", ("Member", "Storeys", "Size", "Number", "Material and bars", "Linear use", "Nonlinear use", "Evidence"), summary, 12),
            ("Storey by storey   ·   Amber marks plate interaction above unity. Check strain and separate strength references.",
             ("Storey", "Beams", "Governing beam", "Beam, linear", "Beam, nonlinear", "Run", "Column bars", "Column", "Joint",
              "Plate", "Wall mesh, both faces: vertical / horizontal", "Wall ends", "Each diagonal, coupling beam", "Wall, linear", "Plate shear, nonlinear", "Plate N + M + V over real yield"), levels, 12)):
            box = ttk.Frame(panes)
            panes.add(box, weight=1)
            ttk.Label(box, text=title, padding=4).pack(anchor="w")
            frame, grid = _table(box, columns, height)
            frame.pack(fill="both", expand=True)
            _fill(grid, rows)
            if rows is levels:
                for key, row in zip(grid.get_children(), rows, strict=True):
                    if row[-1] != "—" and float(row[-1]) > 1:
                        grid.item(key, tags=("missing",))

    def _open_model(self, layout, kind, notice=None):
        """Open a Studio with the final sizes of one layout, or the folder with its Revit file. No command window."""
        try:
            path = _final_model(self.outputs, layout, kind)
            if path.suffix == ".ifc":
                os.startfile(str(path.parent))
                if notice is not None:
                    notice.configure(text=f"{path.name} · {kind} · Static review copy. Check the bar schedule of each run.")
                return
            subprocess.Popen([sys.executable, "-m", "components.ui.opensees_studio", str(path), "--detach"],
                             cwd=Path(__file__).resolve().parents[2], creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if notice is not None:
                notice.configure(text=f"{path.name} · Geometry review copy. Check the bar schedule of each run.")
        except _ERRORS as exc:
            (notice if notice is not None else self.status).configure(text=f"Model unavailable · {exc}")

    def _open_file(self, path):
        """Open a report whose bytes match the index."""
        try:
            if hashlib.sha256(path.read_bytes()).hexdigest() != _index(path.parent)[path.name]:
                raise ValueError("Changed report")
            os.startfile(str(path))
        except _ERRORS as exc:
            self.status.configure(text=f"Report unavailable · {exc}")

    def _open(self, ext, sizing=False, *, b21=False, limits=False, revision=53):
        try:
            if b21:
                os.startfile(str(trial_review._b21_report(ext)))
                return
            if limits and revision not in _SIZING_READERS:
                raise ValueError("Unknown sizing review")
        except _ERRORS as exc:
            self.status.configure(text=f"Report unavailable · {exc}")
            return
        path = self.folder.parent / "REVIEW_51" / f"Depth650_Review_51.{ext}" if sizing else self.folder / f"T1_INTERACTION.{ext}"
        if limits:
            path = self.folder.parent / f"REVIEW_{revision}" / f"Depth650_Review_{revision}.{ext}"
        ReviewPanel._open_file(self, path)

    def follow(self, states, force=False):
        """Read the results again when a run was added, never the histories of a running one. [REF docs/source/components/ui/damper_review.py.md]"""
        self.states = dict(states)
        if self.book.select() != str(self.box):
            return
        place = size_results.folder(self.outputs or "")
        files = [place / f"{n}.csv" for n in ("Response", "Checks")]
        finished = frozenset(p.parent.name for p, s in self.states.items() if s == "Interval done" and t3.applies(p))
        version = finished, place, size_results._review_stamp(place), *(f.stat().st_mtime_ns if f.is_file() else None for f in files)
        if force or self.version != version:
            self.version = version
            self.refresh(place, finished)

    def refresh(self, place, finished=frozenset()):
        """Fill both tables and keep the marked run. [REF docs/source/components/ui/damper_review.py.md]"""
        if self.runs is None:
            self._build()
        self.review_place = place
        self.data = size_results.read(place)
        rows = self.found = size_results.by_run(self.data)
        word, text = size_results.sentence(rows)
        if word == "PASS":
            self.verdict.configure(text=f"DESIGN OPEN   ·   {len(rows)} short intervals within project D/C limits", foreground="#865600")
        else:
            self.verdict.configure(text=f"{word}   ·   {text}" if word else text, foreground=self.COLOURS[word])
        more = len(finished - {r["run"] for r in rows})
        self.coverage_note = self.NOTE + (" 1 additional interval awaiting checks." if more == 1 else
                                          f" {more} additional intervals awaiting checks." if more else "")
        self.filters.offer(self._named(rows))
        self.fill(keep=True)

    @staticmethod
    def _named(rows):
        return [{"run": r, "Layout": r["layout"], "Earthquake": r["event"], "Direction": r["direction"], "Result": r["result"], "Bars": r["bars"]} for r in rows]

    def fill(self, keep=False):
        """Show the runs that fit the filters. ``keep`` leaves the sentence about a run that still has no result. [REF docs/source/components/ui/damper_review.py.md]"""
        if not keep or self.awaited in {(r["layout"], r["event"], r["direction"], str(r["part"])) for r in self.found}:
            self.say("")
        rows, kept = [r["run"] for r in self.filters.keep(self._named(self.found))], self.run()
        keys_shown = {r["run"] for r in rows}
        warning = size_results._review_notice(
            [r for r in self.data["Response"] if r["run"] in keys_shown],
            size_results._review_index(size_results._review_stamp(self.review_place)))
        self.status.configure(text=self.coverage_note + ("\nSelection · " + warning if warning else ""))
        self._show(self.runs, [(r["layout"], r["event"] + (f", part {r['part']}" if r["part"] != "1" else ""), r["direction"], r["result"],
                                "—" if r["use"] is None else f"{r['use']:.2f}", r["member"], r["storey"], table_filters.display("Bars", r["bars"])) for r in rows], [r["result"] for r in rows], [r["run"] for r in rows])
        keys = self.runs.get_children()
        if keys:
            self.runs.selection_set(kept if kept in keys else keys[0])
        self.choose()


class Dampers:
    """Show indexed results without reading any worker history. [REF docs/source/components/ui/damper_review.py.md]"""

    def __init__(self, book, queue):
        self.folder = trial_review._report_root() / "FVD_M246"
        self.book, self.queue = book, queue
        self.rows, self.members = [], {}
        self.box = ttk.Frame(book, padding=6)
        self.loaded = False
        book.bind("<<NotebookTabChanged>>", lambda e: self.follow(self.rows, True), add="+")

    def _build(self):
        bar = ttk.Frame(self.box)
        bar.pack(fill="x")
        for name, ext in (("Word", "docx"), ("Excel", "xlsx")):
            ttk.Button(bar, text=name, command=lambda s=ext: self._open(s)).pack(side="right", padx=3)
        self.basis = ttk.Combobox(bar, state="readonly", width=21,
                                 values=("T1 · Cd 5200", "T1 · Cd 4800", "T1 · Cd 5800", "P36 · earlier NLTHA"))
        self.basis.current(0)
        self.basis.pack(side="left", padx=3)
        self.basis.bind("<<ComboboxSelected>>", lambda e: self.follow(self.rows, True))
        self.live = ttk.Label(bar, foreground="#09576b", wraplength=950)
        self.live.pack(side="left", fill="x", expand=True)
        self.subtitle = ttk.Label(self.box, foreground="#09576b", wraplength=1200)
        self.subtitle.pack(anchor="w", pady=3)
        self.warning = ttk.Label(self.box, foreground="#8d4100", wraplength=1050)
        self.warning.pack(anchor="w")
        split = ttk.Panedwindow(self.box, orient="vertical")
        split.pack(fill="both", expand=True)
        top, self.peaks = _table(split, ("Device demand", *(f"{m} · Storey {z}" for m, z in _LEVELS)), 11)
        split.add(top, weight=3)
        bottom = ttk.Frame(split)
        split.add(bottom, weight=2)
        choose = ttk.Frame(bottom)
        choose.pack(fill="x", pady=5)
        ttk.Label(choose, text="Member checks", foreground="#09576b").pack(side="left")
        self.mode = ttk.Combobox(choose, state="readonly", values=("T1 · Loma XY", *tuple(_VIEWS)), width=23)
        self.mode.current(0)
        self.mode.pack(side="left", padx=10)
        self.mode.bind("<<ComboboxSelected>>", lambda e: self._show())
        ttk.Label(choose, text="*Sampled PMM · ref = comparison · T1 member checks use Cd 5,200 only.",
                  foreground="#8d4100").pack(side="left")
        frame, self.checks = _table(bottom, ("Member", *_LAYOUTS), len(_FAMILIES))
        frame.pack(fill="both", expand=True)
        self.loaded = True

    def _open(self, extension):
        folder = self.folder
        if hasattr(self, "basis") and self.basis.current() != 3:
            folder = folder.parent / "FVD_T1"
        path = folder / f"{folder.name}.{extension}"
        try:
            if hashlib.sha256(path.read_bytes()).hexdigest() != _index(folder)[path.name]:
                raise ValueError(f"Check the indexed copy of {path.name}")
            os.startfile(str(path))
        except _ERRORS as exc:
            self.warning.configure(text=f"Report unavailable · {exc}")

    def _show(self):
        if not self.members:
            return
        if self.mode.current() == 0:
            _fill(self.checks, _trial_members(self.t1[2]))
        else:
            _fill(self.checks, _member_rows(self.members, _VIEWS[self.mode.get()]))

    def show_checks(self):
        """Handle the monitor's member button. [REF docs/source/components/ui/damper_review.py.md]"""
        self.follow(self.rows)
        self.mode.current(0)
        self._show()

    def follow(self, rows, force=False):
        """Refresh only the selected view, reloading reports on demand. [REF docs/source/components/ui/damper_review.py.md]"""
        self.rows = rows
        if self.book.select() != str(self.box):
            return
        if not self.loaded:
            self._build()
            force = True
        self.live.configure(text=_activity(self.queue, rows))
        if force:
            try:
                summary, self.members = _read(self.folder)
                self.t1 = _trial_evidence(self.folder.parent / "FVD_T1")
                summary[0]["trial_status"] = "Loma XY · 5.50 s done"
                if self.basis.current() == 3:
                    self.subtitle.configure(text="Earlier P36 short intervals · ¹ Earlier elastic frame and nonlinear dampers")
                    _fill(self.peaks, _demand_rows(summary))
                else:
                    self.subtitle.configure(text="T1 · 96 elastic modes with nonlinear devices · 8 pairs × 2 directions × 3 factors · "
                                             "The last row uses building terminal travel. See Member review for Review 51.")
                    _fill(self.peaks, _t1_rows(self.t1, self.basis.get().split()[-1]))
                self._show()
                self.warning.configure(text="M2 Loma XY · 23 screen entries within · 11 comparisons above one · "
                                       "4 gaps · No M4 or M6 building NLTHA in this review.")
            except _ERRORS as exc:
                self.members = {}
                for table in (self.peaks, self.checks):
                    table.delete(*table.get_children())
                self.warning.configure(text=f"Damper review unavailable · {exc}")
