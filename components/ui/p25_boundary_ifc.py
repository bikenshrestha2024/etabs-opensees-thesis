"""Fixed-opening P25 embedded steel IFC and coordination, separate from analysis.

[REF docs/source/components/ui/p25_boundary_ifc.py.md]
[REF ANSI/AISC 341-22, Commentary Fig. C-H6.2, p. 9.1-400, concept only]
"""

from __future__ import annotations

import argparse
import csv
import itertools
import math
import re
from collections import Counter
from dataclasses import replace
from pathlib import Path

import numpy as np

from components.model import p25_connector_grid as stud
from components.shared.file_hashing import sha256_file
from components.ui import r90_revit as rev

EPS = 0.001  # mm. Ignore coplanar faces at the source coordinate tolerance.
KINDS = {"VBE": "COLUMN", "HBE": "BEAM", "WEB": "PLATE"}


def bounds_mm(solid):
    """Bounding box of a solid in mm. [REF docs/source/components/ui/p25_boundary_ifc.py.md]"""
    return np.concatenate(solid.bounds()) * 1000


def overlaps(a, b):
    """True when two boxes overlap in all three directions. [REF docs/source/components/ui/p25_boundary_ifc.py.md]"""
    return bool(np.all(np.minimum(a[3:], b[3:]) - np.maximum(a[:3], b[:3]) > EPS))


def hit_solid(box, solid):
    """Separating axis test against a rectangular rib, tube face or FVD proxy. [REF docs/source/components/ui/p25_boundary_ifc.py.md]"""
    low, high = np.array(box[:3]), np.array(box[3:])
    half = (high - low) / 2
    centre = (low + high) / 2
    delta = np.array(solid.centre) * 1000 - centre
    local = np.array([solid.across, np.cross(solid.along, solid.across), solid.along])
    if not overlaps(box, bounds_mm(solid)):
        return False
    if np.array_equal(local, np.eye(3)):
        return True
    cross = np.cross(np.eye(3)[:, None, :], local[None, :, :]).reshape(-1, 3)
    dirs = np.concatenate([local, cross])
    norms = np.linalg.norm(dirs, axis=1)
    dirs = dirs[norms > 1.0e-9] / norms[norms > 1.0e-9, None]
    ext = abs(dirs) @ half + abs(dirs @ local.T) @ (np.array(solid.size) * 500)
    return bool(np.all(abs(dirs @ delta) < ext - EPS))


def bar_gaps(box, bars):
    """Signed lower bound, finite bar capsule to a steel prism in mm.

    The segment-to-box squared distance is quadratic between crossings of
    coordinate planes. Include each interval's stationary point.
    [REF docs/source/components/ui/p25_boundary_ifc.py.md]"""
    a = np.array([b["a"] for b in bars], float)
    v = np.array([b["b"] for b in bars], float) - a
    d = np.array([b["diameter"] for b in bars], float)
    if (
        not np.isfinite(a).all()
        or not np.isfinite(v).all()
        or not np.isfinite(d).all()
        or (d <= 0).any()
        or (np.linalg.norm(v, axis=1) <= 0).any()
    ):
        raise ValueError("Invalid roof bar geometry")
    low, high = np.array(box[:3]), np.array(box[3:])
    times = [np.zeros(len(bars)), np.ones(len(bars))]
    for side in (low, high):
        t = np.divide(side - a, v, out=np.zeros_like(v), where=v != 0)
        times.extend(t.T)
    edges = np.sort(np.clip(np.array(times).T, 0, 1), axis=1)
    lo, hi = edges[:, :-1], edges[:, 1:]
    mid = a[:, None, :] + ((lo + hi) / 2)[:, :, None] * v[:, None, :]
    bound = np.clip(mid, low, high)
    active = np.where(mid == bound, 0, v[:, None, :])
    denom = (active**2).sum(axis=2)
    numer = ((bound - a[:, None, :]) * active).sum(axis=2)
    root = np.divide(numer, denom, out=np.zeros_like(numer), where=denom > 0)
    pts = a[:, None, :] + np.clip(root, lo, hi)[:, :, None] * v[:, None, :]
    return np.linalg.norm(pts - np.clip(pts, low, high), axis=2).min(axis=1) - d / 2


def opening_box(header):
    """Box of the door below a coupling beam. [REF docs/source/components/ui/p25_boundary_ifc.py.md]"""
    low, high = header.bounds()
    high[2] = low[2]
    low[2] = (header.level - 1) * 3.8
    return np.concatenate([low, high]) * 1000


def steel_parts(records):
    """Convert the shared geometry schedule exactly once, mm to IFC m. [REF docs/source/components/ui/p25_boundary_ifc.py.md]"""
    parts = []
    keys = set()
    for member in records:
        tag = member["tag"]
        kind = member["kind"]
        level = member["level"]
        if (
            kind not in KINDS
            or not tag
            or tag in keys
            or level not in range(1, 26)
            or not member["boxes"]
        ):
            raise ValueError(f"Invalid embedded steel member {tag}")
        keys.add(tag)
        bodies = []
        for box in member["boxes"]:
            ext = np.asarray(box, float)
            if (
                ext.shape != (6,)
                or not np.isfinite(ext).all()
                or min(ext[3:] - ext[:3]) <= EPS
            ):
                raise ValueError(f"Bad prism for {tag}")
            bodies.append(
                rev.box((ext[3:] + ext[:3]) / 2000, (ext[3:] - ext[:3]) / 1000)
            )
        parts.append(
            rev.Part(kind, tag, level, kind + " embedded steel", tuple(bodies))
        )
    return parts


