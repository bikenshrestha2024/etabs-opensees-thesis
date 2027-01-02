"""Drift, top movement, base shear and the use of every member in all finished runs with the final sizes, and the decision about each size.

    python -B docs/validation/20261231_FINAL_RUNS/size_report.py <outputs folder>                            new runs, tables, pictures, Excel and Word
    python -B docs/validation/20261231_FINAL_RUNS/size_report.py <outputs folder> --linear <results folder>   gravity, ESM and MRSM again, from check_trials.py

``nonlinear_publish.py`` calls ``update`` after every finished run, so the form and GitHub always have the newest state. No solver runs here.
A size is kept when no check of gravity, ESM, MRSM and of the finished runs is over 1. [REF docs/source/components/ui/size_results.py.md]
"""
from __future__ import annotations

from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT), str(HERE), str(HERE.parent / "20261230_OUTRIGGER_BEAMS")]
import check_runs
import layout_report
import real_sections
from components.nbc105 import member_details as details
from components.ui import size_results as shown
from components.validation import check_sources

CLAUSES = "Member", "Check", "Role", "Clause and page", "Limit", "Title, authors, year, link"
CLAUSE_KEYS = "member", "check", "role", "source", "limit", "documents"
LINEAR = {"Beams": "beams_present_bars", "Columns": "columns_present_bars", "Joints": "joints_present_bars", "Shear walls": "walls_present_bars", "Coupling beams": "coupling_beams_present_bars",
          "Steel braces": "braces"}
RECORDED = {"Braces": "Steel braces"}                                         # names of check_runs.py that differ here
SOURCES = (("NBC 105:2025 main code", "§5.5.3, p. 37", "Drift limits, 2.5 % at ULS and 0.6 % at SLS"), ("NBC 105:2025 main code", "§9.3, pp. 45–48", "Nonlinear time history analysis. Short intervals do not replace it"),
           ("NBC 105:2025 Annex A", "§4.1 to §5.5, pp. 60–80", "Strength of beams, columns, joints, walls and coupling beams"), ("ACI 318-25", "§A.11.3.2, p. 630", "Wall shear in the nonlinear runs, in SI units"),
           ("ASCE 7-22", "Eq. 16.4-1, p. 190", "Load factors for force checks of nonlinear runs"), ("ANSI/AISC 342-22", "Table C3.4, pp. 38–39", "Shortening and extension of the braces"))
NOTE = ("Every run names its bars. Latest means the continuous beam bars with a stirrup leg for each bar, earlier the set before. Paired means the latest bars with a second vertical bar beside the first seven "
        "at both ends of every X wall pier and Ø36 bars in four beams of storey 13, from Kobe on. The sizes are the same. Gravity, ESM and MRSM belong to the paired bars.",
        "Dampers take no force in ESM and MRSM, and the plates are not checked there.",
        "Compare layouts only for the same motion, direction, interval and beam bars.",
        "Keep means retain the trial size under the governing checks. Supplementary comparisons, detailing and full records remain open.")


# --- tables ---

def _write(path, rows):
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def _storeys(numbers):
    """14–24, or 12–13 and 25."""
    parts, numbers = [], sorted(numbers)
    for n in numbers:
        if parts and parts[-1][1] == n - 1:
            parts[-1][1] = n
        else:
            parts.append([n, n])
    names = [str(a) if a == b else f"{a}–{b}" for a, b in parts]
    return " and ".join(filter(None, (", ".join(names[:-1]), names[-1])))


def sizes_now():
    """The present size of every member kind, read from the member tables."""
    beams, plates, brace = {}, {}, details.curves()["brace"]
    for m in details.members("M0", "Beam"):
        s = details.end_section(m, "START")
        beams.setdefault((s["width_mm"], s["depth_mm"]), set()).add(m["storey"])
    for m in details.members("M0", "Shear wall"):
        plates.setdefault(m["plate_mm"], set()).add(m["storey"])
    first, *others = sorted(beams.items(), key=lambda v: -len(v[1]))
    column = details.end_section(details.members("M0", "Column")[0], "START")["width_mm"]
    thick, = {details.wall(m["member"])["thickness_mm"] for m in details.members("M0", "Shear wall")}
    damper = dict((i, v) for _, i, v in details.rows(details.members("M2", "Damper")[0]))
    joints = "Column bars and hoops of the joint"
    return {"Beams": "; ".join([f"{first[0][0]:,.0f} × {first[0][1]:,.0f} mm", *(f"{w:,.0f} × {d:,.0f} mm in storeys {_storeys(at)}" for (w, d), at in sorted(others))]),
            "Columns": f"{column:,.0f} × {column:,.0f} mm", "Joints": joints, "Shear walls": f"{thick:,.0f} mm thick, M45",
            "Steel plates": "; ".join(f"{t:g} mm in storeys {_storeys(at)}" for t, at in sorted(plates.items(), key=lambda v: min(v[1]))), "Coupling beams": "600 × 1,500 mm, diagonal bars",
            "Steel braces": f"Tube Ø{1e3 * brace['width_m']:g} × {1e3 * brace['wall_m']:g} mm, 345 MPa", "Dampers": damper["Rated force and stroke"], "Storeys": "Drift limit 2.5 %"}


def decisions(checks, linear, named):
    """One row for each member kind: highest use of the linear methods and of the finished runs, and whether the size stays."""
    out = []
    for member, size in named.items():
        lin = max(((float(r["use_" + member]), r["layout"]) for r in linear if r.get("use_" + member)), default=(None, ""))
        rows = [r for r in checks if RECORDED.get(r["member"], r["member"]) == member]
        top = max(rows, key=lambda r: float(r["use"]), default=None)
        over = [name for name, use in (("gravity, ESM or MRSM", lin[0]), ("NLTHA", top and float(top["use"]))) if use and use > 1]
        out.append(dict(member=member, size=size, linear_use="" if lin[0] is None else lin[0], linear_layout=lin[1], nonlinear_use=float(top["use"]) if top else "", check=top["compared"] if top else "",
                        run=f"{top['layout']} {top['event']} {top['direction']}" if top else "", storey=top["storey"] if top else "",
                        decision="Over in " + " and ".join(over) + ": bars first, then the size" if over else "Keep"))
    return out


def _response(outputs, checks):
    """Peaks of one finished run. ``checks`` are its rows of check_runs.py."""
    import numpy as np
    from components.nonlinear_time_history import bar_pack, result_book

    first = checks[0]
    folder = shown.case_folder(outputs, first["run"])
    run = result_book.load_run(folder)
    most = max(checks, key=lambda r: float(r["use"]))
    out = {k: first[k] for k in ("run", "layout", "event", "direction", "part")} | dict(bars=dict(first="earlier", second="new", third="paired")[bar_pack.bar_set(folder)], start_s=float(run["plan"].get("start_s") or 0), length_s=round(float(run["time"][-1]), 3))
    for a in result_book.AXES:
        drift, move = run["drift"][a], abs(run["disp"][a][-1])
        out |= {f"top_{a}_mm": round(1e3 * float(move.max()), 1), f"top_{a}_at_s": round(float(run["time"][int(move.argmax())]), 3), f"drift_{a}_percent": round(100 * float(np.max(drift)), 4),
                f"drift_{a}_storey": int(np.argmax(drift)) + 1, f"base_shear_{a}_kN": round(float(abs(run["shear"][a]).max()))}
    return out | dict(highest_use=round(float(most["use"]), 3), highest_check=f"{most['member']}: {most['compared'][0].lower()}{most['compared'][1:]}")


def damper_rows(outputs, response, known):
    """Force, stroke, speed and energy of the dampers of every finished run. ``known`` holds the earlier tables by run, so only new runs are read."""
    from components.nonlinear_time_history import damper_response

    out = []
    for r in response:
        if r["layout"] in ("M2", "M4", "M6"):
            mine = [d for d in known.get(r["run"], ()) if d["run"] == r["run"]]
            out += mine or [dict(run=r["run"], **d) for d in damper_response.rows(shown.case_folder(outputs, r["run"]))]
    return out


def update(outputs, target=shown.FOLDER):
    """Read the new runs and renew all tables in ``target``. Gives the number of finished runs."""
    outputs, target = Path(outputs).resolve(), Path(target)
    checks = check_runs.update(outputs, target)
    kept = {r["run"]: r for folder in (shown.FOLDER, target) for r in shown.read(folder)["Response"]}
    response = []
    for name in dict.fromkeys(r["run"] for r in checks):
        found = kept.get(name)
        response.append(found if found and "bars" in found else _response(outputs, [r for r in checks if r["run"] == name]))
    if not response:
        return 0
    if target != shown.FOLDER:
        for name in ("Linear", "Methods"):
            shutil.copyfile(shown.FOLDER / f"{name}.csv", target / f"{name}.csv")
    _write(target / "Response.csv", response)
    dampers = damper_rows(outputs, response, {r["run"]: shown.read(folder)["Dampers"] for folder in (shown.FOLDER, target) for r in shown.read(folder)["Dampers"]})
    if dampers:
        _write(target / "Dampers.csv", dampers)
    real_sections.update([p.parent for p in (shown.case_folder(outputs, r["run"]) for r in response) if p], target, shown.FOLDER)
    _write(target / "Sizes.csv", decisions(checks, shown.read(target)["Linear"], sizes_now()))
    page(target, checks)
    layout_report.update(outputs, target, response, shown.REPORT if target == shown.FOLDER else target)
    office(target, shown.REPORT if target == shown.FOLDER else target)
    return len(response)


