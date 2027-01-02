"""Tab of the run form: drift, top movement, base shear and the use of every member, run by run, and what they mean for the sizes.

The tab only reads. ``size_report.py`` writes the tables, and the publisher of the queue calls it after every finished run.
A use of 1 is the limit. Gravity, ESM and MRSM use the design strengths, NLTHA the real strength of steel and confined concrete.

[REF NBC105-2025 §5.5.3, printed p. 37, §9.3, printed pp. 45-48] [REF docs/source/components/ui/size_results.py.md]
"""
from __future__ import annotations

from collections import Counter, defaultdict
import csv
from functools import lru_cache
import json
import math
import os
from pathlib import Path
import re
from zipfile import BadZipFile, ZipFile

from components.nonlinear_time_history import layout_effects
from components.ui import layout_comparison, table_filters
from components.validation import check_sources

ROOT = Path(__file__).resolve().parents[2]
QUEUE = "OutriggerBeams/T3/Nonlinear_M0_M6"
FOLDER = ROOT / "docs/validation/20261231_FINAL_RUNS/QuickResults/Sizes"
AUDITS = ROOT / "docs/validation/20261231_MEMBER_DETAILS/Tables"
REPORT = ROOT / "REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/FINAL_RUNS/EARTHQUAKE_SETS"
NAME = "Size_Results_M0-M6"
TABLES = "Sizes", "Response", "Checks", "Linear"
MORE = "Methods", "Dampers", "Sections", "Layouts"                                        # older results do not have these four
LAYOUTS = tuple(f"M{k}" for k in range(7))
SETS = ("earlier", "new", "paired")                                           # bars of a run as Response.csv names them, see bar_name
RUNS = 133                                                                    # 7 earlier runs and the 126 of the queue
VIEWS = ("Sizes and D/C ratios", "NLTHA: drift, displacement, base shear", "NLTHA: D/C ratio by layout", "Gravity, ESM and MRSM together", "NLTHA only", "Gravity only", "ESM only", "MRSM only", *layout_comparison.VIEWS)
METHODS = {VIEWS[5]: "Gravity", VIEWS[6]: "ESM", VIEWS[7]: "MRSM"}
DESIGN = "Design strength, concrete not confined: M45 with 0.67 × 45 / 1.5 = 20.1 MPa, bars with 0.87 × 550 = 478.5 MPa (IS 456:2000 §38.1, p. 69)."
REAL = "NLTHA uses concrete confined in frame cores and wall ends. Cover and wall webs remain unconfined. See each run’s Concrete rows for recorded strengths."
STRENGTH = {VIEWS[0]: "Gravity, ESM and MRSM use design strengths. " + REAL, **dict.fromkeys(VIEWS[1:3] + VIEWS[4:5] + VIEWS[8:], REAL), **dict.fromkeys(VIEWS[3:4] + VIEWS[5:8], DESIGN)}
ALL, EVERY = "Highest of all runs", "All"
FAMILIES = "Beams", "Columns", "Joints", "Shear walls", "Steel plates", "Coupling beams", "Steel braces", "Dampers", "Storeys"
RESPONSE = (("top", "mm", "Top storey displacement (mm)"), ("drift", "percent", "Largest storey drift (%)"), ("base_shear", "kN", "Largest base shear (MN)"))
NAMES = {"Storeys": "Storey drift"}
RECORDED = {"Braces": "Steel braces"}                                         # the check tables say Braces
PLAIN = {                                                                      # what each check compares, for the page with one line per run
    "beam_core": "Corner-bar compression / beam core limit (proxy)", "beam_shear_expected": "Shear and twist against the stirrups",
    "column_core": "Corner-bar compression / column core limit (proxy)", "both_axes_use": "Bending in both directions with axial force", "axial_use": "Axial force",
    "column_shear_expected": "Shear envelope from component maxima", "joint_shear": "Shear in the beam-column joint",
    "wall_core": "Wall concrete index including web", "wall_aci_concrete": "Concrete strain, limit 0.005", "wall_aci_bars": "Strain of the vertical bars, limit 0.01",
    "wall_shear_pier": "Full pier shear / plate capacity", "wall_concrete_share": "Residual shear in RC and jamb links",
    "wall_shear_storey": "Shear of all walls of one direction", "wall_shear_strength": "Wall plane shear / nominal plate strength",
    "wall_shear_struts": "Strain of the diagonal concrete", "wall_shear_bars": "Strain of the horizontal bars", "wall_shear_angle": "Shear angle of a pier", "wall_bars": "Least horizontal bars",
    "plate_strain": "Strain of the steel plate", "plate_shear": "Shear of the steel plate", "coupling_turn": "Rotation", "drift": "Drift, limit 2.5 %",
    "brace_shortening": "Shortening", "brace_extension": "Extension", "damper_force": "Force against the rating", "damper_stroke": "Stroke against the rating",
}
FAMILY_CHECKS = {
    "Beams": {"beam_core", "beam_shear_expected"},
    "Columns": {"column_core", "both_axes_use", "axial_use", "column_shear_expected"},
    "Joints": {"joint_shear"},
    "Shear walls": {k for k in PLAIN if k.startswith("wall_")},
    "Steel plates": {"plate_strain", "plate_shear"},
    "Coupling beams": {"coupling_turn"},
    "Steel braces": {"brace_shortening", "brace_extension"},
    "Dampers": {"damper_force", "damper_stroke"},
    "Storeys": {"drift"},
}
SECTIONS = {                                                                   # real_sections.py: two comparisons with all forces of the same moment
    "wall_section": ("Whole wall section, concrete, bars and plate together", "Plate alone", "plate_use", "plate_strain"),
    "coupling_signed": ("Coupling beam diagonals, only tension adds to the shear", "Compression counted like tension", "coupling_shear", "coupling_turn"),
}
SHEET = 7.4, 7.2                                                               # inches of a drawing
X, Y, INK, MUTED, RED = "#257de0", "#f47230", "#1d3a46", "#6b7f89", "#c92a2a"


# --- tables ---

def folder(outputs):
    """The results beside the queue when they hold as many runs as the published ones, else the published ones. [REF docs/source/components/ui/size_results.py.md]"""
    local = Path(outputs, QUEUE, "Results")
    count = lambda place: len(_rows(place / "Response.csv"))
    return local if all((local / f"{n}.csv").is_file() for n in TABLES) and count(local) >= count(FOLDER) else FOLDER


