"""One schedule of member sizes, steel and NBC results by storey for all layouts, as an Excel and a Word file.

    python -m components.nbc105.sizing_schedule "<M0>" "<M1>" ... [--compare "Present=<folder with the layouts>"]

[REF NBC105-2025 §3.6.1, printed pp. 19–20; §5.5.3, printed p. 37; Annex A §§4–5, printed pp. 60–80]
[REF docs/source/components/nbc105/sizing_schedule.py.md]

The sizes come from the analysed models, and the steel from the reinforcement design of each layout. The load combinations come from
``combination_checks``. A size that differs between the layouts is written with the names of its layouts, so the reader sees at once whether one
size set is used everywhere. A pass is a number inside its limit, not a design approval.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import re
import time

from components.inputs.output_contract import atomic_json
from components.nbc105.combination_checks import GROUPS, STATES, latest, run as run_combinations, storey
from components.nbc105.reinforcement_design import BRACE_FY, latest_design

FOLDER, WORKBOOK, REPORT, CARD = "Sizing_schedule", "Sizing_Schedule.xlsx", "Sizing_Schedule.docx", "Sizing_Schedule.json"
SIZES = dict(columns="Columns (mm)", beams="Beams (mm)", slab="Slab (mm)", coupling="Coupling beams, span × depth × thickness (mm)",
             braces="Steel braces", dampers="FVD legs")
OWN = ("braces", "dampers")         # these belong to a layout by definition, so a difference is not a deviation
SCOPE = ("Research output, not a design approval. Pass counts cover paired force checks and separate gravity. "
         "Review wall geometry, brace classification, detailing, slab and connection capacities separately.")
BASIS = (
    ("Load combinations", "NBC 105:2025 §3.6.1", "pp. 19–20", "1.2 DL + 1.5 LL; DL + 0.3 LL ± E; 0.9 DL ± E. The live load share 0.3 is for floors that are not storage."),
    ("Storey drift", "NBC 105:2025 §5.5.3", "p. 37", "0.025 of the storey height at ULS and 0.006 at SLS."),
    ("Length of a wall", "NBC 105:2025 Annex A §5.1(3)", "p. 76", "The length of a wall is at least four times its thickness."),
    ("Walls with openings", "NBC 105:2025 Annex A §5.6(1)", "p. 79", "Shear strength is checked on the horizontal planes that pass through the openings."),
    ("Shear stress of walls", "NBC 105:2025 Annex A §5.2", "p. 77", "The mean shear stress stays below the largest value for the concrete grade."),
    ("Horizontal wall bars", "ACI 318-19 Eq. 18.10.3.1, side reference", "–", "Sized for three times the analysis shear, up to the NBC stress limit. NBC 105:2025 has no such factor, and it only adds steel."),
    ("Coupling beams", "NBC 105:2025 Annex A §5.5", "pp. 78–79", "Diagonal bars carry the whole earthquake shear when the stress is high."),
    ("Beams and columns", "NBC 105:2025 Annex A §§4.1–4.3", "pp. 60–72", "Bending, capacity shear and confining hoops."),
    ("Brace slenderness", "NBC 105:2025 Annex B §6.1.1", "p. 93", "Eq. 6.1.1 for X. Eq. 6.1.2 for inverted V. K = 1, full pin-to-pin length."),
    ("Adjoining members", "NBC 105:2025 Annex B §6.2", "p. 94", "Separate sensitivity outside the ordinary totals. See AdjacentCapacity and TrialBars for G ± 2.75E."),
)


def _size(row):
    return f"{row['width_mm']:.0f} × {row['depth_mm']:.0f}"


def _section(name):
    found = re.fullmatch(r"(\d+)\*(\d+)\*(\d+) SHS", name)
    return "SHS {} × {} × {}".format(*found.groups()) if found else name


def _counted(values, always=False):
    """The sizes of one storey. Several sizes are written with their number of members."""
    count = Counter(values)
    if always:
        return ", ".join(f"{n} × {text}" for text, n in sorted(count.items()))
    return ", ".join(text if len(count) == 1 else f"{text} ({n})" for text, n in sorted(count.items()))


def layout_sizes(layout):
    """Sizes of one layout: ``{storey: {element: text}}``. [REF docs/source/components/nbc105/sizing_schedule.py.md]"""
    design, levels = layout["design"], layout["levels"]
    found = defaultdict(lambda: defaultdict(list))
    for group, text in (("beams", _size), ("columns", lambda r: f"{r['size_mm']:.0f} × {r['size_mm']:.0f}")):
        for row in {(r[group[:-1]], r["z_m"]): r for r in design[group]}.values():
            found[storey(group, row["z_m"], levels)][group].append(text(row))
    for row in design["walls"]:
        found[storey("walls", row["z_m"], levels)][f"Wall {row['length_mm'] / 1e3:.1f} m long"].append(f"{row['thickness_mm']:.0f}")
    for row in design["coupling_beams"]:
        text = f"{row['span_m']:.1f} m × {1e3 * row['depth_m']:.0f} × {1e3 * row['thickness_m']:.0f}"
        found[storey("walls", row["z_m"], levels)]["coupling"].append(text)
    for row in design["braces"]:
        shape = row["brace_layout"] + " " if row.get("brace_layout") in ("V", "Inverted V") else ""
        found[storey("walls", row["z_m"], levels)]["braces"].append(shape + _section(row["section"]))
    for row in layout["devices"]:
        found[row["storey"]]["dampers"].append(f"Cd {row['Cd']:g} kN(s/m)^{row['alpha']:g}")
    out = {level: {key: _counted(values, key in OWN) for key, values in sizes.items()} for level, sizes in found.items()}
    for level, slabs in layout["slabs"].items():
        out.setdefault(level, {})["slab"] = _counted(f"{1e3 * t:.0f}" for t in slabs)
    return out


def _elements(sizes):
    walls = sorted({key for own in sizes.values() for row in own.values() for key in row if key.startswith("Wall ")})
    return ["columns", "beams", "slab", *walls, *(k for k in ("coupling", *OWN) if any(k in row for own in sizes.values() for row in own.values()))]


def _header(key):
    return SIZES.get(key, f"{key}, thickness (mm)")


def size_rows(layouts):
    """One row for each storey, top storey first, and the elements whose size differs between layouts.

    [REF docs/source/components/nbc105/sizing_schedule.py.md]
    """
    sizes = {layout["name"]: layout_sizes(layout) for layout in layouts}
    rows, different = [], []
    for level, height in reversed(list(enumerate(layouts[0]["levels"], 1))):
        row = dict(storey=level, level_m=round(height, 3))
        for key in _elements(sizes):
            same = defaultdict(list)
            for name, own in sizes.items():
                same[own.get(level, {}).get(key, "")].append(name)
            if key in OWN:
                same.pop("", None)
            if key in OWN or len(same) > 1:
                row[key] = "; ".join(f"{', '.join(names)}: {text or 'none'}" for text, names in same.items())
            else:
                row[key] = next(iter(same))
            if key not in OWN and len(same) > 1 and _header(key) not in different:
                different.append(_header(key))
        rows.append(row)
    return rows, different


def joined(rows):
    """Neighbouring storeys with equal sizes in one row. [REF docs/source/components/nbc105/sizing_schedule.py.md]"""
    out = []
    for row in rows:
        own = {k: v for k, v in row.items() if k not in ("storey", "level_m")}
        if out and out[-1]["own"] == own:
            out[-1]["low"] = row["storey"]
        else:
            out.append(dict(own=own, high=row["storey"], low=row["storey"]))
    return [dict(r["own"], storeys=f"{r['low']}–{r['high']}" if r["low"] < r["high"] else str(r["high"])) for r in out]


def material_rows(layouts):
    """Concrete and steel grade of every member group. [REF docs/source/components/nbc105/sizing_schedule.py.md]"""
    rows = []

    def add(element, values):
        same = defaultdict(list)
        for layout, value in zip(layouts, values):
            if value:
                same[value].append(layout["name"])
        if same:
            rows.append(dict(element=element, grade=next(iter(same)) if len(same) == 1 else "; ".join(f"{', '.join(n)}: {g}" for g, n in same.items())))

    for group, element in (("beams", "Beams"), ("columns", "Columns"), ("walls", "Shear walls"), ("coupling_beams", "Coupling beams")):
        add(element, [", ".join(f"M{v:g}" for v in sorted({r["fck_MPa"] for r in layout["design"][group] if r.get("fck_MPa")})) for layout in layouts])
    add("Slab", [", ".join(layout.get("slab_grades", ())) for layout in layouts])
    add("Reinforcement bars", [f"fy {layout['design']['steel_fy_MPa']:g} MPa" if layout["design"].get("steel_fy_MPa") else "" for layout in layouts])
    add("Steel braces", [f"fy {BRACE_FY:g} MPa" if layout["design"]["braces"] else "" for layout in layouts])
    return rows


def _area(bars):
    return bars[0] * bars[1] ** 2


def _hoops(row):
    h = row["hoops"]
    return f"{h['legs']} legs T{h['hoop_mm']:.0f} at {h['spacing_mm']:.0f}"


def _steel(group, row):
    """(size, main bars, hoops or ties) of one member."""
    if group == "beams":
        return _size(row), f"top {row['top'][0]} T{row['top'][1]:.0f}, bottom {row['bottom'][0]} T{row['bottom'][1]:.0f}", _hoops(row)
    if group == "columns":
        return f"{row['size_mm']:.0f} × {row['size_mm']:.0f}", f"{row['bars']} T{row['bar_mm']:.0f}", _hoops(row)
    if group == "walls":
        ends = f"each end {row['end_bars'][0]} T{row['end_bars'][1]:.0f} in {row['end_zone_mm']:.0f} mm, " if row.get("end_bars") else ""
        level = "horizontal T{:.0f} at {:.0f}".format(*row["horizontal_bars"]) if row.get("horizontal_bars") else ""
        return f"{row['length_mm']:.0f} × {row['thickness_mm']:.0f}", f"{ends}{row['vertical_steel_mm2']:,.0f} mm² vertical in all", level
    if group == "coupling_beams":
        return f"{1e3 * row['depth_m']:.0f} × {1e3 * row['thickness_m']:.0f}", "{} T{:.0f} in each diagonal".format(*row["diagonal_bars"]), ""
    return _section(row["section"]), "", ""


def _weight(group, row):
    return dict(beams=lambda: _area(row["top"]) + _area(row["bottom"]), columns=lambda: row["bars"] * row["bar_mm"] ** 2, walls=lambda: row["vertical_steel_mm2"],
                coupling_beams=lambda: _area(row["diagonal_bars"]), braces=lambda: row["use"])[group]()


def steel_rows(layouts):
    """The member with the most steel of every size, storey and layout, with the highest use of that size and of the storey.

    [REF docs/source/components/nbc105/sizing_schedule.py.md]
    """
    rows = []
    for layout in layouts:
        uses = {(r["state"], r["storey"], r["group"]): r["highest_use"] for r in layout["storeys"]}
        for group, label in GROUPS.items():
            levels = defaultdict(list)
            for row in layout["design"][group]:
                levels[storey(group if group == "beams" else "walls", row["z_m"], layout["levels"]), _steel(group, row)[0]].append(row)
            for (level, _), members in levels.items():
                heavy = max(members, key=lambda r: _weight(group, r))
                size, bars, ties = _steel(group, heavy)
                rows.append(dict(storey=level, group=label, layout=layout["name"], members=len(members), size=size, bars=bars, ties=ties, use=max(r["use"] for r in members),
                                 uls=uses.get(("ULS", level, label)), sls=uses.get(("SLS", level, label))))
    order = list(GROUPS.values())
    return sorted(rows, key=lambda r: (-r["storey"], order.index(r["group"]), r["size"], r["layout"]))


def result_rows(layouts):
    """Load combinations and drift of every layout and limit state. [REF NBC105-2025 §3.6.1, printed pp. 19–20; §5.5.3, printed p. 37]"""
    from components.model.core_review import brace_screen
    from components.nbc105.reinforcement_design import BRACE_FY
    rows = []
    for layout in layouts:
        design = layout["design"]
        short = sum(w["length_mm"] < 4 * w["thickness_mm"] for w in design["walls"])
        outside = sum(brace_screen(b["slenderness"], BRACE_FY, pattern=b.get("brace_layout", "X"))["screen"] == "OUTSIDE"
                      for b in design["braces"] if "slenderness" in b)
        flags = sum(group["not_satisfied"] for group in design.get("summary", {}).values())
        for state in STATES:
            own, drift = [r for r in layout["checks"] if r["state"] == state], [r for r in layout["drift"] if r["state"] == state]
            row = dict(layout=layout["name"], state=state, combinations=None, passed=None, highest_use=None, governing="", drift_pct=None, limit_pct=None, result="NOT RUN")
            row.update(short_piers=short, x_review=outside, design_flags=flags)
            if own:
                cases, bad, worst = {r["case"] for r in own}, {r["case"] for r in own if r["result"] != "PASS"}, max(own, key=lambda r: r["highest_use"])
                row.update(combinations=len(cases), passed=len(cases) - len(bad), highest_use=worst["highest_use"],
                           governing=f"{worst['group']} {worst['member']}, storey {worst['storey']}, {worst['combination']}")
            if drift:
                row.update(drift_pct=max(max(r["ESM_pct"], r["MRSM_pct"]) for r in drift), limit_pct=drift[0]["limit_pct"])
            if own and drift:
                row["result"] = "PASS" if row["passed"] == row["combinations"] and row["drift_pct"] <= row["limit_pct"] else "FAIL"
                if row["result"] == "PASS" and (short or outside or flags):
                    row["result"] = "REVIEW"
                if "combinations" in design:
                    pairs = {n.replace("_POS_", "_PM_").replace("_NEG_", "_PM_")
                             for n in design["combinations"] if state + "_" in n}
                    expected = {(case, label) for case in pairs for key, label in GROUPS.items() if design[key]}
                    if (not pairs or len(own) != len(expected)
                            or {(r["case"], r["group"]) for r in own} != expected
                            or {(r["axis"], r["storey"]) for r in drift} != {
                                (axis, level) for axis in "XY" for level in range(1, len(layout["levels"]) + 1)}):
                        row["result"] = "NOT RUN"
            rows.append(row)
    return rows


def combination_summary(layouts):
    """(state, combination, members that pass and highest use of each group) over all layouts and both earthquake methods.

    [REF NBC105-2025 §3.6.1, printed pp. 19–20]
    """
    found = defaultdict(lambda: defaultdict(lambda: [0, 0, 0.]))
    for layout in layouts:
        for r in layout["checks"]:
            cell = found[r["state"], r["combination"]][r["group"]]
            cell[0], cell[1], cell[2] = cell[0] + r["passed"], cell[1] + r["checked"], max(cell[2], r["highest_use"])
    groups = _groups(layouts)
    order = lambda key: (STATES.index(key[0]), "1.2" not in key[1], "0.9" in key[1], key[1])
    return [(*key, *("{:,} of {:,}, {:.2f}".format(*found[key][g]) if g in found[key] else "–" for g in groups)) for key in sorted(found, key=order)]


def _groups(layouts):
    seen = {r["group"] for layout in layouts for r in layout["checks"]}
    return [g for g in GROUPS.values() if g in seen]


def _by_element(layouts):
    """Sizes of a set of layouts in one line for each element."""
    rows, _ = size_rows(layouts)
    out = {}
    for key in [k for k in rows[0] if k not in ("storey", "level_m")]:
        parts = joined([dict(storey=r["storey"], level_m=0, value=r[key]) for r in rows])
        parts = [p for p in parts if p["value"]]
        out[_header(key)] = parts[0]["value"] if len(parts) == 1 and key not in OWN else "\n".join(f"Storey {p['storeys']}: {p['value']}" for p in reversed(parts))
    return out


def comparison_rows(layouts, compare):
    """Sizes beside those of other size sets, one row for each element. [REF docs/source/components/nbc105/sizing_schedule.py.md]"""
    sets = {"This schedule": _by_element(layouts)} | {name: _by_element(own) for name, own in compare.items()}
    keys = list(dict.fromkeys(k for own in sets.values() for k in own))
    return [dict(element=key, **{name: own.get(key, "") for name, own in sets.items()}) for key in keys]


def tables(layouts, compare=None):
    """Every sheet of the workbook. [REF docs/source/components/nbc105/sizing_schedule.py.md]"""
    from components.nonlinear_time_history.report_tables import Column as C, Table

    sizes, different = size_rows(layouts)
    note = "Every size is the same in all layouts. Braces and dampers belong to their layout." if not different else "Sizes that differ between layouts: " + ", ".join(different) + "."
    keys = [k for k in sizes[0] if k not in ("storey", "level_m")]
    text = lambda key, header: C(key, header, "@")
    found = [
        Table("Result", "Result of every layout, NBC 105:2025", (
            text("layout", "Layout"), text("state", "Limit state"), C("combinations", "Load combinations", "0"), C("passed", "Paired force checks passed", "0"),
            C("highest_use", "Highest use", "0.00"), text("governing", "Governing member"), C("drift_pct", "Largest storey drift (%)", "0.000"), C("limit_pct", "Drift limit (%)", "0.0"),
            text("result", "Screen"), C("short_piers", "Short piers", "0"), C("x_review", "Braces to review", "0"),
            C("design_flags", "Design flags across both states", "0")), result_rows(layouts), SCOPE),
        Table("Sizes by storey", "Sizes by storey for all layouts", (C("storey", "Storey", "0"), C("level_m", "Floor level (m)", "0.0"), *(text(k, _header(k)) for k in keys)), sizes, note),
        Table("Materials", "Concrete and steel grades", (text("element", "Element"), text("grade", "Grade")), material_rows(layouts), "Mn is the cube strength fck of the concrete in MPa."),
        Table("Steel by storey", "Steel by storey", (
            C("storey", "Storey", "0"), text("group", "Members"), text("layout", "Layout"), C("members", "Members designed", "0"), text("size", "Size (mm)"), text("bars", "Main bars"),
            text("ties", "Hoops or horizontal bars"), C("use", "Highest use of this size", "0.00"), C("uls", "ULS, all members of the storey", "0.00"),
            C("sls", "SLS, all members of the storey", "0.00")), steel_rows(layouts),
            "The member with the most steel of each size. All members are in the table of the reinforcement design. fy is 500 MPa."),
        Table("Load combinations", "Every load combination and member group", (
            text("layout", "Layout"), text("state", "Limit state"), text("combination", "Combination, NBC 105:2025 §3.6.1"), text("method", "Earthquake method"), text("group", "Members"),
            C("checked", "Members checked", "0"), C("passed", "Members passed", "0"), C("highest_use", "Highest use", "0.00"), text("member", "Governing member"),
            C("storey", "Storey", "0"), text("case", "Saved case"), C("result", "Result", "@", 'IF({passed}={checked},"PASS","FAIL")')),
            [dict(r, layout=layout["name"], method=r["case"].split("_")[0].replace("ULS", "Gravity")) for layout in layouts for r in layout["checks"]],
            "Use is demand divided by strength. ± covers both signs of the earthquake and the listed eccentricity."),
        Table("Use by storey", "Governing member of every storey", (
            text("layout", "Layout"), text("state", "Limit state"), C("storey", "Storey", "0"), text("group", "Members"), C("checked", "Members checked", "0"),
            C("highest_use", "Highest use", "0.00"), text("member", "Governing member"), text("combination", "Combination"), text("case", "Saved case"), text("result", "Result")),
            [dict(r, layout=layout["name"]) for layout in layouts for r in layout["storeys"]]),
        Table("Drift", "Design storey drift", (
            text("layout", "Layout"), text("state", "Limit state"), text("axis", "Direction"), C("storey", "Storey", "0"), C("ESM_pct", "Static method (%)", "0.000"),
            C("MRSM_pct", "Response spectrum (%)", "0.000"), C("limit_pct", "Limit (%)", "0.0"),
            C("result", "Result", "@", 'IF(MAX({ESM_pct},{MRSM_pct})<={limit_pct},"PASS","FAIL")')),
            [dict(r, layout=layout["name"], result="PASS" if max(r["ESM_pct"], r["MRSM_pct"]) <= r["limit_pct"] else "FAIL") for layout in layouts for r in layout["drift"]]),
        Table("Dampers", "Fluid viscous dampers", (
            text("layout", "Layout"), C("storey", "Storey", "0"), text("bay", "Bay"), text("axis", "Direction"), C("Cd", "Cd (kN(s/m)^α)", "#,##0"), C("alpha", "α", "0.00"),
            C("K", "Stiffness of the leg (kN/m)", "#,##0")), [dict(r, layout=layout["name"]) for layout in layouts for r in layout["devices"]],
            "Force and stroke come from the nonlinear run of the layout."),
    ]
    if compare:
        names = ["This schedule", *compare]
        found.append(Table("Size comparison", "Sizes beside other size sets", (text("element", "Element"), *(text(n, n) for n in names)), comparison_rows(layouts, compare)))
    found.append(Table("Basis", "Rules used", tuple(text(k, h) for k, h in (("item", "Item"), ("clause", "Clause"), ("page", "Printed page"), ("rule", "Rule in short"))),
                       [dict(zip(("item", "clause", "page", "rule"), r)) for r in BASIS]))
    return {t.name: t for t in found}


def _book(path, sheets):
    import xlsxwriter
    from components.nonlinear_time_history import run_report as report

    class Book(report._Book):
        def __init__(self):
            self.book, self.tables, self.formats = xlsxwriter.Workbook(str(path)), sheets, {}
            for table in sheets.values():
                self._table(table)
                sheet, last = self.book.get_worksheet_by_name(table.name), report.FIRST - 2 + max(1, len(table.rows))
                for k, column in enumerate(table.columns):
                    if column.key == "result":
                        for word, colour in (("PASS", report.GOOD), ("FAIL", report.WARN), ("NOT RUN", report.WARN), ("REVIEW", report.WARN)):
                            sheet.conditional_format(report.FIRST - 1, k, last, k, dict(type="cell", criteria="==", value=f'"{word}"', format=self.book.add_format(dict(bg_color=colour))))
                    if table.name in ("Sizes by storey", "Size comparison") and column.style == "@":
                        longest = max((len(line) for r in table.rows for line in str(r.get(column.key) or "").replace("; ", ";\n").split("\n")), default=0)
                        sheet.set_column(k, k, min(44, max(14, longest + 2)))
                if table.name in ("Sizes by storey", "Size comparison"):
                    for n, row in enumerate(table.rows):
                        wrap = self.style(text_wrap=True, valign="top", **({} if n % 2 else dict(bg_color=report.BAND)))
                        for k, column in enumerate(table.columns):
                            if column.style == "@":
                                sheet.write_string(report.FIRST - 1 + n, k, row.get(column.key) or "", wrap)
            self.book.close()
    Book()


def _word(path, layouts, compare, results, sizes, different):
    from components.nonlinear_time_history import run_report as report

    names = [layout["name"] for layout in layouts]
    short = sorted({(w["length_mm"], w["thickness_mm"]) for layout in layouts for w in layout["design"]["walls"]})
    word = report._Word(dict(tables={}), [])
    word.doc.add_paragraph("Sizes and NBC 105:2025 checks of " + (f"{names[0]} to {names[-1]}" if len(names) > 1 else names[0]), "Title")
    word.heading("Result")
    word.bullets(summary(results, different))
    word.text("The screen separates paired force checks from design flags. REVIEW means a separate check remains open. "
              "Geometry and steel counts repeat across both states. Annex B 6.1.1 (p. 93) uses K = 1 here. "
              "See SteelBraces and AdjacentCapacity in the recorder workbook for geometry and separate §6.2 checks.")
    word.table("Load combinations and storey drift", ("Layout", "State", "Load cases", "Passed", "Highest use", "Governing member", "Drift (%)", "Limit (%)", "Result"), [
        (r["layout"], r["state"], *(("–",) * 3 if r["combinations"] is None else (r["combinations"], r["passed"], f"{r['highest_use']:.2f}")), r["governing"],
         *(("–", "–") if r["drift_pct"] is None else (f"{r['drift_pct']:.3f}", f"{r['limit_pct']:.1f}")), r["result"]) for r in results],
        (.9, .7, 1, 1, 1, 4.2, .9, .9, 1.2), (0, 1, 5, 8))
    if any(layout["checks"] for layout in layouts):
        word.table("Members that pass each load combination, and the highest use, over all layouts and both earthquake methods", ("State", "Combination", *_groups(layouts)),
                   combination_summary(layouts), (.9, 2, *([2.1] * len(_groups(layouts)))), (0, 1))
        word.text("Use is demand divided by strength. Each count adds the static and the response spectrum cases of all layouts.")
    word.heading("Sizes")
    keys = [k for k in sizes[0] if k not in ("storey", "level_m")]
    for caption, chosen in (("Concrete frame and slab", ["columns", "beams", "slab"]), ("Core walls and coupling beams", [k for k in keys if k.startswith("Wall ") or k == "coupling"]),
                            ("Outriggers", [k for k in OWN if k in keys])):
        rows = [r for r in joined([dict({k: row[k] for k in chosen}, storey=row["storey"], level_m=0) for row in sizes]) if any(r[k] for k in chosen)]
        word.table(caption + " by storey", ("Storeys", *(_header(k) for k in chosen)), [(r["storeys"], *(r[k] for k in chosen)) for r in rows],
                   (.8, *([2.] * len(chosen))), tuple(range(len(chosen) + 1)))
    word.table("Concrete and steel grades", ("Element", "Grade"), [tuple(r.values()) for r in material_rows(layouts)], (2, 5), (0, 1))
    word.heading("Wall piers beside the openings")
    word.text("Each long core wall has a door opening, so the wall is a row of piers joined by coupling beams. NBC 105:2025 Annex A §5.1(3), p. 76, asks for a wall length of at least "
              "four times the thickness and does not say whether the length is that of the whole wall or of one pier. Annex A §5.6(1), p. 79, asks for the shear check on the "
              "planes through the openings, and that check is made on each pier here. The table uses the stricter reading, the length of the pier by itself.")
    word.table("Length over thickness of the piers", ("Length (mm)", "Thickness (mm)", "Ratio", "Needed", "Result"),
               [(f"{a:.0f}", f"{b:.0f}", f"{a / b:.2f}", "4.00", "PASS" if a / b >= 4 else "FAIL") for a, b in short], None, (4,))
    if compare:
        word.heading("Comparison with other sizes")
        rows = comparison_rows(layouts, compare)
        word.table("Sizes beside other size sets", ("Element", "This schedule", *compare), [tuple(r.values()) for r in rows], None, tuple(range(len(compare) + 2)))
    word.heading("Rules used")
    word.table("Clauses", ("Item", "Clause", "Page", "Rule in short"), BASIS, (1.4, 1.9, .8, 4.2), (0, 1, 2, 3))
    word.text(f"{SCOPE} These are linear results of the static and response spectrum methods. The nonlinear earthquake runs are reported separately, and a pier can reach a higher shear there.")
    word.doc.save(path)


def summary(results, different):
    """The result in plain sentences. [REF docs/source/components/nbc105/sizing_schedule.py.md]"""
    count = Counter(r["result"] for r in results)
    inside = count["PASS"] + count["REVIEW"]        # REVIEW is given only when every force and drift check passes
    lines = [f"{inside} of {len(results)} force and drift checks of a layout and a limit state pass." if inside < len(results)
             else "The recorded ULS and SLS combination and drift screens pass. Check Annex B §6.2 separately in AdjacentCapacity."]
    names = lambda key: ", ".join(dict.fromkeys(r["layout"] for r in results if r[key]))
    if names("short_piers"):
        lines.append(f"Review {names('short_piers')}. Some wall piers are shorter than four times their thickness (NBC 105:2025 Annex A §5.1(3), p. 76).")
    if names("x_review"):
        lines.append(f"Review {names('x_review')}. Steel legs fall outside the limits in NBC 105:2025 Annex B §6.1.1, p. 93. Confirm classification and restraint.")
    if names("design_flags"):
        lines.append(f"Review {names('design_flags')}. The reinforcement design lists members with an open detailing rule.")
    lines += [f"{r['layout']} {r['state']} {r['result'].lower()}" + (f", highest use {r['highest_use']:.2f} ({r['governing']})" if r["highest_use"] else "") + "."
              for r in results if r["result"] in ("FAIL", "NOT RUN")]
    lines.append("All concrete sizes are the same in every layout." if not different else "Sizes that differ between layouts: " + ", ".join(different) + ".")
    return lines


def write(layouts, out, *, compare=None):
    """Write the workbook, the report and a small result card. Returns the folder. [REF docs/source/components/nbc105/sizing_schedule.py.md]"""
    out = Path(out)
    out.mkdir(parents=True)
    (sizes, different), results = size_rows(layouts), result_rows(layouts)
    _book(out / WORKBOOK, tables(layouts, compare))
    try:
        _word(out / REPORT, layouts, compare, results, sizes, different)
    except ImportError:
        print("[NOTE] The package python-docx is not installed, so the Word file is left out.", flush=True)
    atomic_json(out / CARD, dict(layouts=[layout["name"] for layout in layouts], approved=False, results=results, different=different, sizes=sizes, scope=SCOPE,
                                 missing={layout["name"]: layout["missing"] for layout in layouts if layout["missing"]}))
    return out


def _drift(root, sha):
    """Largest design drift of each storey, direction and limit state of both linear methods."""
    rows = []
    for state in STATES:
        static = [p for p in sorted((root / "09_SOFTWARE_DIAGNOSTICS" / "Run_All_Checks").glob(f"*/DRIFT_{state}/ESM_Drift_and_PDelta.json"), reverse=True)
                  if json.loads(p.read_bytes())["model_sha256"] == sha]
        spectrum = (json.loads(p.read_bytes()) for p in sorted((root / "05_MRSM" / "RUNS" / state).glob("*/02_RESULTS/MRSM_Results_V132.json"), reverse=True))
        spectrum = next((s for s in spectrum if all(c["model_sha256"] == sha for c in s.values())), None)
        if not static or spectrum is None:
            continue
        with static[0].with_suffix(".csv").open(encoding="utf-8-sig", newline="") as stream:
            found = list(csv.DictReader(stream))
        for axis in "XY":
            for level in sorted({int(r["storey"]) for r in found}):
                own = [r for r in found if r["axis"] == axis and int(r["storey"]) == level]
                peak = max(s["design_drift_ratio"] for c in spectrum.values() if c["axis"] == axis for s in c["stories"] if s["story_number"] == level)
                rows.append(dict(state=state, axis=axis, storey=level, ESM_pct=100 * max(float(r["design_drift"]) for r in own), MRSM_pct=100 * peak, limit_pct=100 * float(own[0]["limit"])))
    return rows


def read_layout(folder, *, sizes_only=False):
    """Everything the schedule needs from one saved layout. [REF docs/source/components/nbc105/sizing_schedule.py.md]"""
    from components.ui.opensees_studio_case import load_case
    from components.ui.studio_device_workflow import _receipt

    case = load_case(folder)
    root, sha, payload, missing = Path(case.root), case.model_sha256, case.payload, []
    saved = latest_design(root, sha)
    if saved is None:
        raise ValueError(f"{Path(folder).name}: design the reinforcement of this layout first.")
    levels, slabs, grades = sorted(d["master_xyz"][2] for d in payload["diaphragms"]), defaultdict(set), set()
    for shell in payload["shells"]:
        if shell["category"] == "FLOOR":
            slabs[storey("beams", payload["nodes"][str(shell["nodes"][0])][2], levels)].add(round(shell["properties"]["thickness"], 4))
            grades.add(str(shell["properties"].get("material") or ""))
    receipt = _receipt(case)
    devices = [dict(storey=leg["storey"], bay=leg["bay"], axis=leg["axis"], **leg["parameters"]) for leg in json.loads(receipt.read_bytes())["proposed"]] if receipt.is_file() else []
    out = dict(name=Path(folder).name, folder=str(root), levels=levels, slabs=dict(slabs), slab_grades=sorted(grades - {""}), design=json.loads(saved.read_bytes()), devices=devices, checks=[], storeys=[], drift=[], missing=missing)
    if sizes_only:
        return out
    check = latest(root, sha)
    if check is None or check["design"] != saved.parent.name:
        run_combinations(folder)
        check = latest(root, sha)
    out.update(checks=check["rows"], storeys=check["storeys"])
    missing += check["missing"]
    out["drift"] = _drift(root, sha)
    if {r["state"] for r in out["drift"]} != set(STATES):
        missing.append("The storey drift of one limit state is not saved.")
    return out


def main(argv=None):
    """[REF docs/source/components/nbc105/sizing_schedule.py.md]"""
    from components.validation.report_folder import study

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("layouts", type=Path, nargs="+", help="Layout folders, or one folder that holds M0, M1 and so on")
    parser.add_argument("--compare", action="append", default=[], metavar="NAME=FOLDER", help="Another size set to show beside this one")
    parser.add_argument("--output", type=Path, help="New folder for the files. Default: Sizing_schedule beside the layouts")
    args = parser.parse_args(argv)
    inside = lambda folder: sorted(p for p in Path(folder).iterdir() if p.is_dir() and re.fullmatch(r"M\d+", p.name))
    folders = [p for given in args.layouts for p in (inside(given) or [given])]
    layouts = [read_layout(p) for p in folders]
    compare = {name: [read_layout(p, sizes_only=True) for p in inside(folder)] for name, _, folder in (text.partition("=") for text in args.compare)}
    out = write(layouts, args.output or study(folders[0]) / FOLDER / time.strftime("%Y%m%d_%H%M%S"), compare=compare)
    card = json.loads((out / CARD).read_bytes())
    for line in summary(card["results"], card["different"]):
        print("[RESULT]", line, flush=True)
    for name, texts in card["missing"].items():
        for text in texts:
            print(f"[RESULT] NOT RUN {name}: {text}", flush=True)
    print("[OUTPUT]", out, flush=True)
    return 0 if all(r["result"] == "PASS" for r in card["results"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
