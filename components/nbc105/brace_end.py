"""First sizes of the steel connections: ends of a round brace, the plate that carries them into the beam, and the wall plate.

A slotted tube is welded to one gusset plate. The gusset continues into the middle of the concrete beam and hands its force over with
headed studs on both faces. The strengths cover the steel. Concrete breakout, bar clashes and fracture under repeated loading are separate.
[REF docs/source/components/nbc105/brace_end.py.md]
"""

from __future__ import annotations

import argparse
import math

import numpy as np

from components.model.common_sections import LOWER_PLATE, LOWER_STOREYS, PLATE
from components.nbc105 import chs457_plate
from components.nbc105 import p28_connectors as stud
from components.nbc105.chs457_brace import PRODUCTS
from components.nbc105.chs457_connections import E, FU, FY, RISE, RUN
from components.nbc105.p28_leg import buckling
from components.nonlinear_time_history.buckling_braces import ROUND_WIDTH

WELD = 490.                     # tensile strength of the weld metal in MPa
EXPECTED = PRODUCTS["A1085_A"][1]  # 1.25, Ry of an ASTM A1085 tube, AISC 341-22 Table A3.2, p. 9.1-6
CLEAR_MM = 3567.4               # brace length between the beam faces
GUSSET, SLOT_WELD, SIDE = 40., 750., (130., 16.)      # plate, length of each groove weld, and width and thickness of one side plate, mm
EMBEDDED = 4000., 800., 125.    # length and depth of the plate inside the beam and stud spacing, mm
ARM_MM = 500.                   # the brace axes meet at the top of the beam, half a beam depth above the middle of the plate
EDGE_MM = 100.                  # outer studs from the plate edge
PIERS_MM = (2000, 2300), (4000, 3800), (6000, 3800)
WALL_PITCH_MM, EDGE_WELD_MM = 150., 25.      # stud spacing on the wall plate and leg of each of the two fillet welds along its edge
LOWER_PITCH_MM, LOWER_WELD_MM = 120., 40.    # the same for the thicker plate of the lower storeys. A full-penetration groove weld may replace the fillets


def _row(check, rule, demand, strength, unit="kN"):
    return dict(check=check, rule=rule, demand=float(demand), strength=float(strength), use=float(demand / strength), unit=unit)


def area(tube):
    """Steel area of a round tube in mm2 from its diameter and wall. [REF docs/source/components/nbc105/brace_end.py.md]"""
    return math.pi * tube[1] * (tube[0] - tube[1])


def wall_ratio(tube, product="A1085_A"):
    """Diameter over wall of a round tube and its limit for a highly ductile brace. Below the limit the wall needs no ribs.

    ``A500_C`` counts 0.93 of the ordered wall, because this product may be rolled thinner.
    [REF ANSI/AISC 341-22 Table D1.1a, case 3, p. 9.1-17, and Table A3.2, p. 9.1-6; docs/source/components/nbc105/brace_end.py.md]
    """
    share, expected = PRODUCTS[product]
    return tube[0] / (share * tube[1]), ROUND_WIDTH * E / (expected * FY)


def connection_force(tube):
    """Force in kN that the connection must carry. [REF NBC 105:2025 Annex B §3.1(c), Eq. 3.1, p. 87; docs/source/components/nbc105/brace_end.py.md]"""
    return 1.1 * 1.25 * FY * area(tube) / 1e3


def expected_compression(tube, length=CLEAR_MM):
    """Largest expected compression of the brace in kN. [REF ANSI/AISC 341-22 §F2.3, p. 9.1-69; docs/source/components/nbc105/brace_end.py.md]"""
    inner = tube[0] - 2 * tube[1]
    radius = math.hypot(tube[0], inner) / 4
    stress = EXPECTED * FY
    return min(stress, buckling(stress, length / radius) / .877) * area(tube) / 1e3


def shear_lag(tube, plate, length):
    """Eccentricity in mm and shear lag factor of a slotted round tube. [REF ANSI/AISC 360-22 Table D3.1, case 5, p. 16.1-34; docs/source/components/nbc105/brace_end.py.md]"""
    radius = (tube[0] - tube[1]) / 2
    angle = math.acos(plate / 2 / radius)
    offset = radius * math.sin(angle) / angle - plate / 2
    return offset, (1 + (offset / length) ** 3.2) ** -10


