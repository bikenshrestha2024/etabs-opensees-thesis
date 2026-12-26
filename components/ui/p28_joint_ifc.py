"""P28 geometric alternatives for coordination in Revit, with no analysis edits.
[REF docs/source/components/ui/p28_joint_ifc.py.md]
"""

import argparse
import math
import re
from collections import defaultdict
from dataclasses import replace
from pathlib import Path

import numpy as np

from components.shared.file_hashing import sha256_file
from components.ui import p25_boundary_ifc as old
from components.ui import r90_plated_ifc as base
from components.ui import r90_revit as rev

# Projection, thickness and tangential centres, in mm. All are geometric trials.
DETAILS = {"R90": (90, 14, (0,)), "R84": (84, 15, (0,)), "Twin45": (45, 14, (-80, 80))}
RESERVE_MM = 25
SETBACK_MM = 150


def profile(leg, variant):
    """Replace the four exterior ribs, keeping the original SHS and local axes. [REF docs/source/components/ui/p28_joint_ifc.py.md]"""
    if leg.kind != "BRACE" or len(leg.bodies) != 8 or variant not in DETAILS:
        raise ValueError("Expected an R90 steel leg and a recognised alternative")
    d, t, centres = DETAILS[variant]
    section = leg.bodies[0]
    origin = np.mean([s.centre for s in leg.bodies], axis=0)
    u = np.array(section.across)
    v = np.cross(section.along, u)
    parts = [leg.bodies[i] for i in (0, 1, 4, 5)]
    for sign in (-1, 1):
        h = sign * (175 + d / 2)
        for offset in centres:
            for i, j, w, b in ((h, offset, d, t), (offset, h, t, d)):
                parts.append(
                    replace(
                        section,
                        centre=tuple(origin + (i * u + j * v) / 1000),
                        size=(w / 1000, b / 1000, section.size[2]),
                    )
                )
    if not math.isclose(sum(s.size[0] * s.size[1] for s in parts), 0.026416):
        raise ValueError("Section area mismatch")
    return replace(
        leg, bodies=tuple(parts), section=f"{len(parts) - 4} ribs {d}x{t} mm"
    )


def intervals(part, boxes):
    """Contact stations in mm along the leg against each candidate box.

    Same separating axes as p25_boundary_ifc.contact_range, vectorised over
    every host and the mutually parallel, equal-length prisms of one leg.
    [REF docs/source/components/ui/p28_joint_ifc.py.md]"""
    if not len(boxes):
        return np.zeros(0, dtype=int), np.zeros(0), np.zeros(0)
    s = part.bodies[0]
    z, u = np.array([s.along, s.across])
    v = np.cross(z, u)
    e = np.eye(3)
    axes = np.vstack((e, z, np.cross(e, u), np.cross(e, v)))
    norms = np.linalg.norm(axes, axis=1)
    axes = axes[norms > 1e-9] / norms[norms > 1e-9, None]
    velocity = axes @ z
    active = abs(velocity) > 1e-9
    length = s.size[2] * 1000
    dims = np.array([s.size for s in part.bodies]) * 500
    start = np.array([s.centre for s in part.bodies]) * 1000 - z * length / 2
    half = (boxes[:, 3:] - boxes[:, :3]) / 2
    delta = ((boxes[:, :3] + half) @ axes.T)[None, :, :] - (start @ axes.T)[:, None, :]
    extent = (half @ abs(axes.T))[None, :, :] + (
        dims[:, :2] @ abs(axes @ np.array([u, v]).T).T
    )[:, None, :]
    fits = (np.abs(delta[:, :, ~active]) < extent[:, :, ~active] - old.EPS).all(axis=2)
    c = delta[:, :, active] / velocity[active]
    r = extent[:, :, active] / abs(velocity[active])
    first = np.maximum(0, (c - r).max(axis=2))
    last = np.minimum(length, (c + r).min(axis=2))
    piece, host = np.where(fits & (last - first > old.EPS))
    return host, first[piece, host], last[piece, host]