def base_parts(parts):
    """Suppress superseded steel and restore the gross host envelope. [REF docs/source/components/ui/p25_boundary_ifc.py.md]"""
    for p in parts:
        if p.kind == "PLATE":
            continue
        if p.kind == "WALL":
            lo, hi = p.bounds()
            p = replace(
                p,
                section="600 gross RC host",
                bodies=(rev.box((lo + hi) / 2, hi - lo),),
            )
        yield p


def write_model(out, name, parts):
    """Write the IFC model of one layout and return its parts. [REF docs/source/components/ui/p25_boundary_ifc.py.md]"""
    model = rev.Ifc(name)
    rows = []
    for p in parts:
        gid = model.add(replace(p, kind=KINDS.get(p.kind, p.kind)))
        rows.append(
            {
                "global_id": gid,
                "tag": p.key,
                "kind": p.kind,
                "level": p.level,
                "solids": len(p.bodies),
            }
        )
    rev.table(out / f"{name}_tags.csv", rows)
    return save_ifc(out, name, model.finish())


def save_ifc(out, name, text):
    """Write one IFC file after checking its references. [REF docs/source/components/ui/p25_boundary_ifc.py.md]"""
    if set(re.findall(r"#\d+", text)) != set(re.findall(r"#\d+(?==)", text)):
        raise ValueError("Broken STEP references")
    file = out / f"R90_{name}_P25.ifc"
    file.write_text(text, encoding="ascii")
    return sha256_file(file)


def candidate(box, extent):
    """Indices of the boxes that overlap a given box. [REF docs/source/components/ui/p25_boundary_ifc.py.md]"""
    return np.flatnonzero(
        np.all(
            (extent[:, 3:] > box[:3] + EPS) & (extent[:, :3] < box[3:] - EPS), axis=1
        )
    )


def contacts(steel, others, *, self_check=False):
    """Compare global prism extents. Preserve a pair once across solid parts. [REF docs/source/components/ui/p25_boundary_ifc.py.md]"""
    bodies = [(p, s) for p in others for s in p.bodies]
    ext = np.array([bounds_mm(s) for _, s in bodies])
    pairs = set()
    for p in steel:
        for s in p.bodies:
            box = bounds_mm(s)
            for i in candidate(box, ext):
                other, solid = bodies[i]
                pair = p.key, other.key
                if self_check and (p.key > other.key or solid is s):
                    continue
                if pair in pairs or not hit_solid(box, solid):
                    continue
                pairs.add(pair)
                yield {
                    "level": p.level,
                    "steel": p.key,
                    "kind": p.kind,
                    "other": other.key,
                    "family": other.kind,
                }


def opening_hits(steel, headers):
    """Steel parts that enter a door. [REF docs/source/components/ui/p25_boundary_ifc.py.md]"""
    extent = np.array([opening_box(p) for p in headers])
    for p in steel:
        hits = {i for s in p.bodies for i in candidate(bounds_mm(s), extent)}
        for i in sorted(hits):
            yield {
                "level": p.level,
                "steel": p.key,
                "kind": p.kind,
                "other": headers[i].key,
                "family": "CLEAR_OPENING",
            }


def bar_contacts(steel, bars):
    """List possible steel contacts and the nearest clearance by bar. [REF docs/source/components/ui/p25_boundary_ifc.py.md]"""
    nearest = np.full(len(bars), np.inf)
    keys = np.empty(len(bars), object)
    for p in steel:
        for s in p.bodies:
            box = bounds_mm(s)
            if box[5] < 91100:
                continue
            gaps = bar_gaps(box, bars)
            keys[gaps < nearest] = p.key
            nearest = np.minimum(gaps, nearest)
    if not np.isfinite(nearest).all():
        raise ValueError("No steel around roof level")
    return [
        {
            "bar": b["id"],
            "family": b["kind"],
            "nearest": key,
            "gap_bound_mm": round(float(gap), 4),
            "status": (
                "CONTACT" if gap <= EPS else "UNDER_5_MM" if gap < 5 else "CLEAR_SCREEN"
            ),
        }
        for b, key, gap in zip(bars, keys, nearest, strict=True)
    ]


