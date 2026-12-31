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
import math
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import re
import time

from components.inputs.output_contract import atomic_json
from components.nbc105 import rc_section_design as rc
from components.nbc105.combination_checks import GROUPS, STATES, latest, run as run_combinations, storey
from components.nbc105.member_design_table import FILE as MEMBERS
from components.nbc105.reinforcement_design import BRACE_FY, latest_design
from components.sections import concrete_grade

FOLDER, WORKBOOK, REPORT, CARD = "Sizing_schedule", "Sizing_Schedule.xlsx", "Sizing_Schedule.docx", "Sizing_Schedule.json"
SIZES = dict(columns="Columns (mm)", beams="Beams (mm)", slab="Slab (mm)", coupling="Coupling beams, span × depth × thickness (mm)",
             braces="Steel braces", dampers="FVD legs")
AT_FLOOR = ("Beam", "Slab", "Beam-column joint", "Viscous damper")         # these rows carry the level of the floor at the top of the storey
OWN = ("braces", "dampers")         # these belong to a layout by definition, so a difference is not a deviation
SCOPE = ("Research output, not a design approval. Pass counts cover paired force checks and separate gravity. "
         "Review wall geometry, brace classification, detailing and connection plates separately.")
BASIS = (
    ("Load combinations", "NBC 105:2025 §3.6.1", "pp. 19–20", "1.2 DL + 1.5 LL; DL + 0.3 LL ± E; 0.9 DL ± E. The live load share 0.3 is for floors that are not storage."),
    ("Storey drift", "NBC 105:2025 §5.5.3", "p. 37", "0.025 of the storey height at ULS and 0.006 at SLS."),
    ("Length of a wall", "NBC 105:2025 Annex A §5.1(3)", "p. 76", "The length of a wall is at least four times its thickness."),
    ("Walls with openings", "NBC 105:2025 Annex A §5.6(1)", "p. 79", "Shear strength is checked on the horizontal planes that pass through the openings."),
    ("Shear stress of walls", "NBC 105:2025 Annex A §5.2", "p. 77", "The mean shear stress stays below the largest value for the concrete grade."),
    ("Frames without walls and braces", "NBC 105:2025 §1.3, dual system", "p. 3", "The moment frames alone carry at least 25% of the design base shear. Beam and column bars include it."),
    ("Horizontal wall bars", "NBC 105:2025 Annex A §5.2(3)", "p. 77", "Sized in every storey for the largest shear the section may take, 0.62√fck. More than the ULS shear needs, for the higher shear of an earthquake."),
    ("Coupling beams", "NBC 105:2025 Annex A §5.5", "pp. 78–79", "Above the trigger, diagonal reinforcement carries the earthquake shear, bending and axial compression."),
    ("Development", "NBC 105:2025 Annex A Table 4.3 and §5.5(3), Fig. 5-1", "pp. 74, 79–80", "For M45 and Fe500, straight tension development is 36 diameters and each diagonal needs 54 diameters of anchorage in the wall."),
    ("Stiffness irregularity", "NBC 105:2025 §5.4.1.2", "p. 33", "Compare against 70% of the storey above and 80% of the mean of the next three. The centered ESM screen uses first-order drift."),
    ("Beams and columns", "NBC 105:2025 Annex A §§4.1–4.3", "pp. 60–72", "Bending, capacity shear and confining hoops."),
    ("Brace slenderness", "NBC 105:2025 Annex B §6.1.1", "p. 93", "Eq. 6.1.1 for X. Eq. 6.1.2 for V and inverted V. K = 1, length between the faces of the beams, gusset plates included."),
    ("Beams and columns beside braces", "NBC 105:2025 Annex B §§6.1–6.2", "pp. 93–94", "Use 1.1 × 1.25 × 2 = 2.75 on earthquake axial force and bending. Limiting the factor by brace yield is a separate research assumption."),
    ("Brace connections", "NBC 105:2025 Annex B §3.1(c), Eq. 3.1", "p. 87", "Each brace end must carry 1.1 × 1.25 × the brace yield force. Full penetration butt welds are deemed to satisfy it, §3.1(b). Plates and welds are not designed here."),
    ("Scope of Annex B", "NBC 105:2025 Annex B §1", "p. 81", "Written for steel structures. Concrete members beside the braces use it here as a capacity check. The value at the full 2.75 is listed for review."),
    ("Columns beside braces", "IS 800:2007 §§12.2.3, 12.5.1.1–2, side reference", "pp. 87–88", "Axial force at 2.5 E without moment, not more than 1.2 times the strength of the brace gives."),
)


def _size(row):
    return f"{row['width_mm']:.0f} × {row['depth_mm']:.0f}"


def _section(name):
    if round_tube := re.fullmatch(r"([\d.]+)\*([\d.]+) CHS", name):
        return "CHS {} × {}".format(*round_tube.groups())
    found = re.fullmatch(r"(\d+)\*(\d+)\*(\d+) SHS(?: ribs ([\d.]+)\*([\d.]+))?", name)
    if not found:
        return name
    return "SHS {} × {} × {}".format(*found.groups()[:3]) + (" with ribs {} × {}".format(*found.groups()[3:]) if found[4] else "")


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
        key = f"Wall {row['length_mm'] / 1e3:.1f} m long"
        if layout.get("centre_y_m"):
            if row["pier"].startswith("Y"):
                key = "Wall Y centre" if row["pier"].startswith("Y12_") else "Wall Y outer"
            else:
                key = "Wall X"
        plate = f" with {row['plate_mm']:g} steel plate" if row.get("plate_mm") else ""
        found[storey("walls", row["z_m"], levels)][key].append(f"{row['thickness_mm']:.0f}{plate}")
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


def strength_rows(layouts):
    """Concrete rows and moment rows of the layouts, one set for all layouts with the same concrete and hoops.

    [REF docs/source/components/nbc105/member_strengths.py.md]
    """
    from components.nbc105 import member_strengths

    sets, concrete, moments = {}, [], []
    for layout in layouts:
        if layout["design"].get("steel_fy_MPa") and layout["design"].get("cover_mm"):
            rows = member_strengths.concrete_rows(layout["design"])
            sets.setdefault(json.dumps(rows), (rows, []))[1].append(layout)
    for rows, group in sets.values():
        names = ", ".join(layout["name"] for layout in group)
        concrete += [dict(r, layouts=names) for r in rows]
        joint = dict(group[0]["design"], **{k: [r for layout in group for r in layout["design"][k]] for k in ("beams", "columns")})
        moments += [dict(r, layouts=names) for r in member_strengths.moment_rows(joint)]
    return concrete, moments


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
        return f"{row['size_mm']:.0f} × {row['size_mm']:.0f}", rc.bar_text(row), _hoops(row)
    if group == "walls":
        ends = f"each end {row['end_bars'][0]} T{row['end_bars'][1]:.0f} in {row['end_zone_mm']:.0f} mm, " if row.get("end_bars") else ""
        level = "horizontal T{:.0f} at {:.0f}".format(*row["horizontal_bars"]) if row.get("horizontal_bars") else ""
        return f"{row['length_mm']:.0f} × {row['thickness_mm']:.0f}", f"{ends}{row['vertical_steel_mm2']:,.0f} mm² vertical in all", level
    if group == "coupling_beams":
        return f"{1e3 * row['depth_m']:.0f} × {1e3 * row['thickness_m']:.0f}", rc.diagonal_text(row), "T{:.0f} at {:.0f} around each diagonal".format(*row["diagonal_hoops_mm"]) if row.get("diagonal_hoops_mm") else ""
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


def member_rows(layouts):
    """The governing member of every storey, member part and size with its forces, cover and steel.

    [REF docs/source/components/nbc105/member_design_table.py.md]
    """
    def number(text):
        try:
            return float(text)
        except (TypeError, ValueError):
            return text or None

    found = []
    for layout in layouts:
        sets = defaultdict(list)
        for row in layout.get("members", ()):
            level = storey("beams" if row["group"] in AT_FLOOR else "walls", float(row["z_m"]), layout["levels"])
            sets[level, row["group"], row["part"], row["size_mm"]].append(row)
        order = {key: n for n, key in enumerate(sets)}
        for key in sorted(sets, key=lambda k: (k[0], order[k])):
            worst = max(sets[key], key=lambda r: (r["result"] != "PASS", float(r["use"] or "inf")))
            text = ("group", "member", "part", "size_mm", "bars", "hoops", "governing_case", "result", "reason", "clause")
            found.append(dict({k: v if k in text else number(v) for k, v in worst.items()}, layout=layout["name"], storey=key[0],
                              members=len(sets[key]), failed=sum(r["result"] != "PASS" for r in sets[key])))
    return found