def cuts(part, boxes):
    """Round required axial setbacks up to 5 mm on a 25 mm expanded host. [REF docs/source/components/ui/p28_joint_ifc.py.md]"""
    expanded = boxes + np.array([-RESERVE_MM] * 3 + [RESERVE_MM] * 3)
    _, start, end = intervals(part, expanded)
    length = part.bodies[0].size[2] * 1000
    if np.any((start <= length / 2) & (end >= length / 2)):
        raise ValueError(f"Midspan obstruction {part.key}")
    i = max(end[end < length / 2], default=0)
    j = length - min(start[start > length / 2], default=length)
    return tuple(int(math.ceil(k / 5) * 5) for k in (i, j))


def split(part, pair):
    """Expose two tube-only zones and a separate rib set, counted once each. [REF docs/source/components/ui/p28_joint_ifc.py.md]"""
    i, j = pair
    length = part.bodies[0].size[2] * 1000
    if min(i, j) < 0 or i + j + 2 * SETBACK_MM >= length:
        raise ValueError(f"End reservations exhaust leg {part.key}")

    def segment(a, b, key, which, section, kind="BRACE"):
        trimmed = old.cut_leg(part, a, length - b)
        return replace(
            trimmed,
            key=part.key + "-" + key,
            bodies=trimmed.bodies[which],
            section=section,
            kind=kind,
        )

    m, n = i + SETBACK_MM, length - j - SETBACK_MM
    tube = slice(4)
    return [
        segment(i, m, "I", tube, "tube end reservation I"),
        segment(m, n, "SHS", tube, "SHS 350x350x16"),
        segment(n, length - j, "J", tube, "tube end reservation J"),
        segment(m, n, "RIB", slice(4, None), part.section, "PLATE"),
    ]


def hosts(case):
    """RC boxes in m. Source frame intersections retain centreline joins. [REF docs/source/components/ui/p28_joint_ifc.py.md]"""
    from components.nonlinear_time_history.wall_boundary_mapping import (
        node_derived_pier_layout,
    )

    payload = case.payload
    nodes = {int(k): np.array(v, dtype=float) for k, v in payload["nodes"].items()}
    groups = defaultdict(list)
    for f in payload["frames"]:
        if f["category"] != "BRACE":
            groups[str(f["object"])].append(f)
    host = []
    for key, frames in groups.items():
        a, b = rev.merge_frames(frames, nodes)
        f = frames[0]
        width, depth = f["physical_width_m"], f["physical_depth_m"]
        x, y, z = abs(b - a)
        centre = (a + b) / 2
        if f["category"] == "BEAM" and min(x, y) < 1e-6 and z < 1e-6:
            centre[2] -= depth / 2
            size = (x if x > 1e-6 else width, y if y > 1e-6 else width, depth)
        elif f["category"] == "COLUMN" and max(x, y) < 1e-6:
            size = (width, depth, z)
        else:
            raise ValueError("Unknown frame geometry")
        host.append(
            rev.Part(
                f["category"],
                "F" + key,
                round(max(a[2], b[2]) / 3.8),
                f["properties"]["section"],
                (rev.box(centre, size),),
            )
        )
    floor = defaultdict(list)
    for s in payload["shells"]:
        if s["category"] == "FLOOR":
            floor[str(s["object"])].append(s)
    for key, cells in floor.items():
        xyz = np.array([nodes[int(j)] for s in cells for j in s["nodes"]])
        lo, hi = xyz.min(axis=0), xyz.max(axis=0)
        w, h, z = hi - lo
        if z > 1e-6 or not math.isclose(
            w * h, sum(s["area"] for s in cells), abs_tol=1e-6
        ):
            raise ValueError("Unverified slab box")
        t = cells[0]["properties"]["thickness"]
        host.append(
            rev.Part(
                "SLAB",
                "S" + key,
                round(hi[2] / 3.8),
                "Slab",
                (rev.box((lo + hi) / 2 - [0, 0, t / 2], (w, h, t)),),
            )
        )
    headers = rev.lintel_beam_hinge_plan(payload, "TBI", with_demand=False)
    piers = node_derived_pier_layout(payload, case.model_sha256)["piers"]
    plates = base.core(payload, piers, headers)
    for p in plates:
        solid = p.bodies[0]
        direction = np.argmin(solid.size)
        size = list(solid.size)
        size[direction] = 0.286
        offset = np.eye(3)[direction] * 0.157
        wings = tuple(
            rev.box(np.array(solid.centre) + side * offset, size) for side in (-1, 1)
        )
        host.append(rev.Part("WALL", "RC-" + p.key, p.level, "Two RC leaves", wings))
    braces = []
    lookup = {
        str(f["object"]): f for f in payload["frames"] if f["category"] == "BRACE"
    }
    for p in base.layout(case, headers):
        if p.kind in {"BRACE", "FVD"}:
            a, b, *_ = old.diagonal_geometry(p, lookup.pop(p.key[1:]))
            if p.kind == "BRACE" and b[2] <= a[2]:
                raise ValueError("Leg end order")
        (braces if p.kind == "BRACE" else host).append(p)
    if (
        lookup
        or len(floor) != 350
        or len(groups) != 1200
        or len(plates) != 225
        or len(headers) != 100
    ):
        raise ValueError("Incomplete host")
    return host, plates, braces