def stud_layer(out, panels, steel, bars, headers, stud_faces):
    """Re-use eight mapped cylinders groups. Screen full head-width envelopes. [REF docs/source/components/ui/p25_boundary_ifc.py.md]"""
    from components.nbc105.p25_restraint import grid

    name = "BoundaryStuds"
    model = rev.Ifc(name)
    maps = {}
    solids = np.array(
        [bounds_mm(s) for p in steel for s in p.bodies]
        + [opening_box(p) for p in headers]
    )
    rows = []
    bar_gaps_min = np.full(len(bars), np.inf)
    for panel in panels:
        w, h = panel["width"], panel["height"]
        level = panel["level"]
        axis = "XY".index(panel["axis"])
        origin = np.array(panel["origin"], float)
        plate = rev.PlateGrid(panel["tag"], level, tuple(origin), axis, w)
        points = tuple(grid(w, h))
        u, z = np.array(points).T
        if len(set(points)) != len(points) or not np.isfinite(points).all():
            raise ValueError("Invalid stud positions")
        du, dz = np.unique(u), np.unique(z)
        if (
            len(du) * len(dz) != len(points)
            or min(np.diff(du).min(), np.diff(dz).min()) <= stud.HEAD_MM
        ):
            raise ValueError("Check rectangular stud array")
        for sign in (-1, 1):
            along = np.eye(3)[1 - axis] * sign
            pos = np.tile(origin + along * (stud.PLATE_MM / 2), (len(points), 1))
            pos[:, axis] += u
            pos[:, 2] += z
            normal = pos + along * stud.LENGTH_MM / 2
            dims = np.where(along != 0, stud.LENGTH_MM, stud.HEAD_MM) / 2
            box = np.r_[normal.min(axis=0) - dims, normal.max(axis=0) + dims]
            hits = candidate(box, solids)
            count = 0
            for j in hits:
                low, high = solids[j, :3], solids[j, 3:]
                count += int(
                    np.all(
                        (normal + dims > low + EPS) & (normal - dims < high - EPS),
                        axis=1,
                    ).sum()
                )
            if box[-1] > 91100:
                for i, bar in enumerate(bars):
                    low = np.minimum(bar["a"], bar["b"]) - bar["diameter"] / 2 - 5
                    high = np.maximum(bar["a"], bar["b"]) + bar["diameter"] / 2 + 5
                    if np.all(box[:3] <= high) and np.all(box[3:] >= low):
                        bar_gaps_min[i] = min(
                            bar_gaps_min[i], rev.bar_clearance(pos, along, bar).min()
                        )
            key = (axis, w, h, sign, points)
            if key not in maps:
                maps[key] = rev._map_studs(model, plate, sign, points)
            local = (origin - [0, 0, (level - 1) * 3800]) / 1000
            centre = model.entity(
                "IFCCARTESIANPOINT", rev.listing(rev.real(v) for v in local)
            )
            target = model.entity(
                "IFCCARTESIANTRANSFORMATIONOPERATOR3D", "$", "$", centre, "1.", "$"
            )
            mapped = model.entity("IFCMAPPEDITEM", maps[key], target)
            tag = plate.key + ("+" if sign > 0 else "-") + "YX"[axis]
            stud_faces.append(
                (box, tag, np.column_stack((normal - dims, normal + dims)))
            )
            proxy = rev.Part(
                "STUD", tag, level, f"{len(points)} candidate D19 studs", ()
            )
            gid = model.product(proxy, [mapped], "MappedRepresentation")
            rows.append(
                {
                    "tag": tag,
                    "global_id": gid,
                    "level": level,
                    "studs": len(points),
                    "edge_to_head_mm": round(
                        min(u.min(), w - u.max(), z.min(), h - z.max())
                        - stud.HEAD_MM / 2,
                        4,
                    ),
                    "steel_or_opening_contacts": count,
                }
            )
    rev.table(out / "Stud_faces.csv", rows)
    return {
        "studs": sum(r["studs"] for r in rows),
        "stud_steel_or_opening": sum(r["steel_or_opening_contacts"] for r in rows),
        "stud_ifc": save_ifc(out, name, model.finish()),
    }, bar_gaps_min


def csv_rows(path, rows, fields):
    """Write rows as a CSV table with fixed columns. [REF docs/source/components/ui/p25_boundary_ifc.py.md]"""
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def common(out, parts, steel, stud_faces):
    """Write the tables shared by all layouts. [REF docs/source/components/ui/p25_boundary_ifc.py.md]"""
    from components.model import p25_boundary as model

    openings = [p for p in parts if p.kind == "COUPLING"]
    bars = rev.roof_paths(parts, bridge=True)
    contacts_by_bar = bar_contacts(steel, bars)
    stats, stud_gaps = stud_layer(
        out, model.panels(), steel, bars, openings, stud_faces
    )
    for row, gap in zip(contacts_by_bar, stud_gaps, strict=True):
        row["stud_gap_bound_mm"] = round(float(min(5, gap)), 4)
        row["stud_status"] = (
            "CONTACT" if gap <= EPS else "UNDER_5_MM" if gap < 5 else "CLEAR_SCREEN"
        )
    rev.table(out / "Roof_contacts.csv", contacts_by_bar)
    internal = list(contacts(steel, steel, self_check=True))
    doors = list(opening_hits(steel, openings))
    csv_rows(
        out / "Steel_and_openings.csv",
        internal + doors,
        ["level", "steel", "kind", "other", "family"],
    )
    return dict(
        **stats,
        steel_ifc=write_model(out, "BoundarySteel", steel),
        steel_pairs=len(internal),
        opening_hits=len(doors),
        roof_bars=len(bars),
        roof_steel=sum(r["status"] == "CONTACT" for r in contacts_by_bar),
        roof_studs=int((stud_gaps <= EPS).sum()),
        roof_combined=sum(
            r["status"] == "CONTACT" or r["stud_status"] == "CONTACT"
            for r in contacts_by_bar
        ),
    )


def outside_host(steel, parts):
    """Partition each prism on all host edges, integrate uncovered volume once. [REF docs/source/components/ui/p25_boundary_ifc.py.md]"""
    hosts = np.array(
        [bounds_mm(s) for p in parts if p.kind == "WALL" for s in p.bodies]
    )
    for p in steel:
        volume = 0.0
        reach = []
        for s in p.bodies:
            box = bounds_mm(s)
            boxes = hosts[candidate(box, hosts)]
            if np.any(
                np.all(
                    (boxes[:, :3] <= box[:3] + EPS) & (boxes[:, 3:] >= box[3:] - EPS),
                    axis=1,
                )
            ):
                continue
            edges = []
            for axis in range(3):
                levels = np.r_[
                    box[axis], box[axis + 3], boxes[:, axis], boxes[:, axis + 3]
                ]
                levels = np.unique(levels.clip(box[axis], box[axis + 3]).round(5))
                edges.append(list(itertools.pairwise(levels)))
            for step in itertools.product(*edges):
                centre = np.mean(step, axis=1)
                if not np.any(
                    np.all((boxes[:, :3] <= centre) & (centre <= boxes[:, 3:]), axis=1)
                ):
                    volume += math.prod(b - a for a, b in step)
                    reach.extend(zip(*step, strict=True))
        if volume > 1.0:
            lo, hi = np.min(reach, axis=0), np.max(reach, axis=0)
            yield {
                "tag": p.key,
                "level": p.level,
                "xmin_mm": lo[0],
                "ymin_mm": lo[1],
                "zmin_mm": lo[2],
                "xmax_mm": hi[0],
                "ymax_mm": hi[1],
                "zmax_mm": hi[2],
                "outside_m3": round(volume / 1e9, 9),
            }