def report_file(outputs, kind):
    """Prefer more runs, then more matched reference pages. [REF docs/source/components/ui/size_results.py.md]"""
    xml = {"xlsx": "xl/sharedStrings.xml", "docx": "word/document.xml"}[kind]
    best, score = None, (-1, -1, -1)
    for folder in (Path(outputs or "", QUEUE, "Results"), REPORT):
        path = folder / f"{NAME}.{kind}"
        try:
            with ZipFile(path) as package, package.open(xml) as stream:
                # Both exports place this note near the start. A later copy time
                # alone cannot distinguish a snapshot taken before publication.
                note = re.search(rb"Reference pages matched (\d+) of (\d+) runs\.([^<]*)", stream.read(512 * 1024))
        except (OSError, BadZipFile, KeyError, EOFError):
            continue
        pages, runs = map(int, note.group(1, 2)) if note else (0, 0)
        # The publisher can have the same pages before the independent cover audit arrives.
        missing = re.search(rb"(\d+) audits unmatched\.", note[3]) if note else None
        audited = max(0, runs - int(missing[1])) if missing else -1
        if pages <= runs <= RUNS and (runs, pages, audited) > score:
            best, score = path, (runs, pages, audited)
    return best


def comparison_file(outputs, kind):
    """Report of the layout comparison beside the tables that the tab shows, else the published one. [REF docs/source/components/ui/size_results.py.md]"""
    for place in dict.fromkeys((folder(outputs), REPORT)):
        if (place / f"{layout_comparison.REPORT}.{kind}").is_file():
            return place / f"{layout_comparison.REPORT}.{kind}"
    return None


def _rows(path):
    try:
        with Path(path).open(encoding="utf-8-sig", newline="") as file:
            return list(csv.DictReader(file))
    except OSError:
        return []


def read(place):
    """All tables of one folder by name. [REF docs/source/components/ui/size_results.py.md]"""
    tables = {name: _rows(Path(place) / f"{name}.csv") for name in TABLES}
    return tables | {name: _rows(next((p for p in (Path(place) / f"{name}.csv", FOLDER / f"{name}.csv") if p.is_file()), place)) for name in MORE}


def sections(data):
    """The highest whole-section comparison of all runs beside the earlier one.

    A wall leads with the plate at 345 MPa, the strength in the model that gave the forces. ``expected`` has it at 1.1 Fy = 379.5 MPa.
    [REF docs/source/components/ui/size_results.py.md]
    """
    for check, (title, earlier, key, decides) in SECTIONS.items():
        rows = [r for r in data.get("Sections", ()) if r["check"] == check]
        if rows:
            wall = check == "wall_section" and all(r.get("use_345") for r in rows)
            use, storey, place = ("use_345", "storey_345", "place_345") if wall else ("use", "storey", "place")
            top = max(rows, key=lambda r: float(r[use]))
            yield dict(check=check, title=title, earlier=earlier, key=key, decided_by=PLAIN[decides], runs=len(rows), use=float(top[use]), run=top["run"],
                       expected=max(float(r["use"]) for r in rows) if wall else None, storey=top[storey], place=top[place], beside=max(float(r["beside"]) for r in rows),
                       above=sum(float(r[use]) > 1 for r in rows), above_beside=sum(float(r["beside"]) > 1 for r in rows))


def case_folder(outputs, run):
    """Folder with the files of a finished run, or None when it is not on this computer. [REF docs/source/components/ui/size_results.py.md]"""
    for place in (QUEUE, "OutriggerBeams/T3/Critical"):
        top = Path(outputs, place, "Runs", run)
        if (top / "Finished.json").is_file():
            return top / json.loads((top / "Finished.json").read_bytes())["run"]
    return None


def number(text):
    """A number of a table, or None. [REF docs/source/components/ui/size_results.py.md]"""
    try:
        value = float(text)
        return value if math.isfinite(value) else None
    except (TypeError, ValueError):
        return None


def _ratio(row):
    value = number(row.get("use"))
    return value if value is not None and value >= 0 else None


def _required(layout, member=None):
    expected = set(PLAIN if member is None else FAMILY_CHECKS[member])
    if layout in {"M0", "M2"}:
        expected -= FAMILY_CHECKS["Steel braces"]
    if layout not in {"M2", "M4", "M6"}:
        expected -= FAMILY_CHECKS["Dampers"]
    return expected


def _complete_checks(run, checks, member=None):
    # The governing list is layout-specific. A missing device differs from
    # an installed device with a missing, duplicate or invalid check.
    expected = _required(run["layout"], member)
    return (run["layout"] in LAYOUTS and run.get("bars") in SETS
            and len(checks) == len(expected) and {c.get("check") for c in checks} == expected
            and all(_ratio(c) is not None and all(c.get(k) == run[k] for k in ("run", "layout", "event", "direction", "part"))
                    and c["check"] in FAMILY_CHECKS.get(RECORDED.get(c.get("member"), c.get("member")), ()) for c in checks))


def _ambiguous(data):
    """Repeated run IDs or intervals stay ambiguous after a filter hides one of the rows."""
    rows = data.get("Response", ())
    interval = lambda r: tuple(str(r.get(k) or "") for k in ("layout", "event", "direction", "part"))
    names, intervals = Counter(r.get("run") for r in rows), Counter(map(interval, rows))
    return set(data.get("_ambiguous_runs", ())) | {
        r.get("run") for r in rows if not r.get("run") or names[r["run"]] != 1
        or not all(interval(r)) or intervals[interval(r)] != 1}


def _unique_responses(data):
    ambiguous = _ambiguous(data)
    return {r["run"]: r for r in data.get("Response", ()) if r.get("run") not in ambiguous}