def cheeks(part, pair, projection):
    """Two 400 × 45 plates per end, 150 mm lap on untrimmed U faces. [REF docs/source/components/ui/p28_joint_ifc.py.md]"""
    if projection not in (150, 600):
        raise ValueError("Unknown projection")
    s = part.bodies[0]
    origin = np.mean([s.centre for s in part.bodies], axis=0)
    z, u = np.array([s.along, s.across])
    plates = []
    for end, direction, cut in (("I", 1, pair[0]), ("J", -1, pair[1])):
        distance = -s.size[2] / 2 + (cut + (SETBACK_MM - projection) / 2) / 1000
        p = origin + direction * distance * z
        bodies = tuple(
            replace(
                s,
                centre=tuple(p + sign * 0.1975 * u),
                size=(0.045, 0.4, (SETBACK_MM + projection) / 1000),
            )
            for sign in (-1, 1)
        )
        plates.append(
            rev.Part(
                "PLATE",
                part.key + "-P" + end,
                part.level,
                f"2 cheeks 400x45 lap 150 projection {projection} mm",
                bodies,
            )
        )
    return plates


def contact(a, b):
    """Transform b into a's basis for the shared solid intersection check. [REF docs/source/components/ui/p28_joint_ifc.py.md]"""
    local = np.array([a.across, np.cross(a.along, a.across), a.along])
    target = np.array(a.size) * 500
    b_local = rev.Solid(
        tuple(local @ (np.asarray(b.centre) - a.centre)),
        b.size,
        tuple(local @ b.along),
        tuple(local @ b.across),
    )
    return old.hit_solid(np.r_[-target, target], b_local)


def pairs(parts, *, external=False, limit=None):
    """Yield penetrations between different products, excluding coplanar faces. [REF docs/source/components/ui/p28_joint_ifc.py.md]"""
    extents = np.array([old.bounds_mm(p) for p in parts])
    for i, p in enumerate(parts[:limit]):
        for k in old.candidate(extents[i], extents):
            # The split products of one SHS meet on analytical planes by
            # construction. Skip these and pairs of schematic device axes.
            if external and (
                p.key.split("-")[0] == parts[k].key.split("-")[0]
                or p.kind == parts[k].kind == "FVD"
            ):
                continue
            if i < k and any(contact(a, b) for a in p.bodies for b in parts[k].bodies):
                yield p.key, parts[k].key