def closures():
    """Optional quadrants within 600 mm wall-band extents, in metres. [REF docs/source/components/ui/p25_boundary_ifc.py.md]"""
    return [
        rev.Part(
            "WALL",
            f"CAP-{x}-{y}-{level:02d}",
            level,
            "conditional corner 300x300",
            (
                rev.box(
                    (
                        x + (-0.15 if x == 6 else 0.15),
                        y + (-0.15 if y == 6 else 0.15),
                        3.8 * (level - 0.5),
                    ),
                    (0.3, 0.3, 3.8),
                ),
            ),
        )
        for x, y, level in itertools.product((6, 18), (6, 12), range(1, 26))
    ]


def closure_review(out, parts, steel):
    """Check the closing plates against walls, coupling beams and steel. [REF docs/source/components/ui/p25_boundary_ifc.py.md]"""
    caps = closures()
    walls = [p for p in parts if p.kind == "WALL"]
    headers = [p for p in parts if p.kind == "COUPLING"]
    if list(opening_hits(caps, headers)) or list(contacts(caps, walls)):
        raise ValueError("Proposed closure intersects the retained walls or opening")
    if list(outside_host(steel, walls + caps)):
        raise ValueError("Proposed closure fails to enclose the steel")
    # Count each existing rectangular concrete/steel region only once.
    hosts = [
        replace(p, kind="WALL") for p in parts + steel if p.kind not in ("FVD", "BRACE")
    ]
    net = list(outside_host(caps, hosts))
    rev.table(out / "Closure_net.csv", net)
    gross = sum(math.prod(p.bodies[0].size) for p in caps)
    overlap = sum(
        math.prod(
            np.minimum(a.bounds()[1], b.bounds()[1])
            - np.maximum(a.bounds()[0], b.bounds()[0])
        )
        for a, b in itertools.combinations([p for p in walls if p.level == 1], 2)
        if overlaps(bounds_mm(a.bodies[0]), bounds_mm(b.bodies[0]))
    )
    return {
        "closure_ifc": write_model(out, "Closure", caps),
        "closure_gross_m3": round(gross, 6),
        "wall_union_m3": round(
            sum(math.prod(p.bodies[0].size) for p in walls) - 25 * overlap, 6
        ),
        "closure_net_m3": round(sum(r["outside_m3"] for r in net), 6),
    }


def diagonal_geometry(part, frame):
    """Check the actual swept solids against one retained analytical leg.

    [REF docs/source/components/model/outrigger_layout.py.md] The source uses
    sharp-corner SHS, four full-length ribs and the unmodified tube J.
    """
    bodies = part.bodies
    props = frame["properties"]
    device = part.kind == "FVD"
    if len(bodies) != (1 if device else 8):
        raise ValueError(f"Wrong physical body count for {part.key}")
    length = 1000 * bodies[0].size[2]
    z, u = np.array([bodies[0].along, bodies[0].across])
    v = np.cross(z, u)
    basis = np.array([z, u, v])
    origin = np.mean([s.centre for s in bodies], axis=0) * 1000
    a, b = origin - z * length / 2, origin + z * length / 2
    if not np.allclose(basis @ basis.T, np.eye(3)) or length <= 0:
        raise ValueError(f"Bad leg axes on {part.key}")
    if device:
        if props.get("ribs_m") or not np.allclose(bodies[0].size[:2], [0.08, 0.08]):
            raise ValueError(f"Damper axis cannot carry SHS ribs on {part.key}")
        return a, b, ["AXIS"], ("", "", "", "")
    if (
        frame.get("brace_layout") != "Inverted V"
        or not np.allclose(frame["basis"], basis)
        or tuple(props.get("ribs_m", ())) != (0.09, 0.014)
    ):
        raise ValueError(f"Brace axes or ribs differ from R90 on {part.key}")
    expected = {}
    for sign in (-1, 1):
        label = "+" if sign > 0 else "-"
        expected[sign * 167, 0, 16, 350] = "Tube " + label + "U"
        expected[0, sign * 167, 318, 16] = "Tube " + label + "V"
        expected[sign * 220, 0, 90, 14] = "Rib " + label + "U"
        expected[0, sign * 220, 14, 90] = "Rib " + label + "V"
    A = Iu = Iv = 0.0
    labels = []
    for s in bodies:
        axial, i, j = basis @ (np.array(s.centre) * 1000 - origin)
        w, h, L = np.array(s.size) * 1000
        section = tuple(np.round([i, j, w, h], 5))
        if (
            section not in expected
            or abs(axial) > EPS
            or abs(L - length) > EPS
            or not np.allclose([s.along, s.across], basis[:2])
        ):
            raise ValueError(f"Unexpected rib or tube position on {part.key}")
        labels.append(expected.pop(section))
        A += w * h
        Iu += w * h * (h * h / 12 + j * j)
        Iv += w * h * (w * w / 12 + i * i)
    J = props["J"] * 1e12
    if not np.allclose(
        [A, Iu, Iv, J],
        [
            props["A"] * 1e6,
            props["Iy"] * 1e12,
            props["Iz"] * 1e12,
            16 * (350 - 16) ** 3,
        ],
        rtol=1e-9,
    ):
        raise ValueError(f"SHS geometry and section properties disagree on {part.key}")
    return a, b, labels, tuple(round(q, 4) for q in [A, Iu, Iv, J])