def _cover_flags(row, clocks, covers):
    """Return flagged segments or None for missing, duplicate or mismatched compact audits."""
    from components.nonlinear_time_history import peak_window
    from components.ui.member_details_tab import label

    try:
        layout, event, way, part = row["layout"], row["event"], row["direction"], int(row["part"])
        if (part < 1 or layout not in LAYOUTS or row["bars"] not in SETS
                or row["run"] != f"OutriggerBeamsT3_{layout}_{event.replace(' ', '-')}_{way}_ULS_{part}"):
            return None
        start, length = peak_window.pieces(event, way)[part - 1]
        name = label(dict(row, orientation=way, part=part))
        clock, = clocks
        if (clock["crosscheck"] != "Matched" or (number(row["start_s"]), number(row["length_s"])) != (start, length)
                or abs(number(clock["duration"]) - length) > 1e-7
                or any(r["run"] != name or r["schedule"] != bar_name(row["bars"]) for r in [clock, *covers])):
            return None
        # Clock_Audit keeps the signed peaks. Response rounds to 0.1 mm, 0.001 s and 1 kN.
        for axis in "XY":
            if (abs(abs(number(clock[axis + "_roof"])) - number(row[f"top_{axis}_mm"])) > .050001
                    or abs(number(clock[axis + "_t"]) - number(row[f"top_{axis}_at_s"])) > .000501
                    or abs(abs(number(clock[axis + "_shear"])) - number(row[f"base_shear_{axis}_kN"])) > .500001):
                return None
        if len(covers) != 2 or {r["kind"]: int(r["segments"]) for r in covers} != {"Beam": 3300, "Column": 450}:
            return None
        flags = []
        for r in covers:
            ratio, flagged, at = number(r["ratio"]), int(r["flagged"]), number(r["at"])
            if (not 0 <= at <= length + 1e-6 or ratio < 0 or number(r["limit"]) != .006
                    or abs(number(r["strain"]) / .006 - ratio) > 1e-8 or flagged < 0 or (ratio >= 1) != bool(flagged)):
                return None
            if flagged:
                if not 0 <= number(r["first"]) <= at:
                    return None
                flags.append(f"{r['kind']} {r['member']} S{r['storey']} cover {ratio:.5f}")
        return flags
    except (IndexError, KeyError, TypeError, ValueError):
        return None


def _review_rows(data, clocks, covers, references):
    """Keep member-cover flags and the verified page diagnostics separate from deciding checks."""
    from components.ui.member_details_tab import label

    def grouped(rows):
        groups = defaultdict(list)
        for item in rows:
            groups[item.get("run")].append(item)
        return groups

    times, members, pages = map(grouped, (clocks, covers, references))
    found = {}
    for key, row in _unique_responses(data).items():
        if not str(row["part"]).isdigit():
            continue
        name = label(dict(row, orientation=row["direction"], part=int(row["part"])))
        flags = _cover_flags(row, times[name], members[name])
        refs = pages[key]
        flagged = sum(r["use"] > 1 for r in refs)
        high = sum(r.get("Finding", "").endswith(">1") for r in refs)
        missing = sum(r["use"] < 0 or (r["use"] > 1 and r.get("Finding") in (None, "No match")) for r in refs)
        found[key] = row, flags, flagged, high, missing, bool(refs)
    return found


def _native_covers(data):
    """Only the signed Hector Mine increments may supplement a missing compact audit."""
    from components.ui import acceptance46, strain46

    try:
        updates = strain46._increments(acceptance46.STORE)
        if len(updates) != 11 or len({u["native"]["run"] for u in updates}) != 11:
            return {}
        unique = _unique_responses(data)
        verified = {}
        for update in updates:
            record = update["native"]
            run = record["run"]
            if run not in unique or unique[run]["bars"] != "new":
                continue
            subset = {k: [r for r in data[k] if r["run"] == run] for k in ("Response", "Checks", "Dampers")}
            if acceptance46._hash(subset) != update["summary"]:
                continue
            peaks = []
            for region, count in (("Beam cover", 26400), ("Column cover", 3600)):
                ratio, strain, limit, member, level, _, strength = record["peaks"][region]
                if (record["counts"][region] != count or limit != .006 or strength != 36
                        or not math.isfinite(ratio) or ratio < 0 or not math.isclose(strain / limit, ratio)
                        or (ratio >= 1) != bool(record["crossed"].get(region))):
                    break
                peaks.append((ratio, f"{region.split()[0]} {member} S{level}"))
            if len(peaks) == 2:
                verified[run] = tuple(peaks)
        return verified
    except (OSError, EOFError, KeyError, TypeError, ValueError):
        return {}


def _review_stamp(place=None):
    from components.ui import acceptance46, run_checks

    # A local results tree can be ahead of the published one. Bind the native
    # fallback to all three selected tables, including the damper summaries.
    place = Path(place or FOLDER)
    files = (place / "Response.csv", place / "Checks.csv", place / "Dampers.csv",
             *(acceptance46.STORE / f"Update{n}.json.gz" for n in (56, 58, 61)),
             FOLDER / "Response.csv", FOLDER / "Checks.csv", FOLDER.parent / "Runs",
             AUDITS / "Cover_Audit.csv", AUDITS / "Clock_Audit.csv",
             run_checks.EVIDENCE / "Manifest.json", run_checks.EVIDENCE / "Reviewed.csv")
    return tuple((p, p.stat().st_mtime_ns if p.exists() else None) for p in files)


@lru_cache(maxsize=1)
def _review_index(stamp):
    """The two tabs share one cached index of the tracked summaries, never the raw histories."""
    from components.ui import run_checks

    data = {k: _rows(FOLDER / f"{k}.csv") for k in ("Response", "Checks")}
    refs = run_checks._references(data, FOLDER.parent / "Runs")
    index = _review_rows(data, _rows(AUDITS / "Clock_Audit.csv"), _rows(AUDITS / "Cover_Audit.csv"), refs)
    place = stamp[0][0].parent
    selected = {k: _rows(place / f"{k}.csv") for k in ("Response", "Checks", "Dampers")}
    unique = _unique_responses(selected)
    for run, peaks in _native_covers(selected).items():
        if run in index and index[run][1] is None and index[run][0] == unique[run]:
            index[run] = (*index[run], peaks)
    return index


