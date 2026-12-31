"""Strengths, cover, bars, hoops and curves of every member of the final sizes, M0 to M6.

One source for the run form, the Excel file, the Word file and the drawings. The bars are the published tables of the final sizes. The curves
are those of the material commands that the running models use. This module only reads. It starts no solver.

[REF NBC105-2025 Annex A §§4.1-4.3, 5.1-5.5 and Fig. 5-1, printed pp. 60–80]
[REF ACI 318-25 §18.10.7.4(c), printed p. 368: bars around a coupling beam, 0.002 bw s in both directions]
[REF IS 456:2000 §26.4 and §38.1; IS 456 grades are cube strengths]
[REF L031 Mander et al. (1988) DOI 10.1061/(ASCE)0733-9445(1988)114:8(1804) for the hoop-confined concrete]
[REF docs/source/components/nbc105/member_details.py.md]
"""
from __future__ import annotations

import csv
import itertools
import json
import math
from collections import Counter
from functools import lru_cache
from pathlib import Path

from components.nbc105.rc_section_design import CONCRETE_FACTOR

ROOT = Path(__file__).resolve().parents[2]
BARS = ROOT / "docs/validation/20261230_FINAL_SIZES/Tables"
FOLDER = ROOT / "docs/validation/20261231_MEMBER_DETAILS/Tables"
FAMILIES = ("Beam", "Column", "Shear wall", "Coupling beam", "Steel brace", "Damper")
ZONES = ("START", "MIDDLE", "END")
CUBE, BAR_FY = 45., 550.
PLATE_FY, BRACE_FY = 345., 345.
WALL_COVER = 40.                                                              # mm, as in the confined wall ends of the model
RATED_KN, STROKE_MM = 3000., 125.
LARGEST_HOOP = 16.                                                            # mm, the design keeps this room between the cover and the bars of a beam
COLUMN_HALF, WALL_HALF = .65, .30                                             # m, half of a 1,300 mm column and of a 600 mm wall
DIAGONAL_FACE = 105.                                                          # mm from the wall face to the middle of the outer diagonal bars, just inside the bars of the pier
COUPLING_MESH = dict(size_mm=12., spacing_mm=150., into_wall_mm=150.)         # around the diagonals. Not counted in the strength
NUMBERS = ("storey", "x1_m", "y1_m", "z1_m", "x2_m", "y2_m", "z2_m", "length_m", "start_m", "end_m", "gravity_kN", "plate_mm")