def contact_range(solid, boxes):
    """Project the prism intersection onto the brace axis in mm from end i.

    Translate a section rectangle from i to j. Separating-axis projection
    inequalities are linear in the station. The steel may be discontinuous
    between the outer limits returned over all intersecting prisms.
    [REF docs/source/components/ui/p25_boundary_ifc.py.md]"""
    z, u = np.array([solid.along, solid.across])
    v = np.cross(z, u)
    w, h, length = np.array(solid.size) * 1000
    a = np.array(solid.centre) * 1000 - z * length / 2
    axes = np.vstack([np.eye(3), z, np.cross(np.eye(3), u), np.cross(np.eye(3), v)])
    norms = np.linalg.norm(axes, axis=1)
    axes = axes[norms > 1e-9] / norms[norms > 1e-9, None]
    velocity = axes @ z
    move = abs(velocity) > 1.0e-10
    span = abs(axes @ u) * w / 2 + abs(axes @ v) * h / 2
    hits = []
    for box in boxes:
        if not hit_solid(box, solid):
            continue
        lo, hi = np.array(box[:3]), np.array(box[3:])
        width = span + abs(axes) @ ((hi - lo) / 2)
        mid = axes @ ((lo + hi) / 2 - a)
        bounds = (mid[move] + np.array([[-1], [1]]) * width[move]) / velocity[move]
        hits.append(
            (max(0, bounds.min(axis=0).max()), min(length, bounds.max(axis=0).min()))
        )
    if not hits:
        return "", ""
    return round(min(x for x, _ in hits), 3), round(max(y for _, y in hits), 3)


def diagonal_review(case, parts, steel_lookup, checks, stud_faces):
    """Report components within the existing host. Never add a second brace. [REF docs/source/components/ui/p25_boundary_ifc.py.md]"""
    layout = case.root.name
    expected = rev.selection(case)
    frames = [f for f in case.payload["frames"] if f["category"] == "BRACE"]
    lookup = {str(f["object"]): f for f in frames}
    nodes = {int(k): np.array(v) * 1000 for k, v in case.payload["nodes"].items()}
    legs = [p for p in parts if p.kind in ("BRACE", "FVD")]
    counts = Counter(p.kind for p in legs)
    if (
        len(lookup) != len(frames)
        or len(legs) != len(lookup)
        or {p.source for p in legs} != set(lookup)
        or counts["BRACE"] != int(expected["braces"])
        or counts["FVD"] != int(expected["legs"])
    ):
        raise ValueError(f"Check unique SHS and FVD assignments in {layout}")
    targets = {}
    for row in checks:
        if row["family"] in ("BRACE", "FVD"):
            targets.setdefault(row["other"], []).append(row["steel"])
    stud_bounds = np.array([e[0] for e in stud_faces])
    rows, contacts_by_piece = [], []
    seen = set()
    for p in legs:
        frame = lookup[p.source]
        a, b, labels, props = diagonal_geometry(p, frame)
        key = tuple(sorted(tuple(np.round(q, 3)) for q in [a, b]))
        if key in seen:
            raise ValueError(f"Duplicate leg axis in {layout} at {p.key}")
        seen.add(key)
        if p.kind == "BRACE" and not np.allclose(
            [a, b], [nodes[int(t)] for t in frame["nodes"]], atol=EPS, rtol=0
        ):
            raise ValueError(f"Brace work points changed on {p.key}")
        gid = rev.guid("Host_" + layout + "/" + p.key)
        targets_for_leg = targets.get(p.key, [])
        rows.append(
            {
                "layout": layout,
                "level": p.level,
                "tag": p.key,
                "global_id": gid,
                "kind": p.kind,
                "section": p.section,
                "xi_mm": round(a[0], 3),
                "yi_mm": round(a[1], 3),
                "zi_mm": round(a[2], 3),
                "xj_mm": round(b[0], 3),
                "yj_mm": round(b[1], 3),
                "zj_mm": round(b[2], 3),
                "A_mm2": props[0],
                "Iu_mm4": props[1],
                "Iv_mm4": props[2],
                "J_mm4": props[3],
                "steel_pairs": len(targets_for_leg),
            }
        )
        for s, label in zip(p.bodies, labels, strict=True):
            cx, cy, cz = np.round(np.array(s.centre) * 1000, 3)
            steel_hits = [
                spec
                for spec in targets_for_leg
                if any(hit_solid(box, s) for box in steel_lookup[spec])
            ]
            webs = [tag for tag in steel_hits if tag.startswith("WEB-")]
            first, last = contact_range(
                s, [box for tag in steel_hits for box in steel_lookup[tag]]
            )
            wf, wl = contact_range(
                s, [box for tag in webs for box in steel_lookup[tag]]
            )
            studs = []
            bound = bounds_mm(s)
            for n in candidate(bound, stud_bounds):
                _, tag, boxes = stud_faces[n]
                for idx in candidate(bound, boxes):
                    if hit_solid(boxes[idx], s):
                        studs.append(f"{tag}/{idx+1}")
            contacts_by_piece.append(
                {
                    "layout": layout,
                    "level": p.level,
                    "tag": p.key,
                    "component": label,
                    "cx_mm": cx,
                    "cy_mm": cy,
                    "cz_mm": cz,
                    "steel": " | ".join(steel_hits),
                    "first_mm": first,
                    "last_mm": last,
                    "web_first_mm": wf,
                    "web_last_mm": wl,
                    "stud_envelopes": " | ".join(studs),
                }
            )
    stats = {
        "steel_legs": counts["BRACE"],
        "fvd_axes": counts["FVD"],
        "ribs": 4 * counts["BRACE"],
        "rib_web_hits": sum(
            1
            for c in contacts_by_piece
            if c["component"].startswith("Rib") and c["web_first_mm"] != ""
        ),
        "rib_hits": sum(
            1
            for c in contacts_by_piece
            if c["component"].startswith("Rib") and c["steel"]
        ),
        "tube_hits": len(
            {
                c["tag"]
                for c in contacts_by_piece
                if c["component"].startswith("Tube") and c["steel"]
            }
        ),
        "stud_hits": len({c["tag"] for c in contacts_by_piece if c["stud_envelopes"]}),
    }
    return rows, contacts_by_piece, stats