def slab_rows(layouts):
    """Governing panel of each size and edge case, over all storeys and layouts. [REF docs/source/components/nbc105/slab_design.py.md]"""
    sets = defaultdict(list)
    for layout in layouts:
        for r in layout["design"].get("slabs") or ():
            sets[r["thickness_mm"], r["lx_m"], r["ly_m"], r["case"]].append(dict(r, layout=layout["name"]))
    found = []
    for (thickness, lx, ly, case), rows in sorted(sets.items()):
        worst = max(rows, key=lambda r: r["use"])
        found.append(dict({k: worst[k] for k in ("bending_use", "shear_use", "deflection_mm", "deflection_limit_mm", "later_deflection_mm", "later_deflection_limit_mm", "frequency_Hz", "use")},
                          thickness_mm=thickness, panel=f"{lx:.1f} × {ly:.1f}", case=case, panels=len(rows), failed=sum(bool(r["reason"]) for r in rows),
                          governing=f"{worst['layout']} panel {worst['slab']}", result="FAIL" if any(r["reason"] for r in rows) else "PASS"))
    return found


def damper_rows(layouts):
    """Force and stroke of the dampers against their rating. [REF docs/source/components/sections/damper_sizing.py.md]"""
    return [dict(r, layout=layout["name"], result="FAIL" if r["reason"] else "PASS") for layout in layouts for r in layout["design"].get("dampers") or ()]


def wall_part_rows(layouts):
    """Each wall pier with the length over thickness of its whole wall. [REF NBC105-2025 Annex A §§5.1(3), 5.6(1), printed pp. 76, 79]"""
    found = {(w.get("wall_length_mm", w["length_mm"]), w["length_mm"], w["thickness_mm"]) for layout in layouts for w in layout["design"]["walls"]}
    return [dict(whole_mm=whole, length_mm=length, thickness_mm=t, wall_ratio=whole / t, part_ratio=length / t, result="PASS" if whole / t >= 4 else "FAIL")
            for whole, length, t in sorted(found, key=lambda r: (-r[0], r[1:]))]


def coupling_beam_rows(layouts):
    """The beams above the door openings: own span and depth, and the piers they join. [REF NBC105-2025 Annex A §5.5(1), printed p. 78]"""
    count = Counter()
    for n, layout in enumerate(layouts):
        for b in layout["design"]["coupling_beams"]:
            count[n, round(1e3 * b["span_m"], 3), round(1e3 * b["depth_m"], 3), round(1e3 * b["thickness_m"], 3), tuple(b.get("joined_wall_mm", ()))] += 1
    sizes = {key[1:]: number for key, number in sorted(count.items(), reverse=True)}
    return [dict(span_mm=span, depth_mm=depth, width_mm=width, joined=" and ".join(f"{v:.0f}" for v in joined) or "not saved", beams=number,
                 result="NOT RUN" if not joined else "PASS" if len(joined) == 2 and width <= min(joined) + .5 else "FAIL")
            for (span, depth, width, joined), number in sorted(sizes.items())]


def check_trial_cases(folders):
    """Require all project signed load cases, separately from independent 1D+1L gravity. [REF docs/source/components/nbc105/sizing_schedule.py.md]"""
    expected = {"ULS_GRAVITY"}
    for method in ("ESM", "MRSM"):
        for state, families in (("ULS", ("E", "STABILITY")), ("SLS", ("E",))):
            for family in families:
                for axis in "XY":
                    for sign in ("POS", "NEG"):
                        for ecc in ("plus", "minus"):
                            expected.add(f"{method}_{state}_{family}_{axis}_{sign}_PARALLEL_{axis}E{ecc}")
    if set(folders) != expected:
        raise ValueError("Expected the 49 signed parallel cases for this ordinary-occupancy study. Check the load basis.")


def steel_trials(layout, braces):
    """Fixed-force grade screen, NBC 105 Annex B §§2.1, 6.1.1 and supplementary IS 800 §7.1.2.1. [REF docs/source/components/nbc105/sizing_schedule.py.md]"""
    from components.model.core_review import brace_screen
    from components.nbc105.reinforcement_design import BRACE_GAMMA, BRACE_ALPHA, brace_strengths
    rows = []
    if not braces:
        return rows
    for fy in (250., 275., 300., 345., 350.):
        def trial(brace):
            # Back out the gross area of the same analysed section from the saved nominal yield resistance.
            area = brace["yield_kN"] * BRACE_GAMMA * 1e3 / BRACE_FY
            curve = brace.get("buckling_alpha", BRACE_ALPHA)
            tension, compression = brace_strengths(area, brace["slenderness"], fy, curve)
            ratio = max(brace["tension_kN"] / tension, brace["compression_kN"] / compression)
            outside = brace_screen(brace["slenderness"], fy, pattern=brace["brace_layout"])["screen"] == "OUTSIDE"
            return dict(layout=layout, fy=fy, member=brace["brace"], section=brace["section"], curve=curve,
                        ratio=ratio, outside=outside, approval="REVIEW")
        legs = list(map(trial, braces))
        rows.append(dict(max(legs, key=lambda r: r["ratio"]), legs=len(legs),
                         overstressed=sum(r["ratio"] > 1 for r in legs), slender=sum(r["outside"] for r in legs)))
    return rows


def diagonal_trials(actions, beams):
    """Check a two-diagonal equilibrium bound, not a complete connection or detailing design.

    NBC 105:2025 Annex A §5.5, pp.78–79 requires the triggered pair to carry axial
    compression too. Use |N| conservatively, with shear or equivalent end moment from
    the SAME cut and action set. 26° is an angle sensitivity, not prescribed by NBC.
    [REF docs/source/components/nbc105/sizing_schedule.py.md]
    """
    import numpy as np
    from components.nbc105.reinforcement_design import FY, DIAGONAL_DEG
    places = {row["member"]: i for i, row in enumerate(actions.walls) if row["kind"] == "COUPLING_BEAM"}
    result = []
    roof = max((b["z_m"] for b in beams if "z_m" in b), default=None)
    for beam in beams:
        member = beam["beam"]
        loads, cases = actions.sets("wall", places[member], [0, 1, 4])
        if not np.isfinite(loads).all() or beam["span_m"] <= 0:
            raise ValueError("Invalid coupling action or span for " + member)
        axial, shear, moment = np.abs(loads.T)
        equivalent = np.maximum(shear, 2 * moment / beam["span_m"])
        # Recompute forces for the shallower roof option rather than scaling a peak at 26 degrees.
        angles = (DIAGONAL_DEG, 26., 16.) if roof is not None and beam.get("z_m") == roof else (DIAGONAL_DEG, 26.)
        for angle in angles:
            a = math.radians(angle)
            demand = (equivalent / math.sin(a) + axial / math.cos(a)) * 1e3 / (1.74 * FY)
            k = int(demand.argmax())
            required = float(demand[k])
            bars = max(4, math.ceil(required / rc.bar_area(32)))
            saved = beam["diagonal_provided_mm2"]
            result.append(dict(member=member, angle=angle, case=actions.names[cases[k]],
                               trigger="YES" if beam["diagonals_required"] else "NO",
                               axial=float(axial[k]), shear=float(shear[k]), moment=float(moment[k]),
                               required=required, provided=saved, ratio=required / saved if saved else None,
                               count32=bars, rise_mm=beam["span_m"] * 1e3 * math.tan(a),
                               review="BAR AREA" if required > saved else "DETAILS"))
    return result