def linear(outputs, results, target=shown.FOLDER):
    """Gravity, ESM and MRSM of M0 to M6: response from the solved cases, uses from the checks with the present bars."""
    rows = []
    for name in shown.LAYOUTS:
        with (Path(results) / name / "Response.csv").open(encoding="utf-8-sig", newline="") as file:
            found = {r["state"]: r for r in csv.DictReader(file)}
        with (Path(results) / name / "Summary.csv").open(encoding="utf-8-sig", newline="") as file:
            use = {r["kind"]: float(r["largest_use"]) for r in csv.DictReader(file) if r["share_after_buckling"] == "0.3"}
        case = Path(outputs) / "OutriggerBeams/T3/Cases" / name
        for state in ("ULS", "SLS"):
            r = found[state]
            row = dict(layout=name, state=state, period_s=round(float(r["T1_s"]), 4), limit_percent=100 * float(r["drift_limit_X"]))
            drift = max(case.glob(f"09_SOFTWARE_DIAGNOSTICS/Run_All_Checks/*/DRIFT_{state}/ESM_Drift_and_PDelta.csv"))
            with drift.open(encoding="utf-8-sig", newline="") as file:
                roof = [s for s in csv.DictReader(file) if s["storey"] == "25"]
            spectrum = json.loads(max(case.glob(f"05_MRSM/RUNS/{state}/*/02_RESULTS/MRSM_Results_V132.json")).read_bytes())
            for a in "XY":
                factor = lambda s: float(s["design_drift"]) / float(s["elastic_drift_pdelta"])            # from the elastic to the design movement
                row |= {f"base_shear_{a}_kN": round(float(r[f"ESM_shear_{a}_kN"])), f"ESM_drift_{a}_percent": round(100 * float(r[f"ESM_drift_{a}"]), 4), f"MRSM_drift_{a}_percent": round(100 * float(r[f"MRSM_drift_{a}"]), 4),
                        f"ESM_top_{a}_mm": round(max(abs(float(s["master_pdelta_mm"])) * factor(s) for s in roof if s["axis"] == a), 1),
                        f"MRSM_top_{a}_mm": round(1e3 * max(s["design_displacement_m"] for v in spectrum.values() if v["axis"] == a for s in v["stories"] if s["story_number"] == 25), 1)}
            uses = {member: use.get(kind) for member, kind in LINEAR.items()} if state == "ULS" else {}
            uses["Storeys"] = max(row[f"{m}_drift_{a}_percent"] for m in ("ESM", "MRSM") for a in "XY") / row["limit_percent"]
            rows.append(row | {f"use_{k}": "" if uses.get(k) is None else round(uses[k], 4) for k in (*LINEAR, "Storeys")})
    target.mkdir(parents=True, exist_ok=True)
    _write(target / "Linear.csv", rows)


# --- page, Excel and Word ---

def pictures(target, data, draw=True):
    """The drawings of the page and of both reports as (name, title, file). The response is that of the newest complete earthquake."""
    full = shown.complete(data)
    out = []
    for view, name, title, runs in zip(shown.VIEWS, ("01_Uses", "02_Response", "03_Layouts", "04_Linear"),
                                       ("Highest use of every member. 1.00 is the limit", "Top displacement, drift and base shear, " + (full if full != shown.ALL else "highest of all finished runs"),
                                        "Highest D/C ratio in each layout, all finished runs", "ESM and MRSM at ULS: top displacement, drift and base shear"), (shown.ALL, full, shown.ALL, shown.ALL)):
        path = target / f"{name}.png"
        if draw:
            shown.figure(data, view, runs).savefig(path, dpi=110)
        out.append((name, title, path))
    return out


def page(target, checks):
    """The short page for GitHub."""
    data = shown.read(target)
    line = lambda row: "| " + " | ".join(row) + " |"
    text = ["# Results for the final sizes, M0 to M6", "", f"**{shown.summary(data)}**", ""]
    for view in (shown.VIEWS[0], shown.VIEWS[1], shown.VIEWS[3]):
        heads, rows = shown.table(data, view)
        text += [f"## {view}", "", line(heads), line(["---"] * len(heads)), *map(line, rows), ""]
    found = list(shown.sections(data))
    if found:
        text += ["## Whole sections", "", SECTION_NOTE, "", line(SECTION_HEADS), line(["---"] * len(SECTION_HEADS)), *map(line, section_rows(found)), ""]
    text += ["## Comparisons above 1 and what decides", "", READING_NOTE, "", line(READING_HEADS), line(["---"] * len(READING_HEADS)), *map(line, reading_rows(readings())), "",
             *(f"- {r['name']}. {r['compares']} {r['why']}" for r in readings()), ""]
    text += [check_runs.page(checks), "## Pictures", "", *(f"![{title}]({path.name})\n" for _, title, path in pictures(target, data)), "## Notes", "", *(f"- {n}" for n in NOTE), "",
             "Tables: [Sizes](Sizes.csv), [Response](Response.csv), [Checks](Checks.csv), [Results](Results.csv), [Linear](Linear.csv), [Methods](Methods.csv) (gravity, ESM and MRSM apart), [Layouts](Layouts.csv) and [Effects](Effects.csv) (see the [comparison of M0 to M6](Layout_Comparison.md)), [Dampers](Dampers.csv), [Sections](Sections.csv) (whole wall section and coupling beam diagonals). Written by `size_report.py`.", ""]
    (target / "README.md").write_text("\n".join(text), encoding="utf-8", newline="\n")


SECTION_NOTE = ("Whole wall section: axial force and bending of one moment on concrete, confined ends, bars and plate together, without shear. "
                "The first value has the plate at 345 MPa, the strength in the model that gave the forces. The second has it at the expected 1.1 Fy = 379.5 MPa. "
                "Above 1 the pier yields at its foot, and the strain of the plate decides. Steel has 200,000 MPa in both. "
                "The beam sensitivity adds tensile N only. Check compression transfer, anchorage and rotation independently.")
READINGS, PROOF = (HERE.parent / "20270102_PAIR_BARS/Tables" / n for n in ("Readings.csv", "Proof.csv"))
READING_NOTE = ("Highest values of 2 January 2027. Project checks and independent references answer different questions. Confirm load transfer before acceptance. "
                "The paired bars add a second vertical bar beside the first seven at both ends of every X wall pier, and Ø36 bars in four beams of storey 13. "
                "Values with the paired bars are calculated from saved runs with other bars. A solved run of the interval with the highest value replaces it, and the basis says so.")
READING_HEADS = "Comparison", "Highest", "Run and member", "Clause and page", "Decided by", "Its highest", "With the paired bars"
SECTION_HEADS = "Comparison", "Highest", "Plate at 379.5 MPa", "Run", "Storey, member", "Runs above 1", "Earlier comparison", "Its highest", "Decided by"


def readings():
    """The comparisons above 1 with the rule and the check that decides, made by ``readings.py`` in the folder of the paired bars. [REF docs/validation/20270102_PAIR_BARS/README.md]"""
    with READINGS.open(encoding="utf-8", newline="") as file, PROOF.open(encoding="utf-8-sig", newline="") as proof:
        return solved(list(csv.DictReader(file)), list(csv.DictReader(proof)))


def solved(rows, proof):
    """The same comparisons, with the value of a solved run with the paired bars for the interval that had the highest one. Never below the value of the other runs."""
    fields, out = {"Whole wall section at 345 MPa": ("wall_345", "wall_place", ""), "Concrete cover of a beam": ("beam_cover", "beam", "beam ")}, []
    for r in rows:
        value, place, word = fields.get(r["name"], ("", "", ""))
        run = next((p for p in proof if value and p["bars"] == "paired" and r["where"].startswith(f"{p['layout']} {p['event']} {p['direction']},")), None)
        if run:
            r = dict(r, paired=max(run[value], r["paired"], key=float),
                     paired_basis=f"solved in {run['layout']} {run['event']} {run['direction']}, {word}{run[place].split('@')[0]}: {float(run[value]):.3f}. Other runs {r['paired']}, {r['paired_basis']}")
        out.append(r)
    return out


def reading_rows(rows):
    """The lines of the small table in the page and in Word."""
    return [(r["name"], f"{float(r['highest']):.3f}", r["where"].split("@")[0], r["clause"], r["decides"], f"{float(r['decides_use']):.2f}", f"{float(r['paired']):.2f}" if r["paired"] else "not changed") for r in rows]


def section_rows(found):
    """The lines of the small table in the page and in Word."""
    return [(r["title"], f"{r['use']:.2f}", "—" if r["expected"] is None else f"{r['expected']:.2f}", r["run"].removeprefix("OutriggerBeamsT3_").replace("_ULS_", " part ").replace("_", " "), f"{r['storey']}, {r['place'].split('@')[0]}",
             f"{r['above']} of {r['runs']}", r["earlier"], f"{r['beside']:.2f}", r["decided_by"]) for r in found]


DAMPER_NOTE = ("Trial ratings per device are 3,000 kN and ±125 mm. Each peak includes the project margins. "
               "Travel uses terminal displacement. Piston travel and manufacturer qualification remain open.")