def _review_notice(rows, index):
    """Show only the selected rows. An unverified interval cannot inherit a published result."""
    flags, unknown, flagged, high, gaps, pages = [], 0, 0, 0, 0, 0
    native = []
    for row in rows:
        item = index.get(row.get("run"))
        if not item or row != item[0]:
            unknown += 1
            continue
        _, cover, refs, above, missing, page, *fallback = item
        if fallback:
            native.append(fallback[0])
            flags.extend(f"{member} native cover {ratio:.5f}" for ratio, member in fallback[0] if ratio >= 1)
        unknown += cover is None
        flags.extend(cover or ())
        flagged += refs
        high += above
        gaps += missing
        pages += page
    parts = []
    if flags:
        parts.append(", ".join(flags) if len(rows) == 1 else f"{len(flags)} cover flag{'s' if len(flags) != 1 else ''}")
    if native:
        if len(rows) == 1:
            parts.append("Native cover only · " + ", ".join(f"{member} D/C {ratio:.5f}" for ratio, member in native[0]))
        else:
            parts.append(f"{len(native)} with native cover only")
    if unknown:
        parts.append(f"{unknown} {'compact ' if native else ''}cover audit{'s' if unknown != 1 else ''} unmatched")
    if flagged:
        parts.append(f"{flagged} reference{'s' if flagged != 1 else ''} >1")
    if high:
        parts.append(f"{high} diagnostic{'s' if high != 1 else ''} >1")
    if gaps:
        parts.append(f"{gaps} unmatched reference{'s' if gaps != 1 else ''}")
    if pages < len(rows):
        parts.append("reference page missing" if len(rows) == 1 else f"{pages}/{len(rows)} reference pages")
    return " · ".join(parts)


def _results_line(data, earthquake, index):
    selected = _chosen(data, earthquake)
    subset = dict(data, Response=selected, _ambiguous_runs=_ambiguous(data))
    status, words = sentence(by_run(subset))
    if status == "PASS":
        words = "Deciding checks inside limits."
    warning = _review_notice(selected, {k: item for k, item in index.items() if k not in subset["_ambiguous_runs"]})
    if warning:
        words += " Review " + warning + "."
    return f"{len(selected)} of {RUNS} short runs selected. {words}", RED if status == "FAIL" else "#865600" if warning else "#09576b"


def _set(row):
    return f"{row['event']} {row['direction']}"


def sets(data):
    """Earthquakes with their direction that have a finished run. [REF docs/source/components/ui/size_results.py.md]"""
    return list(dict.fromkeys(map(_set, data["Response"])))


def summary(data):
    """One sentence about the state of the sizes. [REF docs/source/components/ui/size_results.py.md]"""
    over = [r["member"] for r in data["Sizes"] if r["decision"] != "Keep"]
    if not data["Sizes"] or not data["Response"] or not data.get("Checks"):
        state = "Member checks incomplete."
    elif over:
        state = "Review " + ", ".join(over) + "."
    else:
        state = sentence(by_run(data))[1]
    return f"{len(data['Response'])} of {RUNS} short runs are finished. {state} A ratio of 1.00 is the limit."


def complete(data):
    """The newest earthquake with a finished run in all seven layouts, or all runs when there is none yet. [REF docs/source/components/ui/size_results.py.md]"""
    full = [s for s in sets(data) if {r["layout"] for r in _chosen(data, s)} == set(LAYOUTS)]
    return full[-1] if full else ALL


def _chosen(data, earthquake, name="Response"):
    """``earthquake`` is ALL, a name, a direction, or both like "Kobe YX"."""
    return [r for r in data[name] if earthquake in (ALL, _set(r), r["event"], r["direction"])]


def bar_name(text):
    """Canonical machine tag for joining saved runs to schedules. [REF docs/source/components/ui/size_results.py.md]"""
    return {"new": "latest"}.get(text, text or "—")                            # "paired" keeps its name


def only(data, layout, bars=EVERY):
    """The tables with the rows of one layout and the runs with one bar set. [REF docs/source/components/ui/size_results.py.md]"""
    if layout != EVERY or bars != EVERY:
        data = dict(data, _ambiguous_runs=_ambiguous(data))
    if layout != EVERY:
        data = dict(data, **{n: [r for r in data.get(n, ()) if r["layout"] == layout] for n in ("Response", "Linear", "Methods", "Dampers")})
        runs = {r["run"] for r in data["Response"]}
        data["Checks"] = [c for c in data["Checks"] if c["layout"] == layout or c["run"] in runs]
    if bars != EVERY:
        label = table_filters.display("Bars", bars)
        kept = [r for r in data["Response"] if table_filters.display("Bars", bar_name(r.get("bars"))) == label]
        runs = {r["run"] for r in kept}
        data = dict(data, Response=kept, **{n: [r for r in data.get(n, ()) if r["run"] in runs] for n in ("Checks", "Dampers")})
    return data


def _sizes(data, earthquake):
    """The size table with the highest use of the runs and layouts that are in ``data``. The size itself is the same in M0 to M6."""
    out = []
    selected = _chosen(data, earthquake)
    checks = _chosen(data, earthquake, "Checks")
    complete_set = bool(selected) and all(r["result"] == "PASS" for r in by_run(dict(data, Response=selected, _ambiguous_runs=_ambiguous(data))))
    for r in data["Sizes"]:
        top = _worst(c for c in checks if RECORDED.get(c["member"], c["member"]) == r["member"])
        linear = max((number(row.get("use_" + r["member"])) or 0 for row in data["Linear"]), default=0)
        decision = r["decision"]
        if top and _ratio(top) > 1:
            decision = "Over limit"
        elif decision == "Keep" and (not top or not complete_set):
            decision = "No data" if not top else "Review"
        out.append(dict(r, decision=decision, linear_use=linear or "", nonlinear_use=top["use"] if top else "", check=top["compared"] if top else "", storey=top["storey"] if top else "",
                        run=f"{top['layout']} {top['event']} {top['direction']}" if top else ""))
    return out


def _show(value, form):
    found = number(value)
    return "—" if found is None else format(found, form)


def _method_rows(data, method):
    """One line for each member and each result of gravity, ESM or MRSM alone: name, text and value in M0 to M6, then the highest with its place."""
    out, found = [], [r for r in data.get("Methods", ()) if r["method"] == method]
    for member in (f for f in FAMILIES if any(r["member"] == f for r in found)):
        mine = {r["layout"]: r for r in found if r["member"] == member}
        top = _worst(mine.values())
        where = top["place"] if member == "Storeys" else f"{top['place']} at level {top['z_m']} m" if top["z_m"] else f"{top['place']}"
        out.append((NAMES.get(member, member), "D/C ratio", [_show(mine[k]["use"], ".2f") if k in mine else "—" for k in LAYOUTS], _show(top["use"], ".2f"), f"{top['layout']}, {where}", top["case"]))
    if method != "Gravity":
        states = {(r["layout"], r["state"]): r for r in data["Linear"]}
        for text, key, unit, form in (("Storey drift", f"{method}_drift", "percent", ".2f"), ("Top displacement", f"{method}_top", "mm", ",.0f"), ("Base shear", "base_shear", "kN", ",.0f")):
            for a in "XY":
                values = {k: number(states[k, "ULS"][f"{key}_{a}_{unit}"]) for k in LAYOUTS if (k, "ULS") in states}
                if values:
                    top = max(values, key=values.get)
                    out.append((f"{text} {a}", {"percent": "%, limit 2.5"}.get(unit, unit), [_show(values.get(k), form) for k in LAYOUTS], _show(values[top], form), top, "ULS"))
    return out


