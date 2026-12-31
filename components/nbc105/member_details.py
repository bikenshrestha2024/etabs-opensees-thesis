"""Strengths, cover, bars, hoops and curves of every member of the final sizes, M0 to M6.

One source for the run form, the Excel file, the Word file and the drawings. The bars are the published tables of the final sizes. The curves
are those of the material commands that the running models use. This module only reads. It starts no solver.

[REF NBC105-2025 Annex A §§4.1-4.3, 5.1-5.5, printed pp. 60–80]
[REF IS 456:2000 §26.4 and §38.1; IS 456 grades are cube strengths]
[REF L031 Mander et al. (1988) DOI 10.1061/(ASCE)0733-9445(1988)114:8(1804) for the hoop-confined concrete]
[REF docs/source/components/nbc105/member_details.py.md]
"""
from __future__ import annotations

import csv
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
    rows += [("Bars", "Total", f"{len(s['bars'])} bars, {s['As_mm2']:,.0f} mm², {100 * s['As_mm2'] / gross:.2f} % of the section")]
    rows += [("Hoops", "Size and spacing", f"Ø{s['link_mm']:g} at {s['pitch_mm']:g} mm"), ("Hoops", "Legs", f"{s['legs_y']} across the width, {s['legs_z']} over the depth"),
             ("Hoops", "Steel", f"Fe550, {s['legs_y'] * math.pi * s['link_mm'] ** 2 / 4 / s['pitch_mm'] * 1e3:,.0f} mm² per m for vertical shear")]
    loop = curves()["loops"][name]
    rows += [("Section curve", "Yield curvature", f"{1e3 * loop['yield_curvature']:.2f} per km"), ("Section curve", "Largest moment", f"{max(loop['moment']):,.0f} and {min(loop['moment']):,.0f} kN·m"),
             ("Section curve", "Axial force", f"{loop['axial_kN']:,.0f} kN compression" + ("" if beam else ", the largest gravity force of a column with these bars"))]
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
    span = member["length_m"]
    return [("Size", "Section", f"600 × 1,500 mm, {span:g} m clear span, above the door"), *_concrete(), *_bar_steel(),
            ("Bars", "Each diagonal", f"{count}Ø{size:g} at {b['diagonal_angle_deg']:.1f}°"), ("Bars", "Steel of one diagonal", f"{b['diagonal_provided_mm2']:,.0f} mm²"),
            ("Hoops", "Around each diagonal", f"Ø{hoop:g} at {spacing:g} mm, {sets:g} hoops side by side"),
            ("Shear hinge", "Strength Vn", f"{g[0][1]:,.0f} kN"), ("Shear hinge", "Strength held to", f"{1e3 * g[1][0] / span:.0f} mrad rotation"),
            ("Shear hinge", "Then falls to", f"{g[2][1]:,.0f} kN at {1e3 * g[2][0] / span:.0f} mrad"), ("Shear hinge", "Beam element", "beam with a shear hinge at midspan, never a shell")]


def _brace(member):
    b = curves()["brace"]
    return [("Size", "Round tube", f"{1e3 * b['width_m']:g} × {1e3 * b['wall_m']:g} mm"), ("Size", "Length between the pins", f"{member['length_m']:.3f} m"), ("Size", "Slenderness", f"{b['slenderness']:.1f}"),
            ("Steel", "Yield strength", f"{BRACE_FY:g} MPa"), ("Steel", "Elastic modulus", f"{b['E_MPa']:,.0f} MPa"), ("Strength", "Tension, yield", f"{b['nominal_tension_kN']:,.0f} kN"),
            ("Strength", "Compression, buckling", f"{b['nominal_compression_kN']:,.0f} kN"), ("Strength", "Design, gravity, ESM and MRSM", f"{b['design_tension_kN']:,.0f} kN tension, {b['design_compression_kN']:,.0f} kN compression"),
            ("Limits", "Shortening after buckling", f"{b['shortening_mm']:.1f} mm"), ("Limits", "Extension after yield", f"{b['extension_mm']:.1f} mm"),
            ("Ends", "Model", "hinged at both ends, buckling and yielding along the tube")]


def _damper(member):
    d = curves()["damper"]
    return [("Damper", "Force law", f"F = {d['Cd']:,.0f} · v^{d['alpha']:g} kN, v in m/s"), ("Damper", "Spring in line", f"{d['K']:,.0f} kN/m"), ("Damper", "Rated force and stroke", f"{RATED_KN:,.0f} kN, ±{STROKE_MM:g} mm"),
            ("Damper", "Speed at the rated force", f"{(RATED_KN / d['Cd']) ** (1 / d['alpha']):.2f} m/s"), ("Size", "Length between the pins", f"{member['length_m']:.3f} m"),
            ("Ends", "Model", "acts only along its line, inverted V like the steel braces")]


def rows(member, zone="START"):
    """All data of one member as (group, item, value). [REF docs/source/components/nbc105/member_details.py.md]"""
    family = member["family"]
    found = _frame(member, zone) if family in ("Beam", "Column") else dict(zip(FAMILIES[2:], (_wall, _coupling, _brace, _damper)))[family](member)
    return found + _place(member)