def write(out, tag, parts, manifest, case, variant, layer):
    """IFC2x3 and STEP id/quantity readback. Global origin inherited from P28. [REF docs/source/components/ui/p28_joint_ifc.py.md]"""
    file = base.write_ifc(out, tag, parts)
    content = file.read_text(encoding="ascii")
    expected = {rev.guid(tag + "/" + p.key) for p in parts}
    actual = set(
        re.findall(
            r"=IFC(?:BEAM|COLUMN|MEMBER|WALL|SLAB|PLATE|BUILDINGELEMENTPROXY)\('([^']+)'",
            content,
        )
    )
    count = sum(len(p.bodies) for p in parts)
    if (
        expected != actual
        or len(expected) != len(parts)
        or content.count("=IFCEXTRUDEDAREASOLID(") != count
        or set(re.findall(r"#\d+", content)) != set(re.findall(r"#\d+(?==)", content))
    ):
        raise ValueError(f"Invalid exchange {tag}")
    manifest.append(
        {
            "layout": case.root.name,
            "variant": variant,
            "layer": layer,
            "file": file.name,
            "products": len(parts),
            "solids": count,
            "sha256": sha256_file(file),
            "model": case.model_sha256,
            "config": case.config_sha256,
        }
    )


def inspect(leg, variant, extents, targets, layout):
    """Screen each axis in millimetres. Keep source tag, end and obstruction. [REF docs/source/components/ui/p28_joint_ifc.py.md]"""
    member = profile(leg, variant)
    around = old.bounds_mm(member) + np.array([-30] * 3 + [30] * 3)
    indices = old.candidate(around, extents)
    boxes = extents[indices]

    def names(hit):
        return {targets[indices[k]] for k in hit}

    raw = names(intervals(member, boxes)[0])
    pair = cuts(member, boxes)
    pieces = split(member, pair)
    row = {
        "layout": layout,
        "variant": variant,
        "brace": leg.key[1:],
        "storey": leg.level,
        "original_length_mm": round(1000 * member.bodies[0].size[-1], 3),
        "original_hosts": len(raw),
        "original_families": " ".join(sorted({r[0] for r in raw})),
        "i_reserve_mm": pair[0],
        "j_reserve_mm": pair[1],
        "shs_mm": round(1000 * pieces[1].bodies[0].size[-1] + 2 * SETBACK_MM, 3),
        "rib_mm": round(1000 * pieces[-1].bodies[0].size[-1], 3),
        "cut_contacts": sum(bool(len(intervals(piece, boxes)[0])) for piece in pieces),
        "release": "OPEN",
    }
    overlays = {}
    revised = []
    for distance in (150, 600):
        plates = cheeks(member, pair, distance)
        overlays[distance] = plates
        for plate in plates:
            end = plate.key[-1]
            ix = old.candidate(old.bounds_mm(plate), extents)
            ids, first, last = intervals(plate, extents[ix])
            if distance == 150:
                delta = max(
                    last if end == "I" else SETBACK_MM + distance - first, default=0.0
                )
                if delta >= distance:
                    raise ValueError("Reservation reaches the tube")
                revised.append(pair[len(revised)] + math.ceil(delta))
            key = f"{end}_{distance}"
            row[key + "_hosts"] = " ".join(sorted({targets[ix[j]][1] for j in ids}))
            row[key + "_families"] = " ".join(sorted({targets[ix[j]][0] for j in ids}))
            row[key + "_max_overlap_mm"] = round(max(last - first, default=0.0), 3)
    face = split(member, revised) + cheeks(member, revised, 150)
    row["face_i_mm"], row["face_j_mm"] = revised
    row["face_shs_mm"] = round(row["original_length_mm"] - sum(revised), 3)
    row["face_contacts"] = sum(
        bool(len(intervals(p, extents[old.candidate(old.bounds_mm(p), extents)])[0]))
        for p in face
    )
    return pieces, overlays, row, face