TRIAL_CUT_MM = 850.0  # Round above gross wall-band reach. Fit trial only.


def cut_leg(part, i_mm, j_mm):
    """Shorten the coordination solids. Leave the saved work points intact. [REF docs/source/components/ui/p25_boundary_ifc.py.md]"""
    if part.kind != "BRACE" or min(i_mm, j_mm) < 0:
        raise ValueError("Only steel braces may have end cuts")
    bodies = []
    for s in part.bodies:
        w, h, length = s.size
        remaining = length - (i_mm + j_mm) / 1000
        if remaining <= 0:
            raise ValueError(f"End cuts exceed brace length on {part.key}")
        centre = np.array(s.centre) + np.array(s.along) * (i_mm - j_mm) / 2000
        bodies.append(replace(s, centre=tuple(centre), size=(w, h, remaining)))
    return replace(
        part,
        bodies=tuple(bodies),
        section=f"{part.section} trial cuts {i_mm:g}/{j_mm:g} mm",
    )


def end_trial(out, layout, parts, steel, legs, pieces):
    """Use a single square cut at each affected SHS end. No device changes. [REF docs/source/components/ui/p25_boundary_ifc.py.md]"""
    affected = {}
    per_leg = {}
    for p in pieces:
        per_leg.setdefault(p["tag"], []).append(p)
    host_name = "EndTrial_" + layout
    for row in legs:
        tag = row["tag"]
        length = math.dist(
            [float(row["xi_mm"]), float(row["yi_mm"]), float(row["zi_mm"])],
            [float(row["xj_mm"]), float(row["yj_mm"]), float(row["zj_mm"])],
        )
        for family in ("tube", "rib", "web", "axis", "steel"):
            limits = [0.0, 0.0]
            for p in per_leg[tag]:
                if family not in ("steel", "web") and not p[
                    "component"
                ].lower().startswith(family):
                    continue
                prefix = "web_" if family == "web" else ""
                lo, hi = p[prefix + "first_mm"], p[prefix + "last_mm"]
                if lo == "":
                    continue
                lo, hi = float(lo), float(hi)
                if lo <= length / 2 <= hi:
                    raise ValueError(f"Midspan interference on {tag}")
                if hi < length / 2:
                    limits[0] = max(limits[0], hi)
                else:
                    limits[1] = max(limits[1], length - lo)
            row[f"{family}_i_mm"], row[f"{family}_j_mm"] = (round(v, 3) for v in limits)
        cuts = tuple(
            TRIAL_CUT_MM if row["kind"] == "BRACE" and row[f"steel_{e}_mm"] else 0.0
            for e in ("i", "j")
        )
        row["trial_i_mm"], row["trial_j_mm"] = cuts
        row["trial_global_id"] = ""
        if any(cuts):
            affected[tag] = cuts
            row["trial_global_id"] = rev.guid(host_name + "/" + tag)
    if not affected:
        return {"trial_cuts": 0, "trial_ifc": ""}
    proposed = [cut_leg(p, *affected[p.key]) if p.key in affected else p for p in parts]
    changed = [p for p in proposed if p.key in affected]
    targets = steel + [p for p in parts if p.kind == "WALL"] + closures()
    remaining = list(contacts(targets, changed))
    if len(changed) != len(affected) or remaining:
        raise ValueError(f"Recheck proposed cuts {layout} {remaining[:4]}")
    return {
        "trial_cuts": len(affected),
        "trial_ifc": write_model(out, host_name, proposed),
    }