def damper_peaks(data):
    """Separate force and travel envelopes by installed bar schedule and layout."""
    groups = {}
    counts = Counter(r["run"] for r in data["Response"])
    for run in data["Response"]:
        layout = run["layout"]
        if layout not in ("M2", "M4", "M6"):
            continue
        bars = run.get("bars") or "Unknown"
        group = groups.setdefault((layout, bars), dict(layout=layout, bars=bars, count=0))
        group["count"] += 1
        selected = [r for r in data["Checks"] if r["run"] == run["run"]]
        if counts[run["run"]] != 1 or bars not in shown.SETS or not shown._complete_checks(run, selected):
            group["open"] = True
            continue
        for row in selected:
            if row["check"] not in ("damper_force", "damper_stroke"):
                continue
            if row.get("place") not in ("X", "Y") or str(row.get("storey")) not in (("13", "25") if layout == "M6" else ("13",)):
                group["open"] = True
                continue
            key = row["check"].removeprefix("damper_")
            ratio = shown.number(row["use"])
            if ratio is not None and ratio > group.get(key, -1):
                part = "" if str(row["part"]) == "1" else f" part {row['part']}"
                group[key] = ratio
                group[key + "_at"] = f"{row['event']} {row['direction']}{part} · S{row['storey']} {row['place']}"
    for key in sorted(groups):
        group = groups[key]
        if group.pop("open", False):
            group.update(force=None, stroke=None, force_at="Check data", stroke_at="Check data")
        yield group


def by_method(data):
    """Highest D/C ratio of every member in gravity, ESM, MRSM and NLTHA, with the layouts they belong to."""
    out = []
    for member, top, status, coverage, _ in shown._family_evidence(data):
        linear = {k: shown._worst(r for r in data["Methods"] if r["member"] == member and r["method"] == k) for k in ("Gravity", "ESM", "MRSM")}
        if status != "Absent" or any(linear.values()):
            found = {**linear, "NLTHA": top if status in ("PASS", "FAIL") else None}
            out.append(dict(member=shown.NAMES.get(member, member), status=status, coverage=coverage,
                            where=", ".join(r["layout"] if r else "—" for r in found.values()),
                            **{k: r and float(r["use"]) for k, r in found.items()}))
    return out


def tables(data):
    """The tables for Excel, with numbers as numbers."""
    from components.nonlinear_time_history.report_tables import Column as C, Table

    clean = lambda rows: [{k: v if k in ("run", "part", "storey", "place") else shown.number(v) if shown.number(v) is not None else v or None for k, v in r.items()} for r in rows]
    t, n, u = "@", "#,##0", "0.00"
    pair = lambda key, head, unit, form: [C(f"{key}_{a}_{unit}", f"{head} {a} ({'%' if unit == 'percent' else unit})", form) for a in "XY"]
    use = lambda k: C("use_" + k, k, u)
    from components.ui import run_checks
    identities = shown._unique_responses(data)
    def checked_bars(row):
        run = identities.get(row["run"])
        return run["bars"] if run_checks._bars(run, row) != "—" else "—"
    made = (Table("Sizes", "Sizes and highest D/C ratios", (C("member", "Member", t), C("size", "Size", t), C("linear_use", "Gravity, ESM, MRSM", u), C("linear_layout", "In", t), C("nonlinear_use", "NLTHA", u), C("check", "Highest NLTHA check", t),
                  C("run", "Run", t), C("storey", "Storey", t), C("decision", "Decision", t)), clean(shown._sizes(data, shown.ALL)), NOTE[3]),
            Table("Response", "Top displacement, drift and base shear of every finished run", (C("layout", "Layout", t), C("event", "Earthquake", t), C("direction", "Way", t), C("part", "Part", t), C("start_s", "From (s)", u), C("length_s", "Length (s)", u),
                  *pair("top", "Top displacement", "mm", n), *pair("drift", "Largest drift", "percent", u), C("drift_X_storey", "Storey of drift X", "0"), C("drift_Y_storey", "Storey of drift Y", "0"), *pair("base_shear", "Base shear", "kN", n),
                  C("highest_use", "Highest D/C", "0.000"), C("highest_check", "Of", t), C("bars", "Bars", t)), clean(data["Response"]), "Drift limit 2.5 % at ULS, NBC 105:2025 main code §5.5.3, p. 37. " + NOTE[-1]),
            Table("Checks", "Governing checks in every finished run", (C("layout", "Layout", t), C("event", "Earthquake", t), C("direction", "Way", t), C("part", "Part", t), C("member", "Member", t), C("compared", "Compared with", t), C("use", "D/C", "0.00000"),
                  C("storey", "Storey", t), C("place", "Element", t), C("bars", "Bars", t)), clean([dict(r, bars=checked_bars(r)) for r in data["Checks"]]), "1.00 is the limit. Confinement applies only to assigned regions. See References for supplementary comparisons."),
            Table("Gravity, ESM and MRSM", "Linear methods, M0 to M6", (C("layout", "Layout", t), C("state", "State", t), C("period_s", "First period (s)", u), *pair("base_shear", "Base shear", "kN", n), C("limit_percent", "Drift limit (%)", "0.0"),
                  *pair("ESM_drift", "ESM drift", "percent", u), *pair("MRSM_drift", "MRSM drift", "percent", u), *pair("ESM_top", "ESM top", "mm", n), *pair("MRSM_top", "MRSM top", "mm", n), *map(use, (*LINEAR, "Storeys"))), clean(data["Linear"]),
                  "Design movements with P-Delta. MRSM is scaled to the base shear of ESM. The last columns are D/C ratios."))
    by_name = {x.name: x for x in made}
    by_name["By method"] = Table("By method", "Highest D/C ratio of each method, M0 to M6", (C("member", "Member", t), *(C(k, k, "0.00000") for k in ("Gravity", "ESM", "MRSM", "NLTHA")), C("where", "In (gravity, ESM, MRSM, NLTHA)", t),
                                 C("status", "NLTHA checks", t), C("coverage", "Applicable intervals", t)),
                                 by_method(data), f"Gravity, ESM and MRSM: {shown.DESIGN} NLTHA: {shown.REAL}")
    if data["Dampers"]:
        by_name["Damper results"] = Table("Damper results", "Force, stroke, speed and energy of the dampers in every finished run",
            (C("run", "Run", t), C("layout", "Layout", t), C("event", "Earthquake", t), C("direction", "Way", t), C("storey", "Storey", t), C("along", "Along", t), C("dampers", "Dampers", "0"),
             C("force_kN", "Recorded force (kN)", n), C("design_force_kN", "Design force (kN)", n), C("rated_force_kN", "Rated force (kN)", n), C("force_use", "Force D/C", "0.00"),
             C("stroke_mm", "Terminal travel (mm)", "0.0"), C("design_stroke_mm", "Design stroke (mm)", "0.0"), C("rated_stroke_mm", "Rated stroke (mm)", "0"), C("stroke_use", "Stroke D/C", "0.00"),
             C("speed_m_s", "End speed (m/s)", "0.000"), C("energy_kJ", "End work (kJ)", n), C("energy_share_percent", "Share of input (%)", "0.0")), clean(data["Dampers"]),
            "Force uses 1.15 × 1.3^0.4 on the recorded peak against 3,000 kN. Stroke uses 1.3 × terminal travel + 10 mm against 125 mm. End work includes spring storage. Verify ASCE 7-22 §18.2.4.6 applicability and manufacturer qualification.")
    if data.get("Sections"):
        titles = {k: v[0] for k, v in shown.SECTIONS.items()}
        by_name["Whole sections"] = Table("Whole sections", "Whole wall section and coupling beam diagonals at the real strength",
            (C("layout", "Layout", t), C("event", "Earthquake", t), C("direction", "Way", t), C("part", "Part", t), C("title", "Comparison", t), C("use", "Ratio", "0.000"), C("use_345", "With the plate at 345 MPa", "0.000"), C("beside", "Earlier comparison", "0.000"),
             C("storey", "Storey", t), C("place", "Member", t), C("time_s", "Time in the interval (s)", "0.00"), C("N_kN", "Axial force (kN)", n), C("V_kN", "Shear (kN)", n), C("M_kNm", "Bending (kN·m)", n)),
            clean([dict(r, title=titles[r["check"]]) for r in data["Sections"]]), SECTION_NOTE + " Axial force: compression is positive in walls, tension is positive in coupling beams.")
    by_name["What decides"] = Table("What decides", "Comparisons above 1, their rule and the check that decides",
        (C("name", "Comparison", t), C("compares", "What it compares", t), C("highest", "Highest", "0.000"), C("where", "Run and member", t), C("clause", "Clause and page", t), C("decides", "Decided by", t),
         C("decides_use", "Its highest", "0.000"), C("decides_where", "Run and member of it", t), C("paired", "With the paired bars", "0.000"), C("paired_basis", "Basis", t), C("why", "Why", t)),
        [{k: (float(v) if v else None) if k in ("highest", "decides_use", "paired") else v for k, v in r.items()} for r in readings()], READING_NOTE)
    peaks = list(damper_peaks(data))
    if peaks:
        by_name["Damper peaks"] = Table("Damper peaks", "Peak damper ratios by layout and bar schedule",
            (C("layout", "Layout", t), C("bars", "Bars", t), C("count", "Intervals", "0"),
             C("force", "Force D/C", "0.00000"), C("force_at", "Force motion and location", t),
             C("stroke", "Travel D/C", "0.00000"), C("stroke_at", "Travel motion and location", t)), peaks, DAMPER_NOTE)
    return by_name