def tube_end(tube, *, plate=GUSSET, length=SLOT_WELD, side=SIDE):
    """Checks of the slotted tube, its groove welds, the side plates and the gusset. [REF docs/source/components/nbc105/brace_end.py.md]"""
    diameter, wall = tube
    force, gross = connection_force(tube), area(tube)
    lag = shear_lag(tube, plate, length)[1]
    net = gross - 2 * (plate + 2) * wall                       # slots with 1 mm of play on each side of the plate
    spread = diameter + 2 * length * math.tan(math.radians(30))
    shear, tension = 2 * length * plate, diameter * plate
    block = .75 * min(.6 * FU * shear + FU * tension, .6 * FY * shear + FU * tension) / 1e3
    slender = 1.2 * 300 / (plate / math.sqrt(12))              # 300 mm from the tube end to the beam, free to move sideways
    push = .9 * (FY if slender <= 25 else buckling(FY, slender)) * spread * plate / 1e3
    rows = [
        _row("Weld along the slots", "ANSI/AISC 360-22 §J4.2, Eqs. J4-3 and J4-4, pp. 16.1-145 to 146", force,
             4 * length * wall * min(.6 * FY, .75 * .6 * FU) / 1e3),
        _row("Slotted tube with side plates", "ANSI/AISC 341-22 §F2.5b(c), p. 9.1-73", gross, lag * (net + 2 * side[0] * side[1]), "mm2"),
        _row("Gusset plate in tension", "ANSI/AISC 360-22 §J4.1, Eq. J4-1, p. 16.1-145", force, .9 * FY * spread * plate / 1e3),
        _row("Gusset plate torn out", "ANSI/AISC 360-22 §J4.3, Eq. J4-5, p. 16.1-146", force, block),
        _row("Gusset plate in compression", "ANSI/AISC 360-22 §J4.4, p. 16.1-146", expected_compression(tube), push),
    ]
    return rows


def side_plate_weld(side=SIDE, leg=10.):
    """Weld length in mm on each side of the slot that develops one side plate. [REF ANSI/AISC 341-22 §F2.5b(c)(2), p. 9.1-73; docs/source/components/nbc105/brace_end.py.md]"""
    return 1.1 * FY * side[0] * side[1] / (2 * .75 * .6 * WELD * leg / math.sqrt(2))