def cage_trials(layouts, *, roof_option=False):
    """One cage per floor across the included layouts, or a separate shallow roof option.

    Illustrative dimension check only. Two independent rectangular cages pass side by side.
    The projected height at a vertical face is the normal dimension divided by cos(angle).
    [REF docs/source/components/nbc105/sizing_schedule.py.md]
    """
    from components.nbc105.rc_section_design import bar_area
    from components.nbc105.reinforcement_design import diagonal_anchorage_mm
    degrees = 16 if roof_option else 26
    groups = defaultdict(list)
    roof_levels = set()
    for layout in layouts:
        trial = layout.get("trial", {})
        if trial.get("diagonals"):
            roof_levels.add(len(layout["levels"]))
        beams = {b["beam"]: b for b in trial.get("common", {}).get("coupling_beams", ())}
        for r in trial.get("diagonals", ()):
            if r["angle"] != degrees:
                continue
            b = beams[r["member"]]
            level = storey("walls", b["z_m"], layout["levels"])
            if not roof_option or level == len(layout["levels"]):
                groups[level].append((r, b, layout["name"]))
    result = []
    cover, hoop, gap = 40, 12, 40
    for level, rows in sorted(groups.items()):
        shapes = {(b["depth_m"], b["span_m"], b["thickness_m"]) for _, b, _ in rows}
        if len(shapes) != 1:
            raise ValueError("Compare only matching coupling dimensions within a storey.")
        depth, span, width = (v * 1e3 for v in next(iter(shapes)))
        critical, _, layout = max(rows, key=lambda item: item[0]["required"])
        required = critical["required"]
        angle = math.radians(degrees)
        complete = all(len(b.get("seat_lengths_mm", ())) == 2 and b.get("fck_MPa")
                       for _, b, _ in rows)
        seat = min(min(b["seat_lengths_mm"]) for _, b, _ in rows) if complete else None
        fck = min(b["fck_MPa"] for _, b, _ in rows) if complete else None
        fits = []
        for dia in (25, 28, 32):
            length = diagonal_anchorage_mm(fck, dia) if complete else None
            projection = length * math.cos(angle) if complete else None
            if complete and projection + cover > seat:
                continue
            for across in (2, 3, 4):
                for layers in range(2, 8):
                    area = across * layers * bar_area(dia)
                    cage = lambda n: 2 * hoop + n * dia + (n - 1) * max(dia, 25)
                    spare_w = width - (2 * cover + gap + 2 * cage(across))
                    spare_d = depth - (2 * cover + span * math.tan(angle) + cage(layers) / math.cos(angle))
                    if roof_option and (not complete or spare_d < length * math.sin(angle)):
                        continue
                    if area >= required and min(spare_w, spare_d) >= 0:
                        fits.append((area, dia, across, layers, spare_w, spare_d))
        row = dict(storey=level, layout=layout, member=critical["member"], required=required,
                   total=len(rows), steel="", provided=None, ratio=None, spare_w=None, spare_d=None, status="NO FIT",
                   seat=seat, anchor=None, projection=None, vertical=None, margin=None, diameter=None,
                   roof_excess=None, width=width, depth=depth, span=span, angle=degrees, roof_margin=None)
        if fits:
            area, dia, across, layers, w, d = min(fits)
            row.update(steel=f"{across} x {layers} D{dia}", provided=area, ratio=required / area,
                       spare_w=w, spare_d=d, diameter=dia, status="REVIEW")
            if complete:
                length = diagonal_anchorage_mm(fck, dia)
                projection = length * math.cos(angle)
                row.update(anchor=length, projection=projection, vertical=length * math.sin(angle),
                           margin=seat - cover - projection)
                if level in roof_levels:
                    # Even putting the low end at bottom cover, the upper end
                    # needs this much extra height. Ignore bar radii for a lower bound.
                    clear = depth - 2 * cover - span * math.tan(angle)
                    row["roof_excess"] = max(0., row["vertical"] - clear)
                    row["roof_margin"] = d - row["vertical"]
                    if row["roof_margin"] < 0:
                        row["status"] = "ROOF DETAIL"
        result.append(row)
    return result


def diagonal_rows(layouts):
    """Diagonal rows. [REF docs/source/components/nbc105/sizing_schedule.py.md]"""
    return [dict(row, layout=l["name"]) for l in layouts for row in l.get("trial", {}).get("diagonals", ())]


def trial_designs(folder, expected_sha):
    """Re-design saved actions with uncapped Annex B §6.2 and a practical Annex A §5.3 cage search.

    Fe550 is for longitudinal column bars only. No stiffness change, no rewriting of the saved design.
    [REF docs/source/components/nbc105/sizing_schedule.py.md]
    """
    from components.nbc105 import reinforcement_design as rc
    from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE
    from components.ui.opensees_studio_case import load_case
    case = load_case(folder)
    if case.model_sha256 != expected_sha:
        raise ValueError("The model changed before grade comparison")
    folders = rc.design_folders(case.root, case.model_sha256)
    check_trial_cases(folders)
    actions = rc.Actions(folders)
    payload = case.payload
    place = {int(r["tag"]) - FRAME_SOLVER_TAG_BASE: i for i, r in enumerate(actions.frames)}
    if len(place) != len(actions.frames) or any(k < 0 or k >= len(payload["frames"]) or
            str(payload["frames"][k]["object"]) != actions.frames[i]["object"] for k, i in place.items()):
        raise ValueError("Check frame tags against the saved actions")
    actions.adjacent = {i: rc.BRACE_NEIGHBOUR for i in rc.beside_braces(payload, place)}
    beams = rc.design_beams(payload, actions, place)
    walls = rc.design_walls(actions, practical=True)
    common = dict(beams=beams, walls=walls, coupling_beams=rc.design_coupling_beams(actions),
                  braces=rc.design_braces(payload, actions, place))
    result = dict(model_sha256=expected_sha, config_sha256=case.config_sha256, cases=sorted(folders),
                  factor=rc.BRACE_NEIGHBOUR, approved=False, common=common, alternatives={},
                  diagonals=diagonal_trials(actions, common["coupling_beams"]))
    for fy in (500, 550):
        columns, joints = rc.design_columns(payload, actions, place, beams, column_fy=fy)
        summary = rc.summarize(dict(common, columns=columns, joints=joints))
        result["alternatives"][str(fy)] = dict(columns=columns, joints=joints, summary=summary)
    return rc._clean(result)


def trial_rows(layouts):
    """Member counts for the two alternative column grades; all other steel stays unchanged. [REF docs/source/components/nbc105/sizing_schedule.py.md]"""
    rows = []
    for layout in layouts:
        for fy, variant in layout.get("trial", {}).get("alternatives", {}).items():
            for group, values in variant["summary"].items():
                rows.append(dict(layout=layout["name"], grade="Fe"+fy, family=group, count=values["designed"],
                                 flags=values["not_satisfied"], peak=values.get("highest_use"),
                                 member=values.get("highest_use_member", "")))
    return rows


def grade_rows(layouts):
    """Recheck recorded pier shear stresses only. NBC 105:2025 Annex A §5.2, MPa. [REF docs/source/components/nbc105/sizing_schedule.py.md]"""
    rows = []
    for layout in layouts:
        walls = layout["design"]["walls"]
        for grade in (30, 35, 40, 45):
            limit = .62 * math.sqrt(grade)
            data = [(w["shear_stress_MPa"], w) for w in walls if w.get("shear_stress_MPa") is not None
                    and math.isfinite(w["shear_stress_MPa"]) and w["shear_stress_MPa"] >= 0]
            stress, wall = max(data, key=lambda pair: pair[0], default=(None, {}))
            over = sum(value > limit for value, _ in data)
            equal = sum(value == limit for value, _ in data)
            rows.append(dict(layout=layout["name"], grade=f"M{grade}", count=len(data), over=over,
                             pier=wall.get("pier", ""), z=wall.get("z_m"), case=wall.get("shear_case", ""),
                             stress=stress, limit=limit, peak=stress / limit if data else None,
                             next="INCOMPLETE" if not data or len(data) != len(walls) else
                             "OVER LIMIT" if over else "CHECK EQUALITY" if equal else "REANALYSE"))
    return rows


def device_limits(layouts):
    """F = Cd |v|^alpha for the dashpot alone. The 3000 kN project assumption needs vendor confirmation. [REF docs/source/components/nbc105/sizing_schedule.py.md]"""
    rows = []
    for layout in layouts:
        groups = Counter((leg["Cd"], leg["alpha"], leg["K"]) for leg in layout["devices"])
        for (cd, alpha, stiffness), count in groups.items():
            if not all(math.isfinite(x) and x > 0 for x in (cd, alpha, stiffness)):
                raise ValueError("Invalid device parameters in " + layout["name"])
            for scale in (.9, 1., 1.1):
                rows.append(dict(layout=layout["name"], legs=count, scale=scale, Cd=cd*scale, alpha=alpha,
                                 K=stiffness, rating=3000., speed=(3000 / (cd*scale)) ** (1 / alpha),
                                 extension=3e6 / stiffness))
    return rows


def adjacent_review(design):
    """Flag missing or excessive utilisation at the full Annex B §6.2 factor in the saved reinforcement. [REF docs/source/components/nbc105/sizing_schedule.py.md]"""
    return sum(r.get("full_rule_use") is None or not math.isfinite(r["full_rule_use"]) or r["full_rule_use"] > 1
               for group in ("beams", "columns") for r in design[group] if r.get("beside_brace"))


def result_rows(layouts):
    """Load combinations and drift of every layout and limit state. [REF NBC105-2025 §3.6.1, printed pp. 19–20; §5.5.3, printed p. 37]"""
    from components.model.core_review import brace_screen
    from components.nbc105.reinforcement_design import BRACE_FY
    rows = []
    for layout in layouts:
        design = layout["design"]
        short = sum(w["length_mm"] < 4 * w["thickness_mm"] for w in design["walls"])
        short_wall_rows = sum(w.get("wall_length_mm", w["length_mm"]) < 4 * w["thickness_mm"] for w in design["walls"])
        outside = sum(brace_screen(b["slenderness"], BRACE_FY, pattern=b.get("brace_layout", "X"))["screen"] == "OUTSIDE"
                      for b in design["braces"] if "slenderness" in b)
        flags = sum(group["not_satisfied"] for group in design.get("summary", {}).values())
        for state in STATES:
            own, drift = [r for r in layout["checks"] if r["state"] == state], [r for r in layout["drift"] if r["state"] == state]
            row = dict(layout=layout["name"], state=state, combinations=None, passed=None, highest_use=None, governing="", drift_pct=None, limit_pct=None, result="NOT RUN")
            row["diagonal_review"] = sum(r["trigger"] == "YES" and r["review"] == "BAR AREA"
                                         for r in layout.get("trial", {}).get("diagonals", ()))
            row["soft"] = sum(r["soft"] for r in layout.get("stiffness", []) if r["state"] == state)
            row.update(adjacent_review=adjacent_review(design), short_piers=short, short_wall_rows=short_wall_rows, x_review=outside, design_flags=flags)
            if own:
                cases, bad, worst = {r["case"] for r in own}, {r["case"] for r in own if r["result"] != "PASS"}, max(own, key=lambda r: r["highest_use"])
                row.update(combinations=len(cases), passed=len(cases) - len(bad), highest_use=worst["highest_use"],
                           governing=f"{worst['group']} {worst['member']}, storey {worst['storey']}, {worst['combination']}")
            if drift:
                row.update(drift_pct=max(max(r["ESM_pct"], r["MRSM_pct"]) for r in drift), limit_pct=drift[0]["limit_pct"])
            if own and drift:
                row["result"] = "PASS" if row["passed"] == row["combinations"] and row["drift_pct"] <= row["limit_pct"] else "FAIL"
                if row["result"] == "PASS" and (short or short_wall_rows or outside or flags or row["adjacent_review"] or row["soft"] or row["diagonal_review"] or layout.get("missing")):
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


