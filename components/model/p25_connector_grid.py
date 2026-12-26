"""Shared P25 coordination proposal in mm, no change to solver bond or mass.
[REF docs/source/components/model/p25_connector_grid.py.md]
"""

from __future__ import annotations

import itertools
import math
import re

STEM_MM = 19
HEAD_MM = 32
HEAD_THICKNESS_MM = 10
LENGTH_MM = 180  # From plate face to outside of head, including the head.
PLATE_MM = 25
PITCH_MM = 250
STAGGER_MM = 30
HEIGHT_MM = 3800
ROWS = 16
ROWS_THICK = 18  # Plates above 30 mm carry more shear and need more studs.


def stud_grid(
    width_mm: int, height_mm: int = HEIGHT_MM, plate_mm: float = PLATE_MM
) -> tuple[tuple[float, ...], tuple[float, ...]]:
    """Return local horizontal and vertical centres for one face on one storey.

    The R90 layout has only 2/4 m segments on X and 6 m segments on Y.
    Stagger crossing axes vertically by 60 mm to reserve 28 mm between
    perpendicular head envelopes. The same stations apply to both faces.
    [REF docs/source/components/model/p25_connector_grid.py.md]
    """
    if width_mm not in (2000, 4000, 6000) or height_mm != HEIGHT_MM:
        raise ValueError("P25 stud grid requires the retained R90 dimensions in mm")
    rows = ROWS_THICK if plate_mm > 30 else ROWS
    dz = STAGGER_MM if width_mm == 6000 else -STAGGER_MM
    return (
        tuple((i + 0.5) * PITCH_MM for i in range(int(width_mm) // PITCH_MM)),
        tuple((j + 0.5) * height_mm / rows + dz for j in range(rows)),
    )


def roof_grid(
    plate: str, face: str, changes: list[dict]
) -> tuple[tuple[float, float], ...]:
    """One X pier face in local mm, from the low-X edge and level 25 base.

    Pass the complete Roof_stud_moves.csv rows or an empty list for nominal.
    Accept just the retained six X piers and their two faces. Check original
    coordinates before consuming any moved elevation.
    [REF docs/source/components/model/p25_connector_grid.py.md]
    """
    match = re.fullmatch(r"P25-X(6|12)-(6|10|16)", plate)
    if not match or face not in ("-Y", "+Y"):
        raise ValueError("Expected P25 roof X plate tag and -Y or +Y face")
    y, x = (1000 * int(s) for s in match.groups())
    y += PLATE_MM / 2 if face == "+Y" else -PLATE_MM / 2
    columns, z = stud_grid(4000 if x == 10000 else 2000)
    base = HEIGHT_MM * 24
    moved = {}
    for r in changes:
        if (r["plate"], r["face"]) != (plate, face):
            continue
        i, j = int(r["column"]) - 1, int(r["row"]) - 1
        if (
            r["result"] != "TRIAL_SHIFT"
            or (i, j) in moved
            or not (0 <= i < len(columns) and 0 <= j < ROWS)
            or (float(r["x_mm"]), float(r["y_mm"]), float(r["z_mm"]))
            != (x + columns[i], y, base + z[j])
        ):
            raise ValueError("Roof stud position does not match the retained grid")
        trial = float(r["trial_z_mm"]) - base
        if not math.isfinite(trial) or abs(trial - z[j]) > 100:
            raise ValueError("Roof trial beyond search range")
        moved[i, j] = trial
    points = []
    for i, u in enumerate(columns):
        heights = [moved.get((i, j), h) for j, h in enumerate(z)]
        if (
            min(heights) < z[0]
            or max(heights) > z[-1]
            or heights[0] + HEIGHT_MM - z[-1] > PITCH_MM
            or any(not 125 <= b - a <= PITCH_MM for a, b in itertools.pairwise(heights))
        ):
            raise ValueError("Roof stud trial outside pitch or edge limits")
        points.extend((u, h) for h in heights)
    return tuple(points)


def bridge_grid(plate: str) -> tuple[tuple[float, float], ...]:
    """Separate two-leaf roof trial in local mm. Use identical rows on both faces.

    Explicit schedule from the bar clearance search. Jamb distances are
    measured away from each opening. No plate or transverse tie is cut.
    [REF docs/source/components/model/p25_connector_grid.py.md]
    """
    match = re.fullmatch(r"P25-X(6|12)-(6|10|16)", plate)
    if not match:
        raise ValueError("Expected P25 roof X plate tag")
    nominal = stud_grid(2000)[1]
    stagger = nominal[:7] + (
        1758.75,
        2008.75,
        2258.75,
        2508.75,
        2758.75,
        2953.75,
        3146.25,
        3341.25,
        3591.25,
    )
    extra = (
        88.75,
        311.25,
        533.75,
        756.25,
        978.75,
        1201.25,
        1423.75,
        1658.75,
        1908.75,
        2158.75,
        2408.75,
    )
    elevations = {
        185: stagger,
        425: nominal[:10] + (2476.25, 2726.25, 2921.25, 3116.25, 3308.75, 3558.75),
        660: stagger,
        875: extra + (2601.25, 2793.75, 2988.75, 3176.25, 3371.25, 3621.25),
        1125: extra + (2631.25, 2826.25, 3018.75, 3208.75, 3403.75, 3623.75),
        1375: tuple(96.25 + 250 * i for i in range(11))
        + (2791.25, 2993.75, 3243.75, 3438.75, 3651.25),
        1625: nominal[:3]
        + tuple(813.75 + 250 * i for i in range(8))
        + (2756.25, 2963.75, 3213.75, 3408.75, 3601.25),
        1875: nominal,
    }
    half = [(u, z) for u, zs in elevations.items() for z in zs]
    side = int(match[2])
    if side == 6:
        return tuple(sorted((2000 - u, z) for u, z in half))
    if side == 16:
        return tuple(half)
    return tuple(half + sorted((4000 - u, z) for u, z in half))