def _family_evidence(data, earthquake=ALL, run=None):
    """Yield a peak, verdict, coverage and bar set for each family across the selected intervals."""
    selected = [r for r in _chosen(data, earthquake) if run is None or r["run"] == run] if "Response" in data else []
    runs = {r["run"]: r for r in selected}
    known, ambiguous = {r["run"] for r in data.get("Response", ())}, _ambiguous(data)
    # Keep even a mislabelled direction under its run key so a filter cannot hide a duplicate.
    checks = [c for c in data.get("Checks", ()) if c["run"] in runs or
              (c["run"] not in known and (run is None or c["run"] == run) and earthquake in (ALL, _set(c), c["event"], c["direction"]))]
    for member in FAMILIES:
        required = {r["run"] for r in selected if _required(r["layout"], member) or r["layout"] not in LAYOUTS}
        mine = [c for c in checks if RECORDED.get(c.get("member"), c.get("member")) == member or c.get("check") in FAMILY_CHECKS[member]]
        high = _worst(mine)
        over = {c["run"] for c in mine if (_ratio(c) or 0) > 1}
        complete = sum(_complete_checks(runs[key], [c for c in mine if c["run"] == key], member) for key in required - ambiguous)
        total = len(required | {c["run"] for c in mine})
        status = "Not checked"
        if over:
            status = "FAIL"
        elif total and complete == total:
            status = "PASS"
        elif not total and selected:
            status = "Absent"
        peak_run = runs.get(high["run"]) if high else None
        bars = bar_name(peak_run.get("bars")) if peak_run and high["run"] not in ambiguous else "—"
        yield member, high, status, f"{complete}/{total} checked, {len(over)} over" if total else "—", bars


def _nonlinear_rows(data, earthquake, run=None):
    """One line for each member with the highest ratio of the nonlinear runs alone."""
    size = {r["member"]: r["size"] for r in data.get("Sizes", ())}
    out = []
    for member, top, status, coverage, bars in _family_evidence(data, earthquake, run):
        row = top or {}
        key = row.get("check")
        out.append((NAMES.get(member, member), "—" if status == "Absent" else size.get(member, ""), _show(row.get("use"), ".2f"), status,
                    PLAIN.get(key, row.get("compared", "—")), f"{top['layout']} {top['event']} {top['direction']}" if top else "—",
                    bars, row.get("storey", "—"), coverage, check_sources.short(key) if key in check_sources.SOURCES else ""))
    return out


def table(data, view, earthquake=ALL):
    """Heads and rows of one view, as text. [REF docs/source/components/ui/size_results.py.md]"""
    if view in layout_comparison.VIEWS:
        return layout_comparison.table(layout_rows(data, earthquake), view)
    if view == VIEWS[0]:
        return (("Member", "Size", "Gravity, ESM, MRSM", "NLTHA", "Decision", "Highest NLTHA check", "Run", "Storey"),
                [(r["member"], r["size"], _show(r["linear_use"], ".2f"), _show(r["nonlinear_use"], ".2f"), r["decision"], r["check"] or "—", r["run"] or "—", r["storey"] or "—") for r in _sizes(data, earthquake)])
    if view == VIEWS[1]:
        rows = sorted(_chosen(data, earthquake), key=lambda r: (sets(data).index(_set(r)), int(r["part"]), r["layout"]))
        return (("Layout", "Earthquake", "Direction", "Part", "Bars", "Seconds", "Top X (mm)", "Top Y (mm)", "Drift X (%)", "Drift Y (%)", "Base shear X (kN)", "Base shear Y (kN)", "Highest D/C", "Of"),
                [(r["layout"], r["event"], r["direction"], r["part"], bar_name(r.get("bars")), _show(r["length_s"], ".1f"), *(_show(r[f"{q}_{a}_{u}"], f) for q, u, f in (("top", "mm", ",.0f"), ("drift", "percent", ".2f"), ("base_shear", "kN", ",.0f"))
                  for a in "XY"), _show(r["highest_use"], ".2f"), r["highest_check"]) for r in rows])
    if view == VIEWS[2]:
        names, values = by_layout(data, earthquake)
        return (("Member", "Compared with", *LAYOUTS, "Highest"),
                [(*name, *(_show(v, ".2f") for v in row), _show(max((v for v in row if v is not None), default=None), ".2f")) for name, row in zip(names, values)])
    if view == VIEWS[4]:
        return ("Member", "Size", "D/C ratio", "Result", "Highest NLTHA check", "Run", "Bars", "Storey", "Runs", "Code or source"), _nonlinear_rows(data, earthquake)
    if view in METHODS:
        return ("Member", "Value", *LAYOUTS, "Highest", "Place", "Load case"), [(a, b, *values, top, place, case or "ULS") for a, b, values, top, place, case in _method_rows(data, METHODS[view])]
    uses = [f for f in FAMILIES if any(r.get("use_" + f) for r in data["Linear"])]
    return (("Layout", "State", "Period (s)", "Base shear X (kN)", "Base shear Y (kN)", "Drift limit (%)", *(f"{m} {q} {a} ({u})" for m in ("ESM", "MRSM") for q, u in (("drift", "%"), ("top", "mm")) for a in "XY"), *uses),
            [(r["layout"], r["state"], _show(r["period_s"], ".2f"), _show(r["base_shear_X_kN"], ",.0f"), _show(r["base_shear_Y_kN"], ",.0f"), _show(r["limit_percent"], ".1f"),
              *(_show(r[f"{m}_{q}_{a}_{u}"], f) for m in ("ESM", "MRSM") for q, u, f in (("drift", "percent", ".2f"), ("top", "mm", ",.0f")) for a in "XY"), *(_show(r["use_" + k], ".2f") for k in uses)) for r in data["Linear"]])


def layout_rows(data, earthquake=ALL):
    """The runs of one choice with all measures of the layout comparison. [REF docs/source/components/ui/size_results.py.md]"""
    return layout_effects.joined(_chosen(data, earthquake), data.get("Layouts", ()), data["Checks"])