def wall_clause_rows(layouts):
    """Audit the scheduled bars of each rectangular pier. NBC 105:2025 Annex A §5, pp.76–80.

    Two faces are assumed by the bar schedule. Neither installed curtains nor wall
    continuity, foundations, opening trim or bar development follow from a mesh.
    [REF docs/source/components/nbc105/sizing_schedule.py.md]
    """
    from components.nbc105.annex_a_rc_detailing import rc_wall_shear_design
    from components.nbc105.rc_section_design import bar_area
    out = []
    for layout in layouts:
        for w in layout["design"]["walls"]:
            t, length = w["thickness_mm"], w["length_mm"]
            wall = w.get("wall_length_mm")
            spacing = min(length / 5, 3 * t, 450.)
            row = dict(layout=layout["name"], pier=w["pier"], thickness=t, length=length,
                       whole=wall / t if wall else None, local=length / t, spacing=spacing,
                       minimum=.0025 * 1000 * t, max_db=t / 10, vsteel=None, hsteel=None,
                       v_pitch=None, h_pitch=None, diameter=None, shear=None, limit=None,
                       required=None, boundary=None, bending=None, joint=None, edge_ratio=None,
                       detail="REVIEW", result="INCOMPLETE")
            out.append(row)
            if not all(w.get(k) is not None for k in (
                    "web_bars", "horizontal_bars", "V_kN", "fck_MPa", "vertical_steel_mm2", "wall_length_mm",
                    "bending_use", "out_of_plane_use", "joint_steel_needed_mm2", "edge_stress_MPa")):
                continue
            dv, sv = w["web_bars"]
            dh, sh = w["horizontal_bars"]
            end = w.get("end_bars")
            if not all(math.isfinite(v) and v > 0 for v in (dv, sv, dh, sh, t, length, wall)):
                raise ValueError("Invalid scheduled dimensions at " + w["pier"])
            steel = w["vertical_steel_mm2"]
            shear = rc_wall_shear_design(thickness_mm=t, wall_length_mm=length, fck_mpa=w["fck_MPa"],
                                         fy_mpa=layout["design"]["steel_fy_MPa"], vertical_ratio=steel/(t*length),
                                         horizontal_spacing_mm=1000., factored_shear_kn=w["V_kN"], rectangular=True)
            row.update(vsteel=2000*bar_area(dv)/sv, hsteel=2000*bar_area(dh)/sh, v_pitch=sv, h_pitch=sh,
                       diameter=max(dv, end[1] if end else 0.), shear=shear["shear_stress_mpa"],
                       limit=shear["maximum_shear_strength_mpa"], required=shear["required_horizontal_mm2"],
                       bending=max(w["bending_use"], w["out_of_plane_use"]), joint=steel-w["joint_steel_needed_mm2"])
            issues = []
            if t < 300 or wall < 4*t:
                issues.append("5.1(2-3)")
            if min(row["vsteel"], row["hsteel"]) < row["minimum"]:
                issues.append("5.1(4)")
            if row["diameter"] > t/10 or max(sv, sh) > spacing:
                issues.append("5.1(8-9)")
            if row["required"] is None or row["hsteel"] < row["required"]:
                issues.append("5.2")
            needed = w["end_zone_required"] or w["edge_stress_MPa"] > .2*w["fck_MPa"]
            row["boundary"] = "REQUIRED" if needed else "NO TRIGGER"
            if end:
                row["edge_ratio"] = 100 * end[0]*bar_area(end[1])/(w["end_zone_mm"]*t)
            if needed:
                links = w.get("end_hoops") or {}
                if (not end or not .8 <= row["edge_ratio"] <= 6
                        or not math.isclose(w["end_zone_mm"], .2*length, abs_tol=.001)
                        or w["end_zone_push_kN"] > w["end_zone_strength_kN"]
                        or not links or links["ash_provided_mm2"] < links["ash_needed_mm2"]):
                    issues.append("5.3")
            if row["bending"] > 1:
                issues.append("5.4")
            if row["joint"] < 0:
                issues.append("5.7")
            row["result"] = ", ".join(issues) or "WITHIN SCREEN"
    return out