def _review_sheet(book, name, title, note, columns, records, height=20):
    """Write full-precision measurements and leave unavailable cells empty."""
    sheet = book.book.add_worksheet(name)
    book._title(sheet, title, note)
    book._header(sheet, 3, [title for _, title, _, _ in columns])
    text = book.style(text_wrap=True, valign="vcenter")
    amber = book.style(text_wrap=True, valign="vcenter", bg_color="#FFEDC5", font_color="#784000")
    numeric = book.style(num_format="0.00000###")
    count = book.style(num_format="0")
    sheet.set_default_row(height)
    sheet.set_row(1, 20)
    sheet.set_row(2, 8)
    sheet.set_row(3, 36)
    for j, (_, _, width, _) in enumerate(columns):
        sheet.set_column(j, j, width)
    for i, r in enumerate(records, 4):
        for j, (k, _, _, fmt) in enumerate(columns):
            v = r.get(k)
            if v is None or v == "":
                continue
            if fmt == "text":
                sheet.write_string(i, j, str(v), amber if k == "Finding" and v != "Within screen" else text)
            else:
                sheet.write_number(i, j, float(v), count if fmt == "int" else numeric)
    for j, (_, _, _, fmt) in enumerate(columns):
        if fmt == "ratio" and records:
            sheet.conditional_format(4, j, 3 + len(records), j, dict(type="cell", criteria=">", value=1, format=amber))
    if records:
        sheet.autofilter(3, 0, len(records) + 3, len(columns) - 1)
    sheet.freeze_panes(4, 3)
    sheet.set_landscape()
    sheet.fit_to_pages(1, 0)
    sheet.repeat_rows(0, 3)


def _fixed_actions(above, piers, beams):
    """Sensitivity to the user limits. These are arithmetic changes to reference capacities only."""
    import math
    if not piers or not beams:
        return []
    cases = []
    def add(item, limit, metric, values, meaning):
        if values:
            cases.append(dict(member=item, option=limit, measure=metric, peak=max(values),
                              above=sum(v > 1 for v in values), count=len(values), meaning=meaning))

    axial = [float(r["review"]["demand_kN"]) / (.40 * 50 * 1400**2 / 1000) for r in above
             if "review" in r and r["key"] == "column_axial"]
    add("Column", "M50 cube, 1,400 mm square", "N / (0.40 fck Ag)", axial,
        "Upper bound on the project reference at unchanged NLTHA force. Check the actual factored combination separately.")
    add("Net RC", "M50 cube, installed plates", "Stress / (0.62 √50)", [float(r["rc_ratio"]) * math.sqrt(45 / 50) for r in piers],
        "Grade alone cannot close a remaining excess. Check the assignment of shear to the concrete leaves.")
    targets = {p["pier"] for p in piers if int(p["storey"]) == 1 and float(p["plate_ratio"]) > 1}
    if targets:
        changed = [p for p in piers if p["pier"] in targets]
        option = f"65 mm at {len(targets)} flagged S1 piers only"
        add("Steel plate", option, "Required / assumed thickness",
            [float(p["required_mm"]) / (65 if p["pier"] in targets else float(p["plate_mm"])) for p in piers],
            "Fixed simultaneous N, M and V. The thickness ratio differs from the original interaction ratio. Recheck weight, connections and redistribution.")
        add("Net RC", option, "Net RC ratio at changed piers",
            [float(p["rc_ratio"]) * (600 - float(p["plate_mm"])) / (600 - 65) for p in changed],
            "The remaining concrete is thinner. Only the affected locations are included. This cannot resolve excesses elsewhere.")
    add("Coupling beam", "Ø40, same count and angle", "Sampled transfer / (0.87 Vn)",
        [float(b["design_ratio"]) * (float(b["diameter_mm"]) / 40)**2 for b in beams],
        "Upper steel area sensitivity only. Fit, cover, concrete limits, anchorage and shared force transfer remain unverified.")
    return cases


def _paths(data, refs):
    """Independent peaks over the matched pages and all saved intervals, including the original seven."""
    from components.ui import run_checks
    rows = run_checks.rows(data)
    cohorts = (("Matched pages", {r["run"] for r in refs}), ("All saved", set(shown._unique_responses(data))))
    for label, runs in cohorts:
        for key, (name, basis, meaning) in run_checks.PATHS.items():
            items = [r for r in rows if r["key"] == key and r["run"] in runs and r["use"] >= 0]
            if not items:
                continue
            peak = max(items, key=lambda r: r["use"])
            yield dict(cohort=label, count=len({r["run"] for r in items}), name=name, basis=basis, meaning=meaning,
                       use=peak["use"], storey=peak["Storey"], location=peak["Element"], key=key, bars=peak["Bars"],
                       case=f"{peak['Layout']} {peak['Earthquake']} {peak['Direction']} p{peak['Part']}")


def _column_table(book, columns):
    if not columns:
        return
    lines = []
    for c in columns:
        for k, name in (("sample", "Sampled / cap"), ("fine", "Every step / cap"), ("reference", "Every step / 0.40 fck Ag")):
            row = {f: c[f] for f in ("layout", "event", "direction", "part", "bars", "n_columns", "n_sample", "n_fine", "run")}
            lines.append(dict(row, comparison=name, **{f[len(k)+1:] if f != k + "_bars" else "cage": v
                                                        for f, v in c.items() if f.startswith(k + "_")}))
    _review_sheet(book, "Column replay", "Axial peaks from separate recorders",
        "M45 cube and 36 MPa unconfined cylinder. Core strength belongs to the confined interaction and strain paths. Both ratios use the force on this line.",
        [("layout", "Layout", 10, "text"), ("event", "Motion", 16, "text"), ("direction", "Axis", 9, "text"),
         ("part", "Part", 8, "int"), ("bars", "Beam bars", 12, "text"), ("comparison", "Peak selected by", 26, "text"),
         ("storey", "Storey", 10, "int"), ("column", "Column", 11, "text"), ("cage", "Installed bars", 22, "text"),
         ("fcc_MPa", "Core MPa", 14, "num"), ("As_mm2", "Steel mm²", 15, "num"), ("local_s", "Local s", 12, "num"),
         ("record_s", "Record s", 12, "num"), ("force_kN", "Force kN", 18, "num"), ("cap_kN", "0.80 P0 kN", 18, "num"),
         ("axial_use", "N / cap", 16, "ratio"), ("reference_kN", "0.40 fck Ag kN", 16, "num"),
         ("reference_use", "N / reference", 17, "ratio"), ("n_columns", "Columns", 11, "int"), ("n_sample", "Samples", 11, "int"),
         ("n_fine", "All states", 12, "int"), ("run", "Run", 46, "text")], lines, 32)


def _path_word(w, paths, covered, total, columns):
    from components.ui import run_checks
    if not paths:
        return
    w.doc.add_heading("Confined cores, plain cover and independent limits", 1).paragraph_format.page_break_before = True
    w.text(run_checks.STRENGTH_NOTE)
    w.text("The tied column compression check uses 0.80 P0. In N and mm² the model uses P0 = 0.85 × 36 × (Ag − As) + 550 × As. "
           "The 0.40 × 45 × Ag reference serves a different design check. The column core peaks of 56.4–62.6 MPa apply to "
           "the confined stress–strain curves and biaxial capacity, never to the whole section. Wall ends use 51.4–62.1 MPa. "
           "The cover and web retain 36 MPa.")
    subset = {x["key"]: x for x in paths if x["cohort"] == "Matched pages"}
    w.table("Highest project D/C by evidence set", ("Check", "Basis", f"Pages ({covered})", f"All ({total})", "All saved peak", "S", "Element"),
            [(p["name"], p["basis"], f"{subset[p['key']]['use']:.5f}" if p["key"] in subset else "—",
              f"{p['use']:.5f}", p["case"], p["storey"], p["location"]) for p in paths if p["cohort"] == "All saved"],
            (1.42, 1.18, .77, .77, 1.48, .38, 1.32), (0, 1, 4, 6))
    w.text("The first set includes intervals with verified reference pages. The second includes every available interval with that check. "
           "Layouts without braces contribute no brace check. Compression and interaction use sampled forces. "
           "Neither the object nor the instant of one peak can be inferred from another.")
    if columns:
        c = max(columns, key=lambda r: float(r["fine_axial_use"]))
        w.doc.add_heading("Column peaks by recorder and limit", 1).paragraph_format.page_break_before = True
        w.text(f"The replay covers {len(columns)} of {total} intervals with 450 columns each and "
               f"{sum(int(x['n_fine']) for x in columns):,} saved time states including initial states. "
               f"The largest every-step axial ratio occurs in {c['layout']} {c['event']} {c['direction']} part {c['part']}. "
               "For that interval, each row uses one object and one time. Compare the two ratios on the same line.")
        w.table("Peak selection within the governing interval", ("Selection", "Column", "Core MPa", "Local s", "Force kN", "0.80 P0 kN", "N / cap", "N / ref"),
                [(label, f"S{c[p+'_storey']} #{c[p+'_column']}", f"{float(c[p+'_fcc_MPa']):.2f}", c[p+'_local_s'],
                  f"{float(c[p+'_force_kN']):,.2f}", f"{float(c[p+'_cap_kN']):,.2f}", f"{float(c[p+'_axial_use']):.5f}",
                  f"{float(c[p+'_reference_use']):.5f}") for p, label in
                 (("sample", "Sampled"), ("fine", "Every step"), ("reference", "Reference"))],
                (1.1, .9, .72, .76, 1.12, 1.12, .82, .82), (0, 1))
        w.text(f"The reference is 0.40 fck Ag = {float(c['reference_reference_kN']):,.2f} kN. "
               f"The every-step axial peak uses {c['fine_bars']}. The reference peak uses {c['reference_bars']}. "
               "Fine axial samples add no simultaneous bending data between saved frame states. Retain the sampled biaxial check.")