def by_layout(data, earthquake=ALL):
    """Names of the checks and their largest use in M0 to M6. [REF docs/source/components/ui/size_results.py.md]"""
    rows = _chosen(data, earthquake, "Checks")
    names = list(dict.fromkeys((r["member"], r["compared"]) for r in rows))
    most = lambda name, layout: max((_ratio(r) for r in rows if (r["member"], r["compared"]) == name and r["layout"] == layout and _ratio(r) is not None), default=None)
    return names, [[most(n, k) for k in LAYOUTS] for n in names]


def _worst(rows):
    """The check with the highest use, or None."""
    return max((r for r in rows if _ratio(r) is not None), key=_ratio, default=None)


def by_run(data):
    """One line per finished run: PASS or FAIL, the highest use and its member. A failure comes first, then the newest earthquake. [REF docs/source/components/ui/size_results.py.md]"""
    order, found = sets(data), []
    ambiguous = _ambiguous(data)
    for r in data["Response"]:
        checks = [c for c in data["Checks"] if c["run"] == r["run"]]
        top = _worst(checks)
        use = number(top["use"]) if top else None
        status = "FAIL" if use is not None and use > 1 else "PASS" if r["run"] not in ambiguous and _complete_checks(r, checks) else "Not checked"
        found.append(dict(run=r["run"], layout=r["layout"], event=r["event"], direction=r["direction"], part=r["part"],
                          bars=bar_name(r.get("bars")), use=use, member=NAMES.get(top["member"], top["member"]) if top else "—",
                          storey=top["storey"] if top else "—", result=status))
    return sorted(found, key=lambda r: (r["result"] != "FAIL", -order.index(_set(r)), int(r["part"]), r["layout"]))


def sentence(rows):
    """(PASS, FAIL or nothing, one sentence) about all finished runs. [REF docs/source/components/ui/size_results.py.md]"""
    if not rows:
        return "", "No finished run yet."
    failed, unchecked = ([r for r in rows if r["result"] == word] for word in ("FAIL", "Not checked"))
    rest = f" {len(unchecked)} {'is' if len(unchecked) == 1 else 'are'} not checked yet." if unchecked else ""
    if failed:
        named = ", ".join(f"{r['layout']} {r['event']} {r['direction']}" for r in failed)
        return "FAIL", f"{len(failed)} of {len(rows)} finished runs {'fails' if len(failed) == 1 else 'fail'}: {named}.{rest}"
    if unchecked:
        return "", f"{len(rows) - len(unchecked)} of {len(rows)} finished runs pass.{rest}"
    return "PASS", f"Project D/C inside the stated limits in {len(rows)} short intervals. Design acceptance remains open. Review references separately."


def members_of(data, run):
    """Peak, evidence status, comparison, storey and clause of each family. [REF docs/source/components/ui/size_results.py.md]"""
    return [(r[0], r[2], r[3], r[4], r[7], r[9]) for r in _nonlinear_rows(data, ALL, run=run)]


# --- drawings ---

def _bare(ax, grid="y"):
    ax.grid(axis=grid, color="#e6ecef", linewidth=.8)
    ax.set_axisbelow(True)
    ax.spines[["top", "right"]].set_visible(False)
    ax.tick_params(labelsize=8, colors=INK, length=0)


def _uses(ax, rows, both=True):
    names = [r["member"] for r in rows]
    for shift, key, colour, label in ((.2, "linear_use", X, "Gravity, ESM and MRSM"), (-.2, "nonlinear_use", Y, "NLTHA, finished runs"))[0 if both else 1:]:
        shift = shift if both else 0
        for k, r in enumerate(rows):
            value, y = number(r[key]), len(rows) - 1 - k + shift
            if value is None:
                ax.text(.01, y, "no value", va="center", fontsize=7, color=MUTED)
                continue
            ax.barh(y, value, height=.36, color=colour, label=label if label not in ax.get_legend_handles_labels()[1] else None)
            inside = .88 < value <= 1                                          # the number must not stand on the limit line
            ax.text(value + (-.012 if inside else .012), y, f"{value:.2f}", va="center", ha="right" if inside else "left", fontsize=8, color="white" if inside else INK)
    ax.axvline(1, color=RED, linewidth=1.4, linestyle="--", label="Limit 1.00")
    ax.set_yticks(range(len(rows)), names[::-1])
    ax.set(xlim=(0, 1.15), ylim=(-.6, len(rows) - .1), xlabel="Demand / limit")
    _bare(ax, "x")
    ax.legend(loc="upper center", bbox_to_anchor=(.45, -.1), ncols=3, frameon=False, fontsize=8)


def _pairs(ax, title, values, limit=None):
    """Bars in X and Y for M0 to M6. ``values`` is {(layout, axis): value}."""
    for shift, axis, colour in ((-.2, "X", X), (.2, "Y", Y)):
        for k, layout in enumerate(LAYOUTS):
            value = values.get((layout, axis))
            if value is not None:
                ax.bar(k + shift, value, width=.36, color=colour, label=f"Direction {axis}" if f"Direction {axis}" not in ax.get_legend_handles_labels()[1] else None)
                ax.text(k + shift, value, format(value, ".0f" if value > 100 else ".1f" if value > 20 else ".2f"), ha="center", va="bottom", fontsize=7, color=INK)
    ax.set_xticks(range(7), LAYOUTS)
    ax.set_title(title + (f", limit {limit:g} %" if limit else ""), fontsize=9.5, fontweight="bold", loc="left", color=INK)
    ax.margins(y=.14)
    _bare(ax)