def tables(layouts, compare=None, strengths=None):
    """Every sheet of the workbook. [REF docs/source/components/nbc105/sizing_schedule.py.md]"""
    from components.nonlinear_time_history.report_tables import Column as C, Table

    sizes, different = size_rows(layouts)
    note = "Every size is the same in all layouts. Braces and dampers belong to their layout." if not different else "Sizes that differ between layouts: " + ", ".join(different) + "."
    concrete, moments = strengths or strength_rows(layouts)
    keys = [k for k in sizes[0] if k not in ("storey", "level_m")]
    text = lambda key, header: C(key, header, "@")
    found = [
        Table("Result", "Result of every layout, NBC 105:2025", (
            text("layout", "Layout"), text("state", "Limit state"), C("combinations", "Load combinations", "0"), C("passed", "Paired force checks passed", "0"),
            C("highest_use", "Highest use", "0.00"), text("governing", "Governing member"), C("drift_pct", "Largest storey drift (%)", "0.000"), C("limit_pct", "Drift limit (%)", "0.0"),
            text("result", "Screen"), C("short_piers", "Piers L/t < 4", "0"), C("short_wall_rows", "Rows with wall L/t < 4", "0"), C("x_review", "Braces to review", "0"),
            C("design_flags", "Design flags across both states", "0"), C("adjacent_review", "Review at 2.75 E (both states)", "0"), C("soft", "Soft storey flags", "0"),
            C("diagonal_review", "Diagonal area flags across angles and states", "0")), result_rows(layouts), SCOPE),
        Table("Sizes by storey", "Sizes by storey for all layouts", (C("storey", "Storey", "0"), C("level_m", "Floor level (m)", "0.0"), *(text(k, _header(k)) for k in keys)), sizes, note),
        Table("Materials", "Concrete and steel grades", (text("element", "Element"), text("grade", "Grade")), material_rows(layouts), "Mn is the cube strength fck of the concrete in MPa."),
        *(() if not concrete else (
            Table("Concrete strengths", "Unconfined and confined concrete of every member", (
                text("layouts", "Layouts"), text("element", "Element"), text("size", "Size (mm)"), C("members", "Members", "0"), text("hoops", "Hoops (mm)"),
                C("fck_MPa", "Cube strength fck (MPa)", "0"), C("design_MPa", "Design stress, linear checks (MPa)", "0.0"), C("cylinder_MPa", "Unconfined cylinder strength, NLTHA (MPa)", "0.0"),
                C("peak_pct", "Unconfined strain at peak (%)", "0.00"), C("lost_pct", "Unconfined strain at loss (%)", "0.00"),
                C("fcc_low_MPa", "Confined strength, lowest (MPa)", "0.0"), C("fcc_high_MPa", "Confined strength, highest (MPa)", "0.0"),
                C("ecc_low_pct", "Confined strain at peak, lowest (%)", "0.00"), C("ecc_high_pct", "Confined strain at peak, highest (%)", "0.00"),
                C("ecu_low_pct", "Confined crushing strain, lowest (%)", "0.00"), C("ecu_high_pct", "Confined crushing strain, highest (%)", "0.00")), concrete,
                "One concrete, three strengths. " + concrete_grade.BASIS_NOTE + " Linear checks use the design stress of IS 456:2000 §38.1(c). The nonlinear model uses the cylinder strength outside the hoops and the "
                "confined strength inside them (Mander et al. 1988). Wall webs have no closed hoops. The hinge of a coupling beam counts its diagonal bars only, "
                "so the confined strength of its diagonals is for information."),
            Table("Moment strengths", "Bending of the governing beam and column, unconfined and confined", (
                text("layouts", "Layouts"), text("element", "Element"), text("size", "Size (mm)"), text("member", "Member"), C("z_m", "Level (m)", "0.0"), text("reason", "Chosen for"), text("direction", "Direction"),
                C("axial_kN", "Axial force, compression positive (kN)", "#,##0"), C("design_kNm", "Design strength (kNm)", "#,##0"), C("plain_kNm", "Unconfined, OpenSees (kNm)", "#,##0"),
                C("confined_kNm", "Confined, OpenSees (kNm)", "#,##0"), C("plain_curvature", "Unconfined last curvature (1/m)", "0.000"),
                C("confined_curvature", "Confined last curvature (1/m)", "0.000"), C("plain_ductility", "Unconfined curvature ductility", "0.0"),
                C("confined_ductility", "Confined curvature ductility", "0.0"), text("ended_by", "Confined curve ends at")), moments,
                "The same bars, bent in OpenSees at the axial force of the governing case. Unconfined ends at a strain of 0.0035 (IS 456:2000 §38.1(b)), confined at the crushing strain of the core. "
                "A bar may reach a tension strain of 0.05 in both (ASCE/SEI 41-17 §10.3.3.1, p. 149). "
                "The design strength has the material factors 1.5 and 1.15."))),
        Table("Steel by storey", "Steel by storey", (
            C("storey", "Storey", "0"), text("group", "Members"), text("layout", "Layout"), C("members", "Members designed", "0"), text("size", "Size (mm)"), text("bars", "Main bars"),
            text("ties", "Hoops or horizontal bars"), C("use", "Highest use of this size", "0.00"), C("uls", "ULS, all members of the storey", "0.00"),
            C("sls", "SLS, all members of the storey", "0.00")), steel_rows(layouts),
            "The member with the most steel of each size. All members are in the table of the reinforcement design. fy is 500 MPa."),
        Table("Members", "Forces, clear cover and steel of the governing members", (
            text("layout", "Layout"), C("storey", "Storey", "0"), text("group", "Members"), text("part", "Part"), text("size_mm", "Size (mm)"), text("member", "Governing member"),
            C("members", "Members in this row", "0"), C("failed", "Failed", "0"), C("P_compression_kN", "Axial compression (kN)", "#,##0"), C("P_tension_kN", "Axial tension (kN)", "#,##0"),
            C("V_major_kN", "Shear, major (kN)", "#,##0"), C("V_minor_kN", "Shear, minor (kN)", "#,##0"), C("T_kNm", "Torsion (kNm)", "#,##0"),
            C("M_major_kNm", "Moment, major (kNm)", "#,##0"), C("M_minor_kNm", "Moment, minor (kNm)", "#,##0"), C("V_design_kN", "Design shear (kN)", "#,##0"),
            C("earthquake_factor", "Earthquake factor beside braces", "0.00"), C("clear_cover_mm", "Clear cover (mm)", "0"), text("bars", "Main bars"),
            C("steel_needed_mm2", "Steel needed (mm²)", "#,##0"), C("steel_provided_mm2", "Steel provided (mm²)", "#,##0"), C("steel_pct", "Steel (%)", "0.00"),
            C("steel_min_pct", "Least steel (%)", "0.00"), C("steel_max_pct", "Most steel (%)", "0.00"), text("hoops", "Hoops or horizontal bars"),
            C("shear_steel_needed_mm2_per_m", "Shear steel needed (mm²/m)", "#,##0"), C("shear_steel_provided_mm2_per_m", "Shear steel provided (mm²/m)", "#,##0"),
            C("use", "Use", "0.00"), C("use_at_2_75E", "Review: use at 2.75 E", "0.00"), C("connection_kN", "Brace connection force (kN)", "#,##0"),
            C("floor_pull_kN", "Pull along the beam line (kN)", "#,##0"), C("floor_steel_mm2", "Extra steel for that pull (mm²)", "#,##0"),
            C("wall_length_over_thickness", "Whole wall length / thickness", "0.0"), text("result", "Result"), text("governing_case", "Governing case"), text("clause", "Clause")),
            member_rows(layouts), "Forces are the largest of all ULS and SLS combinations, one component at a time. Every member is in Member_Design_<layout>.csv."),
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
            C("MRSM_pct", "Response spectrum (%)", "0.000"), C("rotation_mrad", "ESM |Rz| P-Delta (mrad)", "0.0000"), C("limit_pct", "Limit (%)", "0.0"),
            C("result", "Result", "@", 'IF(MAX({ESM_pct},{MRSM_pct})<={limit_pct},"PASS","FAIL")')),
            [dict(r, layout=layout["name"], result="PASS" if max(r["ESM_pct"], r["MRSM_pct"]) <= r["limit_pct"] else "FAIL") for layout in layouts for r in layout["drift"]]),
        Table("Dampers", "Fluid viscous dampers", (
            text("layout", "Layout"), C("storey", "Storey", "0"), text("bay", "Bay"), text("axis", "Direction"), C("Cd", "Cd (kN(s/m)^α)", "#,##0"), C("alpha", "α", "0.00"),
            C("K", "Stiffness of the leg (kN/m)", "#,##0")), [dict(r, layout=layout["name"]) for layout in layouts for r in layout["devices"]],
            "Force and stroke come from the nonlinear run of the layout."),
    ]
    trials = trial_rows(layouts)
    if trials:
        found.append(Table("Column trials", "Full 2.75 E alongside braces and practical boundary cages", (
            text("layout", "Layout"), text("grade", "Column bars"), text("family", "Group"), C("count", "Checks", "0"),
            C("flags", "Flags", "0"), C("peak", "Highest use", "0.00000"), text("member", "Member")), trials,
            "Fe500 hoops and beam steel throughout. Joint checks have counts. See the trial JSON for individual sections."))
        steel = [row for layout in layouts for row in steel_trials(layout["name"], layout["trial"]["common"]["braces"])]
        if steel:
            found.append(Table("SHS trials", "Brace grade sensitivity at fixed envelope forces", (
                text("layout", "Layout"), text("section", "Critical section"), text("member", "Critical leg"),
                C("fy", "fy (MPa)", "0"), C("curve", "Imperfection factor", "0.00"), C("legs", "Legs", "0"),
                C("ratio", "Highest use", "0.00000"), C("overstressed", "Strength flags", "0"),
                C("slender", "KL/r flags", "0"), text("approval", "Status")), steel,
                "Confirm certificates, section class, K, fabrication, gussets and adjoining members. 345 MPa needs Annex B §2.1(b) evidence."))
    walls = wall_clause_rows(layouts)
    if walls:
        found.append(Table("Wall clauses", "NBC Annex A §5, saved design, two scheduled faces", (
            text("layout", "Layout"), text("pier", "Pier"), C("thickness", "t (mm)", "0"),
            C("length", "Pier (mm)", "0"), C("whole", "Wall L/t", "0.000"), C("local", "Pier L/t", "0.000"),
            C("minimum", "Minimum each way (mm²/m)", "0.0"), C("vsteel", "Web vertical (mm²/m)", "0.0"),
            C("hsteel", "Horizontal (mm²/m)", "0.0"), C("spacing", "Max spacing (mm)", "0"),
            C("v_pitch", "Vertical pitch (mm)", "0"), C("h_pitch", "Horizontal pitch (mm)", "0"),
            C("max_db", "Max longitudinal Ø (mm)", "0.0"), C("diameter", "Largest Ø (mm)", "0"),
            C("shear", "Shear (MPa)", "0.0000"), C("limit", "Limit (MPa)", "0.0000"),
            C("required", "§5.2 horizontal (mm²/m)", "0.0"), text("boundary", "Boundary"),
            C("edge_ratio", "End steel (%)", "0.000"), C("bending", "Peak bending use", "0.0000"),
            C("joint", "§5.7 steel margin (mm²)", "0.0"), text("result", "Flagged clauses"),
            text("detail", "Drawings")), walls, "§5.1(3) uses wall length. Review piers below four separately. Confirm foundation, openings, joints, anchorage and laps."))
    diagonal = diagonal_rows(layouts)
    if diagonal:
        found.append(Table("Diagonal fit", "Common 26° cage per floor and separate 16° roof option, bars per diagonal", (
            C("storey", "Storey", "0"), C("total", "Headers", "0"), C("angle", "Angle (°)", "0"), text("layout", "Governs"),
            text("member", "Opening"), C("width", "Width (mm)", "0"), C("depth", "Depth (mm)", "0"),
            C("span", "Clear span (mm)", "0"), C("required", "Needed (mm²)", "0.0"), text("steel", "Across x layers"),
            C("provided", "Trial (mm²)", "0.0"), C("ratio", "Area ratio", "0.0000"),
            C("spare_w", "Spare width (mm)", "0.0"), C("spare_d", "Spare depth (mm)", "0.0"),
            C("anchor", "1.5 Ld (mm)", "0.0"), C("projection", "Horizontal (mm)", "0.0"),
            C("vertical", "Vertical (mm)", "0.0"), C("seat", "Allocated jamb (mm)", "0.0"),
            C("margin", "Jamb left after cover (mm)", "0.0"), C("roof_excess", "Min. extra height at roof (mm)", "0.0"),
            C("roof_margin", "Roof spare with cage (mm)", "0.0"), text("status", "Status")),
            cage_trials(layouts) + cage_trials(layouts, roof_option=True),
            "NBC A Table 4.3 and §5.5. Fe500. Shared jamb split equally. 40 mm cover and gap, 12 mm hoops, 20 mm aggregate. Blank seats need verification."))
        found.append(Table("Coupling trial", "Axial force, shear and moment on each diagonal pair", (
            text("layout", "Layout"), text("member", "Coupling beam"), text("trigger", "§5.5 trigger"),
            C("angle", "Angle (°)", "0"), C("rise_mm", "Rise (mm)", "0"), text("case", "Pair"),
            C("axial", "|N| (kN)", "0.0"), C("shear", "|V| (kN)", "0.0"), C("moment", "|M| (kNm)", "0.0"),
            C("required", "Each diagonal (mm²)", "0.0"), C("provided", "Saved (mm²)", "0.0"),
            C("ratio", "Area ratio", "0.0000"), C("count32", "32 mm bars each, area only", "0"),
            text("review", "Review")), diagonal,
            "Trial bound on the same cut. Verify angle, compression, crossing, anchorage, cover and special confinement separately."))
    stiffness = [dict(row, layout=layout["name"], status="REVIEW" if row["soft"] else "WITHIN")
                 for layout in layouts for row in layout.get("stiffness", [])]
    if stiffness:
        found.append(Table("Storey stiffness", "Centered first-order ESM, NBC 105 §5.4.1.2", (
            text("layout", "Layout"), text("state", "State"), text("axis", "Axis"), C("storey", "Storey", "0"),
            C("shear", "Shear (kN)", "#,##0"), C("delta", "Storey movement (mm)", "0.0000"),
            C("k", "K (kN/m)", "#,##0"), C("adjacent", "K / K above", "0.00000"),
            C("three", "K / mean K above", "0.00000"), text("status", "Screen")), stiffness,
            "Review below 0.70 of the next storey or 0.80 of the mean of three above. Blanks have too few storeys above."))
    found.append(Table("Concrete trials", "Pier shear at fixed recorded forces, NBC Annex A §5.2", (
        text("layout", "Layout"), text("grade", "Grade"), C("count", "Piers", "0"), C("over", "Over limit", "0"),
        text("pier", "Critical pier"), C("z", "Base (m)", "0.0"), text("case", "Combination"),
        C("stress", "Shear (MPa)", "0.000"), C("limit", "Limit (MPa)", "0.000"), C("peak", "Ratio", "0.0000"),
        text("next", "Action")), grade_rows(layouts),
        "Screen only. A changed concrete grade requires new stiffness, forces, drift and member designs."))
    limits = device_limits(layouts)
    if limits:
        found.append(Table("FVD limits", "Piston speed at an assumed 3,000 kN per leg", (
            text("layout", "Layout"), C("legs", "Legs", "0"), C("scale", "Cd multiplier", "0.00"),
            C("Cd", "Cd (kN(s/m)^α)", "#,##0"), C("alpha", "Exponent", "0.00"), C("K", "K (kN/m)", "#,##0"),
            C("rating", "Assumed kN", "#,##0"), C("speed", "Piston speed (m/s)", "0.0000"),
            C("extension", "Spring extension (mm)", "0.00")), limits,
            "Constitutive limits only. Verify actual speed, total stroke, connections and rating separately."))
    slabs, dampers = slab_rows(layouts), damper_rows(layouts)
    if slabs:
        found.append(Table("Slabs", "Floor panels between the beams", (
            C("thickness_mm", "Thickness (mm)", "0"), text("panel", "Panel (m)"), C("case", "Edge case, IS 456 Table 26", "0"), C("panels", "Panels", "0"), C("failed", "Failed", "0"),
            C("bending_use", "Bending use", "0.00"), C("shear_use", "Shear use", "0.00"), C("deflection_mm", "Final deflection (mm)", "0.0"), C("deflection_limit_mm", "Limit (mm)", "0.0"),
            C("later_deflection_mm", "After partitions (mm)", "0.0"), C("later_deflection_limit_mm", "Limit after partitions (mm)", "0.0"), C("frequency_Hz", "Frequency (Hz)", "0.0"),
            C("use", "Highest use", "0.00"), text("governing", "Governing panel"), text("result", "Result")), slabs,
            "1.2 D + 1.5 L of NBC 105:2025 §3.6.1, p. 19. Bending, shear and deflection follow IS 456:2000, the 3 Hz limit IS 16700:2023 §5.6.3."))
    if dampers:
        found.append(Table("Damper sizing", "Force and stroke of the dampers", (
            text("layout", "Layout"), text("storey", "Storey"), text("axis", "Direction"), C("legs", "Legs", "0"), C("Cd", "Cd (kN(s/m)^α)", "#,##0"), C("alpha", "α", "0.00"),
            C("K_kN_m", "Stiffness of the leg (kN/m)", "#,##0"), text("demand_from", "Demand from"), C("peak_force_kN", "Peak force (kN)", "#,##0"), C("peak_stroke_mm", "Peak stroke (mm)", "0.0"),
            C("design_force_kN", "Design force (kN)", "#,##0"), C("rated_force_kN", "Rated force (kN)", "#,##0"), C("design_stroke_mm", "Design stroke (mm)", "0"),
            C("rated_stroke_mm", "Rated stroke (mm)", "0"), C("beam_pull_each_side_kN", "Pull in each half of the beam (kN)", "#,##0"), C("post_axial_kN", "Vertical force at the foot (kN)", "#,##0"),
            C("use", "Use", "0.00"), text("result", "Result")), dampers,
            "Design force: 15% on Cd and 30% on the piston speed. Rated values are project assumptions that a maker must confirm. NBC 105:2025 has no damper rule."))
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


