"""P28 coupling beam reinforcement for coordination. Geometry in mm.
[REF docs/source/components/ui/p28_anchorage.py.md]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from components.nbc105.rc_section_design import diagonal_groups, diagonal_steel_mm2
from components.nbc105.reinforcement_design import diagonal_anchorage_mm
from components.ui import r90_plated_ifc as plated
from components.ui import r90_revit as rev

STAMP = "20261226_093822"
DIGEST = "9c5bc56da877140e228dbf2cb29629ef778fd3bbf2b7ebd7c54f192ac4956265"


def schedule(root):
    """Read the common beam schedule at the reviewed P28 model identities. [REF docs/source/components/ui/p28_anchorage.py.md]"""
    for layout, (model, _, _) in plated.PINS.items():
        path = Path(root) / layout
        p = (
            path
            / "09_SOFTWARE_DIAGNOSTICS"
            / "REINFORCEMENT_DESIGN"
            / STAMP
            / "Reinforcement_Design.json"
        )
        design = json.loads(p.read_bytes())
        bars = design["coupling_beams"]
        digest = hashlib.sha256(
            json.dumps(bars, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
        if (
            design["model_sha256"] != model
            or digest != DIGEST
            or len(bars) != 100
            or design["cover_mm"]["WALL"] != 40
            or design["steel_fy_MPa"] != 500
        ):
            raise ValueError(
                f"{layout} design differs from the common P28 reinforcement"
            )
    return bars


def envelopes(row):
    """One full diagonal in each leaf. NBC 105:2025 Annex A §5.5(2–3), pp. 78–79.

    Keep 25 mm or db to the plate. Split remaining room between wall bars
    and plate as evenly as possible. A narrow outer margin prompts a review.
    [REF docs/source/components/ui/p28_anchorage.py.md]"""
    xc = (row["opening_m"][0] + 1) * 1000
    y = int(row["wall_line"][1:]) * 1000
    z = round(row["z_m"] * 1000) + 750
    level = round((z + 750) / 3800)
    n, db = row["diagonal_bars"]
    w, h = row["diagonal_cage_mm"]
    across = row["diagonal_columns"]
    hoop, spacing, sets = row["diagonal_hoops_mm"]
    gap = max(25.0, db)
    pitch = db + gap
    face = row["wall_bar_face_mm"]
    anchor = row["anchorage_mm"]
    theta = math.radians(row["diagonal_angle_deg"])
    if (
        row["wall_plate_mm"] != 28
        or row["span_m"] != 2
        or row["thickness_m"] != 0.6
        or abs(row["depth_m"] - 1.5) > 1.0e-6
        or row["opening_m"] not in ([8, 10], [14, 16])
        or y not in (6000, 12000)
        or level not in range(1, 26)
        or z + 750 != level * 3800
        or n % across
        or w != 2 * hoop + db + (across - 1) * pitch
        or h != 2 * hoop + db + (n // across - 1) * pitch
        or anchor != diagonal_anchorage_mm(45, db)
        or not (0 < theta < math.pi / 2)
        or spacing > 100
    ):
        raise ValueError("Geometry differs from the P28 cage assumptions")
    free = 286 - face - w
    inner = max(free / 2, gap)
    if inner > free:
        raise ValueError("No clear leaf for this diagonal")
    dy = 14 + inner + w / 2
    dx = 1000 + anchor * math.cos(theta)
    dz = dx * math.tan(theta)
    for sign in (1, -1):
        yield {
            "beam": row["beam"],
            "level": level,
            "sign": sign,
            "width": w,
            "height": h,
            "db": db,
            "n": n,
            "across": across,
            "pitch": pitch,
            "angle_deg": math.degrees(theta),
            "hoop": hoop,
            "hoop_spacing": spacing,
            "sets": sets,
            "anchor_mm": anchor,
            "plate_gap_mm": inner,
            "wall_bar_gap_mm": free - inner,
            "use": row["use"],
            "a": (xc - dx, y + sign * dy, z - sign * dz),
            "b": (xc + dx, y + sign * dy, z + sign * dz),
        }


def roof_trial(row):
    """Preserve the centred 20 mm bar family and location, reduce the inclination.

    §5.5 area comparison using the independent maxima of shear (including
    equivalent moment shear) and axial demand, with absolute compression term.
    [REF docs/source/components/ui/p28_anchorage.py.md]"""
    if (
        row["z_m"] < 93
        or row["diagonal_bars"] != [12, 20.0]
        or row["diagonal_columns"] != 3
    ):
        raise ValueError("Review the roof design before changing the cage")
    n, db = 24, 20.0
    (geometry,) = diagonal_groups(
        db,
        n,
        width_limit=286 - row["wall_bar_face_mm"] - 25,
        depth=1500,
        span=2000,
        fck=row["fck_MPa"],
        fy=500,
        steepest=13.75,
    )
    angle, across, deep, w, h, ash, spacing, _, sets = geometry
    if (across, deep) != (3, 8) or ash > math.pi * 16**2 / 4:
        raise ValueError("Unexpected roof hoop arrangement")
    v = max(abs(row["design_shear_kN"]), 2 * abs(row["M_kNm"]) / row["span_m"])
    a = diagonal_steel_mm2(v, abs(row["N_kN"]), fy=500, angle_deg=math.degrees(angle))
    return row | {
        "diagonal_angle_deg": math.degrees(angle),
        "diagonal_bars": [n, db],
        "diagonal_cage_mm": [w, h],
        "diagonal_hoops_mm": [16.0, spacing, sets],
        "use": float(a / (n * math.pi * db**2 / 4)),
    }


def cages(root, *, revised=False):
    """Common 200 cage footprints for the two-sided stud search. [REF docs/source/components/ui/p28_anchorage.py.md]"""
    for row in schedule(root):
        yield from envelopes(roof_trial(row) if revised and row["z_m"] > 93 else row)


def geometry(c):
    """Evaluate full hoops at faces and end planes, dimensions in mm.

    The anchorage begins at each jamb. Section depth is normal to the
    diagonal, hence the 1/cos projection at a constant-x cut.
    [REF docs/source/components/ui/p28_anchorage.py.md]"""
    theta = math.radians(c["angle_deg"])
    half = c["height"] / (2 * math.cos(theta))
    above = max(c["a"][2], c["b"][2]) + half
    below = min(c["a"][2], c["b"][2]) - half
    face = 750 - 1000 * math.tan(theta) - half
    # The adjacent perpendicular return centreline is 2 m from each jamb.
    # The active P28 core has no P25 embedded vertical boundary flanges.
    return_gap = 2000 - c["anchor_mm"] * math.cos(theta) - 14
    lo = np.minimum(c["a"], c["b"]) - [0, c["width"] / 2, half]
    hi = np.maximum(c["a"], c["b"]) + [0, c["width"] / 2, half]
    return {
        "face_mm": face,
        "top_mm": 95000 - above,
        "bottom_mm": below,
        "return_gap_mm": return_gap,
        "assumed_cover_mm": 40,
        "geometry_flags": int(
            min(face, 95000 - above, below) < 40 - 1.0e-6
            or return_gap <= 0
            or c["plate_gap_mm"] < max(25, c["db"])
            or c["wall_bar_gap_mm"] <= 0
        ),
        # The outside bar surface sits one hoop diameter inside the cage.
        "longitudinal_to_wall_mm": c["wall_bar_gap_mm"] + c["hoop"],
        "outer_gap_under_25": int(c["wall_bar_gap_mm"] < 25),
        "steel_m3": math.pi
        * (c["db"] / 2) ** 2
        * c["n"]
        * math.dist(c["a"], c["b"])
        * 1.0e-9,
    }, np.r_[lo, hi]


def bar_paths(c):
    """Parametric bar axes in mm. Extend 1.5 Ld for every individual bar. [REF docs/source/components/ui/p28_anchorage.py.md]"""
    transverse = np.array([0.0, 1.0, 0.0])
    vertical = np.array([0.0, 0.0, 1.0]) / math.cos(math.radians(c["angle_deg"]))
    deep = c["n"] // c["across"]
    for u in range(c["across"]):
        for v in range(deep):
            vector = c["pitch"] * (
                (u - (c["across"] - 1) / 2) * transverse
                + (v - (deep - 1) / 2) * vertical
            )
            yield {
                "id": f"{c['beam']}_{c['sign']:+d}_{u + 1}_{v + 1}",
                "beam": c["beam"],
                "sign": c["sign"],
                "level": c["level"],
                "diameter": c["db"],
                "anchor_mm": c["anchor_mm"],
                "a": c["a"] + vector,
                "b": c["b"] + vector,
            }


def flat(row):
    """Separate endpoint coordinates for export, preserving the original tags. [REF docs/source/components/ui/p28_anchorage.py.md]"""
    fixed = {k: v for k, v in row.items() if k not in ("a", "b")}
    for label, side in (("i", "a"), ("j", "b")):
        for axis, value in zip("xyz", row[side], strict=True):
            fixed[axis + label + "_mm"] = round(value, 6)
    return fixed


def blocked_by_old_jamb(bars):
    """Counterfactual only, had the P25 trial flanges been kept in these walls. [REF docs/source/components/ui/p28_anchorage.py.md]"""
    from components.model.p25_boundary import members
    from components.ui.p25_boundary_ifc import bar_gaps, candidate

    a = np.array([r["a"] for r in bars])
    b = np.array([r["b"] for r in bars])
    r = np.array([q["diameter"] / 2 for q in bars])[:, None]
    bounds = np.column_stack((np.minimum(a, b) - r, np.maximum(a, b) + r))
    hits = np.zeros(len(bars), bool)
    for section in members():
        if section["kind"] != "VBE" or section["section"] != "JAMB":
            continue
        for box in section["boxes"][:2]:
            ids = candidate(np.array(box), bounds)
            if len(ids):
                gap = bar_gaps(box, [bars[i] for i in ids])
                hits[ids[gap <= 0]] = True
    return hits


def evaluate(rows):
    """Check pairwise separation of conservative three-dimensional cage bounds. [REF docs/source/components/ui/p28_anchorage.py.md]"""
    checks, boxes = zip(*(geometry(c) for c in rows), strict=True)
    boxes = np.array(boxes)
    lo, hi = boxes[:, :3], boxes[:, 3:]
    gap = np.maximum(lo[:, None, :] - hi[None, :, :], lo[None, :, :] - hi[:, None, :])
    distances = np.linalg.norm(np.maximum(0, gap), axis=2)
    np.fill_diagonal(distances, np.inf)
    bars = [b for c in rows for b in bar_paths(c)]
    clashes = blocked_by_old_jamb(bars)
    for b, hit in zip(bars, clashes, strict=True):
        b["with_trial_flange_conflict"] = int(hit)
    info = [
        c | check | {"min_other_cage_mm": sep}
        for c, check, sep in zip(rows, checks, distances.min(axis=1), strict=True)
    ]
    return info, bars


def export_ifc(path, bars):
    """Source axes are absolute, the Revit writer uses storey-local metres. [REF docs/source/components/ui/p28_anchorage.py.md]"""
    model = rev.Ifc("P28_Cages")
    for p in bars:
        a, b = p["a"], p["b"]
        length = math.dist(a, b)
        start = a - [0, 0, 3800 * (p["level"] - 1)]
        body = model.cylinder(
            "ROOF_BAR",
            start / 1000,
            (b - a) / length,
            p["diameter"] / 1000,
            length / 1000,
        )
        part = rev.Part(
            "ROOF_BAR", p["id"], p["level"], f"P28 diagonal D{p['diameter']:g}", ()
        )
        p["global_id"] = model.product(part, [body])
    text = model.finish().replace("R90_P28_Cages_P25.ifc", path.name)
    path.write_text(text, encoding="ascii")


def overview(label, rows, bars):
    """Summary for one common tower layout. All check counts are per tower. [REF docs/source/components/ui/p28_anchorage.py.md]"""
    roof = [q for q in rows if q["level"] == 25]
    return {
        "trial": label,
        "beams": len(rows) // 2,
        "cages": len(rows),
        "bars": len(bars),
        "geometry_flags": sum(r["geometry_flags"] for r in rows),
        "cages_contacting_others": sum(r["min_other_cage_mm"] <= 0 for r in rows),
        "outer_gap_under_25": sum(r["outer_gap_under_25"] for r in rows),
        "with_trial_flange_conflicts": sum(
            r["with_trial_flange_conflict"] for r in bars
        ),
        "plate_gap_mm": min(r["plate_gap_mm"] for r in rows),
        "return_gap_mm": min(r["return_gap_mm"] for r in rows),
        "wall_bar_gap_mm": min(r["wall_bar_gap_mm"] for r in rows),
        "longitudinal_to_wall_mm": min(r["longitudinal_to_wall_mm"] for r in rows),
        "face_mm": min(r["face_mm"] for r in rows),
        "top_mm": min(r["top_mm"] for r in rows),
        "roof_use": max(r["use"] for r in roof),
        "peak_use": max(r["use"] for r in rows),
        "diagonal_m3": sum(r["steel_m3"] for r in rows),
        "design_date": STAMP,
        "design_sha256": DIGEST,
        "release": "OPEN",
    }


def build(root, out):
    """Verify live source geometry, then write a separate review and one IFC. [REF docs/source/components/ui/p28_anchorage.py.md]"""
    root, out = Path(root), Path(out)
    for layout in plated.PINS:
        if not plated.page(rev.load_case(root / layout)):
            raise ValueError(f"Regenerate the matching P28 Revit exchange for {layout}")
    out.mkdir(parents=True, exist_ok=True)
    results = []
    for revised in (False, True):
        rows, bars = evaluate(list(cages(root, revised=revised)))
        if len({r["id"] for r in bars}) != len(bars) or len(rows) != 200:
            raise ValueError("Invalid bar ID or incomplete schedule")
        results.append(
            overview("Roof option" if revised else "Saved design", rows, bars)
        )
        if revised:
            export_ifc(out / "P28_Cages.ifc", bars)
            rev.table(out / "Bar_axes.csv", [flat(b) for b in bars])
        rev.table(
            out / ("Cage_axes.csv" if revised else "Saved_axes.csv"),
            [flat(r) for r in rows],
        )
    rev.table(out / "Anchorage.csv", results)
    return out / "Anchorage.csv"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    print(
        build(
            args.root,
            args.out or plated._out(args.root).parent / "P28_linear" / "Anchorage",
        )
    )