def _table_of_uses(ax, names, values):
    from matplotlib.colors import LinearSegmentedColormap
    import numpy as np

    shade = LinearSegmentedColormap.from_list("use", ("#f4f9fe", "#8fbdf0", "#1b5fae"))
    grid = np.array([[np.nan if v is None else v for v in row] for row in values], dtype=float)
    ax.imshow(np.ma.masked_invalid(grid), cmap=shade, vmin=0, vmax=1, aspect="auto")
    for (k, j), v in np.ndenumerate(grid):
        if v == v:
            ax.text(j, k, f"{v:.2f}", ha="center", va="center", fontsize=7.5, color=RED if v > 1 else "white" if v > .6 else INK, fontweight="bold" if v > 1 else "normal")
        else:
            ax.text(j, k, "–", ha="center", va="center", fontsize=7.5, color=MUTED)
    ax.set_yticks(range(len(names)), [f"{m}: {c[0].lower()}{c[1:]}" for m, c in names], fontsize=7.5)
    ax.set_xticks(range(7), LAYOUTS)
    ax.tick_params(length=0, colors=INK, labelsize=8, top=True, labeltop=True, bottom=False, labelbottom=False)
    ax.spines[:].set_visible(False)
    from matplotlib.patches import Patch
    ax.legend(handles=[*(Patch(color=shade(v), label=f"D/C {v:.1f}") for v in (.2, .5, .8, 1.)), Patch(facecolor="white", edgecolor=RED, label="Red number: over the limit 1.00")],
              loc="upper center", bbox_to_anchor=(.3, -.02), ncols=5, frameon=False, fontsize=7.5, labelcolor=INK)


def figure(data, view, earthquake=ALL):
    """The drawing of one view. [REF docs/source/components/ui/size_results.py.md]"""
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure

    if view in layout_comparison.VIEWS:
        return layout_comparison.figure(layout_rows(data, earthquake), view)
    fig = Figure(figsize=SHEET, layout="constrained", facecolor="white")
    FigureCanvasAgg(fig)
    if view == VIEWS[0]:
        ax = fig.subplots()
        ax.set_title("Highest use of every member" + (", M0 to M6" if earthquake == ALL else f" · {earthquake}"), fontsize=10, fontweight="bold", loc="left", color=INK, pad=14)
        _uses(ax, _sizes(data, earthquake))
    elif view == VIEWS[4]:
        ax = fig.subplots()
        ax.set_title("NLTHA only: highest D/C ratio of every member" + (", M0 to M6" if earthquake == ALL else f" · {earthquake}"), fontsize=10, fontweight="bold", loc="left", color=INK, pad=14)
        _uses(ax, [dict(member=r[0] if r[3] == "PASS" else f"{r[0]} · {r[3]}", nonlinear_use=r[2])
                   for r in _nonlinear_rows(data, earthquake)], both=False)
    elif view in METHODS:
        ax = fig.subplots()
        ax.set_title(f"{METHODS[view]} only: highest D/C ratio of every member", fontsize=10, fontweight="bold", loc="left", color=INK, pad=24)
        found = [r for r in _method_rows(data, METHODS[view]) if r[1] == "D/C ratio"]
        _table_of_uses(ax, [(r[0], "highest load case" if r[0] != NAMES["Storeys"] else "limit 2.5 %") for r in found], [[number(v) for v in r[2]] for r in found])
    elif view == VIEWS[2]:
        ax = fig.subplots()
        ax.set_title(f"Highest D/C ratio in each layout · {earthquake[0].lower()}{earthquake[1:]}" if earthquake == ALL else f"D/C ratio in each layout · {earthquake}", fontsize=10, fontweight="bold", loc="left", color=INK, pad=22)
        names, values = by_layout(data, earthquake)
        plain = {(r["member"], r["compared"]): PLAIN.get(r["check"], r["compared"]) for r in data["Checks"]}       # short enough to stand in full
        _table_of_uses(ax, [(m, plain[m, c]) for m, c in names], values)
    else:
        axes = fig.subplots(3, 1)
        if view == VIEWS[1]:
            rows = _chosen(data, earthquake)
            most = lambda q, u, a, k: max((number(r[f"{q}_{a}_{u}"]) for r in rows if r["layout"] == k), default=None)
            title = "Finished runs, " + (ALL[0].lower() + ALL[1:] if earthquake == ALL else earthquake)
        else:
            rows = {r["layout"]: r for r in data["Linear"] if r["state"] == "ULS"}
            most = lambda q, u, a, k: max(number(rows[k][f"{m}{q}_{a}_{u}"]) for m in (("",) if q == "base_shear" else ("ESM_", "MRSM_"))) if k in rows else None
            title = "ULS, the larger of ESM and MRSM"
        for ax, (q, u, text) in zip(axes, RESPONSE):
            values = {(k, a): most(q, u, a, k) for k in LAYOUTS for a in "XY"}
            if u == "kN":
                values = {at: v and v / 1e3 for at, v in values.items()}
            _pairs(ax, text, values, 2.5 if q == "drift" else None)
        fig.suptitle(title, fontsize=10, fontweight="bold", color=INK)
        axes[-1].legend(*axes[-1].get_legend_handles_labels(), loc="upper center", bbox_to_anchor=(.5, -.12), ncols=2, frameon=False, fontsize=8)
    return fig


# --- tab ---