def _word(path, layouts, compare, results, sizes, different, strengths=((), ())):
    from components.nonlinear_time_history import run_report as report

    names = [layout["name"] for layout in layouts]
    word = report._Word(dict(tables={}), [])
    word.doc.add_paragraph("Sizes and NBC 105:2025 checks of " + (f"{names[0]} to {names[-1]}" if len(names) > 1 else names[0]), "Title")
    word.heading("Result")
    word.bullets(summary(results, different))
    word.text("The screen separates paired force checks from design flags. REVIEW means a separate check remains open. "
              "Geometry and steel counts repeat across both states. Annex B 6.1.1 (p. 93) uses K = 1 here. "
              "The saved design limits earthquake demand using brace strength. Compare the full 2.75 factor on the Members sheet for Annex B §6.2, p. 94. The yield cap is a research assumption.")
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
    concrete, moments = strengths
    if concrete:
        span = lambda low, high, digits: "–" if low is None else f"{low:.{digits}f}" if f"{low:.{digits}f}" == f"{high:.{digits}f}" else f"{low:.{digits}f}–{high:.{digits}f}"
        word.heading("Unconfined and confined strengths")
        word.text(concrete_grade.BASIS_NOTE + " One concrete has three strengths, so the same member shows different numbers in different checks. The linear checks (gravity, static and response spectrum method) use the design "
                  "stress of IS 456:2000 §38.1(c), p. 69. The nonlinear runs use the cylinder strength for the cover and wall webs, and the confined strength of Mander et al. (1988) inside the hoops.")
        word.table("Concrete of every member", ("Layouts", "Element", "Size (mm)", "Cube strength (MPa)", "Design stress (MPa)", "Unconfined, cylinder (MPa)", "Confined, cylinder (MPa)", "Unconfined strain at peak (%)", "Confined crushing strain (%)"),
                   [(r["layouts"], r["element"], r["size"], f"{r['fck_MPa']:.0f}", f"{r['design_MPa']:.1f}", f"{r['cylinder_MPa']:.0f}", span(r["fcc_low_MPa"], r["fcc_high_MPa"], 1),
                     f"{r['peak_pct']:.2f}", span(r["ecu_low_pct"], r["ecu_high_pct"], 2)) for r in concrete], (1.5, 1.7, 1.2, .8, .8, 1, 1.1, 1.1, 1.2), (0, 1, 2))
        word.table("Bending of the governing beam and column", ("Element", "Size (mm)", "Chosen for", "Direction", "Axial (kN)", "Design (kNm)", "Unconfined (kNm)", "Confined (kNm)", "Ductility, unconfined", "Ductility, confined"),
                   [(r["element"], r["size"], r["reason"], r["direction"], f"{r['axial_kN']:,.0f}", *(f"{r[k]:,.0f}" for k in ("design_kNm", "plain_kNm", "confined_kNm")),
                     *("–" if r[k] is None else f"{r[k]:.1f}" for k in ("plain_ductility", "confined_ductility"))) for r in moments], None, (0, 1, 2, 3))
        word.text("Ductility is the last curvature over the curvature at first yield. Axial compression is positive. The hoops of a coupling beam hold its diagonal bars. Its strength in the model comes from these bars alone.")
    word.heading("Walls with openings")
    word.text("Each long core wall is one 12 m wall with door openings. NBC 105:2025 Annex A §5.1(3), p. 76, asks for a wall length of at least four times the thickness, and §5.6(1), "
              "p. 79, speaks of a wall with openings. The length is therefore that of the whole wall. The shear check is made on each pier beside the openings. NBC does not define the "
              "length in words, so the ratio of a single pier is listed for review.")
    word.table("Length over thickness of the walls", ("Whole wall (mm)", "Pier (mm)", "Thickness (mm)", "Wall ratio", "Pier ratio", "Needed", "Result"),
               [(f"{r['whole_mm']:.0f}", f"{r['length_mm']:.0f}", f"{r['thickness_mm']:.0f}", f"{r['wall_ratio']:.2f}", f"{r['part_ratio']:.2f}", "4.00", r["result"])
                for r in wall_part_rows(layouts)], None, (6,))
    beams = coupling_beam_rows(layouts)
    if beams:
        word.text("A coupling beam is only the part of the wall above a door. It is designed with its own span and depth (Annex A §5.5, pp. 78–79) and may not be wider than the piers it joins. "
                  "Its diagonal bars alone carry the shear, the bending and the axial force together (§5.5(2), p. 79). The bars pass between the wall bars and end inside the piers.")
        word.table("Coupling beams above the openings", ("Clear span (mm)", "Depth (mm)", "Width (mm)", "Joins walls of (mm)", "Beams per layout", "Width check"),
                   [(f"{r['span_mm']:.0f}", f"{r['depth_mm']:.0f}", f"{r['width_mm']:.0f}", r["joined"], str(r["beams"]), r["result"]) for r in beams], None, (3, 5))
    slabs, dampers = slab_rows(layouts), damper_rows(layouts)
    if slabs:
        word.heading("Slabs")
        word.table("Governing floor panel of each size, 1.2 D + 1.5 L", ("Thickness (mm)", "Panel (m)", "Edge case", "Panels", "Bending", "Shear", "Deflection (mm)", "After partitions (mm)", "Frequency (Hz)", "Result"),
                   [(f"{r['thickness_mm']:.0f}", r["panel"], str(r["case"]), str(r["panels"]), f"{r['bending_use']:.2f}", f"{r['shear_use']:.2f}", f"{r['deflection_mm']:.1f} of {r['deflection_limit_mm']:.1f}",
                     f"{r['later_deflection_mm']:.1f} of {r['later_deflection_limit_mm']:.1f}", f"{r['frequency_Hz']:.1f}", r["result"]) for r in slabs], None, (1, 6, 7, 9))
        word.text("Edge cases are those of IS 456:2000 Table 26, p. 91. Deflection counts cracking, creep and shrinkage (Annex C, pp. 88–89) with the limits of §23.2, p. 37. The frequency limit is 3 Hz, IS 16700:2023 §5.6.3.")
    if dampers:
        word.heading("Dampers")
        word.table("Force and stroke of the dampers against their rating", ("Layout", "Storey", "Direction", "Legs", "Demand from", "Peak force (kN)", "Design force (kN)", "Design stroke (mm)", "Use", "Result"),
                   [(r["layout"], r["storey"], r["axis"], str(r["legs"]), r["demand_from"], f"{r['peak_force_kN']:,.0f}", f"{r['design_force_kN']:,.0f} of {r['rated_force_kN']:,.0f}",
                     f"{r['design_stroke_mm']:.0f} of {r['rated_stroke_mm']:.0f}", f"{r['use']:.2f}", r["result"]) for r in dampers], (.8, .9, .9, .6, 2.6, 1, 1.4, 1.1, .6, .8), (0, 1, 2, 4, 6, 7, 9))
        word.text("The design force has 15% on the damper constant and 30% on the piston speed. The rated force and stroke are project assumptions that a maker must confirm.")
    if compare:
        word.heading("Comparison with other sizes")
        rows = comparison_rows(layouts, compare)
        word.table("Sizes beside other size sets", ("Element", "This schedule", *compare), [tuple(r.values()) for r in rows], None, tuple(range(len(compare) + 2)))
    wall_data = wall_clause_rows(layouts)
    if wall_data:
        word.heading("Shear wall checks · NBC 105:2025 Annex A §5, pp. 76–80")
        word.text("The web schedule assumes two curtains. Check both directions for 0.25% minimum steel. "
                  "Compare connected walls and individual pier strips separately. A short strip needs classification. "
                  "The table uses the saved bars. Boundary steel above 4% needs a congestion review even below the 6% limit.")
        word.table("Counts by layout", ("Model", "Piers", "Pier L/t < 4", "Annex A §5.2 flags", "End steel > 4%", "Incomplete"),
                   [(n, str(len(w)), str(sum(r["local"] < 4 for r in w)), str(sum("5.2" in r["result"] for r in w)),
                     str(sum((r["edge_ratio"] or 0) > 4 for r in w)), str(sum(r["result"] == "INCOMPLETE" for r in w)))
                    for n in names if (w := [r for r in wall_data if r["layout"] == n])], None, (0,))
        word.text("Check §5.1(10) foundation continuity. Under §5.6 replace interrupted steel around all four opening edges. "
                  "Confirm full-storey vertical bars and horizontal development. Verify §5.7 joint locations and crossing bars, "
                  "§5.8 anchorage and §5.9 splices on drawings. Numeric margins alone cannot establish these details.")
    diagonal = diagonal_rows(layouts)
    if diagonal:
        word.heading("Coupling beam diagonal review")
        word.text("NBC Annex A §5.5 requires the triggered diagonal pairs to carry compression, shear and bending. "
                  "This trial uses absolute axial force with the larger of shear and twice the end moment divided by the span. "
                  "Count per diagonal is by area only. Check fit, stability, confinement and anchorage.")
        word.table("Triggered beams exceeding the saved bar area", ("Layout", "Angle", "Triggered", "Over area", "Peak ratio", "Max 32 mm bars"),
                   [(n, f"{angle}°", str(len(group)), str(sum(r["review"] == "BAR AREA" for r in group)),
                     f"{max((r['ratio'] or 0 for r in group), default=0):.3f}" if all(r["ratio"] is not None for r in group) else "Missing",
                     str(max(r["count32"] for r in group)))
                    for n in names for angle in sorted({r["angle"] for r in diagonal})
                    if (group := [r for r in diagonal if r["layout"] == n and r["angle"] == angle and r["trigger"] == "YES"])],
                   None, (0,))
        cages = cage_trials(layouts)
        if cages:
            word.text("Common 26° cage trial per storey with 40 mm cover, 12 mm hoops, 40 mm between cages and 20 mm aggregate. "
                      "Fe500 anchorage uses NBC Annex A Table 4.3 p.74 and §5.5(3) p.79. "
                      "The horizontal check assigns half a shared pier to each opening. Verify vertical clearance, "
                      "especially above the roof, and clashes with boundary steel. Blank lengths require review.")
            word.table("Both diagonals use the same bars", ("Storey", "Layout", "Each diagonal", "Area ratio", "Width left (mm)", "Depth left (mm)"),
                       [(str(row["storey"]), row["layout"], row["steel"] or row["status"],
                         *(f"{row[key]:.3f}" if row[key] is not None else "—" for key in ("ratio", "spare_w", "spare_d"))) for row in cages],
                       None, (1, 2))
            for row in cages:
                if row.get("roof_excess"):
                    word.text(f"Storey {row['storey']} needs a roof detail. Straight continuation of the upper diagonal "
                              f"needs at least {math.ceil(row['roof_excess'])} mm of additional height if the wall ends at the roof. "
                              "No bent or mechanical anchorage has been qualified.")
            for row in cage_trials(layouts, roof_option=True):
                if row["steel"]:
                    word.text(f"Roof alternative at 16° with {row['steel']} per diagonal and {row['anchor']:.0f} mm anchorage. "
                              f"Placing the low end at bottom cover leaves {row['roof_margin']:.1f} mm after the upward extension. "
                              "Verify the descending leg, shifted force path, joint confinement and bar clashes.")
                else:
                    word.text("The separate 16° roof option needs further detailing. No complete fit was established.")
            anchors = sorted({(r["diameter"], r["anchor"], r["projection"], r["vertical"], r["seat"])
                              for r in cages if r["anchor"] is not None})
            if anchors:
                word.table("Straight anchorage at each end (mm)", ("Bar", "1.5 Ld", "Horizontal", "Vertical", "Jamb"),
                           [tuple(f"{v:.0f}" for v in values) for values in anchors], None, ())
    word.heading("Concrete and device trials")
    variants = trial_rows(layouts)
    if variants:
        word.text("The column trials use the full 2.75 earthquake factor at adjoining members and a 4% wall boundary target. The paired force table above retains the original saved reinforcement.")
        word.table("Member and joint flags with the alternate cages", ("Layout", "Fe500 columns", "Fe550 columns"),
                   [(name, *(sum(r["flags"] for r in variants if r["layout"] == name and r["grade"] == grade)
                              for grade in ("Fe500", "Fe550"))) for name in names], (2, 3, 3), (0,))
    word.text("The Excel concrete trials hold shear fixed. Check a changed grade with a fresh model. Device limits are piston speeds at an assumed rating. Verify stroke and force against a qualified dynamic record.")
    word.heading("Rules used")
    word.table("Clauses", ("Item", "Clause", "Page", "Rule in short"), BASIS, (1.4, 1.9, .8, 4.2), (0, 1, 2, 3))
    word.text(f"{SCOPE} These are linear results of the static and response spectrum methods. The nonlinear earthquake runs are reported separately, and a pier can reach a higher shear there.")
    word.doc.save(path)