def generate(root, *, study="Boundary25"):
    """Write optional links without changing R90 or its earlier IFC files. [REF docs/source/components/ui/p25_boundary_ifc.py.md]"""
    from components.model import p25_boundary as model

    root = Path(root).resolve()
    if not study.startswith("Boundary25") or Path(study).name != study:
        raise ValueError("Invalid boundary study")
    out = rev.reports_root(root / "M0") / rev.TOGETHER / study / "IFC"
    out.mkdir(parents=True, exist_ok=True)
    steel = steel_parts(model.members())
    steel_lookup = {p.key: [bounds_mm(s) for s in p.bodies] for p in steel}
    stud_faces, leg_rows, piece_rows = [], [], []
    rows = []
    for i in range(7):
        name = f"M{i}"
        case = rev.load_case(root / name)
        raw = list(rev.members(case))
        parts = list(base_parts(raw))
        if i == 0:
            signature = rev.core_signature(raw)
            shared = common(out, parts, steel, stud_faces)
            shared.update(closure_review(out, parts, steel))
            outside = list(outside_host(steel, parts))
            csv_rows(
                out / "Outside_hosts.csv",
                outside,
                [
                    "tag",
                    "level",
                    "xmin_mm",
                    "ymin_mm",
                    "zmin_mm",
                    "xmax_mm",
                    "ymax_mm",
                    "zmax_mm",
                    "outside_m3",
                ],
            )
            shared["outside_m3"] = round(sum(v["outside_m3"] for v in outside), 6)
            shared["outside_members"] = len(outside)
            print(shared, flush=True)
            shared["roof_ifc"] = save_ifc(
                out,
                "BridgeBars",
                rev.roof_overlay(rev.roof_paths(parts, bridge=True), bridge=True),
            )
        elif rev.core_signature(raw) != signature:
            raise ValueError("Cannot share boundary steel across distinct cores")
        checks = list(contacts(steel, parts))
        legs, pieces, counts_by_leg = diagonal_review(
            case, parts, steel_lookup, checks, stud_faces
        )
        counts_by_leg.update(end_trial(out, name, parts, steel, legs, pieces))
        leg_rows.extend(legs)
        piece_rows.extend(pieces)
        counts = Counter(c["family"] for c in checks)
        rev.table(out / f"{name}_interfaces.csv", checks)
        stats = {
            kind: counts[kind]
            for kind in ("COLUMN", "BEAM", "SLAB", "WALL", "BRACE", "FVD", "COUPLING")
        }
        host = write_model(out, "Host_" + name, parts)
        print(name, stats, counts_by_leg, flush=True)
        rows.append(
            dict(
                layout=name,
                **stats,
                **counts_by_leg,
                **shared,
                model=case.model_sha256,
                config=case.config_sha256,
                host_ifc=host,
            )
        )
    rev.table(out / "Legs.csv", leg_rows)
    rev.table(out / "Leg_components.csv", piece_rows)
    rev.table(out / "Manifest.csv", rows)
    return index(out, rows)