class SizeResults:
    """Choices, one table and one drawing. [REF docs/source/components/ui/size_results.py.md]"""

    WIDE = {"Size": 392, "Bars": 88, "Highest NLTHA check": 330, "Of": 380, "Compared with": 300, "Run": 130, "Member": 132, "Decision": 90, "Result": 103, "Value": 84, "Place": 300, "Load case": 300, "Code or source": 380, "Runs": 168,
            "Measure": 238, "System": 196, "Goal": 196, "Group": 132, "Reading": 136}

    def __init__(self, book, outputs):
        import tkinter as tk
        from tkinter import ttk

        self.outputs, self.canvas, self.data, self.seen = Path(outputs), None, None, None
        self.box = box = ttk.Frame(book, name="size_results", padding=(0, 6))
        bar = ttk.Frame(box)
        bar.pack(fill="x", pady=(2, 4))
        self.view, self.names = tk.StringVar(box, VIEWS[0]), {}
        ttk.Label(bar, text="Show").pack(side="left", padx=(0, 3))
        made = ttk.Combobox(bar, textvariable=self.view, values=VIEWS, state="readonly", width=32)
        made.pack(side="left", padx=(0, 10))
        made.bind("<<ComboboxSelected>>", lambda e: self.show())
        self.filters = table_filters.Filters(bar, ("Layout", "Earthquake", "Direction", "Bars"), self.show)
        self.filters.box.pack(side="left", padx=(0, 10))
        for text, work in (("Excel", lambda: self.report("xlsx")), ("Word", lambda: self.report("docx"))):
            ttk.Button(bar, text=text, command=work, width=len(text) + 1).pack(side="left", padx=(0, 4))
        self.line = ttk.Label(box, foreground="#09576b", wraplength=1350)
        self.line.pack(fill="x", pady=(0, 2))
        self.strength = ttk.Label(box, foreground="#865600", wraplength=1350)
        self.strength.pack(fill="x", pady=(0, 4))
        halves = ttk.Panedwindow(box, orient="horizontal")
        halves.pack(fill="both", expand=True)
        left, self.right = ttk.Frame(halves, width=800), ttk.Frame(halves, width=560)
        left.pack_propagate(False)                                            # a wide table scrolls and leaves room for the drawing
        self.right.pack_propagate(False)
        halves.add(left, weight=1)
        halves.add(self.right, weight=1)
        self.grid = ttk.Treeview(left, show="headings", height=18)
        for way, side, fill, view in (("horizontal", "bottom", "x", self.grid.xview), ("vertical", "right", "y", self.grid.yview)):
            scroll = ttk.Scrollbar(left, orient=way, command=view)
            scroll.pack(side=side, fill=fill)
            self.grid.configure(**{fill + "scrollcommand": scroll.set})
        self.grid.pack(fill="both", expand=True)
        self.grid.tag_configure("odd", background="#edf5f8")
        self.grid.tag_configure("over", background="#ffe3e3")
        self.grid.tag_configure("open", background="#fff0cc")
        box.bind("<Map>", lambda e: self.open())

    def open(self):
        """Read the tables when the tab is seen, and again when a run was added. [REF docs/source/components/ui/size_results.py.md]"""
        place = folder(self.outputs)
        reviews = _review_stamp(place)
        stamp = place, reviews, *((place / f"{n}.csv").stat().st_mtime_ns if (place / f"{n}.csv").is_file() else 0 for n in TABLES)
        if stamp != self.seen:
            self.seen, self.data = stamp, read(place)
            self.reviews = _review_index(reviews)
            self.filters.offer([dict(Layout=r["layout"], Earthquake=r["event"], Direction=r["direction"], Bars=bar_name(r.get("bars"))) for r in self.data["Response"]])
            self.show()

    def refresh(self):
        """Look for a newly finished run while the tab is on the screen. [REF docs/source/components/ui/size_results.py.md]"""
        if self.box.winfo_ismapped():
            self.open()

    def choose(self, view=None, **filters):
        """Set the view and the filters and show them. [REF docs/source/components/ui/size_results.py.md]"""
        self.view.set(view or self.view.get())
        self.filters.choose(**filters)

    def chosen(self):
        """The run of the marked line, or None where a line stands for many runs. [REF docs/source/components/ui/size_results.py.md]"""
        picked = self.grid.selection()
        return self.names.get(picked[0]) if picked else None

    def show(self):
        """Fill the table and draw. [REF docs/source/components/ui/size_results.py.md]"""
        from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
        from components.ui.member_details_tab import MemberDetails

        view = self.view.get()
        for name in ("Earthquake", "Direction", "Bars"):                      # linear methods use the Paired schedule
            self.filters.lists[name].configure(state="disabled" if view == VIEWS[3] or view in METHODS else "readonly")
        compared = view in layout_comparison.VIEWS                            # these views need all layouts
        self.filters.lists["Layout"].configure(state="disabled" if compared else "readonly")
        self.strength.configure(text=STRENGTH[view])
        if not self.data or not self.data["Response"]:
            self.line.configure(text="No finished run yet.")
            return
        words = [self.filters.value(name) for name in ("Earthquake", "Direction") if self.filters.value(name) != table_filters.ALL]
        earthquake, data = " ".join(words) or ALL, only(self.data, EVERY if compared else self.filters.value("Layout"), self.filters.value("Bars"))
        mixed = view in VIEWS[1:3] and earthquake == ALL and data is self.data
        if compared:
            rows = layout_rows(data, earthquake)
            self.line.configure(text=(layout_comparison.proposal(rows) or layout_comparison.sentences(rows))[0] + " Preliminary until all eight earthquakes are finished.", foreground="#09576b")
        elif view == VIEWS[3] or view in METHODS:
            self.line.configure(text="Gravity, ESM and MRSM use the paired bars of new runs. See NLTHA views for interval reviews.", foreground="#09576b")
        else:
            line, colour = _results_line(data, earthquake, self.reviews)
            self.line.configure(text=line + (" Compare layouts within one earthquake." if mixed else " Short intervals only, no design approval."), foreground=colour)
        heads, rows = table(data, view, earthquake)
        self.grid.delete(*self.grid.get_children())
        self.names, found = {}, {}
        for r in data["Response"]:
            found[r["layout"], r["event"], r["direction"], r["part"]] = r["run"]
            found.setdefault(f"{r['layout']} {r['event']} {r['direction']}", r["run"])
        self.grid.configure(columns=heads)
        for k, head in enumerate(heads):
            words = head in self.WIDE
            width = self.WIDE.get(head, max(46, 6 * len(head) + 14))
            self.grid.heading(head, text=head, anchor="w" if words else "center")
            self.grid.column(head, width=width, minwidth=width, anchor="w" if words else "center", stretch=False)
        for k, row in enumerate(rows):
            row = [str(table_filters.display(head, v)).replace(" in storeys ", " in S") for head, v in zip(heads, row)]
            tags = ("odd",) if k % 2 else ()
            if "FAIL" in row or any(v.startswith("Over ") for v in row):
                tags = ("over",)
            elif "Not checked" in row or "Review" in row:
                tags = ("open",)
            key = self.grid.insert("", "end", values=row, tags=tags)
            self.names[key] = found.get(tuple(row[:4])) if view == VIEWS[1] else found.get(row[6]) if view == VIEWS[0] else found.get(row[5]) if view == VIEWS[4] else None
        if rows:
            self.grid.selection_set(self.grid.get_children()[0])
        if self.canvas:
            self.canvas.get_tk_widget().destroy()
        drawn = figure(data, view, earthquake)
        self.canvas = FigureCanvasTkAgg(drawn, master=self.right)
        widget = self.canvas.get_tk_widget()
        widget.configure(width=400, height=300)
        widget.bind("<Configure>", lambda e, f=drawn, c=self.canvas: MemberDetails.fit(f, c, SHEET, e.width, e.height), add="+")
        widget.pack(fill="both", expand=True)
        self.canvas.draw_idle()

    def report(self, kind):
        """Open the available report with the most complete coverage."""
        found = (comparison_file if self.view.get() in layout_comparison.VIEWS else report_file)(self.outputs, kind)
        if found:
            os.startfile(str(found))
        else:
            self.line.configure(text="The report is not written yet.")