def _interval_review(data, refs, piers, beams):
    """Independent location peaks. Restrict each axis to the complete installed pier set."""
    checks = shown._review_rows(data, shown._rows(shown.AUDITS / "Clock_Audit.csv"),
                                shown._rows(shown.AUDITS / "Cover_Audit.csv"), refs)
    walls, links = defaultdict(list), defaultdict(list)
    for p in piers:
        walls[p["run"]].append(p)
    for b in beams:
        links[b["run"]].append(b)
    for r in data["Response"]:
        key = r["run"]
        row = {k: r[k] for k in ("layout", "event", "direction", "part")}
        row["bars"] = shown.bar_name(r["bars"])
        flags = checks[key][1] if key in checks else None
        row["cover"] = "Unmatched" if flags is None else ", ".join(flags) or "No crossing"
        if key in checks:
            for axis, n in (("X", 150), ("Y", 75)):
                group = [p for p in walls[key] if p["pier"].startswith(axis)]
                if len(group) == len({p["pier"] for p in group}) == n:
                    peak = max(group, key=lambda p: float(p["rc_ratio"]))
                    row.update({axis + k: peak[k] for k in ("pier", "storey", "rc_ratio", "rc_time_s")})
                    row[axis + "above"] = sum(float(p["rc_ratio"]) > 1 for p in group)
            if len(walls[key]) == 225 and "Xpier" in row and "Ypier" in row:
                plate = max(walls[key], key=lambda p: float(p["plate_ratio"]))
                row.update({k: plate[k] for k in ("pier", "plate_ratio", "plate_time_s")})
            if len(links[key]) == len({b["beam"] for b in links[key]}) == 100:
                peak = max(links[key], key=lambda b: float(b["ratio"]))
                row.update({k: peak[k] for k in ("beam", "storey", "ratio", "time_s")})
                row["above"] = sum(float(b["ratio"]) > 1 for b in links[key])
        yield row


def _interval_sheet(book, rows):
    fields = [("layout", "Layout", 10, "text"), ("event", "Motion", 18, "text"),
              ("direction", "Pair", 8, "text"), ("part", "Part", 8, "int"),
              ("bars", "Bars", 12, "text"), ("cover", "Frame cover at cutoff", 35, "text")]
    for a in "XY":
        fields.extend([(a + "pier", a + " pier", 26, "text"), (a + "storey", a + " storey", 10, "int"),
                       (a + "rc_ratio", a + " net RC", 14, "ratio"), (a + "rc_time_s", a + " time (s)", 13, "num"),
                       (a + "above", a + " piers >1", 12, "int")])
    fields.extend([("pier", "Plate pier", 26, "text"), ("plate_ratio", "Plate N-M-V", 14, "ratio"),
                   ("plate_time_s", "Plate time (s)", 14, "num"), ("beam", "Coupling ID", 12, "text"),
                   ("storey", "Storey", 10, "int"), ("ratio", "Transfer / Vn", 16, "ratio"),
                   ("time_s", "Transfer time (s)", 15, "num"), ("above", "Beams >1", 12, "int")])
    _review_sheet(book, "Interval review", "Review by interval and wall direction",
                  "Independent peaks in local seconds. Blank = no matched set. X and Y identify walls, not the record order.",
                  fields, rows, 32)


def _repeat_locations(piers, beams):
    """Count a location at most once per interval for each supplemental comparison."""
    overview = []
    for label, source, tag, ratio, when in (
            ("Net RC", piers, "pier", "rc_ratio", "rc_time_s"),
            ("Plate N-M-V", piers, "pier", "plate_ratio", "plate_time_s"),
            ("Transfer / Vn", beams, "beam", "ratio", "time_s")):
        places = defaultdict(dict)
        for r in source:
            group = places[r[tag], r["storey"]]
            if r["run"] in group:
                raise ValueError("Duplicate location in one interval")
            group[r["run"]] = r
        for (member, storey), cases in places.items():
            high = [r for r in cases.values() if float(r[ratio]) > 1]
            if not high:
                continue
            peak = max(high, key=lambda r: float(r[ratio]))
            counts = Counter(r["bars_used"] for r in cases.values())
            flags = Counter(r["bars_used"] for r in high)
            overview.append(dict(kind=label, member=member, storey=storey, over=len(high), total=len(cases),
                                 earlier=flags["earlier"], first=counts["earlier"], latest=flags["latest"],
                                 second=counts["latest"], paired=flags["paired"], third=counts["paired"], peak=float(peak[ratio]), time=peak[when],
                                 layout=peak["layout"], event=peak["event"], way=peak["direction"],
                                 part=peak["part"], bars=peak["bars_used"]))
    return sorted(overview, key=lambda r: (r["kind"], -r["over"], -r["peak"], r["member"]))


def _repeat_sheet(book, rows):
    _review_sheet(book, "Repeated locations", "Where a diagnostic exceeds unity",
                  "One count per location per interval. The schedules cover different motions. Peaks use local seconds.",
                  [("kind", "Comparison", 18, "text"), ("member", "Object", 26, "text"), ("storey", "Storey", 10, "int"),
                   ("over", "Above 1", 10, "int"), ("total", "Matched", 10, "int"), ("earlier", "Earlier >1", 12, "int"),
                   ("first", "Earlier total", 12, "int"), ("latest", "Latest >1", 12, "int"), ("second", "Latest total", 12, "int"),
                   ("paired", "Paired >1", 12, "int"), ("third", "Paired total", 12, "int"),
                   ("peak", "Peak ratio", 15, "ratio"), ("time", "Local s", 14, "num"), ("layout", "Layout", 10, "text"),
                   ("event", "Motion", 18, "text"), ("way", "Pair", 9, "text"), ("part", "Part", 8, "int"),
                   ("bars", "Peak bars", 11, "text")], rows, 24)


def _interval_word(w, rows, repeated):
    def case(r):
        return f"{r['layout']} {r['event']} {r['direction']} · {r['part']}"

    cover = [(case(r), r["bars"], r["cover"]) for r in rows if r["cover"] != "No crossing"]
    if cover:
        w.doc.add_heading("Frame cover review", 1).paragraph_format.page_break_before = True
        w.text("The ratio uses the model’s unconfined cover cutoff of 0.006. The confined core has its own "
               "strain limit. Check local damage and bar restraint wherever the cover cutoff was reached. "
               "Unmatched means the installed schedule and response could not be confirmed together.")
        w.table("Cover crossings and missing audits", ("Interval", "Bars", "Member and cover ratio"),
                cover, (2.45, 1.0, 3.65), (0, 1, 2))
    if repeated:
        w.heading("Locations to review first")
        w.text("The table ranks locations by the number of intervals above unity, then by the peak ratio. "
               "Each row counts a given object once per interval. The earlier and latest bar schedules cover "
               "different motions. The workbook lists every flagged location in Repeated locations.")
        example = []
        for kind in sorted({r["kind"] for r in repeated}):
            found = [r for r in repeated if r["kind"] == kind]
            for r in found[:2]:
                example.append((kind, r["member"], str(r["storey"]), f"{r['earlier']}/{r['first']}",
                                f"{r['latest']}/{r['second']}", f"{r['peak']:.5f}"))
        w.table("Two most frequent locations per comparison", ("Comparison", "Object", "Storey", "Earlier", "Latest", "Peak"),
                example, (1.3, 2.15, .62, .92, .92, .92), (0, 1))
        transfers = [r for r in repeated if r["kind"] == "Transfer / Vn"]
        frequency = max((r["over"] for r in transfers), default=0)
        leaders = [r for r in transfers if r["over"] == frequency]
        summary = "No sampled coupling transfer comparison exceeds unity. "
        if leaders:
            summary = (f"The sampled transfer comparison exceeds unity in {frequency} of {leaders[0]['total']} "
                       f"matched intervals at {len(leaders)} coupling beam locations. ")
        w.text(summary + "Review the simultaneous shear, axial force and moment at the wall face "
               "and the development of the diagonals. Rotation alone cannot verify that load path.")
        w.text("At the wall, verify how the two concrete leaves transfer load to the steel plate through "
               "the studs, splices and anchorage. Keep the net concrete and plate interaction checks separate.")
    matched = [r for r in rows if "plate_ratio" in r and "ratio" in r]
    if not matched:
        return
    w.doc.add_heading("Review by interval and wall direction", 1).paragraph_format.page_break_before = True
    w.text(f"{len(matched)} of {len(rows)} intervals have both location sets. The X and Y columns show the highest net RC "
           "ratio and its storey among 150 X piers and 75 Y piers. Plate interaction and sampled coupling transfer "
           "have independent peaks. See Interval review in Excel for locations, counts and times.")
    w.table("Location checks by interval", ("Layout, motion and part", "Bars", "X net RC", "Y net RC", "Plate N-M-V", "Transfer / Vn"),
            [(case(r), r["bars"], *(f"{float(r[a+'rc_ratio']):.5f} S{r[a+'storey']}" for a in "XY"),
              f"{float(r['plate_ratio']):.5f}", f"{float(r['ratio']):.5f}") for r in matched],
            (2.08, .78, 1.14, 1.14, .95, .95), (0, 1))