def build(root, out):
    """Export alternatives once for each pinned layout. No solver or Revit execution. [REF docs/source/components/ui/p28_joint_ifc.py.md]"""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    root = Path(root).resolve()
    manifest, summary, details = [], [], []
    for i, name in enumerate(base.PINS):
        case = rev.load_case(root / name)
        if not base.page(case):
            raise ValueError(f"Verified P28 IFC exchange required for {name}")
        host, plates, legs = hosts(case)
        devices = [h for h in host if h.kind == "FVD"]
        if (
            len(legs) != (0, 20, 0, 56, 36, 112, 72)[i]
            or len(devices) != (0, 0, 20, 0, 20, 0, 40)[i]
        ):
            raise ValueError(f"Unexpected assignment {name}")
        write(out, name + "_Frame", host, manifest, case, "ALL", "Frame")
        targets = [
            (p.kind, p.key) for p in host + plates if p.kind != "FVD" for _ in p.bodies
        ]
        extents = np.array(
            [
                old.bounds_mm(b)
                for p in host + plates
                if p.kind != "FVD"
                for b in p.bodies
            ]
        )
        for variant in DETAILS if legs else ("NONE",):
            products = []
            adjusted = []
            layers = {150: [], 600: []}
            records = []
            for leg in legs:
                parts, options, record, face = inspect(
                    leg, variant, extents, targets, name
                )
                products.extend(parts)
                records.append(record)
                adjusted.extend(face)
                for length, layer in layers.items():
                    layer.extend(options[length])
            details.extend(records)
            common = name + "_" + variant
            if products:
                write(out, common, products, manifest, case, variant, "Brace")
                write(
                    out,
                    common + "_Face150",
                    adjusted,
                    manifest,
                    case,
                    variant,
                    "Face150 complete",
                )
                for length, layer in layers.items():
                    write(
                        out,
                        f"{common}_P{length}",
                        layer,
                        manifest,
                        case,
                        variant,
                        f"Cheeks {length} mm",
                    )
            report = {
                "layout": name,
                "variant": variant,
                "legs": len(legs),
                "devices": len(devices),
                "ribs": sum(len(p.bodies) for p in products if p.key.endswith("-RIB")),
                "raw_host_hits": sum(bool(r["original_hosts"]) for r in records),
                "after_cut_hits": sum(bool(r["cut_contacts"]) for r in records),
                "min_shs_mm": min((r["shs_mm"] for r in records), default=""),
                "max_shs_mm": max((r["shs_mm"] for r in records), default=""),
                "face_host_hits": sum(bool(r["face_contacts"]) for r in records),
                "face_external_pairs": sum(
                    1
                    for _ in pairs(
                        adjusted + devices, external=True, limit=len(adjusted)
                    )
                )
                if adjusted
                else 0,
                "face_min_shs_mm": min((r["face_shs_mm"] for r in records), default=""),
                "face_max_shs_mm": max((r["face_shs_mm"] for r in records), default=""),
                "brace_or_axis_pairs": sum(
                    1
                    for _ in pairs(
                        products + devices, external=True, limit=len(products)
                    )
                )
                if products
                else 0,
            }
            for d, layer in layers.items():
                report[f"P{d}_ends_in_host"] = sum(
                    bool(r[f"{end}_{d}_hosts"]) for r in records for end in ("I", "J")
                )
                report[f"P{d}_max_overlap_mm"] = max(
                    (
                        r[f"{end}_{d}_max_overlap_mm"]
                        for r in records
                        for end in ("I", "J")
                    ),
                    default="",
                )
                report[f"P{d}_steel_or_axis_pairs"] = (
                    sum(
                        1
                        for _ in pairs(
                            layer + products + devices, external=True, limit=len(layer)
                        )
                    )
                    if layer
                    else 0
                )
            summary.append(report)
    rev.table(out / "Index.csv", manifest)
    rev.table(out / "Clearance.csv", details)
    rev.table(out / "Summary.csv", summary)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    folder = (
        rev.reports_root(args.root.resolve() / "M0")
        / rev.TOGETHER
        / "P28_joint"
        / "IFC"
    )
    print(len(build(args.root, folder)), folder)
