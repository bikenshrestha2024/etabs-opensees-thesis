"""Does a proposed diagonal bar group fit the 3D lintel, and what diagonal angle does the geometry actually give?

[REF L078 IS 13920:2016 Cl. 10.5.2 (diagonal groups, minimum core dimensions; verify the exact limits against the clause text before use)]
[REF components/sections/lintel_diagonal_design.py]
[REF docs/source/components/sections/lintel_diagonal_geometry.py.md]

Pure geometry. Cover, tie diameter and the minimum clear bar spacing are INPUTS with labelled defaults (40 mm cover, 12 mm tie, spacing max(db, 25 mm),
the usual RC rule); none comes from the project drawings. The group is laid out as rows of bars across the wall thickness; the diagonal angle is
atan((h - 2 e) / ln) with e the distance from the lintel face to the group centroid. It checks the plan-normal core width against the thickness
(a group wider than tw - 2 (cover + tie) cannot be laid out) and reports the in-plane group height.
"""
from __future__ import annotations

import math

DEFAULTS = dict(cover_mm=40.0, tie_mm=12.0, min_clear_spacing_mm=25.0)


def group_layout(n_bars, db_mm, tw_mm, *, cover_mm=DEFAULTS["cover_mm"], tie_mm=DEFAULTS["tie_mm"], min_clear_spacing_mm=DEFAULTS["min_clear_spacing_mm"]):
    """Rows x bars-per-row for one diagonal group laid out across the thickness; returns core width and height in mm.

    [REF docs/source/components/sections/lintel_diagonal_geometry.py.md]
    """
    clear = max(db_mm, min_clear_spacing_mm)
    avail = tw_mm - 2.0 * (cover_mm + tie_mm)
    per_row = max(1, int((avail + clear) // (db_mm + clear)))
    rows = math.ceil(n_bars / per_row)
    width = min(n_bars, per_row) * db_mm + (min(n_bars, per_row) - 1) * clear
    height = rows * db_mm + (rows - 1) * clear
    return dict(bars_per_row=per_row, rows=rows, core_width_mm=width, core_height_mm=height, fits_across_thickness=width <= avail + 1e-9, available_width_mm=avail)


def diagonal_angle_deg(n_bars, db_mm, ln_m, depth_m, tw_m, **kw):
    """Angle of the diagonal group centroid line to the beam axis, with the group fitted inside the cover and ties.

    [REF docs/source/components/sections/lintel_diagonal_geometry.py.md]
    """
    p = {**DEFAULTS, **kw}
    g = group_layout(n_bars, db_mm, tw_m * 1000.0, cover_mm=p["cover_mm"], tie_mm=p["tie_mm"], min_clear_spacing_mm=p["min_clear_spacing_mm"])
    e = (p["cover_mm"] + p["tie_mm"] + 0.5 * g["core_height_mm"]) / 1000.0
    lever = depth_m - 2.0 * e
    if lever <= 0:
        raise ValueError("group too tall for the lintel depth")
    return math.degrees(math.atan2(lever, ln_m)), dict(g, centroid_edge_distance_mm=e * 1000.0, lever_m=lever)