def _detail_tables(book, above, piers, beams):
    identity = [("layout", "Layout", 10, "text"), ("event", "Motion", 16, "text"), ("direction", "Axis", 9, "text"),
                ("part", "Part", 7, "int"), ("bars_used", "Bars", 11, "text"), ("storey", "Storey", 10, "int")]
    detail = []
    for r in above:
        check = r.get("review", {})
        detail.append(dict(check, layout=r["Layout"], event=r["Earthquake"], direction=r["Direction"], part=r["Part"],
                           bars_used=r["Bars"], storey=r["Storey"], element=r["Element"], member=r["Member"],
                           original=r["Check"], demand=r["demand"], limit=r["limit"], unit=r["unit"], original_use=r["use"],
                           Finding=r["Finding"], linked=r["Decided by"], linked_use=r["decided"][0] if r.get("decided") else None,
                           record_s=r["start"] + float(check["time_s"]) if check else None))
    _review_sheet(book, "Saved review", "Follow-up of references above unity",
        "The original D/C is unchanged. Matched ratios use different criteria. The net RC value for a storey is its worst individual pier. Times start at the interval unless marked record.",
        identity + [("member", "Member", 17, "text"), ("element", "Object", 23, "text"), ("original", "Comparison", 32, "text"),
        ("original_use", "Original D/C", 15, "ratio"), ("Finding", "Finding", 20, "text"), ("check", "Matched check", 24, "text"),
        ("ratio", "Matched D/C", 15, "ratio"), ("rc_ratio", "Net RC", 14, "ratio"), ("transfer_ratio", "Transfer / Vn", 16, "ratio"),
        ("interaction", "Plate N-M-V", 16, "ratio"), ("time_s", "Force peak s", 15, "num"), ("record_s", "Record s", 15, "num"),
        ("demand", "Demand", 16, "num"), ("limit", "Reference", 16, "num"), ("unit", "Unit or basis", 19, "text"),
        ("evidence", "Saved evidence", 63, "text"), ("action", "Still to verify", 42, "text"),
        ("source", "Source in run folder", 36, "text"), ("run", "Run", 46, "text"),
        ("linked", "Decided by in same run", 38, "text"), ("linked_use", "Run D/C", 15, "ratio")], detail, 98)
    options = _fixed_actions(above, piers, beams)
    if options:
        _review_sheet(book, "Fixed actions", "Sensitivity at saved forces only",
            "Each row changes a single assumption. Counts cover the rows indicated. These bounds cannot predict the response of a modified building.",
            [("member", "Member", 18, "text"), ("option", "Assumption", 28, "text"), ("measure", "Comparison", 26, "text"),
             ("peak", "Highest ratio", 17, "ratio"), ("above", "Above 1", 12, "int"), ("count", "Rows", 10, "int"),
             ("meaning", "Interpretation", 60, "text")], options, 62)
    if piers:
        _review_sheet(book, "Pier envelopes", "Wall and plate envelopes at all accepted steps",
            "Separate local peak times. Fixed-force thickness is a mathematical bound before redistribution, detailing and transfer checks.",
            identity + [("pier", "Pier", 25, "text"), ("rc_ratio", "Net RC ratio", 16, "ratio"),
            ("rc_time_s", "RC peak s", 15, "num"), ("rc_z_m", "RC cut m", 13, "num"), ("rc_shear_kN", "RC kN", 18, "num"),
            ("rc_limit_kN", "RC ref. kN", 18, "num"), ("plate_mm", "Plate mm", 12, "int"), ("plate_ratio", "Plate N-M-V", 16, "ratio"),
            ("plate_time_s", "Plate peak s", 15, "num"), ("plate_ratio_z_m", "Plate cut m", 15, "num"),
            ("required_mm", "Fixed-force bound mm", 19, "num"), ("required_time_s", "Bound peak s", 16, "num"),
            ("required_mm_z_m", "Bound cut m", 15, "num"), ("run", "Run", 46, "text")], piers)
    if beams:
        _review_sheet(book, "Coupling transfer", "Simultaneous sampled actions at coupling beams",
            "Review 58 sensitivity only. All signed actions are at the indicated local time. This comparison cannot verify diagonal development or anchorage.",
            identity + [("beam", "Beam ID", 11, "text"), ("ratio", "Demand / Vn", 16, "ratio"),
            ("design_ratio", "Demand / 0.87 Vn", 17, "ratio"), ("demand_kN", "Demand kN", 18, "num"),
            ("nominal_kN", "Vn kN", 18, "num"), ("design_kN", "0.87 Vn kN", 17, "num"),
            ("time_s", "Local s", 12, "num"), ("V_kN", "V kN", 17, "num"), ("N_kN", "N kN", 17, "num"),
            ("M_kNm", "M kNm", 17, "num"), ("samples", "Samples", 11, "int"), ("opening", "Opening", 24, "text"),
            ("bars", "Bars per diagonal", 14, "int"), ("diameter_mm", "Bar mm", 11, "int"), ("angle_deg", "Angle deg", 13, "num"),
            ("run", "Run", 46, "text")], beams)


def _review_word(w, above, piers, beams):
    linked = [r for r in above if r.get("review")]
    if not linked:
        return
    w.heading("What the saved histories explain")
    counts = Counter(r["Finding"] for r in linked)
    w.text(f"{len(linked)} of {len(above)} flagged rows match saved histories. "
           f"{len(linked) - counts['Within screen']} have an additional diagnostic above unity. These include "
           f"{counts['RC >1']} concrete channel, {counts['N-M-V >1']} plate interaction and {counts['Transfer >1']} transfer comparisons. "
           "These counts describe diagnostic rows. A pier can appear repeatedly. The original project decisions remain unchanged.")
    entries = []
    for key in sorted({r["key"] for r in linked}):
        items = [r for r in linked if r["key"] == key]
        peak = max(items, key=lambda r: float(r["review"]["ratio"]))
        entries.append((peak["Check"], str(len(items)), peak["Matched check"], peak["Matched D/C"],
                        str(sum(r["Finding"] != "Within screen" for r in items))))
    w.table("Matched checks and additional flags", ("Original reference", "Rows", "Related screen", "Peak D/C", "Still flagged"),
            entries, (2.6, .6, 2.2, .9, .8), (0, 2))
    w.text("Column compression uses the installed bars and the project 0.80 P0 expression. This cannot establish the factored axial limit, "
           "biaxial strength or confinement detailing. Brace deformation screens address extension and shortening. "
           "Gussets, restraint, fracture and receivers remain separate checks.")
    if not piers or not beams:
        w.text("Full location tables could not be matched. Check the evidence manifest.")
        return

    def highest(data, key):
        return max(data, key=lambda r: float(r[key]))

    def where(r):
        return f"{r['layout']} {r['event']} {r['direction']}, part {r['part']}, S{r['storey']}"

    def n_over(data, key):
        return sum(float(r[key]) > 1 for r in data)

    rc, plate, bound = (highest(piers, k) for k in ("rc_ratio", "plate_ratio", "required_mm"))
    beam = highest(beams, "ratio")
    w.doc.add_heading("Checks beyond the reported peak locations", 1).paragraph_format.page_break_before = True
    w.text("The wall review reads all accepted steps. The coupling comparison uses sampled simultaneous actions. "
           "Peak times below are seconds from the start of the selected interval.")
    w.table("Independent maxima across the matched intervals", ("Comparison", "Above 1", "Peak", "Layout and interval", "Location", "Time s"),
            [(label, f"{n_over(data, k)}/{len(data)}", f"{float(x[k]):.5f}", where(x), x.get("pier", x.get("beam")), f"{float(x[time]):.5f}")
             for label, data, x, k, time in (("Net RC stress", piers, rc, "rc_ratio", "rc_time_s"),
                  ("Plate N-M-V", piers, plate, "plate_ratio", "plate_time_s"),
                  ("Transfer / Vn", beams, beam, "ratio", "time_s"),
                  ("Transfer / 0.87 Vn", beams, highest(beams, "design_ratio"), "design_ratio", "time_s"))],
            (1.35, 1.0, .85, 1.8, 1.6, .85), (0, 3, 4))
    w.heading("Wall force transfer")
    w.text(f"{rc['pier']} carries {float(rc['rc_shear_kN']):,.1f} kN in the RC channel against {float(rc['rc_limit_kN']):,.1f} kN. "
           "This comparison uses the net concrete leaves and 0.8 times the pier length. The governing residual check includes jamb links "
           "and uses a different area and strength. Verify the load path and interface forces before relying on plate capacity.")
    w.heading("Plate interaction")
    w.text(f"The largest fixed-force thickness bound is {float(bound['required_mm']):.2f} mm at {where(bound)}, {bound['pier']}. "
           "The calculation holds the recorded plate actions fixed. A thicker plate would alter both stiffness and the remaining concrete area. "
           "An independent vertical strain envelope cannot demonstrate simultaneous stress, buckling resistance or anchorage.")
    w.heading("Coupling beams")
    w.text("The TESTED hinge has a small rising plateau. Check the rotation and the separate Review 58 sensitivity "
           "(|V| + 2|M|/L + |N| tan θ) / Vn. It uses concurrent V, N and M at each saved sample. "
           f"The largest nominal comparison uses {float(beam['demand_kN']):,.1f} kN against {float(beam['nominal_kN']):,.1f} kN. "
           "Verify diagonal development and local transfer within the available pier length. The sensitivity is a diagnostic, not a code criterion.")
    w.text("See Saved review, Pier envelopes and Coupling transfer in Excel for the original data and traceable locations.")
    w.doc.add_heading("What changes at fixed forces", 1).paragraph_format.page_break_before = True
    w.text("Each comparison changes one assumption at a time. None of the options has been installed or analysed as a revised structure. "
           "Areas, stiffnesses, confinement, inertia and force paths would need to be checked together.")
    w.table("Bounds at unchanged demand", ("Member", "Assumption", "Comparison", "Peak", "Above 1 / rows"),
            [(r["member"], r["option"], r["measure"], f"{r['peak']:.5f}", f"{r['above']} / {r['count']}")
             for r in _fixed_actions(above, piers, beams)], (1.15, 1.85, 2.1, .85, 1.05), (0, 1, 2))
    targets = sorted({p["pier"] for p in piers if int(p["storey"]) == 1 and float(p["plate_ratio"]) > 1})
    if targets:
        w.text("The plate sensitivity applies only to " + " and ".join(targets) + ". The thickness ratio compares the minimum mathematical "
               "thickness at the saved actions with the assumed thickness. It does not check the connection or the change in wall stiffness.")
    w.text("The concrete grade sensitivity uses the cube strength appropriate to each original comparison. The recorded core laws remain unchanged. "
           "Column axial force under earthquake loading cannot replace a factored design combination. The bar area sensitivity keeps the "
           "recorded number and angle of diagonals. Check development length and fit before considering a larger diameter.")
    w.text("The original 14-bar diagonal at storey 6 illustrates the fit problem. With the project development estimate, "
           "changing Ø32 to Ø40 at the same angle moves the projected end including cover from 1,860 to 2,313 mm. "
           "This exceeds the 2,000 mm pier. The estimate uses an extrapolation for Fe550. It does not qualify an anchorage.")
    w.text("Use the recorded controls to plan the connection and confinement review. No modified section has been verified. "
           "Method context for interpreting actions and deformations separately comes from PEER Report 2017/06, "
           "Guidelines for Performance-Based Seismic Design of Tall Buildings, Chapter 6 and Appendix E.")


