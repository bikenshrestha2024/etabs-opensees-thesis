"""Revit IFC2x3 coordination exports from verified Common480 R90 layouts, in metres.
[REF docs/source/components/ui/r90_revit.py.md]
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import itertools
import json
import math
import re
import uuid
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from components.model.damper_hosts import review_path
from components.model.lintel_beam_hinge import lintel_beam_hinge_plan
from components.model.support_case_contract import PROJECT_PRIMARY_32
from components.sections.retained_fvd import selection
from components.shared.file_hashing import sha256_file
from components.ui.opensees_studio_case import load_case
from components.validation.report_folder import TOGETHER, reports_root

TYPES = {
    "BEAM": "IFCBEAM",
    "COLUMN": "IFCCOLUMN",
    "BRACE": "IFCMEMBER",
    "FVD": "IFCBUILDINGELEMENTPROXY",
    "COUPLING": "IFCBEAM",
    "SLAB": "IFCSLAB",
    "WALL": "IFCWALL",
    "PLATE": "IFCPLATE",
}
COLOUR = {
    "BEAM": (0.35, 0.54, 0.7),
    "COLUMN": (0.26, 0.4, 0.54),
    "WALL": (0.57, 0.67, 0.74),
    "SLAB": (0.78, 0.84, 0.86),
    "FVD": (0.94, 0.51, 0.06),
    "COUPLING": (0.58, 0.28, 0.78),
    "BRACE": (0.06, 0.55, 0.48),
    "PLATE": (0.81, 0.16, 0.13),
}
X = (1.0, 0.0, 0.0)
Z = (0.0, 0.0, 1.0)
ZERO = (0.0, 0.0, 0.0)


@dataclass(frozen=True)
class Solid:
    """Rectangular solid with its centre, size and axes, in metres. [REF docs/source/components/ui/r90_revit.py.md]"""
    centre: tuple
    size: tuple
    along: tuple = Z
    across: tuple = X

    def bounds(self):
        axes = np.array([self.across, np.cross(self.along, self.across), self.along])
        half = np.asarray(self.size) @ np.abs(axes) / 2
        return self.centre - half, self.centre + half


def box(centre, size):
    """Solid parallel to the global axes. [REF docs/source/components/ui/r90_revit.py.md]"""
    return Solid(tuple(centre), tuple(size))


@dataclass(frozen=True)
class Part:
    """One building element of the coordination model. [REF docs/source/components/ui/r90_revit.py.md]"""
    kind: str
    key: str
    level: int
    section: str
    bodies: tuple
    source: str = ""

    def bounds(self):
        lo, hi = zip(*(s.bounds() for s in self.bodies), strict=True)
        return np.min(lo, axis=0), np.max(hi, axis=0)


def guid(key):
    """Compressed IFC GlobalId, stable by scheme, layout and source identity. [REF docs/source/components/ui/r90_revit.py.md]"""
    value = uuid.uuid5(uuid.NAMESPACE_URL, "urn:r90:plate25:" + key).int
    alphabet = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_$"
    return "".join(alphabet[(value >> i) & 63] for i in range(126, -1, -6))


def quoted(s):
    """Text in the quotes of a STEP file. [REF docs/source/components/ui/r90_revit.py.md]"""
    return "'" + s.replace("'", "''") + "'"


def real(x):
    """Finite number in STEP form. [REF docs/source/components/ui/r90_revit.py.md]"""
    if not math.isfinite(x):
        raise ValueError("Non-finite geometry")
    return f"{x:.10f}".rstrip("0")


def listing(refs):
    """List of references in STEP form. [REF docs/source/components/ui/r90_revit.py.md]"""
    return "(" + ",".join(refs) + ")"


class Ifc:
    """Small STEP writer for the Revit 2027 IFC2X3_TC1 schema.
    [REF docs/validation/R90_REVIT.md]
    """

    def entity(self, kind, *args):
        ref = f"#{len(self.lines) + 1}"
        self.lines.append(f"{ref}={kind}{listing(args)};")
        return ref

    def rooted(self, kind, key, name, *args):
        return self.entity(
            kind,
            quoted(guid(self.layout + "/" + key)),
            self.owner,
            quoted(name),
            "$",
            *args,
        )

    def axis(self, centre=ZERO, z=Z, x=X):
        def vector(kind, values):
            return self.entity(kind, listing(real(q) for q in values))

        return self.entity(
            "IFCAXIS2PLACEMENT3D",
            vector("IFCCARTESIANPOINT", centre),
            vector("IFCDIRECTION", z),
            vector("IFCDIRECTION", x),
        )

    def __init__(self, layout):
        self.layout = layout
        self.lines = []
        self.now = dt.datetime.now(dt.UTC)
        p = self.entity("IFCPERSON", "$", "'Research'", "$", "$", "$", "$", "$", "$")
        company = self.entity("IFCORGANIZATION", "$", "'R90'", "$", "$", "$")
        actor = self.entity("IFCPERSONANDORGANIZATION", p, company, "$")
        app = self.entity(
            "IFCAPPLICATION", company, "'1.0'", "'OpenSees R90 geometry'", "'R90'"
        )
        self.owner = self.entity(
            "IFCOWNERHISTORY",
            actor,
            app,
            "$",
            ".ADDED.",
            "$",
            "$",
            "$",
            str(int(self.now.timestamp())),
        )
        zero = self.axis()
        self.world = self.entity(
            "IFCGEOMETRICREPRESENTATIONCONTEXT", "$", "'Model'", "3", "1.E-6", zero, "$"
        )
        self.profile_axis = self.entity(
            "IFCAXIS2PLACEMENT2D", self.entity("IFCCARTESIANPOINT", "(0.,0.)"), "$"
        )
        self.up = self.entity("IFCDIRECTION", "(0.,0.,1.)")
        units = [
            self.entity("IFCSIUNIT", "*", "." + k + "UNIT.", "$", "." + v + ".")
            for k, v in (
                ("LENGTH", "METRE"),
                ("AREA", "SQUARE_METRE"),
                ("VOLUME", "CUBIC_METRE"),
                ("PLANEANGLE", "RADIAN"),
            )
        ]
        project = self.rooted(
            "IFCPROJECT",
            "project",
            "R90 " + layout,
            "$",
            "$",
            "$",
            listing([self.world]),
            self.entity("IFCUNITASSIGNMENT", listing(units)),
        )
        placement = self.entity("IFCLOCALPLACEMENT", "$", zero)
        site = self.rooted(
            "IFCSITE",
            "site",
            "Local axes",
            "$",
            placement,
            "$",
            "$",
            ".ELEMENT.",
            "$",
            "$",
            "$",
            "$",
            "$",
        )
        base = self.entity("IFCLOCALPLACEMENT", placement, zero)
        self.building = self.rooted(
            "IFCBUILDING",
            "building",
            layout,
            "$",
            base,
            "$",
            "$",
            ".ELEMENT.",
            "$",
            "$",
            "$",
        )
        self.levels = {}
        self.contents = defaultdict(list)
        self.keys = set()
        self.styles = {}
        for kind, rgb in COLOUR.items():
            col = self.entity("IFCCOLOURRGB", "$", *(real(q) for q in rgb))
            shade = self.entity("IFCSURFACESTYLESHADING", col)
            style = self.entity(
                "IFCSURFACESTYLE", quoted(kind), ".BOTH.", listing([shade])
            )
            self.styles[kind] = listing(
                [self.entity("IFCPRESENTATIONSTYLEASSIGNMENT", listing([style]))]
            )
        for lev in range(1, 26):
            z = (lev - 1) * 3.8
            pos = self.entity("IFCLOCALPLACEMENT", base, self.axis((0, 0, z)))
            floor = self.rooted(
                "IFCBUILDINGSTOREY",
                f"L{lev}",
                f"Storey {lev:02d}",
                "$",
                pos,
                "$",
                "$",
                ".ELEMENT.",
                real(z),
            )
            self.levels[lev] = (floor, pos)
        for parent, children in [
            (project, [site]),
            (site, [self.building]),
            (self.building, [i[0] for i in self.levels.values()]),
        ]:
            self.rooted(
                "IFCRELAGGREGATES",
                "parent" + parent,
                "Decomposition",
                parent,
                listing(children),
            )

    def add(self, part):
        if part.key in self.keys:
            raise ValueError(f"Repeated physical key {part.key}")
        self.keys.add(part.key)
        kind = part.kind
        bodies = []
        for s in part.bodies:
            w, h, length = s.size
            if min(w, h, length) <= 0 or abs(np.dot(s.along, s.across)) > 1e-6:
                raise ValueError("Invalid extrusion")
            origin = (
                np.asarray(s.centre)
                - np.asarray(s.along) * length / 2
                - [0, 0, 3.8 * (part.level - 1)]
            )
            pos = self.axis(origin, s.along, s.across)
            profile = self.entity(
                "IFCRECTANGLEPROFILEDEF",
                ".AREA.",
                "$",
                self.profile_axis,
                real(w),
                real(h),
            )
            solid = self.entity(
                "IFCEXTRUDEDAREASOLID", profile, pos, self.up, real(length)
            )
            self.entity("IFCSTYLEDITEM", solid, self.styles[kind], "$")
            bodies.append(solid)
        representation = self.entity(
            "IFCSHAPEREPRESENTATION",
            self.world,
            "'Body'",
            "'SweptSolid'",
            listing(bodies),
        )
        shape = self.entity(
            "IFCPRODUCTDEFINITIONSHAPE", "$", "$", listing([representation])
        )
        extra = {"SLAB": [".FLOOR."], "FVD": [".ELEMENT."]}.get(kind, [])
        frame = self.entity(
            "IFCLOCALPLACEMENT", self.levels[part.level][1], self.axis()
        )
        ref = self.rooted(
            TYPES[kind],
            part.key,
            part.key + " " + part.section,
            quoted(kind),
            frame,
            shape,
            quoted(part.key),
            *extra,
        )
        self.contents[part.level].append(ref)
        return guid(self.layout + "/" + part.key)

    def finish(self):
        for level, refs in sorted(self.contents.items()):
            self.rooted(
                "IFCRELCONTAINEDINSPATIALSTRUCTURE",
                f"Storey{level}",
                f"Members {level}",
                listing(refs),
                self.levels[level][0],
            )
        name = f"R90_{self.layout}_P25.ifc"
        stamp = self.now.strftime("%Y-%m-%dT%H:%M:%S")
        return (
            "ISO-10303-21;\nHEADER;\nFILE_DESCRIPTION(('ViewDefinition [CoordinationView]'),'2;1');\n"
            f"FILE_NAME('{name}','{stamp}',('R90'),('Research'),'R90','OpenSees geometry','');\n"
            "FILE_SCHEMA(('IFC2X3'));\nENDSEC;\nDATA;\n"
            + "\n".join(self.lines)
            + "\nENDSEC;\nEND-ISO-10303-21;\n"
        )


def merge_frames(parts, nodes):
    """Collapse the analytical segmentation of one frame object, preserving its orientation. [REF docs/source/components/ui/r90_revit.py.md]"""
    spans = sorted(parts, key=lambda s: s["start"])
    if any(
        a["nodes"][1] != b["nodes"][0]
        or not math.isclose(a["end"], b["start"], abs_tol=1e-6)
        for a, b in itertools.pairwise(spans)
    ):
        raise ValueError("Disconnected frame object")
    p, q = nodes[spans[0]["nodes"][0]], nodes[spans[-1]["nodes"][1]]
    if not math.isclose(math.dist(p, q), sum(x["length"] for x in spans), abs_tol=1e-6):
        raise ValueError("Nonlinear frame path")
    return p, q


def brace_bodies(a, b, across, device):
    """Four tube walls and four external ribs in metres. Damper proxy is schematic only. [REF docs/source/components/ui/r90_revit.py.md]"""
    centre = (a + b) / 2
    length = math.dist(a, b)
    z = (b - a) / length
    y = np.cross(z, across)

    def body(i, j, w, h):
        return Solid(
            tuple(centre + i * across + j * y), (w, h, length), tuple(z), tuple(across)
        )

    if device:
        return (body(0, 0, 0.08, 0.08),)
    shapes = []
    for side in [-1, 1]:
        shapes.extend(
            [
                body(side * 0.167, 0, 0.016, 0.350),
                body(0, side * 0.167, 0.318, 0.016),
                body(side * 0.220, 0, 0.09, 0.014),
                body(0, side * 0.220, 0.014, 0.09),
            ]
        )
    return tuple(shapes)


def members(case):
    """Building elements of one saved layout. [REF docs/source/components/ui/r90_revit.py.md]"""
    selected = selection(case)
    if not selected:
        raise ValueError("Verified retained R90 saved layout required")
    model = case.payload
    nodes = {int(k): np.array(v, dtype=float) for k, v in model["nodes"].items()}
    devices = {}
    if int(selected["legs"]):
        review = json.loads(review_path(case.root, case.model_sha256).read_bytes())
        for x in review["proposed"]:
            devices[str(x["source_frame"])] = [x["node_i"], x["node_j"]]
    objs = defaultdict(list)
    for f in model["frames"]:
        objs[str(f["object"])].append(f)
    for oid, group in objs.items():
        f = group[0]
        kind = f["category"]
        a, b = merge_frames(group, nodes)
        width, depth = f["physical_width_m"], f["physical_depth_m"]
        if kind == "BRACE":
            if oid in devices:
                kind = "FVD"
                a, b = (nodes[int(n)] for n in devices[oid])
            z = (b - a) / math.dist(a, b)
            transverse = np.cross(Z, z)
            transverse /= np.linalg.norm(transverse)
            bodies = brace_bodies(a, b, transverse, kind == "FVD")
            section = (
                "Cd5200 alpha0.4 AXIS ONLY"
                if kind == "FVD"
                else "SHS350x350x16 4 ribs 90x14"
            )
        else:
            section = f["properties"]["section"]
            if kind == "COLUMN":
                bodies = (box((a + b) / 2, (width, depth, math.dist(a, b))),)
            elif kind == "BEAM":
                x, y, z = np.abs(a - b)
                if abs(z) > 1e-6 or min(x, y) > 1e-6:
                    raise ValueError("Unexpected beam orientation")
                bodies = (
                    box(
                        (a + b) / 2 - [0, 0, depth / 2],
                        (x if x > 1e-6 else width, y if y > 1e-6 else width, depth),
                    ),
                )
            else:
                raise ValueError(f"Unknown frame category {kind}")
        yield Part(kind, "F" + oid, round(max(a[2], b[2]) / 3.8), section, bodies, oid)
    headers = lintel_beam_hinge_plan(model, "TBI", with_demand=False)
    groups = defaultdict(list)
    for panel in model["shells"]:
        groups[str(panel["object"])].append(panel)
    walls = defaultdict(list)
    for oid, quad in groups.items():
        xyz = np.array([nodes[int(t)] for q in quad for t in q["nodes"]])
        lo, hi = xyz.min(axis=0), xyz.max(axis=0)
        d = hi - lo
        if not math.isclose(
            np.prod(sorted(d)[1:]), sum(q["area"] for q in quad), abs_tol=1e-5
        ):
            raise ValueError(f"Nonrectangular mesh object {oid}")
        centre = (lo + hi) / 2
        level = round(hi[2] / 3.8)
        if oid in headers:
            p = headers[oid]
            if not np.allclose(d, [p["ln_m"], 0, p["depth_m"]]):
                raise ValueError("Check coupling beam geometry")
            yield Part(
                "COUPLING",
                "CB" + oid,
                level,
                "600x1500",
                (box(centre, (d[0], p["tw_m"], d[2])),),
                oid,
            )
        elif quad[0]["category"] == "FLOOR":
            t = quad[0]["properties"]["thickness"]
            yield Part(
                "SLAB",
                "S" + oid,
                level,
                "140",
                (box(centre - [0, 0, t / 2], (d[0], d[1], t)),),
                oid,
            )
        else:
            normal = 0 if d[0] < 1e-6 else 1
            if not math.isclose(d[2], 3.8, abs_tol=1e-6):
                raise ValueError("Unexpected storey height")
            walls[level, normal, round(centre[normal], 4)].append((lo, hi, oid))

    # On each wall line merge adjacent source objects into contiguous piers.
    for (level, normal, line), items in sorted(walls.items()):
        axis = 1 - normal
        runs = []
        for lo, hi, oid in sorted(items, key=lambda v: v[0][axis]):
            if runs and abs(runs[-1][1][axis] - lo[axis]) < 1e-6:
                runs[-1][1] = hi
                runs[-1][2].append(oid)
            else:
                runs.append([lo, hi, [oid]])
        for lo, hi, oids in runs:
            centre = (lo + hi) / 2
            size = hi - lo
            code = f"{level:02d}-{'XY'[axis]}{line:g}-{lo[axis]:g}"
            source = "/".join(oids)
            size[normal] = 0.025
            yield Part(
                "PLATE", "P" + code, level, "Steel 25 mm", (box(centre, size),), source
            )
            size[normal] = (0.600 - 0.025) / 2
            offset = np.eye(3)[normal] * (0.600 + 0.025) / 4
            yield Part(
                "WALL",
                "W" + code,
                level,
                "600 incl centre plate",
                tuple(box(centre + s * offset, size) for s in [-1, 1]),
                source,
            )


def conflicts(parts):
    """Report coincident plate envelopes and members encroaching on reserved wall openings. [REF docs/source/components/ui/r90_revit.py.md]"""
    for level in sorted({p.level for p in parts}):
        items = [(p, *p.bounds()) for p in parts if p.level == level]
        plates = [v for v in items if v[0].kind == "PLATE"]
        for (p, a, b), (q, c, d) in itertools.combinations(plates, 2):
            if np.min(np.minimum(b, d) - np.maximum(a, c)) > 1e-6:
                yield {
                    "level": level,
                    "scope": "PLATE_JUNCTION",
                    "first": p.key,
                    "second": q.key,
                    "action": "Review shared corner or T weld and continuity",
                }
        for header, lo, _ in items:
            if header.kind != "COUPLING":
                continue
            low, high = header.bounds()
            low[2] = (level - 1) * 3.8
            high[2] = lo[2]
            for p, a, b in items:
                if p.kind == "COUPLING":
                    continue
                if np.min(np.minimum(high, b) - np.maximum(low, a)) > 1e-6:
                    yield {
                        "level": level,
                        "scope": "OPENING_ENVELOPE",
                        "first": header.key,
                        "second": p.key,
                        "action": "Review opening intrusion, bounding envelope only",
                    }


def table(path, rows):
    """Write rows as CSV. [REF docs/source/components/ui/r90_revit.py.md]"""
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        out = csv.DictWriter(stream, fieldnames=list(rows[0]))
        out.writeheader()
        out.writerows(rows)


def export(case, out):
    """Write the coordination file of one layout and count its elements. [REF docs/source/components/ui/r90_revit.py.md]"""
    name = case.root.name
    selected = selection(case)
    parts = list(members(case))
    counts = Counter(p.kind for p in parts)
    if counts != Counter(
        {
            "COLUMN": 450,
            "BEAM": 750,
            "BRACE": int(selected["braces"]),
            "FVD": int(selected["legs"]),
            "SLAB": 350,
            "WALL": 225,
            "PLATE": 225,
            "COUPLING": 100,
        }
    ):
        raise ValueError(f"Check physical inventory {counts}")
    volume = sum(math.prod(p.bodies[0].size) for p in parts if p.kind == "PLATE")
    if not math.isclose(volume, 80.75, abs_tol=1e-5):
        raise ValueError("Incorrect nominal volume")
    model = Ifc(name)
    catalogue = []
    for p in parts:
        key = model.add(p)
        catalogue.append(
            {
                "global_id": key,
                "tag": p.key,
                "family": p.kind,
                "storey": p.level,
                "detail": p.section,
                "source_objects": p.source,
            }
        )
    issues = list(conflicts(parts))
    if sum(x["scope"] == "PLATE_JUNCTION" for x in issues) != 150:
        raise ValueError("Check plate junction count")
    text = model.finish()
    if set(re.findall(r"#\d+", text)) != set(re.findall(r"#\d+(?==)", text)):
        raise ValueError("Broken STEP reference")
    ifc = out / f"R90_{name}_P25.ifc"
    ifc.write_text(text, encoding="ascii")
    table(out / f"{name}_objects.csv", catalogue)
    table(out / f"{name}_coordination.csv", issues)
    points = []
    for tag in PROJECT_PRIMARY_32:
        k = str(tag)
        x, y, z = case.payload["nodes"][k]
        if abs(z) > 1e-6 or k not in case.payload["supports"]:
            raise ValueError("Unverified support location")
        points.append({"tag": tag, "x_m": x, "y_m": y, "z_m": z})
    table(out / f"{name}_supports.csv", points)
    return {
        "layout": name,
        "braces": counts["BRACE"],
        "dampers": counts["FVD"],
        "objects": len(parts),
        "junctions": 150,
        "opening_reviews": len(issues) - 150,
        "nominal_plate_m3": round(volume, 6),
        "model": case.model_sha256,
        "config": case.config_sha256,
        "ifc": sha256_file(ifc),
    }


def generate(root):
    """Generate local coordination files from the common geometry and reviewed device pins. [REF docs/source/components/ui/r90_revit.py.md]"""
    out = reports_root(root / "M0") / TOGETHER / "Revit25"
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for i in range(7):
        row = export(load_case(root / f"M{i}"), out)
        rows.append(row)
        print(row["layout"], row["objects"], row["opening_reviews"], flush=True)
    table(out / "Manifest.csv", rows)
    links = []
    for row in rows:
        name = row["layout"]
        links.append(
            f'<tr><td><a href="R90_{name}_P25.ifc">{name}.ifc</a></td>'
            f"<td>{row['braces']}</td><td>{row['dampers']}</td>"
            f'<td><a href="{name}_objects.csv">{row["objects"]} objects</a></td>'
            f'<td><a href="{name}_supports.csv">32 points</a></td>'
            f'<td><a href="{name}_coordination.csv">150 junctions, {row["opening_reviews"]} opening alerts</a></td></tr>'
        )
    page = out / "index.html"
    page.write_text(
        """<!doctype html><meta charset="utf-8"><title>R90 · Revit coordination</title>
<style>body{max-width:970px;margin:5% auto;color:#183853;font:16px/1.55 Segoe UI,sans-serif}
table{width:100%;border-collapse:collapse}th,td{text-align:left;padding:10px;border-bottom:1px solid #d1e0eb}
th{background:#183853;color:white}a{color:#065b8d}</style>
<h1>R90 · Revit coordination</h1><p>In Revit 2027 use <b>Insert → Link IFC</b> on one layout at a time.
Keep the local origin. Compare the 95 m roof elevation and 600 mm composite wall before coordination.</p>
<table><tr><th>IFC2x3</th><th>Braces</th><th>FVD</th><th>Source map</th><th>Supports</th><th>Review queue</th></tr>"""
        + "".join(links)
        + """</table>
<p>Every layout has 100 coupling beams, 225 wall piers and 225 centre plates.
FVD axes are symbolic. Support coordinates are listed separately. The report checks plate intersections
and opening envelopes only. Review reinforcement, anchors, device envelopes and all welds separately.
No design acceptance or quantity takeoff. <a href="Manifest.csv">Model fingerprints</a></p>""",
        encoding="utf8",
    )
    return page


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    print(generate(parser.parse_args().root.resolve()))
