"""Illustrative straight coupling diagonal paths. No trim, hoops or approval.
[REF docs/source/components/ui/p25_rise_ifc.py.md]
"""

import argparse
import math
from pathlib import Path

import numpy as np

from components.model import p25_boundary as steel
from components.model import p25_connector_grid as stud
from components.nbc105 import r90_plate_detail as detail
from components.nbc105.p25_restraint import grid
from components.nbc105.p25_roof import OPENINGS
from components.ui import p25_boundary_ifc as bc
from components.ui import r90_revit as rev


def paths(level, y, left):
    """One group in each leaf. Nominal face reservations, in mm. [REF docs/source/components/ui/p25_rise_ifc.py.md]"""
    if level not in range(1, 26) or (y, left) not in OPENINGS.values():
        raise ValueError("Unknown coupling beam")
    roof = level == 25
    rise = 294 if roof else 694
    c = detail.roof_split(rise_mm=rise) if roof else detail.cage(False, rise_mm=rise)
    face = 88 if roof else 92
    margin = detail.side_margin(face, c["width_mm"])
    if margin < 0:
        raise ValueError("Insufficient leaf for illustrative cage")
    centre = detail.PLATE / 2 + detail.RESERVE + (margin + c["width_mm"]) / 2
    db = c["db_mm"]
    anchor = c["anchor_mm"]
    angle = math.radians(c["angle_deg"])
    cosine = math.cos(angle)
    reach = 1000 + anchor * cosine
    beam = f"L{level:02d}-Y{y}-X{left}"
    for sign in (1, -1):
        for column in range(c["across"]):
            offset = sign * (centre + (column - (c["across"] - 1) / 2) * 2 * db)
            for row in range(c["deep"]):
                # Pitch is measured normal to the inclined bar. Each end
                # develops from the vertical jamb along the bar itself.
                mid = level * 3800 - 750 + (row - (c["deep"] - 1) / 2) * 2 * db / cosine
                dz = sign * reach * rise / 2000
                yield {
                    "id": f"{beam}-{sign:+d}-{column+1}-{row+1}",
                    "beam": beam,
                    "level": level,
                    "rise_mm": rise,
                    "diameter": db,
                    "anchor_mm": anchor,
                    "face_assumed_mm": face,
                    "strip_margin_mm": margin,
                    "parallel_clear_mm": db,
                    "side_clear_mm": round(300 - abs(offset) - db / 2, 4),
                    "a": (left + 1000 - reach, y + offset, mid - dz),
                    "b": (left + 1000 + reach, y + offset, mid + dz),
                }


def stud_faces():
    """Share the design grid and orientation with the boundary IFC. [REF docs/source/components/ui/p25_rise_ifc.py.md]"""
    for p in steel.panels():
        axis = "XY".index(p["axis"])
        u, z = np.asarray(grid(p["width"], p["height"])).T
        for sign in (-1, 1):
            v = np.eye(3)[1 - axis] * sign
            starts = np.tile(np.array(p["origin"]) + v * stud.PLATE_MM / 2, (len(u), 1))
            starts[:, axis] += u
            starts[:, 2] += z
            ends = starts + v * stud.LENGTH_MM
            low = np.minimum(starts.min(0), ends.min(0)) - stud.HEAD_MM / 2
            high = np.maximum(starts.max(0), ends.max(0)) + stud.HEAD_MM / 2
            tag = p["tag"] + ("+" if sign > 0 else "-") + "YX"[axis]
            yield np.r_[low, high], starts, v, tag


def check(bars):
    """Use a 25 mm search halo for close geometry. Count each object once. [REF docs/source/components/ui/p25_rise_ifc.py.md]"""
    boxes = [(p["tag"], np.array(box)) for p in steel.members() for box in p["boxes"]]
    a = np.array([p["a"] for p in bars])
    b = np.array([p["b"] for p in bars])
    allowance = np.array([p["diameter"] / 2 + 25.01 for p in bars])[:, None]
    bounds = np.column_stack(
        [np.minimum(a, b) - allowance, np.maximum(a, b) + allowance]
    )
    gaps = np.full(len(bars), 25.0)
    hits = [set() for _ in bars]
    for name, box in boxes:
        idx = bc.candidate(box, bounds)
        if not len(idx):
            continue
        gap = bc.bar_gaps(box, [bars[i] for i in idx])
        gaps[idx] = np.minimum(gaps[idx], gap)
        for i in idx[gap <= bc.EPS]:
            hits[i].add(name)
    studs = [[] for _ in bars]
    stud_gap = np.full(len(bars), 25.0)
    for bound, starts, v, tag in stud_faces():
        for i in bc.candidate(bound, bounds):
            dist = rev.bar_clearance(starts, v, bars[i])
            stud_gap[i] = min(stud_gap[i], float(dist.min()))
            studs[i].extend(f"{tag}/{j+1}" for j in np.flatnonzero(dist <= bc.EPS))
    for i, p in enumerate(bars):
        p.update(
            steel_gap_capped_mm=round(gaps[i], 4),
            steel_contacts=len(hits[i]),
            steel_tags=" | ".join(sorted(hits[i])),
            stud_gap_capped_mm=round(stud_gap[i], 4),
            stud_contacts=len(studs[i]),
            stud_ids=" | ".join(studs[i]),
        )


def generate(root, *, study="Boundary25"):
    """Write two opt-in files per study. See p25_boundary_ifc for the host. [REF docs/source/components/ui/p25_rise_ifc.py.md]"""
    if not study.startswith("Boundary25") or Path(study).name != study:
        raise ValueError("Invalid boundary study")
    out = rev.reports_root(Path(root).resolve() / "M0") / rev.TOGETHER / study / "IFC"
    out.mkdir(exist_ok=True, parents=True)
    bars = [
        p
        for level in range(1, 26)
        for y, x in OPENINGS.values()
        for p in paths(level, y, x)
    ]
    if len(bars) != 2880 or len({p["id"] for p in bars}) != len(bars):
        raise ValueError("Check geometry of 100 coupling beams")
    check(bars)
    model = rev.Ifc("Rise")
    for p in bars:
        a, b = (np.array(p.pop(k)) for k in ("a", "b"))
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
            "ROOF_BAR",
            p["id"],
            p["level"],
            f'Illustrative diagonal D{p["diameter"]}',
            (),
        )
        p["global_id"] = model.product(part, [body])
        for end, q in zip("ij", (a, b), strict=True):
            for k, value in zip("xyz", q, strict=True):
                p[k + end + "_mm"] = round(value, 4)
    text = model.finish().replace("R90_Rise_P25.ifc", "Rise.ifc")
    path = out / "Rise.ifc"
    path.write_text(text, encoding="ascii")
    rev.table(out / "Rise_contacts.csv", bars)
    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--study", default="Boundary25")
    args = parser.parse_args()
    print(generate(args.root, study=args.study))