def office(source, target):
    """Excel and Word with the same tables and pictures. Gives both paths."""
    from components.nonlinear_time_history.run_report import _Book, _Word
    from components.nonlinear_time_history.report_tables import Column as C, Table
    from components.ui import run_checks

    data = shown.read(source)
    drawn = pictures(source, data, draw=False)
    refs = run_checks._references(data, run_checks._pages(Path(source)))
    covered = len({r["run"] for r in refs})
    above = [r for r in refs if r["Result"] == "Review >1"]
    piers = run_checks._members(above, "Piers.csv", "pier", 225)
    beams = run_checks._members(above, "Coupling.csv", "beam", 100)
    intervals = list(_interval_review(data, refs, piers, beams))
    repeated = _repeat_locations(piers, beams)
    comparisons = list(run_checks.reference_summary(refs))
    strengths = list(_paths(data, refs))
    columns = list(run_checks.column_evidence(data))
    linked_pass = sum(bool(r.get("decided")) and r["decided"][0] <= 1 for r in above)
    extra = sum(r["Finding"].endswith(">1") for r in above)
    cover = sum(r["cover"] not in ("Unmatched", "No crossing") for r in intervals)
    missing = sum(r["cover"] == "Unmatched" for r in intervals)
    note = (f"Reference pages matched {covered} of {len(data['Response'])} runs. "
            f"{len(above)} comparisons exceed 1. {linked_pass} have a linked project check within limits. "
            f"{extra} further diagnostics exceed 1. Cover crossings in {cover} intervals, {missing} audits unmatched.")
    bars = {r["run"]: r.get("bars", "") for r in data["Response"]}

    class Book(_Book):
        def _dashboard(self):
            sheet, wrap = self.dashboard, self.style(text_wrap=True, align="left")
            self._title(sheet, "Results for the final sizes, M0 to M6", shown.summary(data))
            report_note = note + (f" See Saved review for {sum('review' in r for r in above)} matched rows. Acceptance remains open." if above else "")
            sheet.merge_range(2, 0, 2, 4, report_note, self.style(bold=True, bg_color="#FFEDC5", font_color="#784000", text_wrap=True))
            sheet.set_row(2, 56)
            self._header(sheet, 3, ("Member", "Size", "Gravity, ESM, MRSM", "NLTHA", "Decision"))
            for line, row in enumerate(self.tables["Sizes"].rows, 4):
                for k, key in enumerate(("member", "size", "linear_use", "nonlinear_use", "decision")):
                    if key.endswith("_use"):
                        found = self.style(num_format="0.00", align="center")
                        sheet.write_formula(line, k, f"=IF('Sizes'!{'C' if key == 'linear_use' else 'E'}{line + 1}=\"\",\"\",'Sizes'!{'C' if key == 'linear_use' else 'E'}{line + 1})", found, "" if row[key] is None else row[key])
                    else:
                        sheet.write(line, k, row[key], wrap)
            for line, text in enumerate(NOTE, 6 + len(self.tables["Sizes"].rows)):
                sheet.write(line, 0, text, self.style(font_color="#6B7F89", font_size=9))
            for k, width in enumerate((18, 62, 14, 14, 44)):
                sheet.set_column(k, k, width)
            sheet.set_landscape(), sheet.fit_to_pages(1, 1)

        def _settings(self):
            return None

        def _literature(self):
            _column_table(self, columns)
            if strengths:
                _review_sheet(self, "Strength paths", "Trial 3 material and acceptance paths",
                    "M45 cube · 36 MPa plain cylinder · Fe550. Each peak is independent. Counts include only runs with a recorded check.",
                    [("cohort", "Coverage", 18, "text"), ("count", "Runs", 9, "int"), ("name", "Check", 25, "text"),
                     ("basis", "Basis", 21, "text"), ("use", "Highest D/C", 15, "ratio"), ("case", "Peak run", 28, "text"),
                     ("storey", "Storey", 10, "text"), ("location", "Object", 28, "text"), ("bars", "Bars", 12, "text"),
                     ("meaning", "Material and comparison", 64, "text"), ("key", "Project key", 27, "text")], strengths, 58)
            _interval_sheet(self, intervals)
            if repeated:
                _repeat_sheet(self, repeated)
            if above:
                _detail_tables(self, above, piers, beams)
            sheet = self.book.add_worksheet("References")
            self._title(sheet, "Supplementary comparisons", note)
            fields = ("Layout", "Earthquake", "Direction", "Part", "Bars", "Member", "Check", "D/C", "Result", "Storey", "Element", "Decided by", "Code or source")
            self._header(sheet, 3, fields)
            for k, width in enumerate((9, 16, 11, 7, 11, 19, 43, 12, 15, 10, 25, 46, 78)):
                sheet.set_column(k, k, width)
            for line, row in enumerate(refs, 4):
                values = dict(row, Bars=bars[row["run"]])
                sheet.set_row(line, max(48, 15 * (2 + len(row["Code or source"] or "") // 65)))
                for k, key in enumerate(fields):
                    if key == "D/C" and row["use"] >= 0:
                        sheet.write_number(line, k, row["use"], self.style(num_format="0.00000###"))
                    else:
                        flag = key == "Result" and row[key] in ("Review >1", "Open")
                        sheet.write_string(line, k, str(values[key] or "—"), self.style(text_wrap=True, bg_color="#FFEDC5" if flag else "#F0F6F8" if line % 2 else "#FFFFFF"))
            if refs:
                sheet.autofilter(3, 0, 3 + len(refs), len(fields) - 1)
            sheet.freeze_panes(4, 2), sheet.set_landscape(), sheet.fit_to_pages(1, 0)
            sheet = self.book.add_worksheet("Sources")
            self._title(sheet, "Sources", "NBC 105:2025 is the main standard.")
            self._header(sheet, 3, ("Source", "Part", "Used for"))
            for line, row in enumerate(SOURCES, 4):
                for k, value in enumerate(row):
                    sheet.write(line, k, value, self.style(text_wrap=True, align="left"))
            for k, width in enumerate((34, 34, 70)):
                sheet.set_column(k, k, width)
            sheet = self.book.add_worksheet("Checks and clauses")
            self._title(sheet, "Clause and source of every check", "Decides: pass or fail. Comparison: for information only.")
            self._header(sheet, 3, CLAUSES)
            for line, row in enumerate(check_sources.rows(), 4):
                for k, key in enumerate(CLAUSE_KEYS):
                    sheet.write(line, k, row[key], self.style(text_wrap=True, align="left", valign="top"))
            for k, width in enumerate((16, 44, 12, 52, 62, 90)):
                sheet.set_column(k, k, width)
            sheet.freeze_panes(4, 2), sheet.set_landscape(), sheet.fit_to_pages(1, 0)

    target.mkdir(parents=True, exist_ok=True)
    paths = [target / f"{shown.NAME}.{kind}" for kind in ("xlsx", "docx")]
    made = tables(data)
    if comparisons:
        made["Review by bars"] = Table("Review by bars", "Supplementary comparisons by beam reinforcement",
            (C("bars", "Bars", "@"), C("member", "Member", "@"), C("check", "Comparison", "@"),
             C("valid", "Valid", "0"), C("above", "Above 1", "0"), C("gaps", "Invalid", "0"),
             C("use", "Highest ratio", "0.00000###"), C("location", "Layout and motion", "@"),
             C("storey", "Storey", "@"), C("element", "Element", "@"),
             C("decided_use", "Highest deciding D/C", "0.00"), C("decided_by", "Check that decides", "@")), comparisons,
            f"{covered} matching pages. Latest and paired name the bar sets. Counts use unrounded ratios. Missing pages and absent hardware are excluded.")
    Book(paths[0], dict(tables=made, plan={}), drawn)
    w = _Word(dict(tables={}), drawn)
    w.doc.add_heading("Results for the final sizes, M0 to M6", 0)
    w.text(shown.summary(data))
    w.text(note + " The References sheet lists the comparisons and their basis. Review 63 covers the original seven intervals.")
    w.heading("Sizes")
    rows = [r[:5] for r in shown.table(data, shown.VIEWS[0])[1]]
    w.table("Sizes and highest D/C ratios", ("Member", "Size", "Gravity, ESM, MRSM", "NLTHA", "Decision"), rows, (1.1, 2.9, .9, .7, 1.2), (0, 1, 4))
    w.bullets(NOTE)
    w.figure("01_Uses")
    w.heading("Gravity, ESM, MRSM and NLTHA apart")
    w.text("Gravity, ESM and MRSM. " + shown.DESIGN)
    w.text("NLTHA. " + shown.REAL)
    show = lambda v, form=".2f": "—" if v is None else format(v, form)
    w.table("Highest D/C ratio by method and coverage of the governing NLTHA checks",
            ("Member", "Gravity", "ESM", "MRSM", "NLTHA", "Layouts", "NLTHA checks"),
            [(r["member"], *(show(r[k], ".5f") for k in ("Gravity", "ESM", "MRSM", "NLTHA")),
              r["where"], f"{r['status']} · {r['coverage']}") for r in made["By method"].rows],
            (1.45, .85, .85, .85, .85, 1.5, 1.65), (0, 5, 6))
    if data.get("Sections"):
        w.heading("Comparisons above 1 and what decides")
        w.text(READING_NOTE)
        w.table("Rule, clause and deciding check", READING_HEADS, reading_rows(readings()), (1.25, .55, 1.3, 1.6, 1.3, .55, .75), (0, 2, 3, 4))
        for r in readings():
            w.text(f"{r['name']}. {r['compares']} {r['why']}")
        w.heading("Whole sections")
        w.text(SECTION_NOTE)
        w.table("Whole wall section and coupling beam diagonals, highest of all runs", SECTION_HEADS, section_rows(shown.sections(data)), (1.35, .6, .65, 1.1, 1.05, .6, .95, .6, .85), (0, 3, 4, 6, 8))
    w.heading("Drift, top displacement and base shear")
    rows = [(f"{r[0]} {r[1]} {r[2]}" + (f" part {r[3]}" if r[3] != "1" else "") + f" · {r[4]}", *r[5:12]) for r in shown.table(data, shown.VIEWS[1])[1]]
    w.table("Finished runs. The drift limit is 2.5 %", ("Run", "Top X (mm)", "Top Y (mm)", "Drift X (%)", "Drift Y (%)", "Shear X (kN)", "Shear Y (kN)", "Highest D/C"), rows, (2.2, .8, .8, .8, .8, .9, .9, .8), (0,))
    w.figure("02_Response")
    w.heading("Members in each layout")
    w.figure("03_Layouts")
    w.heading("Gravity, ESM and MRSM")
    rows = [(f"{r['layout']} {r['state']}", f"{float(r['period_s']):.2f}", *(f"{float(r[f'base_shear_{a}_kN']):,.0f}" for a in "XY"), *(f"{max(float(r[f'{m}_drift_{a}_percent']) for m in ('ESM', 'MRSM')):.2f}" for a in "XY"),
             *(f"{max(float(r[f'{m}_top_{a}_mm']) for m in ('ESM', 'MRSM')):,.0f}" for a in "XY")) for r in data["Linear"]]
    w.table("The larger value of ESM and MRSM. Drift limits 2.5 % at ULS and 0.6 % at SLS", ("Layout", "Period (s)", "Shear X (kN)", "Shear Y (kN)", "Drift X (%)", "Drift Y (%)", "Top X (mm)", "Top Y (mm)"), rows, (1.2, .8, 1, 1, .9, .9, .9, .9), (0,))
    w.figure("04_Linear")
    w.doc.add_page_break()
    if "Damper peaks" in made:
        w.heading("Damper force and travel")
        w.text(DAMPER_NOTE)
        peaks = made["Damper peaks"]
        w.table("Peaks by layout and beam bars", ("Layout", "Bars", "Runs", "Force D/C", "Force location", "Travel D/C", "Travel location"),
                [tuple("—" if row[c.key] is None else f"{row[c.key]:.5f}" if c.key in ("force", "stroke") else str(row[c.key])
                       for c in peaks.columns) for row in peaks.rows], (.6, .65, .5, .75, 1.9, .75, 1.9), (0, 1, 4, 6))
    if "Damper results" in made:
        w.text(made["Damper results"].note)
        w.table("Dampers in every finished run", ("Run", "Storey, along", "Force (kN)", "Design force (kN)", "Force D/C", "Travel (mm)", "Design stroke (mm)", "Stroke D/C", "End work (kJ)"),
                [(f"{r['layout']} {r['event']} {r['direction']}", f"{r['storey']}, {r['along']}", show(r["force_kN"], ",.0f"), show(r["design_force_kN"], ",.0f"), show(r["force_use"]),
                  show(r["stroke_mm"], ".1f"), show(r["design_stroke_mm"], ".1f"), show(r["stroke_use"]), show(r["energy_kJ"], ",.0f")) for r in made["Damper results"].rows],
                (1.7, .7, .7, .8, .6, .7, .8, .6, .7), (0, 1))
    w.doc.add_page_break()
    w.heading("References above unity")
    w.text(note)
    w.text("These references include design stresses, concrete without the steel plate, initial buckling and first yield. "
           "The last column shows the highest linked project ratio across the group. It can occur on a different object or in another interval.")
    w.text("These comparisons use different limits from the governing checks. Review load transfer, anchorage and restraint before accepting a size.")
    w.text("Latest and paired name the bar sets. Counts use unrounded ratios and include only valid comparisons on matched pages. "
           "The schedules cover different motions. A difference between peaks cannot isolate the effect of a bar change.")
    w.table("Flagged comparisons by beam bars", ("Member and comparison", "Bars", "Above 1 / valid", "Highest ratio", "Layout and motion", "Storey", "Decided by"),
            [(f"{r['member']} · {r['check']}", r["bars"], f"{r['above']} / {r['valid']}",
              run_checks.reference_text(r["use"]), r["location"], str(r["storey"]),
              "Not checked" if r["decided_use"] is None else f"{r['decided_use']:.2f} · {r['decided_by']}") for r in comparisons if r["above"]],
            (2.1, .65, .75, .8, 1.5, .6, 1.75), (0, 1, 4, 6))
    w.text("Gross concrete wall comparisons exclude plate resistance. Verify how the wall transfers force to the plate. "
           "Check brace restraint and receiver forces together. Compare coupling shear with rotation at the same member and time. "
           "Plate interaction and strain maxima may come from different locations.")
    _path_word(w, strengths, covered, len(data["Response"]), columns)
    _review_word(w, above, piers, beams)
    _interval_word(w, intervals, repeated)
    w.heading("Sources")
    w.table("Standards", ("Source", "Part", "Used for"), SOURCES, (1.6, 1.6, 2.6), (0, 1, 2))
    w.table("Clause of every check. A comparison is for information only", CLAUSES[:5], [tuple(r[k] for k in CLAUSE_KEYS[:5]) for r in check_sources.rows()], (.9, 1.5, .8, 1.7, 2.1), (0, 1, 2, 3, 4))
    w.table("Documents", ("Title", "Authors or publisher", "Year", "Link"), check_sources.used(), (2.6, 2.2, .6, 1.6), (0, 1, 2, 3))
    w.doc.save(str(paths[1]))
    return paths


def to_site(source, results, site):
    """Stage the summary after the individual page so that its references are included."""
    target = results / "Sizes"
    target.mkdir(parents=True, exist_ok=True)
    for path in source.iterdir():
        if path.suffix in (".csv", ".md", ".png"):
            shutil.copyfile(path, target / path.name)
    export_summary(target, site)


def export_summary(target, site):
    """Refresh both indexed reports from the staged tables, including partial directions."""
    from components.validation import report_folder

    data = shown.read(target)
    if data["Response"] and (site / "REPORTS/INDEX.csv").is_file():
        reports = site / shown.REPORT.relative_to(shown.ROOT)
        for paths, name in ((office(target, reports), "Results for the final sizes"), (layout_report.write(target, reports), "Comparison of the layouts M0 to M6")):
            for path, kind in zip(paths, ("Excel workbook", "Word report")):
                report_folder.add_file(site / "REPORTS", path.relative_to(site / "REPORTS").as_posix(), layout="M0–M6", stage="Trial 3 (final sizes), short nonlinear runs",
                                       report=f"{kind} · {name}, {len(data['Response'])} of {shown.RUNS} runs", basis="Research review")


if __name__ == "__main__":
    if "--linear" in sys.argv:
        linear(sys.argv[1], sys.argv[sys.argv.index("--linear") + 1])
    print(update(sys.argv[1]), "finished runs")
