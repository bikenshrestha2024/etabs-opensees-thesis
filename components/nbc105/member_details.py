"""Strengths, cover, bars, hoops and curves of every member of the final sizes, M0 to M6.

One source for the run form, the Excel file, the Word file and the drawings. The bars are the tables of 2 January 2027 (``BARS``), made from those of 31 December 2026: the main bars of a
beam run straight and with one size through the whole grid line. ``SCHEDULES`` holds all three sets, for the runs that have an older one.
The saved run identity and material ledger identify installed bars. This module only reads. It starts no solver.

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
RUNNING = ROOT / "docs/validation/20261230_FINAL_SIZES/Tables"                # the first set
SCHEDULES = dict(earlier=RUNNING, latest=ROOT / "docs/validation/20261231_BEAM_BARS/Tables", paired=ROOT / "docs/validation/20270102_PAIR_BARS/Tables")
DESIGN = "paired"                                                             # the set of new runs, which the drawings show
BARS = SCHEDULES[DESIGN]
FOLDER = ROOT / "docs/validation/20261231_MEMBER_DETAILS/Tables"
FAMILIES = ("Beam", "Column", "Shear wall", "Coupling beam", "Steel brace", "Damper")
ZONES = ("START", "MIDDLE", "END")
CUBE, BAR_FY = 45., 550.
PLATE_FY, BRACE_FY = 345., 345.
WALL_COVER = 40.                                                              # mm, as in the confined wall ends of the model
RATED_KN, STROKE_MM = 3000., 125.
LARGEST_HOOP = 16.                                                            # mm, the design keeps this room between the cover and the bars of a beam
COLUMN_HALF, WALL_HALF = .65, .30                                             # m, half of a 1,300 mm column and of a 600 mm wall
SMALL_BAR = 12.                                                               # mm, in a stirrup corner without a main bar. It ends at the column
DIAGONAL_FACE = 113.                                                          # mm from the wall face to the middle of the outer diagonal bars, inside the horizontal and the thickest end bars of the wall
LEAST_GAP, WIDEST_GAP = 25., 150.                                             # mm clear between the main bars of a beam, IS 456:2000 §26.3.2 and Table 15 for Fe500
PLATE_GAP = 20.                                                               # mm of concrete between the steel plate and the hoops of a wall end
COUPLING_CAGE = dict(main_mm=20., side_mm=12., side_spacing_mm=150., stirrup_mm=12., stirrup_spacing_mm=150., inner_mm=50., into_wall_mm=150.)
# bars around the diagonals of a coupling beam, not counted in its strength. ``inner_mm`` is the place of the inner main bars from the middle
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


def section_of_row(r):
    """One row of a bar table as a section: sizes in mm and every bar as (across, up, diameter) from the centre. [REF docs/source/components/nbc105/member_details.py.md]"""
    return dict(id=r["id"], kind=r["kind"], **{k: float(r[k]) for k in ("width_mm", "depth_mm", "cover_mm", "link_mm", "pitch_mm", "tie_bar_mm", "As_mm2")},
                legs_y=int(r["legs_y"]), legs_z=int(r["legs_z"]), bars=[(y, z, round(math.sqrt(4 * a / math.pi), 2)) for y, z, a in json.loads(r["fibres_y_z_mm_area_mm2"])])


@lru_cache(None)
def sections():
    """Beam and column sections by id. [REF docs/source/components/nbc105/member_details.py.md]"""
    return {name: section_of_row(r) for name, r in raw_sections().items()}


@lru_cache(None)
def _held(schedule):
    held = {r["id"]: section_of_row(r) for r in _rows(SCHEDULES[schedule] / "Sections.csv")}
    return {(p["kind"], p["member"], p["zone"] or "START"): held[p["matched_id"]] for p in _rows(SCHEDULES[schedule] / "Map.csv")}


def scheduled(member, zone="START", schedule=DESIGN):
    """The section at this location in one of the three sets of bars. [REF docs/source/components/nbc105/member_details.py.md]"""
    found = _held(schedule)
    return found.get((member["family"].upper(), member["member"], zone)) or found[member["family"].upper(), member["member"], "START"]


def running_section(member, zone="START"):
    """The earlier baseline section for this location. [REF docs/source/components/nbc105/member_details.py.md]"""
    return scheduled(member, zone, "earlier")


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
    return round(edge - max(z + d / 2 for _, z, d in section["bars"]), 1) + 0., round(edge - max(d / 2 - z for _, z, d in section["bars"]), 1) + 0.


def _beside(place, legs, touch):
    """The place of a bar, moved beside an inner leg that would run through it."""
    near = min(legs[1:-1], key=lambda v: abs(place - v), default=None)
    if near is None or abs(place - near) >= touch - 1e-6:
        return place
    return near + math.copysign(touch, place - near if abs(place - near) > 1e-6 else -near or 1.)


def _at_the_legs(places, legs, touch, least=0.):
    """A layer of bars with one bar beside every inner leg, even gaps in between and two equal halves.

    Bars closer than ``least`` mm between their centres come last. Of the others the layer with the smallest widest gap wins.
    """
    end, best = len(places) - 1, None
    near = lambda v: sorted(range(1, end), key=lambda k: (abs(places[k] - v), k))[:3]
    options = [[(k, v + side) for k in near(v) for side in (-touch, touch)] for v in legs[1:-1] if v < 1e-6]
    for chosen in itertools.product(*options):
        fixed = {0: places[0], end: places[-1]}
        for (k, y), v in zip(chosen, legs[1:-1]):
            fixed[k] = y
            if v < -1e-6:
                fixed[end - k] = -y                                           # a leg in the middle holds one bar, all others have their mirror image
        known, row = sorted(fixed), [places[0]]
        for a, b in zip(known, known[1:]):
            row += [fixed[a] + (fixed[b] - fixed[a]) * k / (b - a) for k in range(1, b - a + 1)]
        held = all(any(abs(abs(y - v) - touch) < 1e-6 for y in row) for v in legs[1:-1])
        gaps = [b - a for a, b in zip(row, row[1:])]
        score = round(min(*gaps, least), 6), round(-max(gaps), 6), round(min(gaps), 6)
        if held and (best is None or score > best[0]):
            best = score, row
    return best[1]


def drawn_bars(section, level=(0., 0.)):
    """Main bars as they have to stand in the cage, as (across, up, diameter).

    Column: one bar or a pair in every stirrup corner. Beam: ``level`` mm inside the stirrup at the top and at the bottom, and the bar next to an inner
    leg touches this leg. [REF docs/source/components/nbc105/member_details.py.md]
    """
    if section["kind"] == "COLUMN":
        return even_bars(section["bars"], leg_places(section)[0], section["link_mm"])
    held, reach, (legs, rows) = lower_mm(section), _reach(section), leg_places(section, level)
    top, bottom = (a - b for a, b in zip(held, level))
    out, layers_ = [[y, z, d] for y, z, d in section["bars"]], {}
    for bar in out:
        if abs(bar[1]) >= reach:
            layers_.setdefault(round(bar[1]), []).append(bar)
    side = [sorted((b for b in out if abs(b[1]) < reach and s * b[0] > 0), key=lambda b: b[1]) for s in (1, -1)]
    for row in (sorted(r) for r in layers_.values() if len(r) >= len(legs)):
        for bar, y in zip(row, _at_the_legs([b[0] for b in row], legs, (row[0][2] + section["link_mm"]) / 2, row[0][2] + max(row[0][2], LEAST_GAP))):
            bar[0] = y
    for row in (r for r in layers_.values() if len(r) < len(legs)):
        for bar in row:
            bar[0] = _beside(bar[0], legs, (bar[2] + section["link_mm"]) / 2)
    for row in layers_.values():
        for bar in row:
            bar[1] += top if bar[1] > 0 else -bottom
    for bars in side:
        for bar, v in zip(bars, rows[1:-1]) if len(bars) == len(rows) - 2 else ():
            bar[1] = v - math.copysign((bar[2] + section["link_mm"]) / 2, v)      # one side bar at each cross tie
    return [tuple(b) for b in out]


def even_bars(bars, legs, link):
    """The bars of a square column with one bar or one pair in every stirrup corner, as (across, up, diameter).

    ``legs`` are the axes of the even stirrup legs of ``link`` mm. Every bar touches the leg that holds it, on the side nearer to the middle. With more bars
    than corners the second bar of a pair stands behind the first and touches it: first in the four corners, then in the corners next to them. The thickest
    bars stand outside. [REF IS 456:2000 §26.1.1; ACI 318-25 §25.6.1, printed p. 543] [REF docs/source/components/nbc105/member_details.py.md]
    """
    edge = max(legs)
    spots = [(a, b) for a in legs for b in legs if edge in (abs(a), abs(b))]
    from_middle = lambda p: round(min(map(abs, p)), 1)
    ranked = sorted(spots, key=from_middle, reverse=True)
    pairs = ranked[:len(bars) - len(spots)]
    if not 0 <= len(bars) - len(spots) <= len(spots) or {*map(from_middle, pairs)} & {*map(from_middle, ranked[len(pairs):])}:
        raise ValueError(f"No even layout for {len(bars)} bars")
    sizes = sorted((d for *_, d in bars), reverse=True)
    beside = lambda v, d: v - math.copysign((d + link) / 2, v)
    front = dict(zip(ranked, sizes))
    made = [(beside(a, d), beside(b, d), d) for (a, b), d in front.items()]
    in_corner = lambda p: from_middle(p) > edge - 1                           # its second bar is nearest to the middle, so the thinner bars go there
    for (a, b), d in zip(sorted(pairs, key=lambda p: (in_corner(p), -from_middle(p))), sizes[len(spots):]):
        first, apart = front[a, b], (front[a, b] + d) / 2
        step = apart / 2 ** .5 if in_corner((a, b)) else math.sqrt(apart ** 2 - ((first - d) / 2) ** 2)
        made.append(tuple(beside(v, first) - math.copysign(step, v) if abs(v) == edge else beside(v, d) for v in (a, b)) + (d,))
    return made


def _spread(count, half):
    """Places of ``count`` legs at even spacing. The confinement of the model counts them like this."""
    return [-half + 2 * half * k / (count - 1) for k in range(count)]


def leg_places(section, level=(0., 0.)):
    """Hoop legs across the width and over the depth in mm from the middle, at even spacing.

    The stirrup of a beam is bent to its main bars, so each bar sits on a leg. With bars ``level`` mm inside, it is lower by the same distance.
    A beam with more side bars than cross ties has its ties at the nearest side bars. [REF docs/source/components/nbc105/member_details.py.md]
    """
    beam = section["kind"] == "BEAM"
    inside = section["cover_mm"] + (LARGEST_HOOP if beam else section["link_mm"]) - section["link_mm"] / 2
    across = _spread(section["legs_y"], section["width_mm"] / 2 - inside)
    up = _spread(section["legs_z"], section["depth_mm"] / 2 - inside)
    if any(level):
        low, high = up[0] + level[1], up[-1] - level[0]
        up = [low + (high - low) * k / (len(up) - 1) for k in range(len(up))]
    side = sorted({(z, d) for _, z, d in section["bars"] if abs(z) < _reach(section)}) if beam else []
    if len(side) > len(up) - 2:
        near = [min(side, key=lambda b: (round(abs(b[0] - v), 3), b)) for v in up[1:-1]]
        up = [up[0], *sorted(z + math.copysign((d + section["link_mm"]) / 2, z) for z, d in near), up[-1]]
    return across, up


def open_corners(section, level=(0., 0.)):
    """Stirrup corners of a beam without a main bar, as (across, up) of a small bar in each in mm.

    [REF docs/source/components/nbc105/member_details.py.md]
    """
    if section["kind"] == "COLUMN":                                           # every corner has a bar or a pair, see even_bars
        return []
    across, up = leg_places(section, level)
    bars, reach, found, link = drawn_bars(section, level), _reach(section), [], section["link_mm"]
    beside = (link + SMALL_BAR) / 2
    x = across[-1] - beside
    tie = lambda v: v - math.copysign(beside, v) if abs(v) > 1 else v + beside
    for s, down in zip((1, -1), level):
        face = [(v, d) for v, z, d in bars if s * z >= reach - down]
        spare = len({round(v) for v, _ in face}) - len(across) + 2            # a face with enough bars can put one in every corner
        inner = [v for v in across[1:-1] if spare < 2 and all(abs(v - b) > d / 2 + link for b, d in face)]
        found += [(tie(v), up[-1] - beside if s > 0 else up[0] + beside) for v in inner]
        side = [(z, d) for v, z, d in bars if s * v > 0]
        found += [(s * x, tie(v)) for v in up[1:-1] if all(abs(v - b) > d / 2 + link for b, d in side)]
    return found


@lru_cache(None)
def _grouped_gain(name, running):
    """Bending strength of a column in the earlier schedule over that with the bars of ``even_bars``, at 15 % of the cube strength on the gross area."""
    from components.nbc105 import rc_section_design as rc

    s = sections()[name]
    size, axial = s["width_mm"], .15 * CUBE * s["width_mm"] ** 2 / 1e3
    a, b = (float(rc.moment_capacity(rc.interaction(size, size, [(size / 2 + z, rc.bar_area(d)) for _, z, d in bars], CUBE, BAR_FY), axial)) for bars in (running, s["bars"]))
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


def _line(member):
    way = runs_along(member)
    return member["storey"], way, round(member["y1_m"] if way == "X" else member["x1_m"], 2)


def _flat(section, face):
    """Layers of one face as they are when the outer bars touch the stirrup."""
    held = lower_mm(section)[face < 0]
    return [(round(a - held, 1), round(b - held, 1)) for a, b in layers(section, face)]


def _crossing(member, end):
    """Layers of the beams across one end of a beam, as (face, near, far) in mm from the top (1) or the bottom (-1) of this beam."""
    deep, way, found = end_section(member, end)["depth_mm"], runs_along(member), set()
    for m, e in _nodes()[1][_at(member, end)]:
        if runs_along(m) != way:
            s = end_section(m, e)
            for k, face in enumerate((1, -1)):
                step = (0. if face > 0 else deep - s["depth_mm"]) + beam_level(m)[k]      # the tops are level, the undersides may not be
                found |= {(face, round(a + step, 1), round(b + step, 1)) for a, b in _flat(s, face)}
    return sorted(found)


def beam_level(member):
    """How far the top and the bottom bars of a beam stand inside their highest place in mm, the same from the first to the last support of its line.

    The beams along X have the full height, in storey 12 those along Y. The others run straight under them, and their stirrups are lower by the same distance.
    The bar table holds the bars at this level. [REF docs/source/components/nbc105/member_details.py.md]
    """
    return lower_mm(end_section(member, "START"))


def at_the_column(member, end="START"):
    """Layers of the main bars of a beam (``own``, top and bottom) and of the beams that cross it at one end (``crossing``), in mm from the face.

    [REF docs/source/components/nbc105/member_details.py.md]
    """
    s = end_section(member, end)
    own = {name: [(round(a + down, 1), round(b + down, 1)) for a, b in _flat(s, face)] for name, face, down in zip(("top", "bottom"), (1, -1), beam_level(member))}
    return dict(crossing=_crossing(member, end), own=own)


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


def coupling_stirrups():
    """Axes of the outer and the inner closed stirrup of a coupling beam, as (half width, half height) in mm. The inner one stands between the diagonals.

    [REF ACI 318-25 §18.10.7.4(c), printed pp. 368-369] [REF docs/source/components/nbc105/member_details.py.md]
    """
    c = COUPLING_CAGE
    edge, up = (v - WALL_COVER - c["stirrup_mm"] / 2 for v in (300., 750.))
    return [(edge, up), (c["inner_mm"] + (c["main_mm"] + c["stirrup_mm"]) / 2, up)]


def coupling_bars():
    """Horizontal bars of a coupling beam as (across, up, diameter, kind) in mm: four main bars at the top and at the bottom, one in every stirrup corner, and
    the side bars inside the outer stirrup. The diagonals carry the whole force, so these bars end a short way into the wall.

    [REF NBC105-2025 Annex A §5.5(2) and Fig. 5-1, printed pp. 78-80; ACI 318-25 §18.10.7.4(c), printed pp. 368-369]
    """
    c, (outer, inner) = COUPLING_CAGE, coupling_stirrups()
    beside = lambda leg, d: leg - (c["stirrup_mm"] + d) / 2
    y, z = beside(outer[0], c["main_mm"]), beside(outer[1], c["main_mm"])
    rows = math.ceil(2 * z / c["side_spacing_mm"])
    main = [(s * v, up * z, c["main_mm"], "main") for up in (1, -1) for s in (1, -1) for v in (y, beside(inner[0], c["main_mm"]))]
    return main + [(s * beside(outer[0], c["side_mm"]), -z + 2 * z * k / rows, c["side_mm"], "side") for s in (1, -1) for k in range(1, rows)]


# --- vertical bars of a wall ---

def web_places(w):
    """Places of the vertical bars between the boundary elements in mm from the end of the pier. [REF docs/source/components/nbc105/member_details.py.md]"""
    size, spacing = w["web_bars"]
    first, last = w["end_zone_mm"] + spacing / 2, w["length_mm"] - w["end_zone_mm"] - size
    return [first + k * spacing for k in range(max(0, math.ceil((last - first) / spacing)))]


def second_bars(member):
    """Second vertical bars of a pier of an X wall as (x from the end of the pier, y from the middle of the thickness, diameter) in mm.

    A door of 2 m cuts 13 bars of each face. Half of them stands on each side of the door, beside the first seven bars there and in contact with them.
    Both ends of every pier are the same, at a door and at the outer end of the wall. Other walls have none.
    [REF NBC105-2025 Annex A §5.6(2)(a), p. 79] [REF IS 456:2000 §26.1.1] [REF docs/source/components/nbc105/member_details.py.md]
    """
    w = wall(member["member"])
    if "pair_bars" not in w:
        return []
    number, size = w["pair_bars"]
    face, end, first = w["thickness_mm"] / 2 - WALL_COVER - w["horizontal_bars"][0], w["end_zone_mm"], w["end_bars"][1]
    own = sorted({x for x, _, _ in wall_end(member)["bars"]})
    places = [x + (1 if x < end / 2 + 1 else -1) * (first + size) / 2 for x in own][:number]
    places += [x + (w["web_bars"][0] + size) / 2 for x in web_places(w)[:number - len(places)]]
    return [(x, side * (face - size / 2), size) for v in places for x in (v, w["length_mm"] - v) for side in (1, -1)]


def face_bars(member):
    """Every vertical bar of a pier, first and second ones, as in ``second_bars``. [REF docs/source/components/nbc105/member_details.py.md]"""
    w = wall(member["member"])
    face, length, size = w["thickness_mm"] / 2 - WALL_COVER - w["horizontal_bars"][0], w["length_mm"], w["web_bars"][0]
    ends = [(at, y, d) for x, y, d in wall_end(member)["bars"] for at in (x, length - x)]
    return ends + [(x, side * (face - size / 2), size) for x in web_places(w) for side in (1, -1)] + second_bars(member)


# --- confined ends of a wall ---

def wall_end(member):
    """Bars and hoops of one confined end of a wall in mm: x from the end of the wall, y from the middle of its thickness.

    The steel plate divides the end, so each side has its own closed hoop and no leg crosses the plate. The hoop touches the main bars inside the
    horizontal wall bars. Every main bar stands in a hoop corner or at a cross tie. The middle bar of an odd row has a tie on both sides, and a tie goes
    around a pair where a second bar stands beside the first (``second_bars``). Small bars hold the
    corners at the plate. [REF NBC105-2025 Annex A §4.3(c), printed pp. 67-70] [REF docs/source/components/nbc105/member_details.py.md]
    """
    w = wall(member["member"])
    (link, most), end = (w["end_hoops"][k] for k in ("hoop_mm", "link_mm")), w["end_zone_mm"]
    count, size = int(w["end_bars"][0]) // 2, w["end_bars"][1]
    face = w["thickness_mm"] / 2 - WALL_COVER - w["horizontal_bars"][0]       # inner side of the horizontal bars
    first, last = WALL_COVER + link + size / 2, end - WALL_COVER - link - size / 2
    at = [first + (last - first) * k / (count - 1) for k in range(count)]
    near, far, x0, x1 = member["plate_mm"] / 2 + PLATE_GAP + link / 2, face + link / 2, WALL_COVER + link / 2, end - WALL_COVER - link / 2
    beside, hook = (size + link) / 2, (link + SMALL_BAR) / 2
    sides = lambda x: (-1, 1) if abs(x - end / 2) < 1 else (-1,) if x < end / 2 else (1,)
    second = w["pair_bars"][1] if "pair_bars" in w else 0.                     # the second bar of the middle one stands on the far side from the end
    legs = [(x + k * (beside + (second if k > 0 and x < end / 2 + 1 else 0.)), -k * hook) for x in at[1:-1] for k in sides(x)]
    inner, middle = near + hook, (near + far) / 2 if far - near > most else None        # a third leg along the wall where two stand too far apart
    corners = [x0 + hook, x1 - hook]
    small = [(x, inner) for x in (*corners, *(x + k for x, k in legs))] + ([(x, middle - hook) for x in corners] if middle else [])
    ties = [((x, far), (x, near)) for x, _ in legs] + ([((x0, middle), (x1, middle))] if middle else [])
    return dict(bars=[(x, s * (face - size / 2), size) for x in at for s in (1, -1)], hoops=[(x0, s * near, x1, s * far) for s in (1, -1)],
                ties=[((a, s * b), (c, s * d)) for s in (1, -1) for (a, b), (c, d) in ties], small=[(x, s * y) for s in (1, -1) for x, y in small])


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
    across, up = leg_places(s, beam_level(member) if beam else (0., 0.))
    clear = [half - v - s["link_mm"] / 2 for half, v in ((s["width_mm"] / 2, across[-1]), (s["depth_mm"] / 2, up[-1]), (s["depth_mm"] / 2, -up[0]))]
    faces_ = f"{clear[1]:.0f} mm top and bottom" if abs(clear[1] - clear[2]) < .5 else f"{clear[1]:.0f} top and {clear[2]:.0f} mm bottom"
    bars = drawn_bars(s, beam_level(member) if beam else (0., 0.))
    side, top, bottom = s["width_mm"] / 2 - max(y for y, _, _ in bars), s["depth_mm"] / 2 - max(z for _, z, _ in bars), s["depth_mm"] / 2 + min(z for _, z, _ in bars)
    centre = f"{side:.0f} mm sides, {top:.0f} mm top, {bottom:.0f} mm bottom" if beam else f"{side:.0f} mm"
    rows += [("Cover", "Clear cover to the hoop", f"{s['cover_mm']:g} mm" + (f" in the model, as built {clear[0]:.0f} mm sides, {faces_}" if beam else "")), ("Cover", "Face to the bar centre", centre)]
    rows += [("Bars", k.title() if beam else "Around the edge", faces[k]) for k in ("top", "bottom", "side") if faces[k]]
    if not beam:
        extra, pairs = 100 * (_grouped_gain(member["start"], tuple(running_section(member)["bars"])) - 1), len(s["bars"]) - 4 * (s["legs_y"] - 1)
        corners = 4 * (s["legs_y"] - 1)
        place = "one bar in every stirrup corner" if not pairs else f"{pairs} pairs, one in every stirrup corner" if pairs == corners else f"{pairs} pairs and {corners - pairs} singles, one group in every stirrup corner"
        rows += [("Bars", "Place", place), ("Bars", "Earlier schedule", f"same bars in other places, {abs(extra):.0f} % {'more' if extra > 0 else 'less'} bending strength")]
    if beam:
        level, small, earlier = beam_level(member), len(open_corners(s, beam_level(member))), bar_text(running_section(member, zone))
        inside = f"{level[0]:.0f} mm" if level[0] == level[1] else f"top {level[0]:.0f} and bottom {level[1]:.0f} mm"
        rows += [("Bars", "Along the grid line", "the same bars from the first to the last support"),
                 ("Bars", "Level", f"straight, {inside} inside, under the crossing beam" if any(level) else "straight, at the full height"),
                 ("Bars", "Earlier schedule", f"earlier bars, top {earlier['top']}, bottom {earlier['bottom']}")]
        if small:
            rows.append(("Bars", "Small bars", f"{small}Ø{SMALL_BAR:g} in the stirrup corners without a main bar, not counted"))
    rows += [("Bars", "Total", f"{len(s['bars'])} bars, {s['As_mm2']:,.0f} mm², {100 * s['As_mm2'] / gross:.2f} % of the section")]
    rows += [("Hoops", "Size and spacing", f"Ø{s['link_mm']:g} at {s['pitch_mm']:g} mm"), ("Hoops", "Legs", f"{s['legs_y']} across the width, {s['legs_z']} over the depth"),
             *([("Hoops", "Height", f"{up[-1] - up[0] + s['link_mm']:,.0f} mm, every main bar sits on a leg")] if beam else []),
             ("Hoops", "Steel", f"Fe550, {s['legs_y'] * math.pi * s['link_mm'] ** 2 / 4 / s['pitch_mm'] * 1e3:,.0f} mm² per m for vertical shear")]
    loop = curves()["loops"][name]
    rows += [("Section curve", "Yield curvature", f"{1e3 * loop['yield_curvature']:.2f} per km"), ("Section curve", "Largest moment", f"{max(loop['moment']):,.0f} and {min(loop['moment']):,.0f} kN·m"),
             ("Section curve", "Axial force", f"{loop['axial_kN']:,.0f} kN" + ("" if beam else ", largest gravity force with these bars"))]
    return rows


def _wall(member):
    w = wall(member["member"])
    core = curves()["walls"][member["member"]]
    vertical, level, end, hoop, plate = w["web_bars"], w["horizontal_bars"], w["end_bars"], w["end_hoops"], member["plate_mm"]
    return [("Size", "Thickness", f"{w['thickness_mm']:g} mm, of which {plate:g} mm steel plate and {w['thickness_mm'] - plate:g} mm concrete"), ("Size", "Length", f"{w['length_mm']:,.0f} mm"),
            ("Size", "Boundary elements", f"{w['end_zone_mm']:,.0f} mm at each end, {w['end_zone_mm'] / w['length_mm']:.2f} × length, NBC 105:2025 Annex A §5.3(2), p. 78"),
            ("Size", "Central part", f"{w['length_mm'] - 2 * w['end_zone_mm']:,.0f} mm, {1 - 2 * w['end_zone_mm'] / w['length_mm']:.2f} × length"),
            ("Size", "Height", f"{member['z2_m'] - member['z1_m']:g} m"), *_concrete(core), *_bar_steel(),
            ("Steel plate", "Yield strength", f"{PLATE_FY:g} MPa, no hardening in the model"), ("Steel plate", "Thickness", f"{plate:g} mm in the middle of the wall"),
            ("Cover", "Clear cover", f"{WALL_COVER:g} mm to the horizontal bars, {WALL_COVER + level[0] - hoop['hoop_mm']:g} mm to the hoops"),
            ("Bars", "Vertical, between the ends", f"Ø{vertical[0]:g} at {vertical[1]:g} mm in two curtains"), ("Bars", "Horizontal", f"Ø{level[0]:g} at {level[1]:g} mm in two curtains"),
            ("Bars", f"Each end, {w['end_zone_mm']:g} mm long", f"{end[0]}Ø{end[1]:g}"),
            *([("Bars", "Second bars, each end", f"{w['pair_bars'][0]}Ø{w['pair_bars'][1]:g} on each face, beside the first seven vertical bars, NBC 105:2025 Annex A §5.6(2)(a), p. 79")] if "pair_bars" in w else []),
            ("Bars", "Steel share", f"vertical {100 * w['web_ratio']:.2f} %, horizontal {100 * w['horizontal_ratio']:.2f} %, ends {100 * w['end_ratio']:.2f} %"),
            ("Hoops", "Wall ends", f"Ø{hoop['hoop_mm']:g} at {hoop['spacing_mm']:g} mm, one closed hoop on each side of the plate"),
            ("Hoops", "Ties", f"Ø{hoop['hoop_mm']:g} at every main bar, legs not more than {hoop['link_mm']:g} mm apart"),
            ("Hoops", "Small bars", f"{len(wall_end(member)['small'])}Ø{SMALL_BAR:g} in the corners at the plate, not counted")]


def _coupling(member):
    b, hinge = coupling_beam(member["member"]), curves()["hinges"][member["member"]]
    count, size = b["diagonal_bars"]
    hoop, spacing, sets = b["diagonal_hoops_mm"]
    g = hinge["points"]
    span, c = member["length_m"], COUPLING_CAGE
    main, side = (sum(kind == k for *_, kind in coupling_bars()) // 2 for k in ("main", "side"))
    return [("Size", "Section", f"600 × 1,500 mm, {span:g} m clear span, above the door"), *_concrete(), *_bar_steel(),
            ("Bars", "Each diagonal", f"{count}Ø{size:g} at {b['diagonal_angle_deg']:.1f}°"), ("Bars", "Steel of one diagonal", f"{b['diagonal_provided_mm2']:,.0f} mm²"),
            ("Bars", "Main bars", f"{main}Ø{c['main_mm']:g} top, {main}Ø{c['main_mm']:g} bottom, in stirrup corners"),
            ("Bars", "Side bars", f"{side}Ø{c['side_mm']:g} at each face"),
            ("Bars", "Main and side bars", f"end {c['into_wall_mm']:g} mm inside the wall, not in the strength"),
            ("Cover", "Clear cover", f"{WALL_COVER:g} mm to the stirrup, {DIAGONAL_FACE - size / 2:.0f} mm to the diagonals"),
            ("Hoops", "Around the whole beam", f"Ø{c['stirrup_mm']:g} at {c['stirrup_spacing_mm']:g} mm, 4 legs (outer, inner)"),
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