def index(out, rows):
    """Independent local report. Each host links to the same verified core. [REF docs/source/components/ui/p25_boundary_ifc.py.md]"""
    data = rows[0]
    links = []
    trials = []
    diagonals = []
    for r in rows:
        m = r["layout"]
        if r["trial_ifc"]:
            trials.append(
                f'<a href="R90_EndTrial_{m}_P25.ifc">{m} alternate host ({r["trial_cuts"]} cuts)</a>'
            )
        diagonals.append(
            f"""<tr><td>{m}</td><td>{r['steel_legs']}</td><td>{r['ribs']}</td>
        <td>{r['fvd_axes']}</td><td>{r['tube_hits']}</td><td>{r['rib_hits']}</td>
        <td>{r['rib_web_hits']}</td><td>{r['stud_hits']}</td></tr>"""
        )
        links.append(
            f"""<tr><td><a href="R90_Host_{m}_P25.ifc">{m} host</a></td>
        <td>{r['COLUMN']}</td><td>{r['BEAM']}</td><td>{r['COUPLING']}</td>
        <td>{r['SLAB']}</td><td>{r['BRACE']}</td><td>{r['FVD']}</td>
        <td><a href="{m}_interfaces.csv">Pairs</a> · <a href="Host_{m}_tags.csv">Tags</a></td></tr>"""
        )
    page = out / "index.html"
    page.write_text(
        """<!doctype html><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Fixed openings · embedded steel coordination</title>
<style>body{font:16px/1.55 Segoe UI,sans-serif;color:#15324b;margin:3% auto;padding:0 18px;max-width:1080px}
h1,h2{line-height:1.2}h2{margin-top:1.5em}table{border-collapse:collapse;width:100%}
td,th{padding:8px 11px;border-bottom:1px solid #cbd8e1;text-align:left}th{color:white;background:#173751}
a{color:#045783}aside{padding:14px;background:#fff2db;border-left:4px solid #a85619}
section{overflow-x:auto}svg{width:260px;max-width:95%;float:right;margin:0 20px 16px}
footer{clear:both;padding:16px 0;border-top:1px solid #abc}</style>
<h1>Fixed openings · 25 mm plate and embedded steel</h1>
<p>In Revit use <b>Insert → Link IFC → Auto – IFC Origin to Internal Origin</b>. Link one host and
the two shared steel and stud layers. Hide older R90 links. Set a section box around the core.
The optional roof bars illustrate an earlier scheme that needs redesign.</p>
<p><a href="R90_BoundarySteel_P25.ifc">Embedded steel and clear plates</a> ·
<a href="R90_BoundaryStuds_P25.ifc">Stud layer</a> ·
<a href="R90_BridgeBars_P25.ifc">Previous roof bars for conflict review</a></p>
<section><table><thead><tr><th>Layout</th><th>Columns</th><th>Beams</th><th>Headers</th>
<th>Slabs</th><th>Braces</th><th>FVD axes</th><th>Audit</th></tr></thead><tbody>"""
        + "".join(links)
        + """</tbody></table></section>
<p>Entries count intersecting <b>pairs</b> of embedded steel objects and existing members.
A beam, slab or wall overlap can indicate intentional concrete embedment. Check brace cuts,
gussets, pin offsets and clearances separately. Damper axes are symbolic. No travel envelope is supplied.</p>
<h2>Brace ribs and damper locations</h2>
<svg viewBox="-350 -350 700 700" role="img" aria-label="Section with four exterior centre ribs">
<path fill="#133754" fill-rule="evenodd" d="M-175 -175h350v350h-350Z M-159 -159h318v318h-318Z"/>
<path fill="#bb4f10" d="M-7 -265h14v90h-14Z M-7 175h14v90h-14Z M175 -7h90v14h-90Z M-265 -7h90v14h-90Z"/>
<g text-anchor="middle" font-size="39" fill="#15324b"><text x="0" y="-285">+V</text>
<text x="0" y="310">−V</text><text x="305" y="12">+U</text><text x="-305" y="12">−U</text>
<text x="0" y="-18">SHS 350</text><text x="0" y="42">t = 16 mm</text></g></svg>
<p>Each steel leg is already in its host IFC. Four 90 × 14 mm longitudinal ribs start at
the centre of each outside tube face. Their centroids lie 220 mm from the brace axis,
with a 530 mm overall tip span. The model extends the ribs between analytical work points.
Damper locations carry only an 80 mm square axis marker.</p>
<p><a href="Legs.csv">Work points, IFC IDs and properties</a> ·
<a href="Leg_components.csv">Tube and rib centres, steel tags and stud envelopes</a>.
U is the horizontal transverse direction. V is the brace axis crossed with U.</p>
<section style="clear:both"><table><thead><tr><th>Layout</th><th>Steel legs</th><th>Ribs</th>
<th>FVD axes</th><th>Tubes hitting steel</th><th>Ribs hitting steel</th>
<th>Of those, ribs at webs</th><th>Legs or axes at stud envelopes</th></tr></thead><tbody>"""
        + "".join(diagonals)
        + f"""</tbody></table></section>
<p>Counts refer to distinct tubes, ribs or work lines. A rib and its tube can both contact the same
vertical boundary. The four columns ending in <i>first_mm</i> and <i>last_mm</i> in the component table
bound the contact zones from work point i, for all steel and for web plates alone.
They may span gaps between steel pieces. Resolve end cuts and load transfer before use.
The stud test encloses the full projection in a 32 mm square box.</p>
<h3>Optional steel end cuts</h3>
<p>{' · '.join(trials)}</p>
<aside>Replace the selected host when viewing this trial. Never link both hosts at once.
Only steel legs meeting the core have a {TRIAL_CUT_MM:g} mm end cut from the affected work point.
The clipped legs clear the modelled boundary steel, concrete walls and corner closures.
<a href="Legs.csv">End setbacks by leg</a> give geometric interference limits, before fabrication allowance.
The trial leaves a gap for an unresolved gusset and load path. It has no effect on the saved model.
Check end restraint, force transfer, welds, anchors, changed section length and stiffness separately.
Damper axes remain symbolic and unchanged.</aside>
<h2>Shared steel and roof conflicts</h2>
<aside>Of {data['roof_bars']} straight bar segments from the earlier two-leaf detail,
<b>{data['roof_combined']} need review</b> for possible contact with the new steel or studs.
The steel count is {data['roof_steel']} and the stud count is {data['roof_studs']}.
A bar can occur in both. <a href="Roof_contacts.csv">Bar identifiers and gaps</a></aside>
<p>The steel layer replaces the full-height plates with 850 clear webs, 500 vertical and 867 horizontal
boundary pieces. The geometry screen found {data['steel_pairs']} overlapping steel pairs,
{data['opening_hits']} steel intrusions into the 100 reserved openings, and
{data['stud_steel_or_opening']} possible contacts with steel or openings from {int(data['studs']):,} studs.
<a href="Steel_and_openings.csv">Steel and openings</a> ·
<a href="BoundarySteel_tags.csv">Steel tags</a> · <a href="Stud_faces.csv">Stud faces</a></p>
<h2>Exterior corner detail</h2>
<svg viewBox="-340 -340 840 840" role="img" aria-label="Nominal corner wall terminations and steel box in plan">
<path fill="#ccdce6" d="M0 -300H500V300H300V500H-300V0H0Z"/>
<path fill="#ffd2a5" stroke="#b94e13" stroke-width="5" stroke-dasharray="16 10" d="M-300 -300H0V0H-300Z"/>
<rect x="-205" y="-205" width="410" height="410" stroke="#173751" stroke-width="40" fill="none"/>
<text x="-160" y="-70" font-size="44" fill="#8f4109">225</text>
<path d="M0 -300V500M-300 0H500" fill="none" stroke="#183853" stroke-width="3" stroke-dasharray="20 8"/>
</svg>
<p>At four exterior corners the rectangular wall envelopes end at their centrelines. The orange square
shows a possible closure zone for review. A 225 × 225 mm quadrant of
each 450 mm box extends beyond those envelopes. The steel strips outside the host total
<b>{float(data['outside_m3']):.6f} m³</b> across {data['outside_members']} vertical pieces per layout.
<a href="R90_Closure_P25.ifc">Optional 300 × 300 mm closure layer</a> fills four corner quadrants inside
the outer wall-band limits. This provides 75 mm to the outside box face before allowing for reinforcement.
The gross wall union is {float(data['wall_union_m3']):.3f} m³ before closure.
The closure adds {float(data['closure_gross_m3']):.3f} m³ gross and {float(data['closure_net_m3']):.6f} m³
after deducting the union of represented rectangular concrete and steel solids.
<a href="Closure_net.csv">Net by piece</a>. Brace connections, ties and bars are excluded.
No analysis or mass update is implied. Confirm the physical corner closure and cover before use.
<a href="Outside_hosts.csv">Coordinates and volumes</a></p>
<footer>Research geometry only. No member approval, nonlinear performance or construction clearance is implied.
<a href="Manifest.csv">Model fingerprints</a></footer>""",
        encoding="utf-8",
    )
    return page


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    print(generate(parser.parse_args().root))
