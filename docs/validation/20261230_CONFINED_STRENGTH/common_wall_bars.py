"""Final bars of the walls and the coupling beams: one mesh in two curtains for all piers, and diagonals that end inside the wall.

    python -B docs/validation/20261230_CONFINED_STRENGTH/common_wall_bars.py <bar tables of the final sizes> <new table folder>

Sizes, plates, beams and columns stay. ``Before/WallAndHeader.json`` holds the bars before this step.
[REF NBC105-2025 Annex A §§5.1, 5.3 and 5.5, printed pp. 76-80; README.md beside this file]
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
if str(HERE.parents[2]) not in sys.path:
    sys.path.insert(0, str(HERE.parents[2]))
EARLIER = HERE / "Before/WallAndHeader.json"
FY, WALL_MM, COVER_MM, PIER_MM, DOOR_MM = 550., 600., 40., 2000., 2000.
DEVELOPMENT = 1.5 * 36 * FY / 500           # bar diameters: 36 for Fe500 in M40 and above, Annex A Table 4.3, p. 74, times 1.5 of §5.5(3), p. 79, raised for Fe550
# Bars as (diameter, spacing) on each face. ``ends`` is (number, diameter) for each 400 mm of a wall end, half of them on each face.
BANDS = (dict(storeys=5, web=(25., 150.), ends=(6, 36.), horizontal=(20., 100.)),
         dict(storeys=25, web=(20., 150.), ends=(6, 25.), horizontal=(20., 125.)))
DIAGONALS = ((10, 14), (17, 10), (24, None), (25, 12))             # up to this storey, number of 32 mm bars in each diagonal. None keeps the 6 bars of 36 mm, which already fit
DIAGONAL_MM, ROOF_ANGLE_STEP = 32., .1


def area(bar):
    return math.pi * bar ** 2 / 4


def storey(z):
    """Storey of a pier that stands at height ``z`` in m. Storeys 13 and 25 are 3.8 m high, the others 4 m."""
    return 1 + round(z / 4) if z < 50 else 14 + round((z - 51.8) / 4)


def beam_storey(name):
    """The storey whose door the coupling beam ``X6_Z2.5_gap8-10`` covers."""
    z = float(name.split("_")[1][1:])
    return max(s for s in range(1, 26) if (4 * (s - 1) if s <= 13 else 51.8 + 4 * (s - 14)) < z)


def band(at):
    return next(b for b in BANDS if at <= b["storeys"])


def jamb_ratio(bars, plate):
    """Bars of a wall end with half of the vertical bars that a door cuts, over the concrete beside the plate. Limit 6 %, Annex A §5.3(4), p. 78."""
    count, end = bars["ends"]
    return (count * area(end) + DOOR_MM / bars["web"][1] * area(bars["web"][0])) / (400 * (WALL_MM - plate))


def wall(row):
    from components.nbc105.reinforcement_design import end_zone_hoops

    bars, zone, thick = band(storey(row["z_m"])), row["end_zone_mm"], row["thickness_mm"]
    count, end = bars["ends"][0] * round(zone / 400), bars["ends"][1]
    ratio = lambda pair: 2 * area(pair[0]) / (pair[1] * thick)
    return dict(row, web_bars=list(bars["web"]), web_ratio=ratio(bars["web"]), horizontal_bars=list(bars["horizontal"]), horizontal_ratio=ratio(bars["horizontal"]),
                end_bars=[count, end], end_ratio=count * area(end) / (thick * zone), end_hoops=end_zone_hoops(zone, thick, end, row["fck_MPa"]))


def free_width(at, bar=DIAGONAL_MM):
    """Width in mm for one diagonal cage between the vertical bars and the plate of the wall beside the beam."""
    bars, plate = band(at), 55. if at <= 5 else 36.
    return (WALL_MM - plate) / 2 - COVER_MM - bars["horizontal"][0] - max(bars["web"][0], bars["ends"][1]) - bar


def fit(row):
    """Where the bars of one diagonal end and how much room their cage has, for a beam of 1,500 mm depth and 2,000 mm span. Two bars side by side."""
    (count, bar), (hoop, *_), angle = row["diagonal_bars"], row["diagonal_hoops_mm"], math.radians(row["diagonal_angle_deg"])
    at, high, reach = beam_storey(row["beam"]), (count // 2 - 1) * 2 * bar + bar + 2 * hoop, DEVELOPMENT * bar * math.cos(angle)
    middle = 1000 + reach if at == 25 else 1000                    # below the roof the bars must also stay under the top of the wall
    return dict(cage_width_mm=2 * hoop + 3 * bar, cage_depth_mm=high, free_width_mm=free_width(at, bar), end_from_opening_mm=reach + high / 2 * math.sin(angle) + COVER_MM,
                cover_mm=750 - middle * math.tan(angle) - high / 2 / math.cos(angle))


def diagonal(row):
    from components.nbc105 import rc_section_design as rc

    at = beam_storey(row["beam"])
    count = next(n for top, n in DIAGONALS if at <= top)
    if count is None:
        return dict(row)
    angle, _, _, _, _, needed, pitch, _, sets = rc.diagonal_groups(DIAGONAL_MM, count, width_limit=free_width(at), depth=1500., span=2000., fck=row["fck_MPa"], fy=500.)[0]
    out = dict(row, diagonal_bars=[count, int(DIAGONAL_MM)], diagonal_hoops_mm=[16, pitch, sets], diagonal_angle_deg=round(math.degrees(angle), 2), diagonal_provided_mm2=count * area(DIAGONAL_MM))
    while at == 25 and fit(out)["cover_mm"] < COVER_MM:
        out["diagonal_angle_deg"] = round(out["diagonal_angle_deg"] - ROOF_ANGLE_STEP, 2)
    out["design_strength_kN"] = 1.74 * FY / 1e3 * out["diagonal_provided_mm2"] * math.sin(math.radians(out["diagonal_angle_deg"]))
    if needed > area(16.):
        raise ValueError(f"{row['beam']}: a 16 mm hoop is too small for this cage.")
    return out


def new_table(old):
    return dict(old, walls=[wall(w) for w in old["walls"]], coupling_beams=[diagonal(b) for b in old["coupling_beams"]])


def steel_t(table):
    """Weight in t of the vertical bars of the webs, the bars of the wall ends, the horizontal bars and the diagonals."""
    out = dict(web=0., ends=0., horizontal=0., diagonals=0.)
    for w in table["walls"]:
        thick, length, zone, high = w["thickness_mm"] / 1e3, w["length_mm"] / 1e3, w["end_zone_mm"] / 1e3, 3.8 if storey(w["z_m"]) in (13, 25) else 4.
        out["web"] += 7.85 * w["web_ratio"] * thick * (length - 2 * zone) * high
        out["ends"] += 7.85 * 2 * (w["end_ratio"] if w["end_bars"] else w["web_ratio"]) * thick * zone * high
        out["horizontal"] += 7.85 * w["horizontal_ratio"] * thick * length * high
    for b in table["coupling_beams"]:
        long = 2 / math.cos(math.radians(b["diagonal_angle_deg"])) + 2 * DEVELOPMENT * b["diagonal_bars"][1] / 1e3
        out["diagonals"] += 7.85 * 2 * b["diagonal_provided_mm2"] / 1e6 * long
    return out


def main(source, target):
    target.mkdir(parents=True)
    for name in ("Map.csv", "Sections.csv"):
        (target / name).write_bytes((source / name).read_bytes().replace(b"\r\n", b"\n"))
    old = json.loads(EARLIER.read_bytes())
    table = new_table(old)
    (target / "WallAndHeader.json").write_text(json.dumps(table, sort_keys=True, separators=(",", ":")) + "\n", "utf8", newline="")
    digest = {n: hashlib.sha256((target / n).read_bytes()).hexdigest() for n in ("Map.csv", "Sections.csv", "WallAndHeader.json")}
    (target / "Digest.json").write_text(json.dumps(digest, sort_keys=True) + "\n", "utf8", newline="")
    for name, t in (("before", old), ("after", table)):
        print(name, {k: round(v, 1) for k, v in steel_t(t).items()}, "total", round(sum(steel_t(t).values()), 1))
    for bars, plate in zip(BANDS, (55., 36.)):
        print("bars beside a door", f"{jamb_ratio(bars, plate):.2%}")
    for at in (1, 12, 20, 25):
        row = next(b for b in table["coupling_beams"] if beam_storey(b["beam"]) == at)
        print(at, row["diagonal_bars"], row["diagonal_angle_deg"], row["diagonal_hoops_mm"], round(row["design_strength_kN"]), {k: round(v, 1) for k, v in fit(row).items()})


if __name__ == "__main__":
    main(*(Path(a).resolve() for a in sys.argv[1:3]))