def summary(results, different):
    """The result in plain sentences. [REF docs/source/components/nbc105/sizing_schedule.py.md]"""
    count = Counter(r["result"] for r in results)
    inside = count["PASS"] + count["REVIEW"]        # REVIEW is given only when every force and drift check passes
    lines = [f"{inside} of {len(results)} force and drift checks of a layout and a limit state pass." if inside < len(results)
             else "The recorded ULS and SLS combination and drift screens pass. The saved design uses a research cap at brace yield. Verify Annex B §§6.1–6.2 separately, including the full 2.75 factor."]
    names = lambda key: ", ".join(dict.fromkeys(r["layout"] for r in results if r[key]))
    if names("short_piers"):
        lines.append(f"Review {names('short_piers')}. Individual piers have L/t below four. Verify wall classification separately (NBC 105:2025 Annex A §5.1(3), p. 76).")
    if names("x_review"):
        lines.append(f"Review {names('x_review')}. Steel legs fall outside the limits in NBC 105:2025 Annex B §6.1.1, p. 93. Confirm classification and restraint.")
    if names("soft"):
        lines.append(f"Review {names('soft')} for soft storeys. See the Storey stiffness sheet for levels and directions.")
    if names("adjacent_review"):
        lines.append(f"Review {names('adjacent_review')}. Full Annex B §6.2 utilisation is missing or exceeds one with the selected reinforcement.")
    if names("design_flags"):
        lines.append(f"Review {names('design_flags')}. The reinforcement design lists members with an open detailing rule.")
    if any(r.get("diagonal_review") for r in results):
        lines.append("See Coupling trial for triggered diagonals exceeding the saved steel area with axial force.")
    lines += [f"{r['layout']} {r['state']} {r['result'].lower()}" + (f", highest use {r['highest_use']:.2f} ({r['governing']})" if r["highest_use"] else "") + "."
              for r in results if r["result"] in ("FAIL", "NOT RUN")]
    lines.append("All concrete sizes are the same in every layout." if not different else "Sizes that differ between layouts: " + ", ".join(different) + ".")
    return lines


