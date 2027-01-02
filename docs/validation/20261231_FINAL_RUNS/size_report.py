"""Drift, top movement, base shear and the use of every member in all finished runs with the final sizes, and the decision about each size.

    python -B docs/validation/20261231_FINAL_RUNS/size_report.py <outputs folder>                            new runs, tables, pictures, Excel and Word
    python -B docs/validation/20261231_FINAL_RUNS/size_report.py <outputs folder> --linear <results folder>   gravity, ESM and MRSM again, from check_trials.py

``nonlinear_publish.py`` calls ``update`` after every finished run, so the form and GitHub always have the newest state. No solver runs here.
A size is kept when no check of gravity, ESM, MRSM and of the finished runs is over 1. [REF docs/source/components/ui/size_results.py.md]
"""
from __future__ import annotations

from collections import Counter
import csv
import json
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT), str(HERE), str(HERE.parent / "20261230_OUTRIGGER_BEAMS")]
import check_runs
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
NOTE = ("Every run names its bars. New runs have the continuous beam bars with a stirrup leg for each bar, earlier runs the set before. The sizes are the same. Gravity, ESM and MRSM belong to the new bars.",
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
    out = {k: first[k] for k in ("run", "layout", "event", "direction", "part")} | dict(bars="new" if bar_pack.bar_set(folder) == "second" else "earlier", start_s=float(run["plan"].get("start_s") or 0), length_s=round(float(run["time"][-1]), 3))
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
    _write(target / "Sizes.csv", decisions(checks, shown.read(target)["Linear"], sizes_now()))
    page(target, checks)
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
    text += [check_runs.page(checks), "## Pictures", "", *(f"![{title}]({path.name})\n" for _, title, path in pictures(target, data)), "## Notes", "", *(f"- {n}" for n in NOTE), "",
             "Tables: [Sizes](Sizes.csv), [Response](Response.csv), [Checks](Checks.csv), [Results](Results.csv), [Linear](Linear.csv), [Methods](Methods.csv) (gravity, ESM and MRSM apart), [Dampers](Dampers.csv). Written by `size_report.py`.", ""]
    (target / "README.md").write_text("\n".join(text), encoding="utf-8", newline="\n")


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
        if counts[run["run"]] != 1 or bars not in ("earlier", "new") or not shown._complete_checks(run, selected):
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
             C("stroke_mm", "Recorded stroke (mm)", "0.0"), C("design_stroke_mm", "Design stroke (mm)", "0.0"), C("rated_stroke_mm", "Rated stroke (mm)", "0"), C("stroke_use", "Stroke D/C", "0.00"),
             C("speed_m_s", "Speed (m/s)", "0.000"), C("energy_kJ", "Energy (kJ)", n), C("energy_share_percent", "Share of input (%)", "0.0")), clean(data["Dampers"]),
            "Two separate limits. Force: recorded force × 1.277 against 3,000 kN. Stroke: 1.3 × recorded stroke + 10 mm against 125 mm. The 1.3 comes from ASCE 7-22 §18.2.4.6, p. 207. The rating is a project assumption until a maker confirms it.")
    peaks = list(damper_peaks(data))
    if peaks:
        by_name["Damper peaks"] = Table("Damper peaks", "Peak damper ratios by layout and bar schedule",
            (C("layout", "Layout", t), C("bars", "Bars", t), C("count", "Intervals", "0"),
             C("force", "Force D/C", "0.00000"), C("force_at", "Force motion and location", t),
             C("stroke", "Travel D/C", "0.00000"), C("stroke_at", "Travel motion and location", t)), peaks, DAMPER_NOTE)
    return by_name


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
    comparisons = list(run_checks.reference_summary(refs))
    note = (f"Reference pages matched {covered} of {len(data['Response'])} runs. "
            f"{len(above)} comparisons exceed 1. Missing pages stay open.")
    bars = {r["run"]: r.get("bars", "") for r in data["Response"]}

    class Book(_Book):
        def _dashboard(self):
            sheet, wrap = self.dashboard, self.style(text_wrap=True, align="left")
            self._title(sheet, "Results for the final sizes, M0 to M6", shown.summary(data))
            sheet.merge_range(2, 0, 2, 4, note, self.style(bold=True, bg_color="#FFEDC5", font_color="#784000", text_wrap=True))
            sheet.set_row(2, 30)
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
            f"{covered} matching pages. Latest means new bars. Counts use unrounded ratios. Missing pages and absent hardware are excluded.")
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
        w.table("Dampers in every finished run", ("Run", "Storey, along", "Force (kN)", "Design force (kN)", "Force D/C", "Stroke (mm)", "Design stroke (mm)", "Stroke D/C", "Energy (kJ)"),
                [(f"{r['layout']} {r['event']} {r['direction']}", f"{r['storey']}, {r['along']}", show(r["force_kN"], ",.0f"), show(r["design_force_kN"], ",.0f"), show(r["force_use"]),
                  show(r["stroke_mm"], ".1f"), show(r["design_stroke_mm"], ".1f"), show(r["stroke_use"]), show(r["energy_kJ"], ",.0f")) for r in made["Damper results"].rows],
                (1.7, .7, .7, .8, .6, .7, .8, .6, .7), (0, 1))
    w.doc.add_page_break()
    w.heading("References above unity")
    w.text(note)
    w.text("A ratio above 1 in this table is no failed member. The limits use a design strength without confinement, a wall without its steel plate, or the first yield of steel. "
           "The last column gives the highest check with the real strength in the same runs, and that check decides.")
    w.text("These comparisons use different limits from the governing checks. Review load transfer, anchorage and restraint before accepting a size.")
    w.text("Latest means new beam bars. Counts use unrounded ratios and include only valid comparisons on matched pages. "
           "The schedules cover different motions. A difference between peaks cannot isolate the effect of a bar change.")
    w.table("Flagged comparisons by beam bars", ("Member and comparison", "Bars", "Above 1 / valid", "Highest ratio", "Layout and motion", "Storey", "Decided by"),
            [(f"{r['member']} · {r['check']}", r["bars"], f"{r['above']} / {r['valid']}",
              run_checks.reference_text(r["use"]), r["location"], str(r["storey"]),
              "Not checked" if r["decided_use"] is None else f"{r['decided_use']:.2f} · {r['decided_by']}") for r in comparisons if r["above"]],
            (2.1, .65, .75, .8, 1.5, .6, 1.75), (0, 1, 4, 6))
    w.text("Gross concrete wall comparisons exclude plate resistance. Verify how the wall transfers force to the plate. "
           "Check brace restraint and receiver forces together. Compare coupling shear with rotation at the same member and time. "
           "Plate interaction and strain maxima may come from different locations.")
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
        for path, kind in zip(office(target, site / shown.REPORT.relative_to(shown.ROOT)), ("Excel workbook", "Word report")):
            report_folder.add_file(site / "REPORTS", path.relative_to(site / "REPORTS").as_posix(), layout="M0–M6", stage="Trial 3 (final sizes), short nonlinear runs",
                                   report=f"{kind} · Results for the final sizes, {len(data['Response'])} of {shown.RUNS} runs", basis="Research review")


if __name__ == "__main__":
    if "--linear" in sys.argv:
        linear(sys.argv[1], sys.argv[sys.argv.index("--linear") + 1])
    print(update(sys.argv[1]), "finished runs")