def stud_forces(length, depth, pitch, force, moment):
    """Place and force in mm and kN of every stud of one face. ``force`` in kN and ``moment`` in kNm act on both faces together.

    [REF docs/source/components/nbc105/brace_end.py.md]
    """
    def line(size):
        count = int((size - 2 * EDGE_MM) // pitch) + 1
        return (np.arange(count) - (count - 1) / 2) * pitch

    x, z = (v.ravel() for v in np.meshgrid(line(length), line(depth)))
    count, polar = 2 * len(x), 2 * float((x ** 2 + z ** 2).sum())
    turn = moment * 1e3 / polar
    return x, z, force[0] / count - turn * z, force[1] / count + turn * x


def embedded_plate(tube, *, length=EMBEDDED[0], depth=EMBEDDED[1], pitch=EMBEDDED[2]):
    """Studs of the plate inside the beam where one or two braces arrive. [REF docs/source/components/nbc105/brace_end.py.md]"""
    along, up = (v / math.hypot(RUN, RISE) for v in (RUN, RISE))
    pull, push = connection_force(tube), expected_compression(tube)
    stages = {"Studs, both braces at full force": (pull + push, pull - push),
              "Studs, after one brace has buckled": (pull + .3 * push, pull - .3 * push),
              "Studs, one brace alone": (pull, pull)}
    rows = []
    for name, (side, lift) in stages.items():
        _, _, h, v = stud_forces(length, depth, pitch, (side * along, lift * up), side * along * ARM_MM / 1e3)
        rows.append(_row(name, "ANSI/AISC 360-22 §I8.3a, Eq. I8-3, p. 16.1-117, with ANSI/AISC 341-22 §D2.8, p. 9.1-35", np.hypot(h, v).max(), stud.V))
    return rows


def wall_plate(pitch=WALL_PITCH_MM, plate_m=PLATE, weld_mm=EDGE_WELD_MM):
    """Studs and edge welds of one wall plate for every pier width. The default is ``common_sections.PLATE``. [REF docs/source/components/nbc105/brace_end.py.md]"""
    rows, plate = [], 1e3 * plate_m
    for width, height in PIERS_MM:
        found = chs457_plate.connector(width, height, pitch)
        rows.append(_row(f"Studs of a {width / 1e3:g} m pier", "ANSI/AISC 341-22 §H6.6d(2), p. 9.1-127", found["target_per_stud_kN"] * plate / stud.T, stud.V))
    rows.append(_row("Weld along the plate edges, per mm", "ANSI/AISC 341-22 §H6.6c, p. 9.1-127, with 360-22 Table J2.5, p. 16.1-132",
                     .6 * FY * plate / 1e3, 2 * .75 * .6 * WELD * weld_mm / math.sqrt(2) / 1e3))
    return rows


def wall_plates():
    """The checks of both wall plates of the building, each with its own studs and welds. [REF docs/source/components/nbc105/brace_end.py.md]"""
    both = ((f"{1e3 * PLATE:g} mm plate", wall_plate()), (f"{1e3 * LOWER_PLATE:g} mm plate, storeys 1 to {LOWER_STOREYS}", wall_plate(LOWER_PITCH_MM, LOWER_PLATE, LOWER_WELD_MM)))
    return [dict(r, check=f"{r['check']}, {name}") for name, rows in both for r in rows]


def parts(tube):
    """What to build at a brace end and in the walls, as (part, size) rows. [REF docs/source/components/nbc105/brace_end.py.md]"""
    length, depth, pitch = EMBEDDED
    studs = 2 * len(stud_forces(length, depth, pitch, (0., 0.), 0.)[0])
    return [
        ("Gusset plate", f"{GUSSET:g} mm thick, yield strength {FY:g} MPa, at least {2 * GUSSET:g} mm free between the tube and the beam"),
        ("Welds between tube and gusset", f"Four full-penetration groove welds, each {SLOT_WELD:g} mm long"),
        ("Side plates over the slots", f"Two {SIDE[0]:g} × {SIDE[1]:g} mm plates, each with 10 mm fillet welds over {math.ceil(side_plate_weld() / 10) * 10} mm on both sides of the slot end"),
        ("Plate inside the beam", f"The gusset continues as {GUSSET:g} × {depth:g} × {length:,.0f} mm with {studs} studs {stud.STEM:g} × {stud.LENGTH:g} mm at {pitch:g} mm on both faces together"),
        ("Studs on the wall plate", f"{stud.STEM:g} × {stud.LENGTH:g} mm on both faces at {WALL_PITCH_MM:g} mm, and at {LOWER_PITCH_MM:g} mm in storeys 1 to {LOWER_STOREYS}. The part below the base needs its own check"),
        ("Joints of the wall plate", f"Full-penetration butt welds between plates, two {EDGE_WELD_MM:g} mm fillet welds along the edges, {LOWER_WELD_MM:g} mm or a full-penetration groove weld in storeys 1 to {LOWER_STOREYS}"),
    ]


def drawing(tube, beam=(550., 1000.)):
    """Drawing to scale of two braces that meet at a beam, as SVG text: side view and cut through the beam. [REF docs/source/components/nbc105/brace_end.py.md]"""
    scale, middle, top = .2, 430., 60.                         # pixels per mm, place of the work point
    slope = math.atan2(RUN, RISE)
    down, across = (math.sin(slope), math.cos(slope)), (math.cos(slope), -math.sin(slope))
    diameter = tube[0]
    length, depth, pitch = EMBEDDED
    end = beam[1] / math.cos(slope) + 300                      # tube end, along the brace from the work point
    half = diameter / 2 + SLOT_WELD * math.tan(math.radians(30))
    at = lambda u, v, side: (middle + side * scale * (u * down[0] + v * across[0]), top + scale * (u * down[1] + v * across[1]))
    path = lambda points: " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
    box = lambda x, y, w, h, style: f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" {style}/>'
    text = lambda x, y, words, anchor="start": f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}">{words}</text>'
    line = lambda a, b, style='stroke="#0b0b0b"': f'<line x1="{a[0]:.1f}" y1="{a[1]:.1f}" x2="{b[0]:.1f}" y2="{b[1]:.1f}" {style}/>'
    concrete, steel, brace = 'fill="#e6e5df" stroke="#8d8c84"', 'fill="#cd9b92" stroke="#8c3a2c"', 'fill="#a9cfc2" stroke="#2f6b5a"'
    bottom = top + scale * beam[1]
    out = [box(middle - 430, top, 860, scale * beam[1], concrete)]
    for side in (-1, 1):
        inner = at(end, -half, side)
        out.append(f'<polygon points="{path([at(end, half, side), at(end + SLOT_WELD, diameter / 2 + 40, side), at(end + SLOT_WELD, -diameter / 2 - 40, side), inner, (inner[0], bottom), at(end - 450, half, side)])}" {steel}/>')
    out.append(box(middle - scale * length / 2, top + scale * (beam[1] - depth) / 2, scale * length, scale * depth, steel))
    x, z, *_ = stud_forces(length, depth, pitch, (0., 0.), 0.)
    out += [f'<circle cx="{middle + scale * a:.1f}" cy="{top + scale * (beam[1] / 2 - b):.1f}" r="1.9" fill="#5a2318"/>' for a, b in zip(x, z)]
    far = end + SLOT_WELD + 800
    for side in (-1, 1):
        out.append(f'<polygon points="{path([at(end, diameter / 2, side), at(far, diameter / 2, side), at(far, -diameter / 2, side), at(end, -diameter / 2, side)])}" {brace} fill-opacity=".85"/>')
        out += [line(at(end, v, side), at(end + SLOT_WELD, v, side), 'stroke="#b32424" stroke-width="5"') for v in (-diameter / 2, diameter / 2)]
        out.append(f'<polygon points="{path([at(end + SLOT_WELD - 260, SIDE[0] / 2, side), at(end + SLOT_WELD + 260, SIDE[0] / 2, side), at(end + SLOT_WELD + 260, -SIDE[0] / 2, side), at(end + SLOT_WELD - 260, -SIDE[0] / 2, side)])}" fill="none" stroke="#184f95" stroke-width="2"/>')
        out.append(line((middle, top), at(far + 100, 0, side), 'stroke="#52514e" stroke-dasharray="10 4 2 4"'))
    # cut through the beam
    left, plate = 960., scale * GUSSET
    out += [box(left, top, scale * beam[0], scale * beam[1], concrete),
            box(left + scale * beam[0] / 2 - plate / 2, top + scale * (beam[1] - depth) / 2, plate, scale * (beam[1] + depth) / 2 + 40, steel)]
    for b in sorted(set(z)):
        y = top + scale * (beam[1] / 2 - b)
        for side in (-1, 1):
            a = left + scale * beam[0] / 2 + side * plate / 2
            out += [line((a, y), (a + side * scale * stud.LENGTH, y), 'stroke="#5a2318" stroke-width="3"'),
                    line((a + side * scale * stud.LENGTH, y - 3.5), (a + side * scale * stud.LENGTH, y + 3.5), 'stroke="#5a2318" stroke-width="3"')]
    weld, sideplate = at(end + 400, diameter / 2, 1), at(end + SLOT_WELD + 200, 0, 1)
    out += [text(middle, 24, "Side view of the beam above two braces", "middle"), text(left + scale * beam[0] / 2, 24, "Cut", "middle"),
            text(middle, 48, f"Plate {GUSSET:g} × {depth:g} × {length:,.0f} mm inside the beam, {2 * len(x)} studs {stud.STEM:g} × {stud.LENGTH:g} mm at {pitch:g} mm", "middle"),
            text(left + scale * beam[0] / 2, 48, f"{beam[0]:g} × {beam[1]:,.0f} mm", "middle"),
            text(middle, bottom + 150, f"Gusset {GUSSET:g} mm", "middle"),
            line((weld[0] + 4, weld[1]), (weld[0] + 110, weld[1]), 'stroke="#b32424"'), text(weld[0] + 115, weld[1] + 5, f"4 groove welds, {SLOT_WELD:g} mm each"),
            line((sideplate[0] + 10, sideplate[1]), (sideplate[0] + 92, sideplate[1]), 'stroke="#184f95"'), text(sideplate[0] + 97, sideplate[1] + 5, f"2 side plates {SIDE[0]:g} × {SIDE[1]:g} mm"),
            text(at(far, 0, -1)[0] + 95, at(far, 0, -1)[1] - 6, f"Tube {tube[0]:g} × {tube[1]:g} mm")]
    height = at(far + 100, diameter / 2, 1)[1] + 30
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1100 {height:.0f}" font-family="Segoe UI, Arial, sans-serif" font-size="15" fill="#0b0b0b" role="img" '
            f'aria-label="Brace ends and plate inside the beam, to scale"><rect width="1100" height="{height:.0f}" fill="#ffffff"/>{"".join(out)}</svg>')


def main(argv=None):
    """Print all checks of one tube size. [REF docs/source/components/nbc105/brace_end.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--tube-mm", nargs=2, type=float, default=(406.4, 20.), metavar=("DIAMETER", "WALL"))
    tube = tuple(parser.parse_args(argv).tube_mm)
    for r in tube_end(tube) + embedded_plate(tube) + wall_plates():
        print(f"{r['use']:.2f}  {r['check']:<62} {r['demand']:>10,.1f} of {r['strength']:>10,.1f} {r['unit']:<4} {r['rule']}")
    print(f"Connection force {connection_force(tube):,.0f} kN")
    for part, size in parts(tube):
        print(f"{part}: {size}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