def write(layouts, out, *, compare=None):
    """Write the workbook, the report and a small result card. Returns the folder. [REF docs/source/components/nbc105/sizing_schedule.py.md]"""
    out = Path(out)
    out.mkdir(parents=True)
    (sizes, different), results = size_rows(layouts), result_rows(layouts)
    for layout in layouts:
        if layout.get("trial"):
            atomic_json(out / f"Trial_{layout['name']}.json", layout["trial"])
        if layout.get("members"):
            rows = layout["members"]
            with (out / f"Member_Design_{layout['name']}.csv").open("w", encoding="utf-8-sig", newline="") as stream:
                table = csv.DictWriter(stream, tuple(rows[0]))
                table.writeheader()
                table.writerows(rows)
    cages = cage_trials(layouts) + cage_trials(layouts, roof_option=True)
    if cages:
        with (out / "Coupling_schedule.csv").open("w", encoding="utf-8-sig", newline="") as stream:
            schedule = csv.DictWriter(stream, tuple(cages[0]))
            schedule.writeheader()
            schedule.writerows(cages)
    strengths = strength_rows(layouts)
    _book(out / WORKBOOK, tables(layouts, compare, strengths))
    try:
        _word(out / REPORT, layouts, compare, results, sizes, different, strengths)
    except ImportError:
        print("[NOTE] The package python-docx is not installed, so the Word file is left out.", flush=True)
    atomic_json(out / CARD, dict(layouts=[layout["name"] for layout in layouts], approved=False, results=results, different=different, sizes=sizes, scope=SCOPE,
                                 missing={layout["name"]: layout["missing"] for layout in layouts if layout["missing"]}))
    return out


def centered_stiffness(rows, state, axis):
    """Recover centered storey stiffness from the four signed parallel ESM cases.

    NBC 105:2025 §5.4.1.2, p.33. Superposition applies only to the linear first-order
    displacements. The concurrent storey shear is the applied force sum in kN.
    [REF docs/source/components/nbc105/sizing_schedule.py.md]
    """
    levels = sorted({int(row["storey"]) for row in rows if row["axis"] == axis})
    if not levels or levels != list(range(1, len(levels) + 1)):
        raise ValueError("Need consecutive ESM storeys starting at one")
    result, last = [], 0.
    for level in levels:
        disps, shears = [], []
        for sign, factor in (("POS", 1), ("NEG", -1)):
            for ecc in ("plus", "minus"):
                name = f"ESM_{state}_E_{axis}_{sign}_PARALLEL_{axis}E{ecc}"
                match = [r for r in rows if r["case"] == name and r["axis"] == axis and int(r["storey"]) == level]
                if len(match) != 1:
                    raise ValueError(f"Check signed eccentric case {name} at storey {level}")
                disps.append(factor * float(match[0]["master_first_mm"]))
                shears.append(factor * float(match[0]["storey_shear_kN"]))
        if any(not math.isfinite(v) for v in disps + shears) or min(shears) <= 0 or not math.isclose(min(shears), max(shears)):
            raise ValueError(f"Inconsistent signed ESM response at storey {level}")
        u = math.fsum(disps) / 4
        delta = u - last
        if delta <= 0:
            raise ValueError(f"Check zero or reversed centered displacement increment at storey {level}")
        result.append(dict(state=state, axis=axis, storey=level, shear=shears[0], delta=delta, k=shears[0]*1000/delta))
        last = u
    for i, row in enumerate(result):
        above = [r["k"] for r in result[i+1:i+4]]
        adj = row["k"] / above[0] if above else None
        three = 3 * row["k"] / sum(above) if len(above) == 3 else None
        row.update(adjacent=adj, three=three, soft=(adj is not None and adj < .70) or (three is not None and three < .80))
    return result


def _drift(root, sha, *, stiffness=None):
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
            if stiffness is not None:
                stiffness.extend(centered_stiffness(found, state, axis))
            for level in sorted({int(r["storey"]) for r in found}):
                own = [r for r in found if r["axis"] == axis and int(r["storey"]) == level]
                peak = max(s["design_drift_ratio"] for c in spectrum.values() if c["axis"] == axis for s in c["stories"] if s["story_number"] == level)
                rows.append(dict(state=state, axis=axis, storey=level, ESM_pct=100 * max(float(r["design_drift"]) for r in own), MRSM_pct=100 * peak, limit_pct=100 * float(own[0]["limit"]),
                                 rotation_mrad=1000 * max(abs(float(r["master_rz_rad"])) for r in own) if all(r.get("master_rz_rad") for r in own) else None))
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
    trial = json.loads(case.config_path.read_bytes()).get("core_trial", {})
    out = dict(name=Path(folder).name, folder=str(root), centre_y_m=trial.get("centre_y_m"), levels=levels, slabs=dict(slabs), slab_grades=sorted(grades - {""}), design=json.loads(saved.read_bytes()), devices=devices, checks=[], storeys=[], drift=[], missing=missing)
    if devices:
        from components.sections import damper_sizing, retained_fvd
        if retained_fvd.selection(case):
            # Refresh only the reduced comparison. Preserve any separate history rows in the saved design.
            previous = out["design"].get("dampers", [])
            out["design"]["dampers"] = damper_sizing.case_rows(case, include_latest=False) + [
                row for row in previous if row["demand_from"].startswith("Nonlinear run,")]
    if sizes_only:
        return out
    if (saved.parent / MEMBERS).is_file():
        with (saved.parent / MEMBERS).open(encoding="utf-8-sig", newline="") as stream:
            out["members"] = list(csv.DictReader(stream))
    else:
        missing.append("The member table with forces, cover and steel is not saved. Design this layout again.")
    check = latest(root, sha)
    if check is None or check["design"] != saved.parent.name:
        run_combinations(folder)
        check = latest(root, sha)
    out.update(checks=check["rows"], storeys=check["storeys"])
    missing += check["missing"]
    out["stiffness"] = []
    out["drift"] = _drift(root, sha, stiffness=out["stiffness"])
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
    parser.add_argument("--grade-review", action="store_true", help="Recheck Fe500 and Fe550 longitudinal column bars with full adjacent demand")
    args = parser.parse_args(argv)
    inside = lambda folder: sorted(p for p in Path(folder).iterdir() if p.is_dir() and re.fullmatch(r"M\d+", p.name))
    folders = [p for given in args.layouts for p in (inside(given) or [given])]
    layouts = [read_layout(p) for p in folders]
    if args.grade_review:
        for layout in layouts:
            print("[TRIAL]", layout["name"], flush=True)
            layout["trial"] = trial_designs(layout["folder"], layout["design"]["model_sha256"])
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