def _rows(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


@lru_cache(None)
def _all_members():
    return [{**r, **{k: float(r[k]) if r[k] else None for k in NUMBERS}, "storey": int(r["storey"])} for r in _rows(FOLDER / "Members.csv")]


def members(layout, family=None, storey=None):
    """Members of a layout, for one family and one storey when given. [REF docs/source/components/nbc105/member_details.py.md]"""
    return [m for m in _all_members() if layout in m["layouts"].split() and family in (None, m["family"]) and storey in (None, m["storey"])]


def storeys(layout, family):
    """Storeys that have members of this family. [REF docs/source/components/nbc105/member_details.py.md]"""
    return sorted({m["storey"] for m in members(layout, family)})


@lru_cache(None)
def raw_sections():
    """Rows of the published bar table by section id. [REF docs/source/components/nbc105/member_details.py.md]"""
    return {r["id"]: r for r in _rows(BARS / "Sections.csv")}


@lru_cache(None)
def sections():
    """Beam and column sections: sizes in mm and every bar as (across, up, diameter) from the section centre. [REF docs/source/components/nbc105/member_details.py.md]"""
    out = {}
    for name, r in raw_sections().items():
        out[name] = dict(id=name, kind=r["kind"], **{k: float(r[k]) for k in ("width_mm", "depth_mm", "cover_mm", "link_mm", "pitch_mm", "tie_bar_mm", "As_mm2")},
                         legs_y=int(r["legs_y"]), legs_z=int(r["legs_z"]),
                         bars=[(y, z, round(math.sqrt(4 * a / math.pi), 2)) for y, z, a in json.loads(r["fibres_y_z_mm_area_mm2"])])
    return out


@lru_cache(None)
def _walls():
    pack = json.loads((BARS / "WallAndHeader.json").read_text(encoding="utf-8"))
    return {w["pier"]: w for w in pack["walls"]}, {b["beam"]: b for b in pack["coupling_beams"]}


def wall(name):
    """Bars and sizes of one wall pier. [REF docs/source/components/nbc105/member_details.py.md]"""
    return _walls()[0][name]


def coupling_beam(name):
    """Bars and sizes of one coupling beam. [REF docs/source/components/nbc105/member_details.py.md]"""
    return _walls()[1][name]


@lru_cache(None)
def curves():
    """Strengths and calculated curves, made by build_details.py from the commands of a running model. [REF docs/source/components/nbc105/member_details.py.md]"""
    return json.loads((FOLDER / "Curves.json").read_text(encoding="utf-8"))


def law(name):
    """Stress against strain of one material, compression positive for concrete. [REF docs/source/components/nbc105/member_details.py.md]"""
    return curves()["laws"][name]


def section_loop(name):
    """Calculated moment against curvature of one beam or column section under growing cycles. [REF docs/source/components/nbc105/member_details.py.md]"""
    return curves()["loops"][name]


def _count(diameters):
    return " + ".join(f"{n}Ø{d:g}" for d, n in sorted(Counter(round(d, 1) for d in diameters).items(), reverse=True)) or "none"


def bar_text(section):
    """Bars of a section by face. For a column ``top`` holds all bars. [REF docs/source/components/nbc105/member_details.py.md]"""
    if section["kind"] == "COLUMN":
        return dict(top=_count(d for *_, d in section["bars"]), bottom="", side="")
    faces = dict(top=[], bottom=[], side=[])
    reach = max(abs(z) for _, z, _ in section["bars"]) - 100.                 # the layers of one face stand in at most 100 mm
    for _, z, d in section["bars"]:
        faces["top" if z >= reach else "bottom" if z <= -reach else "side"].append(d)
    return {k: _count(v) for k, v in faces.items()}


# --- where bars and hoop legs stand ---

def _reach(section):
    """Bars farther from the middle than this belong to the top or the bottom. The layers of one face stand in at most 100 mm."""
    return max(abs(z) for _, z, _ in section["bars"]) - 100.


def lower_mm(section):
    """How far the top and the bottom bars of a beam stand inside their usual place, so that they pass the bars of the crossing beam in the column.

    [REF docs/source/components/nbc105/member_details.py.md]
    """
    if section["kind"] != "BEAM":
        return 0., 0.
    edge = section["depth_mm"] / 2 - section["cover_mm"] - LARGEST_HOOP
    gaps = (edge - max(z + d / 2 for _, z, d in section["bars"]), edge - max(d / 2 - z for _, z, d in section["bars"]))
    return tuple(round(g, 1) if g > 30 else 0. for g in gaps)


def _at_the_legs(places, legs, touch):
    """A layer of bars with one bar touching every inner leg and even gaps in between. The widest smallest gap wins."""
    picks = [min(range(len(places)), key=lambda k: abs(places[k] - v)) for v in legs[1:-1]]
    options = [[places[k]] if abs(places[k] - v) <= touch else [v - touch, v + touch] for k, v in zip(picks, legs[1:-1])]
    best = None
    for chosen in itertools.product(*options):
        fixed = dict(zip(picks, chosen)) | {0: places[0], len(places) - 1: places[-1]}
        known = sorted(fixed)
        row = [fixed[known[0]]]
        for a, b in zip(known, known[1:]):
            row += [fixed[a] + (fixed[b] - fixed[a]) * k / (b - a) for k in range(1, b - a + 1)]
        gap = min(b - a for a, b in zip(row, row[1:]))
        if best is None or gap > best[0] + 1e-9:
            best = gap, row
    return best[1]


def drawn_bars(section):
    """Main bars as they have to stand in the cage, as (across, up, diameter).

    Column: a bar in every stirrup corner. Beam between its columns: the bars touch the stirrup, and the bar next to an inner leg touches this leg.
    [REF docs/source/components/nbc105/member_details.py.md]
    """
    if section["kind"] == "COLUMN":
        return even_bars(section["bars"])
    (top, bottom), reach, (legs, rows) = lower_mm(section), _reach(section), leg_places(section)
    out = [[y, z + (top if z >= reach else -bottom if z <= -reach else 0.), d] for y, z, d in section["bars"]]
    layers_ = {}
    for bar in out:
        if abs(bar[1]) >= reach:
            layers_.setdefault(round(bar[1]), []).append(bar)
    for row in (sorted(r) for r in layers_.values() if len(r) >= len(legs)):
        for bar, y in zip(row, _at_the_legs([b[0] for b in row], legs, (row[0][2] + section["link_mm"]) / 2)):
            bar[0] = y
    for s in (1, -1):
        side = sorted((b for b in out if abs(b[1]) < reach and s * b[0] > 0), key=lambda b: b[1])
        for bar, v in zip(side, rows[1:-1]) if len(side) == len(rows) - 2 else ():
            bar[1] = v                                                        # one side bar for each cross tie
    return [tuple(b) for b in out]


def even_bars(bars):
    """The bars of a square column at even spacing, a bar in every stirrup corner, as (across, up, diameter).

    The outer ring has equal gaps. Further bars stand behind the outer bars, and one stands where the stirrup legs next to a corner cross.
    Thicker bars stay nearer to the corners. [REF docs/source/components/nbc105/member_details.py.md]
    """
    outer = max(abs(v) for v, _, _ in bars)
    ring = [b for b in bars if max(abs(b[0]), abs(b[1])) > outer - 1]
    count = len(ring) // 4 + 1
    lines = [outer * (2 * k / (count - 1) - 1) for k in range(count)]
    places = [(a, b) for a in lines for b in lines if outer in (abs(a), abs(b))]
    second = max((max(abs(a), abs(b)) for a, b, _ in bars if max(abs(a), abs(b)) < outer - 1), default=0.)
    behind = [v for v in lines if abs(v) < outer * .6]
    if len(bars) > len(places):
        next_ = lines[1]
        places += [(s * second, v) for s in (1, -1) for v in behind] + [(v, s * second) for s in (1, -1) for v in behind] + [(a, b) for a in (next_, -next_) for b in (next_, -next_)]
    third = min((max(abs(a), abs(b)) for a, b, _ in bars), default=0.)
    if len(bars) > len(places):
        inner = [v for v in lines if abs(v) < outer * .2]
        places += [(s * third, v) for s in (1, -1) for v in inner] + [(v, s * third) for s in (1, -1) for v in inner]
    if len(places) != len(bars):
        raise ValueError(f"No even layout for {len(bars)} bars")
    sizes = sorted((d for *_, d in bars), reverse=True)
    order = sorted(range(len(places)), key=lambda k: (-max(map(abs, places[k])).__round__(1), -min(map(abs, places[k])).__round__(1)))
    made = [None] * len(places)
    for k, d in zip(order, sizes):
        made[k] = (*places[k], d)
    return made


def _spread(count, half):
    """Places of ``count`` legs at even spacing. The confinement of the model counts them like this."""
    return [-half + 2 * half * k / (count - 1) for k in range(count)]


def leg_places(section):
    """Hoop legs across the width and over the depth in mm from the middle, at even spacing.

    A beam with more side bars than cross ties has its ties at the nearest side bars. [REF docs/source/components/nbc105/member_details.py.md]
    """
    inside = section["cover_mm"] + section["link_mm"] / 2
    across, up = _spread(section["legs_y"], section["width_mm"] / 2 - inside), _spread(section["legs_z"], section["depth_mm"] / 2 - inside)
    side = sorted({z for _, z, _ in section["bars"] if abs(z) < _reach(section)}) if section["kind"] == "BEAM" else []
    if len(side) > len(up) - 2:
        up = [up[0], *sorted(min(side, key=lambda z: (round(abs(z - v), 3), z)) for v in up[1:-1]), up[-1]]
    return across, up


def open_corners(section):
    """Ends of the inner hoop legs of a section without a bar to hold, as (across, up) in mm. [REF docs/source/components/nbc105/member_details.py.md]"""
    if section["kind"] == "COLUMN":                                           # one bar stands in every corner, see even_bars
        return []
    across, up = leg_places(section)
    bars, reach, found = drawn_bars(section), _reach(section), []
    x, y = across[-1] - section["link_mm"], up[-1] - section["link_mm"]
    for s in (1, -1):
        face = [(v, d) for v, z, d in bars if s * z >= reach]
        spare = len({round(v) for v, _ in face}) - len(across) + 2            # a face with enough bars can put one in every corner
        found += [(v, s * y) for v in across[1:-1] if spare < 2 and all(abs(v - b) > d / 2 + section["link_mm"] for b, d in face)]
        side = [(z, d) for v, z, d in bars if s * v > 0 and abs(z) < max(abs(q) for _, q, _ in bars) + 1]
        found += [(s * x, v) for v in up[1:-1] if all(abs(v - b) > d / 2 + section["link_mm"] for b, d in side)]
    return found


@lru_cache(None)
def _grouped_gain(name):
    """Bending strength of a column with the grouped bars of the running models over that with even bars, at 15 % of the cube strength on the gross area."""
    from components.nbc105 import rc_section_design as rc

    s = sections()[name]
    size, axial = s["width_mm"], .15 * CUBE * s["width_mm"] ** 2 / 1e3
    a, b = (float(rc.moment_capacity(rc.interaction(size, size, [(size / 2 + z, rc.bar_area(d)) for _, z, d in bars], CUBE, BAR_FY), axial)) for bars in (s["bars"], even_bars(s["bars"])))
    return a / b


# --- beams at their columns ---

def layers(section, face):
    """Layers of the top (1) or bottom (-1) bars as (near, far) in mm from that face. [REF docs/source/components/nbc105/member_details.py.md]"""
    half, reach = section["depth_mm"] / 2, _reach(section)
    return sorted({(round(half - face * z - d / 2, 1), round(half - face * z + d / 2, 1)) for _, z, d in section["bars"] if face * z >= reach})


def lowering(own, other, gap=0.):
    """Least distance in mm that the layers ``own`` have to move inwards until none of them crosses a layer of ``other`` at the same height.

    [REF docs/source/components/nbc105/member_details.py.md]
    """
    need, moved = 0., True
    while moved:
        moved = False
        for near, far in own:
            for a, b in other:
                if near + need < b + gap - 1e-6 and a < far + need + gap - 1e-6:
                    need, moved = b + gap - near, True
    return round(need, 1)


def runs_along(member):
    """X or Y, the direction of a beam. [REF docs/source/components/nbc105/member_details.py.md]"""
    return "X" if abs(member["x1_m"] - member["x2_m"]) > abs(member["y1_m"] - member["y2_m"]) else "Y"


def _at(member, end):
    k = "1" if end == "START" else "2"
    return round(member[f"x{k}_m"], 2), round(member[f"y{k}_m"], 2), member["storey"]


@lru_cache(None)
def _nodes():
    columns = {_at(m, "START") for m in _all_members() if m["family"] == "Column"}
    beams = {}
    for m in (m for m in _all_members() if m["family"] == "Beam"):
        for end in ("START", "END"):
            beams.setdefault(_at(m, end), []).append((m, end))
    return columns, beams


def _support(place):
    column = place in _nodes()[0]
    return dict(kind="column" if column else "wall", half_m=COLUMN_HALF if column else WALL_HALF)


def supports(member):
    """What carries both ends of a beam, and its half width in m. [REF docs/source/components/nbc105/member_details.py.md]"""
    return [_support(_at(member, end)) for end in ("START", "END")]


def end_section(member, end):
    """Bars of a beam at its start or its end. [REF docs/source/components/nbc105/member_details.py.md]"""
    return sections()[member["end"] if end == "END" and member["end"] else member["start"]]


def at_the_column(member, end="START", gap=0.):
    """Bars of the crossing beams at one end of a beam, and how far the bars of this beam still have to go lower there.

    The beams along Y go under the beams along X, as in the lower storeys of the bar table. ``crossing`` has (face, near, far) in mm from the top (1) or
    the bottom (-1) of this beam. ``still_lower_mm`` has one value for the top and one for the bottom bars.
    [REF docs/source/components/nbc105/member_details.py.md]
    """
    own, way = end_section(member, end), runs_along(member)
    crossing, need = [], [0., 0.]
    others = [(m, e) for m, e in _nodes()[1][_at(member, end)] if runs_along(m) != way]
    for k, face in enumerate((1, -1)):
        found = set()
        for m, e in others:
            s = end_section(m, e)
            step = 0. if face > 0 else own["depth_mm"] - s["depth_mm"]            # the tops are level, the undersides may not be
            down = at_the_column(m, e, gap)["still_lower_mm"][k] if way == "X" else 0.
            found |= {(round(a + step + down, 1), round(b + step + down, 1)) for a, b in layers(s, face)}
        crossing += [(face, a, b) for a, b in sorted(found)]
        if way == "Y" and found:
            need[k] = lowering(layers(own, face), sorted(found), gap)
    return dict(crossing=crossing, still_lower_mm=tuple(need))


# --- inverted V of braces and dampers ---

@lru_cache(None)
def _beam_lines():
    lines = {}
    for m in (m for m in _all_members() if m["family"] == "Beam"):
        way = runs_along(m)
        fixed, a, b = (m["y1_m"], m["x1_m"], m["x2_m"]) if way == "X" else (m["x1_m"], m["y1_m"], m["y2_m"])
        lines.setdefault((way, round(fixed, 2), m["storey"]), []).append((min(a, b), max(a, b), m))
    return lines


def brace_frame(member):
    """Bay of a brace or damper: storey height, bay, beams above and below, supports, and the length that is clear of column and beam.

    The braces are modelled between the axes of beams and columns. [REF docs/source/components/nbc105/member_details.py.md]
    """
    way = runs_along(member)
    a, b = ((member["x1_m"], member["y1_m"], member["z1_m"]), (member["x2_m"], member["y2_m"], member["z2_m"]))
    foot, apex = (a, b) if a[2] < b[2] else (b, a)
    k, high = (0 if way == "X" else 1), apex[2] - foot[2]
    half, middle, fixed = abs(apex[k] - foot[k]), apex[k], round(foot[1 - k], 2)

    def beam(storey):
        m = next(m for low, top, m in _beam_lines()[way, fixed, storey] if low < middle < top)
        s = sections()[m["start"]]
        return s["width_mm"], s["depth_mm"]

    ends = []
    for at in (middle - half, middle + half):
        ends.append(dict(_support((round(at, 2), fixed, member["storey"]) if way == "X" else (fixed, round(at, 2), member["storey"])), at_m=at))
    upper, lower, length = beam(member["storey"]), beam(member["storey"] - 1), math.hypot(half, high)
    own = ends[0] if foot[k] < middle else ends[1]
    first = max(own["half_m"] / half, lower[1] / 2e3 / high) * length
    last = (1 - upper[1] / 2e3 / high) * length
    return dict(high_m=round(high, 3), bay_m=round(2 * half, 3), upper_mm=upper, lower_mm=lower, ends=ends, foot=0 if foot[k] < middle else 1, first_m=first, clear_m=last - first)


def coupling_mesh_bars():
    """Horizontal bars around a coupling beam as (across, up, diameter) in mm, inside closed vertical hoops. [REF NBC105-2025 Annex A Fig. 5-1, printed p. 80]"""
    d = COUPLING_MESH["size_mm"]
    x, y = 300 - WALL_COVER - 1.5 * d, 750 - WALL_COVER - 1.5 * d
    rows = math.ceil(2 * y / COUPLING_MESH["spacing_mm"])
    return [(s * x, -y + 2 * y * k / rows, d) for s in (1, -1) for k in range(rows + 1)] + [(v, s * y, d) for s in (1, -1) for v in (-90., 0., 90.)]


# --- texts ---

def _concrete(core=None, gain="hoops"):
    cylinder = curves()["concrete"]["cylinder_MPa"]
    rows = [("Concrete", "Cube strength (grade)", f"{CUBE:g} MPa (M{CUBE:g})"),
            ("Concrete", "Cylinder strength, unconfined", f"{cylinder:g} MPa = {cylinder / CUBE:g} × cube, used for the cover in NLTHA"),
            ("Concrete", "Design stress, gravity, ESM and MRSM", f"{CONCRETE_FACTOR * CUBE:.1f} MPa = {CONCRETE_FACTOR:.3f} × cube"),
            ("Concrete", "Elastic modulus", f"{curves()['concrete']['Ec_MPa']:,.0f} MPa")]
    if core:
        rows += [("Concrete", "Confined strength inside the hoops", f"{core['fcc']:.1f} MPa, {core['fcc'] / cylinder:.2f} × cylinder, used in NLTHA"),
                 ("Concrete", "Strain at the strength", f"{100 * curves()['concrete']['eps_c0']:.2f} % unconfined, {100 * core['ecc']:.2f} % confined"),
                 ("Concrete", "Strain limit", f"{100 * curves()['concrete']['eps_lost']:.2f} % unconfined, {100 * core['ecu']:.2f} % confined")]
    return rows


def _bar_steel(kind="beams and columns"):
    s = curves()["steel"]
    return [("Bar steel", "Yield strength", f"{BAR_FY:g} MPa (Fe550, IS 1786), used as it is in NLTHA"), ("Bar steel", "Design stress, gravity, ESM and MRSM", f"{.87 * BAR_FY:.1f} MPa = 0.87 × yield"),
            ("Bar steel", "Elastic modulus and hardening", f"{s['E_MPa']:,.0f} MPa, {100 * s['b']:g} %"), ("Bar steel", "Yield strain", f"{100 * BAR_FY / s['E_MPa']:.2f} %")]


def _place(member):
    x1, y1, z1, x2, y2, z2 = (member[k] for k in ("x1_m", "y1_m", "z1_m", "x2_m", "y2_m", "z2_m"))
    if member["family"] == "Column":
        where = f"X {x1:g} m, Y {y1:g} m, level {z1:g} to {z2:g} m"
    else:
        reach = lambda a, b: f"{a:g} m" if a == b else f"{a:g} to {b:g} m"
        where = f"X {reach(x1, x2)}, Y {reach(y1, y2)}, level {reach(z1, z2)}"
    return [("Place", "Storey", str(member["storey"])), ("Place", "Position", where), ("Place", "Same in", member["layouts"].replace(" ", ", "))]


def section_of(member, zone="START"):
    """Section id of a beam zone or a column. [REF docs/source/components/nbc105/member_details.py.md]"""
    return member[zone.lower()] or member["start"]


def _frame(member, zone):
    name = section_of(member, zone)
    s, core = sections()[name], curves()["sections"][name]
    faces, gross = bar_text(s), s["width_mm"] * s["depth_mm"]
    beam = s["kind"] == "BEAM"
    rows = [("Size", "Section", f"{s['width_mm']:,.0f} × {s['depth_mm']:,.0f} mm"), ("Size", "Length", f"{member['length_m']:g} m")]
    if beam:
        rows.append(("Size", "Zone", f"{zone.title()}. Start {member['start_m']:g} m and end {member['end_m']:g} m have the end bars" if member["start_m"] else "One set of bars over the length"))
    rows += _concrete(core) + _bar_steel()
    rows += [("Cover", "Clear cover to the hoop", f"{s['cover_mm']:g} mm"), ("Cover", "Face to the bar centre", f"{s['width_mm'] / 2 - max(abs(y) for y, _, _ in s['bars']):.0f} mm")]
    rows += [("Bars", k.title() if beam else "Around the edge", faces[k]) for k in ("top", "bottom", "side") if faces[k]]
    if not beam:
        extra = 100 * (_grouped_gain(member["start"]) - 1)
        rows += [("Bars", "Place", "evenly spaced, one in every stirrup corner"), ("Bars", "In the running NLTHA", f"grouped nearer to the corners, {extra:.0f} % more bending strength")]
    if beam and zone != "MIDDLE":
        lower, still = max(lower_mm(s)), max(at_the_column(member, zone)["still_lower_mm"])
        if lower:
            rows.append(("Bars", "At the column", f"{lower:.0f} mm lower, under the bars of the crossing beam. In the model all along"))
        elif still:
            rows.append(("Bars", "At the column", f"must go {still:.0f} mm lower, under the crossing bars. Not yet in the model"))
    rows += [("Bars", "Total", f"{len(s['bars'])} bars, {s['As_mm2']:,.0f} mm², {100 * s['As_mm2'] / gross:.2f} % of the section")]
    rows += [("Hoops", "Size and spacing", f"Ø{s['link_mm']:g} at {s['pitch_mm']:g} mm"), ("Hoops", "Legs", f"{s['legs_y']} across the width, {s['legs_z']} over the depth"),
             ("Hoops", "Steel", f"Fe550, {s['legs_y'] * math.pi * s['link_mm'] ** 2 / 4 / s['pitch_mm'] * 1e3:,.0f} mm² per m for vertical shear")]
    missing = len(open_corners(s))
    if missing:
        rows.append(("Hoops", "Corners without a bar", f"{missing} inner corners still need a small bar"))
    loop = curves()["loops"][name]
    rows += [("Section curve", "Yield curvature", f"{1e3 * loop['yield_curvature']:.2f} per km"), ("Section curve", "Largest moment", f"{max(loop['moment']):,.0f} and {min(loop['moment']):,.0f} kN·m"),
             ("Section curve", "Axial force", f"{loop['axial_kN']:,.0f} kN" + ("" if beam else ", largest gravity force with these bars"))]
    return rows


def _wall(member):
    w = wall(member["member"])
    core = curves()["walls"][member["member"]]
    vertical, level, end, hoop, plate = w["web_bars"], w["horizontal_bars"], w["end_bars"], w["end_hoops"], member["plate_mm"]
    return [("Size", "Thickness", f"{w['thickness_mm']:g} mm, of which {plate:g} mm steel plate and {w['thickness_mm'] - plate:g} mm concrete"), ("Size", "Length", f"{w['length_mm']:,.0f} mm"),
            ("Size", "Height", f"{member['z2_m'] - member['z1_m']:g} m"), *_concrete(core), *_bar_steel(),
            ("Steel plate", "Yield strength", f"{PLATE_FY:g} MPa, no hardening in the model"), ("Steel plate", "Thickness", f"{plate:g} mm in the middle of the wall"),
            ("Cover", "Clear cover to the hoop", f"{WALL_COVER:g} mm"),
            ("Bars", "Vertical, between the ends", f"Ø{vertical[0]:g} at {vertical[1]:g} mm in two curtains"), ("Bars", "Horizontal", f"Ø{level[0]:g} at {level[1]:g} mm in two curtains"),
            ("Bars", f"Each end, {w['end_zone_mm']:g} mm long", f"{end[0]}Ø{end[1]:g}"),
            ("Bars", "Steel share", f"vertical {100 * w['web_ratio']:.2f} %, horizontal {100 * w['horizontal_ratio']:.2f} %, ends {100 * w['end_ratio']:.2f} %"),
            ("Hoops", "Wall ends", f"Ø{hoop['hoop_mm']:g} at {hoop['spacing_mm']:g} mm, legs not more than {hoop['link_mm']:g} mm apart")]


def _coupling(member):
    b, hinge = coupling_beam(member["member"]), curves()["hinges"][member["member"]]
    count, size = b["diagonal_bars"]
    hoop, spacing, sets = b["diagonal_hoops_mm"]
    g = hinge["points"]
    span, mesh = member["length_m"], COUPLING_MESH
    return [("Size", "Section", f"600 × 1,500 mm, {span:g} m clear span, above the door"), *_concrete(), *_bar_steel(),
            ("Bars", "Each diagonal", f"{count}Ø{size:g} at {b['diagonal_angle_deg']:.1f}°"), ("Bars", "Steel of one diagonal", f"{b['diagonal_provided_mm2']:,.0f} mm²"),
            ("Bars", "Horizontal, each face", f"Ø{mesh['size_mm']:g} at {mesh['spacing_mm']:g} mm, {mesh['into_wall_mm']:g} mm into the wall, not in the strength"),
            ("Bars", "Vertical, closed hoops", f"Ø{mesh['size_mm']:g} at {mesh['spacing_mm']:g} mm around the whole beam, not in the strength"),
            ("Cover", "Clear cover", f"{WALL_COVER:g} mm to the outer hoops, {DIAGONAL_FACE - size / 2:.0f} mm to the diagonal bars"),
            ("Hoops", "Around each diagonal", f"Ø{hoop:g} at {spacing:g} mm, {sets:g} overlapping hoops"),
            ("Shear hinge", "Strength Vn", f"{g[0][1]:,.0f} kN"), ("Shear hinge", "Strength held to", f"{1e3 * g[1][0] / span:.0f} mrad rotation"),
            ("Shear hinge", "Then falls to", f"{g[2][1]:,.0f} kN at {1e3 * g[2][0] / span:.0f} mrad"), ("Shear hinge", "Beam element", "beam with a shear hinge at midspan, never a shell")]


def _brace(member):
    b = curves()["brace"]
    return [("Size", "Round tube", f"{1e3 * b['width_m']:g} × {1e3 * b['wall_m']:g} mm"), ("Size", "Length between the axes", f"{member['length_m']:.3f} m, used for buckling"),
            ("Size", "Clear of column and beam", f"{brace_frame(member)['clear_m']:.2f} m"), ("Size", "Slenderness", f"{b['slenderness']:.1f}"),
            ("Steel", "Yield strength", f"{BRACE_FY:g} MPa"), ("Steel", "Elastic modulus", f"{b['E_MPa']:,.0f} MPa"), ("Strength", "Tension, yield", f"{b['nominal_tension_kN']:,.0f} kN"),
            ("Strength", "Compression, buckling", f"{b['nominal_compression_kN']:,.0f} kN"), ("Strength", "Design, gravity, ESM and MRSM", f"{b['design_tension_kN']:,.0f} kN tension, {b['design_compression_kN']:,.0f} kN compression"),
            ("Limits", "Shortening after buckling", f"{b['shortening_mm']:.1f} mm"), ("Limits", "Extension after yield", f"{b['extension_mm']:.1f} mm"),
            ("Ends", "Model", "hinged at both ends, buckling and yielding along the tube")]


def _damper(member):
    d = curves()["damper"]
    return [("Damper", "Force law", f"F = {d['Cd']:,.0f} · v^{d['alpha']:g} kN, v in m/s"), ("Damper", "Spring in line", f"{d['K']:,.0f} kN/m"), ("Damper", "Rated force and stroke", f"{RATED_KN:,.0f} kN, ±{STROKE_MM:g} mm"),
            ("Damper", "Speed at the rated force", f"{(RATED_KN / d['Cd']) ** (1 / d['alpha']):.2f} m/s"), ("Size", "Length between the axes", f"{member['length_m']:.3f} m"),
            ("Size", "Clear of column and beam", f"{brace_frame(member)['clear_m']:.2f} m for damper, tube and end plates"), ("Ends", "Model", "acts only along its line, inverted V like the steel braces")]


def rows(member, zone="START"):
    """All data of one member as (group, item, value). [REF docs/source/components/nbc105/member_details.py.md]"""
    family = member["family"]
    found = _frame(member, zone) if family in ("Beam", "Column") else dict(zip(FAMILIES[2:], (_wall, _coupling, _brace, _damper)))[family](member)
    return found + _place(member)
