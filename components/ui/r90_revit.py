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

from components.model import p25_connector_grid as grid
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
    "STUD": "IFCBUILDINGELEMENTPROXY",
    "ROOF_BAR": "IFCBUILDINGELEMENTPROXY",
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
    "STUD": (0.96, 0.55, 0.07),
    "ROOF_BAR": (0.03, 0.55, 0.69),
}
X = (1.0, 0.0, 0.0)
Z = (0.0, 0.0, 1.0)
ZERO = (0.0, 0.0, 0.0)


@dataclass(frozen=True)
class Solid:
    """Rectangular or hollow circular extrusion and its bounding box, in metres. [REF docs/source/components/ui/r90_revit.py.md]"""
    centre: tuple
    size: tuple
    along: tuple = Z
    across: tuple = X
    tube_wall: float | None = None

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


def _elevations(height):
    """Convert storey heights in metres to absolute elevations, including the base."""
    heights = (height,) * 25 if isinstance(height, (int, float)) else tuple(height)
    if len(heights) != 25 or any(not math.isfinite(h) or h <= 0 for h in heights):
        raise ValueError("Expected 25 positive storey heights in metres")
    return (0., *itertools.accumulate(heights))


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

    def __init__(self, layout, *, storey_height_m=3.8):
        self.level_z = _elevations(storey_height_m)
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
            z = self.level_z[lev - 1]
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
                - [0, 0, self.level_z[part.level - 1]]
            )
            pos = self.axis(origin, s.along, s.across)
            if s.tube_wall is not None:
                if w != h or not 0 < 2 * s.tube_wall < w:
                    raise ValueError("Invalid circular hollow profile")
                profile = self.entity("IFCCIRCLEHOLLOWPROFILEDEF", ".AREA.", "$",
                                      self.profile_axis, real(w / 2), real(s.tube_wall))
            else:
                profile = self.entity("IFCRECTANGLEPROFILEDEF", ".AREA.", "$",
                                      self.profile_axis, real(w), real(h))
            solid = self.entity(
                "IFCEXTRUDEDAREASOLID", profile, pos, self.up, real(length)
            )
            self.entity("IFCSTYLEDITEM", solid, self.styles[kind], "$")
            bodies.append(solid)
        return self.product(part, bodies)

    def product(self, part, bodies, representation_type="SweptSolid"):
        kind = part.kind
        representation = self.entity(
            "IFCSHAPEREPRESENTATION",
            self.world,
            "'Body'",
            quoted(representation_type),
            listing(bodies),
        )
        shape = self.entity(
            "IFCPRODUCTDEFINITIONSHAPE", "$", "$", listing([representation])
        )
        extra = (
            [".ELEMENT."]
            if TYPES[kind] == "IFCBUILDINGELEMENTPROXY"
            else [".FLOOR."] if kind == "SLAB" else []
        )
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

    def cylinder(self, kind, origin, along, diameter, length):
        """Circular extrusion in metres, referenced to a local coordinate system."""
        if diameter <= 0 or length <= 0:
            raise ValueError("Invalid cylinder")
        across = np.cross(Z if abs(along[2]) < 0.99 else X, along)
        across /= np.linalg.norm(across)
        axis = self.axis(origin, along, across)
        profile = self.entity(
            "IFCCIRCLEPROFILEDEF", ".AREA.", "$", self.profile_axis, real(diameter / 2)
        )
        solid = self.entity(
            "IFCEXTRUDEDAREASOLID", profile, axis, self.up, real(length)
        )
        self.entity("IFCSTYLEDITEM", solid, self.styles[kind], "$")
        return solid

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


def brace_bodies(a, b, across, device, ribs=(0.09, 0.014)):
    """Four tube walls and four external ribs, given by depth and thickness in metres. Damper proxy is schematic only. [REF docs/source/components/ui/r90_revit.py.md]"""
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
    depth, thickness = ribs
    offset = 0.175 + depth / 2
    for side in [-1, 1]:
        shapes.extend(
            [
                body(side * 0.167, 0, 0.016, 0.350),
                body(0, side * 0.167, 0.318, 0.016),
                body(side * offset, 0, depth, thickness),
                body(0, side * offset, thickness, depth),
            ]
        )
    return tuple(shapes)


def members(case, *, layout=None, plate=0.025, ribs=(0.09, 0.014), storey_height_m=3.8):
    """Building elements of one saved layout. A reviewed study passes its own layout row, wall plate (one thickness or one for each storey) and ribs in metres.

    [REF docs/source/components/ui/r90_revit.py.md]
    """
    levels = _elevations(storey_height_m)
    selected = layout or selection(case)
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
            if kind == "BRACE" and f["properties"].get("round_m"):
                diameter, wall = f["properties"]["round_m"]
                bodies = (Solid(tuple((a + b) / 2), (diameter, diameter, math.dist(a, b)),
                                tuple(z), tuple(transverse), wall),)
                section = f"CHS {1000*diameter:g}x{1000*wall:g} mm"
            else:
                bodies = brace_bodies(a, b, transverse, kind == "FVD", ribs)
                section = (
                    "Cd5200 alpha0.4 AXIS ONLY"
                    if kind == "FVD"
                    else "SHS350x350x16 4 ribs {:g}x{:g}".format(*(1000 * v for v in ribs))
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
        yield Part(kind, "F" + oid, min(range(1, 26), key=lambda i: abs(levels[i] - max(a[2], b[2]))), section, bodies, oid)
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
        level = min(range(1, 26), key=lambda i: abs(levels[i] - hi[2]))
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
            if not math.isclose(d[2], levels[level] - levels[level-1], abs_tol=1e-6):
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
            t = plate if isinstance(plate, float) else plate[level - 1]
            size[normal] = t
            yield Part(
                "PLATE", "P" + code, level, f"Steel {1000 * t:g} mm", (box(centre, size),), source
            )
            size[normal] = (0.600 - t) / 2
            offset = np.eye(3)[normal] * (0.600 + t) / 4
            yield Part(
                "WALL",
                "W" + code,
                level,
                "600 incl centre plate",
                tuple(box(centre + s * offset, size) for s in [-1, 1]),
                source,
            )


def conflicts(parts, *, storey_height_m=3.8):
    """Report coincident plate envelopes and members encroaching on reserved wall openings. [REF docs/source/components/ui/r90_revit.py.md]"""
    levels = _elevations(storey_height_m)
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
            low[2] = levels[level - 1]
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


@dataclass(frozen=True)
class PlateGrid:
    """Plate centreline starts at the low edge and storey base. All dimensions mm. [REF docs/source/components/ui/r90_revit.py.md]"""

    key: str
    level: int
    base: tuple
    axis: int
    width: int

    @classmethod
    def from_plate(cls, p):
        lo, hi = p.bounds()
        size = (hi - lo) * 1000
        axis = int(size[1] > size[0])
        width = round(size[axis])
        if (
            abs(size[axis] - width) > 1e-3
            or abs(size[1 - axis] - grid.PLATE_MM) > 1e-3
            or abs(size[2] - grid.HEIGHT_MM) > 1e-3
            or abs(lo[2] * 1000 - (p.level - 1) * grid.HEIGHT_MM) > 1e-3
            or (axis == 1) != (width == 6000)
        ):
            raise ValueError(f"{p.key} does not match the retained P25 plate")
        base = lo * 1000
        base[1 - axis] += grid.PLATE_MM / 2
        return cls(p.key, p.level, tuple(base.round(3)), axis, width)

    def face(self, sign):
        columns, rows = grid.stud_grid(self.width)
        starts = np.zeros((len(columns) * len(rows), 3))
        starts[:, self.axis] = np.repeat(columns, len(rows))
        starts[:, 1 - self.axis] = sign * grid.PLATE_MM / 2
        starts[:, 2] = np.tile(rows, len(columns))
        return starts + self.base, np.eye(3)[1 - self.axis] * sign


def _map_studs(model, plate, sign, stations):
    """One reusable IFC shape per plate width and face, in local coordinates."""
    along = np.eye(3)[1 - plate.axis] * sign
    bodies = []
    stem = grid.LENGTH_MM - grid.HEAD_THICKNESS_MM
    for u, z in stations:
        base = along * (grid.PLATE_MM / 2)
        base[plate.axis], base[2] = u, z
        for offset, diameter, length in (
            (0, grid.STEM_MM, stem),
            (stem, grid.HEAD_MM, grid.HEAD_THICKNESS_MM),
        ):
            bodies.append(
                model.cylinder(
                    "STUD",
                    (base + offset * along) / 1000,
                    along,
                    diameter / 1000,
                    length / 1000,
                )
            )
    shape = model.entity(
        "IFCSHAPEREPRESENTATION", model.world, "'Body'", "'SweptSolid'", listing(bodies)
    )
    return model.entity("IFCREPRESENTATIONMAP", model.axis(), shape)


def connector_overlay(parts, shifts=None, *, bridge=False):
    """Link this one optional layer beside any layout with identical core geometry. [REF docs/source/components/ui/r90_revit.py.md]"""
    if bridge and shifts is not None:
        raise ValueError("Separate bridge and original shift trials")
    model = Ifc(
        "BridgeStuds" if bridge else "RoofTrial" if shifts is not None else "Studs"
    )
    changes = {
        (r["plate"], r["face"], r["column"], r["row"]): r["trial_z_mm"]
        for r in (shifts or [])
        if r["result"] == "TRIAL_SHIFT"
    }
    if len(changes) != len(shifts or []):
        raise ValueError("Unresolved or repeated roof movement")
    rows, maps = [], {}
    for p in parts:
        if p.kind != "PLATE":
            continue
        plate = PlateGrid.from_plate(p)
        columns, heights = grid.stud_grid(plate.width)
        for sign in (-1, 1):
            axis = "XY"[plate.axis]
            face = ("+" if sign > 0 else "-") + "YX"[plate.axis]
            key = "A" + plate.key[1:] + face
            if key in model.keys:
                raise ValueError("Duplicate stud face key")
            model.keys.add(key)
            elevations = tuple(
                changes.pop((plate.key, face, i, j), plate.base[2] + z) - plate.base[2]
                for i in range(1, len(columns) + 1)
                for j, z in enumerate(heights, 1)
            )
            z_grid = np.array(elevations).reshape((-1, grid.ROWS))
            dz = np.diff(z_grid, axis=1)
            if (
                dz.max() > grid.PITCH_MM
                or dz.min() < 125
                or z_grid.min() < heights[0]
                or z_grid.max() > heights[-1]
                or (z_grid[:, 0] + grid.HEIGHT_MM - heights[-1]).max() > grid.PITCH_MM
            ):
                raise ValueError("Stud trial outside spacing or offset range")
            is_bridge = bridge and plate.level == 25 and axis == "X"
            points = (
                grid.bridge_grid(plate.key)
                if is_bridge
                else tuple(zip(np.repeat(columns, grid.ROWS), elevations, strict=True))
            )
            if is_bridge:
                by_u = defaultdict(list)
                for u, v in points:
                    by_u[u].append(v)
                columns = tuple(sorted(by_u))
                z_grid = np.array([v for u, v in points])
                dz = np.concatenate([np.diff(vs) for vs in by_u.values()])
                if (
                    np.diff(columns).max() > grid.PITCH_MM
                    or np.diff(columns).min() < 125
                    or dz.max() > grid.PITCH_MM
                    or dz.min() < 125
                    or z_grid.min() < heights[0]
                    or z_grid.max() > grid.HEIGHT_MM - 88.75
                    or any(
                        vs[0] + grid.HEIGHT_MM - heights[-1] > grid.PITCH_MM
                        for vs in by_u.values()
                    )
                ):
                    raise ValueError("Bridge spacing")
            variant = (plate.width, sign, points)
            if variant not in maps:
                maps[variant] = _map_studs(model, plate, sign, points)
            x, y, z = plate.base
            origin = model.entity(
                "IFCCARTESIANPOINT", listing((real(x / 1000), real(y / 1000), "0."))
            )
            target = model.entity(
                "IFCCARTESIANTRANSFORMATIONOPERATOR3D", "$", "$", origin, "1.", "$"
            )
            mapped = model.entity("IFCMAPPEDITEM", maps[variant], target)
            count = len(points)
            detail = f"{count} candidate D{grid.STEM_MM} studs on {p.key}"
            proxy = Part("STUD", key, plate.level, detail, ())
            gid = model.product(proxy, [mapped], "MappedRepresentation")
            rows.append(
                {
                    "global_id": gid,
                    "plate": plate.key,
                    "tag": key,
                    "storey": plate.level,
                    "axis": axis,
                    "face": face,
                    "studs": count,
                    "columns": len(columns),
                    "rows": "16 or 17" if is_bridge else len(heights),
                    "base_x_mm": x,
                    "base_y_mm": y,
                    "first_column_mm": columns[0],
                    "first_z_mm": z + z_grid.min(),
                    "pitch_mm": np.diff(columns).max(),
                    "pitch_z_min_mm": dz.min(),
                    "pitch_z_max_mm": dz.max(),
                    "changed_rows": (
                        "see Bridge_studs"
                        if is_bridge
                        else int((z_grid != np.array(heights)).sum())
                    ),
                    "clear_to_wall_face_mm": 300 - grid.PLATE_MM / 2 - grid.LENGTH_MM,
                    "head_clear_end_mm": min(columns[0], plate.width - columns[-1])
                    - grid.HEAD_MM / 2,
                    "head_clear_bottom_mm": z_grid.min() - grid.HEAD_MM / 2,
                    "head_clear_top_mm": grid.HEIGHT_MM
                    - z_grid.max()
                    - grid.HEAD_MM / 2,
                }
            )
    if changes:
        raise ValueError("Unknown stud location in shift schedule")
    text = model.finish()
    if set(re.findall(r"#\d+", text)) != set(re.findall(r"#\d+(?==)", text)):
        raise ValueError("Broken connector IFC references")
    return text, rows


def connector_clearances(parts):
    """Conservative axis-aligned clearance of full head-width boxes, in mm.

    Use one storey at a time. Vertical face-end margins and repeated pitch
    bound adjacent-storey interactions. A negative gap indicates overlap.
    [REF docs/source/components/ui/r90_revit.py.md]
    """
    plates = [PlateGrid.from_plate(p) for p in parts if p.kind == "PLATE"]
    limits = {
        "orthogonal_studs_mm": math.inf,
        "other_plate_mm": math.inf,
        "opening_mm": math.inf,
    }
    boxes = {}
    for p in parts:
        if p.kind in ("PLATE", "COUPLING"):
            a, b = (np.round(q * 1000, 3) for q in p.bounds())
            if p.kind == "COUPLING":
                b[2] = a[2]
                a[2] = (p.level - 1) * grid.HEIGHT_MM
            boxes[p.key] = p.kind, (a + b) / 2, (b - a) / 2
    studs = []
    for plate in plates:
        for sign in (-1, 1):
            starts, direction = plate.face(sign)
            centres = starts + direction * grid.LENGTH_MM / 2
            radii = np.where(direction != 0, grid.LENGTH_MM, grid.HEAD_MM) / 2
            for key, (kind, centre, half) in boxes.items():
                if plate.key == key:
                    continue
                gap = float((abs(centres - centre) - radii - half).max(axis=1).min())
                label = "other_plate_mm" if kind == "PLATE" else "opening_mm"
                limits[label] = min(limits[label], gap)
            for other, prev, dimensions in studs:
                if plate.axis == other.axis:
                    continue
                span = radii + dimensions
                # Select overlapping plan columns before comparing their elevations.
                plan = abs(
                    centres[:: grid.ROWS, None, :2] - prev[None, :: grid.ROWS, :2]
                )
                if np.any(np.all(plan <= span[:2], axis=2)):
                    dz = abs(centres[: grid.ROWS, None, 2] - prev[None, : grid.ROWS, 2])
                    limits["orthogonal_studs_mm"] = min(
                        limits["orthogonal_studs_mm"], float(dz.min() - span[2])
                    )
            studs.append((plate, centres, radii))
    return limits


def bar_clearance(starts, direction, bar):
    """Lower bound on bar-to-stud face gap, all positions and diameters in mm.

    Compare the bar capsule to separate stem and head capsules. Intersect each
    stud capsule with its axial limits so a fictitious rounded head beyond
    the nominal face does not report an avoidable clash with the outer bars.
    [REF docs/source/components/ui/r90_revit.py.md]
    """
    a, b = np.asarray(bar["a"], float), np.asarray(bar["b"], float)
    v = b - a
    vv = v @ v
    if (
        not (vv > 0 and bar["diameter"] > 0)
        or not np.isfinite([*a, *b, bar["diameter"]]).all()
    ):
        raise ValueError("Bad roof bar segment")
    u = np.asarray(direction)

    def offset(begin, end, diameter):
        # The minimum is at a segment endpoint or an interior perpendicular.
        # Clip the foot along the stud on every candidate.
        w = a - starts
        uv = u @ v
        wu = w @ u
        wv = w @ v

        def dist(t):
            d = w + np.asarray(t).reshape(-1, 1) * v
            d -= np.clip(d @ u, begin, end)[:, None] * u
            return np.linalg.norm(d, axis=1)

        candidates = [dist(0), dist(1)]
        if vv - uv * uv > 1e-9:
            candidates.append(dist(np.clip((wu * uv - wv) / (vv - uv * uv), 0, 1)))
        for r in (begin, end):
            candidates.append(dist(np.clip((r * uv - wv) / vv, 0, 1)))
        radial = np.minimum.reduce(candidates) - diameter / 2
        axial = np.maximum(
            np.minimum(wu, wu + uv) - end, begin - np.maximum(wu, wu + uv)
        )
        return np.maximum(radial, axial) - bar["diameter"] / 2

    stem = grid.LENGTH_MM - grid.HEAD_THICKNESS_MM
    return np.minimum(
        offset(0, stem, grid.STEM_MM), offset(stem, grid.LENGTH_MM, grid.HEAD_MM)
    )


def move_rows(z, constraints):
    """Minimise total absolute offset within a vertical column, or return None.

    Trials every 2.5 mm, ±100 mm, with 125–250 mm pitch. Preserve the
    lower-storey transition, edge distances and row count. Project screen only.
    [REF docs/source/components/ui/r90_revit.py.md]
    """
    grid_z = z[:, None] + np.arange(-100.0, 100.5, 2.5)
    # All candidate heights on one regular grid, evaluate geometry once.
    q = np.arange(grid_z.min(), grid_z.max() + 1.0, 2.5)
    feasible = constraints(q)[np.rint((grid_z - q[0]) / 2.5).astype(int)] >= 0
    feasible &= (grid_z >= z[0]) & (grid_z <= z[-1])
    feasible[0] &= grid_z[0] <= z[-1] - grid.HEIGHT_MM + grid.PITCH_MM
    cost = abs(grid_z - z[:, None])
    cost[~feasible] = np.inf
    links = []
    for i in range(1, len(z)):
        gap = grid_z[i, :, None] - grid_z[i - 1]
        prev = np.where((gap >= 125) & (gap <= grid.PITCH_MM), cost[i - 1], np.inf)
        links.append(prev.argmin(axis=1))
        cost[i] += prev.min(axis=1)
    if not np.isfinite(cost[-1]).any():
        return None
    best = [cost[-1].argmin()]
    for link in reversed(links):
        best.append(link[best[-1]])
    return grid_z[np.arange(len(z)), list(reversed(best))]


def roof_paths(parts, *, bridge=False):
    """Bar axes of the roof diagonals of all openings, in mm. [REF docs/source/components/ui/r90_revit.py.md]"""
    from components.nbc105.p25_roof import OPENINGS, bridge_paths, paths

    gaps = {
        (round(p.bodies[0].centre[1] * 1000), round(p.bounds()[0][0] * 1000))
        for p in parts
        if p.level == 25 and p.kind == "COUPLING"
    }
    if gaps != set(OPENINGS.values()):
        raise ValueError("Roof paths do not match the selected openings")
    build = bridge_paths if bridge else paths
    return [bar for gap in sorted(gaps) for bar in build(*gap)]


def roof_studs(parts, bars, clear=5):
    """Screen each roof stud against matching axes. Trial shifts are independent.

    Fixed X/Y plan stations. Retain crossing lines at the nominated stagger.
    Search unrelated X columns for vertical offsets within the agreed pitch.
    [REF docs/source/components/ui/r90_revit.py.md]
    """
    a = np.array([bar["a"] for bar in bars])
    b = np.array([bar["b"] for bar in bars])
    r = (
        np.array([bar["diameter"] for bar in bars])[:, None] / 2
        + grid.HEAD_MM / 2
        + clear
    )
    lower, upper = np.minimum(a, b) - r, np.maximum(a, b) + r
    records = []
    y_lines = [
        p.bodies[0].centre[0] * 1000
        for p in parts
        if p.level == 25
        and p.kind == "PLATE"
        and p.bodies[0].size[0] < p.bodies[0].size[1]
    ]
    for p in parts:
        if p.level != 25 or p.kind != "PLATE":
            continue
        plate = PlateGrid.from_plate(p)
        for sign in (-1, 1):
            starts, direction = plate.face(sign)
            for i, column in enumerate(starts.reshape((-1, grid.ROWS, 3))):
                begin = column[0, :2]
                end = begin + grid.LENGTH_MM * direction[:2]
                match = (upper[:, :2] >= np.minimum(begin, end)) & (
                    lower[:, :2] <= np.maximum(begin, end)
                )
                group = [bars[j] for j in np.flatnonzero(match.all(axis=1))]
                if not group:
                    continue
                z = column[:, 2]

                def gaps(q, column=column, direction=direction, group=group):
                    trial = np.tile(column[0], (len(q), 1))
                    trial[:, 2] = q
                    return np.array(
                        [bar_clearance(trial, direction, bar) for bar in group]
                    )

                old = gaps(z)
                if old.min() >= clear:
                    continue
                crossing = (
                    plate.axis != 0
                    or min(abs(begin[0] - line) for line in y_lines)
                    < grid.LENGTH_MM + grid.PLATE_MM / 2 + grid.HEAD_MM / 2
                )
                moved = (
                    None
                    if crossing
                    else move_rows(z, lambda q: gaps(q).min(axis=0) - clear)
                )
                new = old if moved is None else gaps(moved)
                for j in range(grid.ROWS):
                    if old[:, j].min() >= clear and (moved is None or moved[j] == z[j]):
                        continue
                    records.append(
                        {
                            "plate": p.key,
                            "face": ("+" if sign > 0 else "-") + "YX"[plate.axis],
                            "column": i + 1,
                            "row": j + 1,
                            "x_mm": begin[0],
                            "y_mm": begin[1],
                            "z_mm": z[j],
                            "nearest_screened_bar": group[old[:, j].argmin()]["id"],
                            "nominal_gap_bound_mm": round(
                                float(min(clear, old[:, j].min())), 3
                            ),
                            "trial_z_mm": "" if moved is None else moved[j],
                            "trial_gap_bound_mm": round(
                                float(min(clear, new[:, j].min())), 3
                            ),
                            "result": "UNRESOLVED" if moved is None else "TRIAL_SHIFT",
                        }
                    )
    return records


def roof_overlay(bars, *, bridge=False):
    """Colour-coded roof bar axes with their proposed diameters, in a separate IFC. [REF docs/source/components/ui/r90_revit.py.md]"""
    model = Ifc("BridgeBars" if bridge else "RoofBars")
    for bar in bars:
        a, b = (np.asarray(bar[key], float) / 1000 for key in ("a", "b"))
        length = math.dist(a, b)
        if bar["id"] in model.keys or not length:
            raise ValueError("Duplicate or zero length bar")
        model.keys.add(bar["id"])
        body = model.cylinder(
            "ROOF_BAR",
            a - [0, 0, 24 * 3.8],
            (b - a) / length,
            bar["diameter"] / 1000,
            length,
        )
        model.product(
            Part("ROOF_BAR", bar["id"], 25, "D" + str(bar["diameter"]), ()), [body]
        )
    return model.finish()


def core_signature(parts):
    """Verify shared overlay geometry and storey repetition before sharing a detail. [REF docs/source/components/ui/r90_revit.py.md]"""
    all_floors = []
    for level in range(1, 26):
        core = [
            p
            for p in parts
            if p.level == level and p.kind in ("COUPLING", "WALL", "PLATE")
        ]

        def signature(p, level=level):
            return p.kind, tuple(
                (
                    tuple(
                        np.round(
                            (np.array(b.centre) - [0, 0, (level - 1) * 3.8]) * 1000, 3
                        )
                    ),
                    tuple(np.round(np.array(b.size) * 1000, 3)),
                )
                for b in p.bodies
            )

        all_floors.append(sorted(map(signature, core)))
    if len(all_floors[0]) != 22 or any(s != all_floors[0] for s in all_floors):
        raise ValueError("Check repeated plate and opening geometry")
    return all_floors[0], sorted(p.key for p in parts if p.kind == "PLATE")


def bridge_check(parts, bars):
    """Independent two-leaf option. Test all roof plate, stud and bar axes.

    The spanning links required to enclose both lanes are absent. A bar or
    stud passing through plate steel invalidates the geometry trial.
    [REF docs/source/components/ui/r90_revit.py.md]
    """
    plates = [p for p in parts if p.kind == "PLATE" and p.level == 25]
    a = np.array([r["a"] for r in bars])
    b = np.array([r["b"] for r in bars])
    radius = np.array([r["diameter"] for r in bars])[:, None] / 2
    lo, hi = np.minimum(a, b) - radius, np.maximum(a, b) + radius
    boxes = [(low * 1000, high * 1000) for low, high in (p.bounds() for p in plates)]
    outputs, locations = [], []
    for plate_index, p in enumerate(plates):
        plate = PlateGrid.from_plate(p)
        low, high = boxes[plate_index]
        bar_plate = float(np.maximum(low - hi, lo - high).max(axis=1).min())
        for sign in (-1, 1):
            nominal, along = plate.face(sign)
            face = ("+" if sign > 0 else "-") + "YX"[plate.axis]
            proposed = nominal
            if plate.axis == 0:
                points = grid.bridge_grid(p.key)
                proposed = (
                    np.array([[u, sign * grid.PLATE_MM / 2, z] for u, z in points])
                    + plate.base
                )
                locations.extend(
                    {"plate": p.key, "face": face, "u_mm": u, "z_mm": z}
                    for u, z in points
                )
            centre = proposed + along * grid.LENGTH_MM / 2
            r = np.where(along != 0, grid.LENGTH_MM, grid.HEAD_MM) / 2
            stud_plate = min(
                float(np.maximum(c - centre - r, centre - r - d).max(axis=1).min())
                for j, (c, d) in enumerate(boxes)
                if plate_index != j
            )
            combined = np.concatenate([nominal, proposed])
            distances = np.minimum.reduce(
                [bar_clearance(combined, along, bar) for bar in bars]
            )
            old, new = np.split(distances, [len(nominal)])
            outputs.append(
                {
                    "plate": p.key,
                    "face": face,
                    "nominal_studs": len(nominal),
                    "bridge_studs": len(proposed),
                    "nominal_possible_contacts": int((old <= 0).sum()),
                    "bridge_possible_contacts": int((new <= 0).sum()),
                    "stud_to_bar_mm": round(float(new.min()), 5),
                    "bar_to_plate_mm": round(bar_plate, 5),
                    "stud_to_other_plate_mm": round(stud_plate, 5),
                }
            )
            if new.min() < 5 or min(bar_plate, stud_plate) <= 0:
                raise ValueError(f"Bridge option requires review at {p.key} {face}")
    return outputs, locations


def bridge_exports(parts, out):
    """Save the two-leaf roof option as separate layers. [REF docs/source/components/ui/r90_revit.py.md]"""
    bars = roof_paths(parts, bridge=True)
    review, locations = bridge_check(parts, bars)
    text, rows = connector_overlay(parts, bridge=True)
    if sum(r["studs"] for r in rows) != 108832 or len(locations) != 2080:
        raise ValueError("Review bridge stud count")
    table(out / "Bridge_studs.csv", locations)
    table(out / "Bridge_faces.csv", rows)
    table(out / "Bridge_coordination.csv", review)
    stud = out / "R90_BridgeStuds_P25.ifc"
    roof = out / "R90_BridgeBars_P25.ifc"
    stud.write_text(text, encoding="ascii")
    roof.write_text(roof_overlay(bars, bridge=True), encoding="ascii")
    return {
        "bridge_before": sum(r["nominal_possible_contacts"] for r in review),
        "bridge_after": sum(r["bridge_possible_contacts"] for r in review),
        "bridge_bar_clearance_mm": min(r["stud_to_bar_mm"] for r in review),
        "bridge_plate_clearance_mm": min(r["bar_to_plate_mm"] for r in review),
        "bridge_stud_hash": sha256_file(stud),
        "bridge_bar_hash": sha256_file(roof),
        "bridge_csv": sha256_file(out / "Bridge_studs.csv"),
    }


def detail_exports(parts, out):
    """Export one common set, keeping private coordinates out of the repository. [REF docs/source/components/ui/r90_revit.py.md]"""
    bars = roof_paths(parts)
    shifts = roof_studs(parts, bars)
    if not shifts:
        raise ValueError("Review change to reference roof screen")
    text, rows = connector_overlay(parts)
    if len(rows) != 450 or sum(r["studs"] for r in rows) != 108800:
        raise ValueError("Review stud count")
    table(out / "Stud_faces.csv", rows)
    table(out / "Roof_stud_moves.csv", shifts)
    nominal = out / "R90_Studs_P25.ifc"
    nominal.write_text(text, encoding="ascii")
    roof = out / "R90_RoofBars_P25.ifc"
    roof.write_text(roof_overlay(bars), encoding="ascii")
    result = {
        "stud_count": sum(r["studs"] for r in rows),
        "roof_axis_count": len(bars),
        "nominal_conflicts": sum(r["nominal_gap_bound_mm"] <= 0 for r in shifts),
        "trial_conflicts": sum(r["trial_gap_bound_mm"] <= 0 for r in shifts),
        "shifts": sum(
            r["result"] == "TRIAL_SHIFT" and r["z_mm"] != r["trial_z_mm"]
            for r in shifts
        ),
        "unresolved": sum(r["result"] == "UNRESOLVED" for r in shifts),
        "stud_ifc": sha256_file(nominal),
        "roof_ifc": sha256_file(roof),
        "trial_ifc": "",
        "shift_csv": sha256_file(out / "Roof_stud_moves.csv"),
    }
    if not result["unresolved"]:
        text, rows = connector_overlay(parts, shifts)
        if sum(r["changed_rows"] for r in rows) != result["shifts"]:
            raise ValueError("IFC shift count differs from schedule")
        table(out / "Trial_faces.csv", rows)
        trial = out / "R90_RoofTrial_P25.ifc"
        trial.write_text(text, encoding="ascii")
        result["trial_ifc"] = sha256_file(trial)
    result.update(bridge_exports(parts, out))
    return result, shifts


def roof_view(bars, shifts, bridge_bars):
    """Interactive elevation based on actual 3D bar axes and the same shift schedule. [REF docs/source/components/ui/r90_revit.py.md]"""
    data = {}
    moves = {(r["plate"], r["face"], r["column"], r["row"]): r for r in shifts}
    for line, face in itertools.product((6, 12), ("-Y", "+Y")):
        rows = []
        for start, width in [(6, 2000), (10, 4000), (16, 2000)]:
            plate = f"P25-X{line}-{start}"
            xs, zs = grid.stud_grid(width)
            for i, x in enumerate(xs, 1):
                for j, z in enumerate(zs, 1):
                    r = moves.get((plate, face, i, j))
                    trial = (
                        float(r["trial_z_mm"]) - 91200
                        if r and r["trial_z_mm"] != ""
                        else z
                    )
                    rows.append(
                        [
                            1000 * start + x,
                            z,
                            trial,
                            bool(r and r["nominal_gap_bound_mm"] <= 0),
                            bool(r and r["trial_gap_bound_mm"] <= 0),
                            f"{plate} {face}, column {i}, row {j}",
                        ]
                    )
        lines = [
            b
            for b in bars
            if 0 < (b["a"][1] - line * 1000) * (1 if face == "+Y" else -1) < 300
        ]
        data[str(line) + face] = {"rows": rows, "lines": lines}
        # bridge_check rejects any contact before this view is published.
        bridge_rows = []
        for start in (6, 10, 16):
            plate = f"P25-X{line}-{start}"
            for u, z in grid.bridge_grid(plate):
                bridge_rows.append(
                    [1000 * start + u, z, z, False, False, f"{plate} {face}, u {u} mm"]
                )
        data["B" + str(line) + face] = {
            "rows": bridge_rows,
            "lines": [
                b
                for b in bridge_bars
                if 0 < (b["a"][1] - line * 1000) * (1 if face == "+Y" else -1) < 300
            ],
        }
    return (
        """<h2>Roof detail · X walls</h2>
<div class="controls"><label>View <select id="face">
<option value="6-Y">Y = 6 m · −Y</option><option value="6+Y">Y = 6 m · +Y</option>
<option value="12-Y">Y = 12 m · −Y</option><option value="12+Y">Y = 12 m · +Y</option>
</select></label> <label>Option <select id="mode"><option value="2">Two-leaf grid</option>
<option value="0">Single leaf · nominal</option>
<option value="1">Single leaf · vertical shift</option></select></label> <b id="count"></b></div>
<svg id="roof" viewBox="5800 -95150 12400 4100" role="img" aria-label="Roof bar and stud elevation"></svg>
<p>Teal lines show bar axes. Red circles mark possible contact. Orange circles mark moved studs.
Hover to locate a bar or stud. The dots are enlarged. Bars at different depths can coincide in elevation.</p>
<script>
const data="""
        + json.dumps(data, separators=(",", ":"))
        + """;
const face=document.querySelector('#face'),mode=document.querySelector('#mode');
function draw(){
 const {rows,lines}=data[(mode.value==='2'?'B':'')+face.value], m=Number(mode.value==='1');
 let view='<rect x="6000" y="-95000" width="12000" height="3800" fill="#e6edf4"/>';
 for(const x of [8000,14000])view+='<rect x="'+x+'" y="-93500" width="2000" height="2300" fill="white"/>';
 for(const b of lines)view+='<line stroke="#137c80" opacity=".6" stroke-width="'+b.diameter+
 '" x1="'+b.a[0]+'" y1="'+(-b.a[2])+'" x2="'+b.b[0]+'" y2="'+(-b.b[2])+'"><title>'+b.id+'</title></line>';
 let clashes=0;
 for(const r of rows){
  const z=r[1+m]+91200, alert=r[3+m]; clashes+=Number(alert);
  const color=alert?'#c1272d':m&&r[1]!==r[2]?'#dd7000':'#21364d';
  view+='<circle fill="'+color+'" cx="'+r[0]+'" cy="'+(-z)+'" r="'+(alert?43:27)+
  '"><title>'+r[5]+' · X '+r[0]+' · Z '+z+' mm</title></circle>';
 }
 document.querySelector('#count').textContent=clashes+' potential contacts on this face';
 document.querySelector('#roof').innerHTML=view;
}
face.onchange=mode.onchange=draw;draw();
</script>"""
    )


def table(path, rows):
    """Write rows as CSV. [REF docs/source/components/ui/r90_revit.py.md]"""
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        out = csv.DictWriter(stream, fieldnames=list(rows[0]))
        out.writeheader()
        out.writerows(rows)


# Members that are the same in every layout. Braces and dampers come from the layout itself.
FIXED_COUNTS = {"COLUMN": 450, "BEAM": 750, "SLAB": 350, "WALL": 225, "PLATE": 225, "COUPLING": 100}


def export(case, out, *, parts=None):
    """Write the coordination file of one layout and count its elements. [REF docs/source/components/ui/r90_revit.py.md]"""
    name = case.root.name
    selected = selection(case)
    parts = list(members(case)) if parts is None else parts
    counts = Counter(p.kind for p in parts)
    if counts != Counter(
        {**FIXED_COUNTS, "BRACE": int(selected["braces"]), "FVD": int(selected["legs"])}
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
        **connector_clearances([p for p in parts if p.level == 1]),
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
        case = load_case(root / f"M{i}")
        parts = list(members(case))
        signature = core_signature(parts)
        if i == 0:
            shared = signature
        elif signature != shared:
            raise ValueError("Cannot share connector or roof layers on different cores")
        row = export(case, out, parts=parts)
        rows.append(row)
        print(row["layout"], row["objects"], row["opening_reviews"], flush=True)
    details, shifts = detail_exports(parts, out)
    with (out / "Roof_stud_moves.csv").open(encoding="utf-8-sig", newline="") as f:
        schedule = list(csv.DictReader(f))
    if not details["unresolved"]:
        for p in parts:
            if p.kind == "PLATE" and p.level == 25 and p.bodies[0].size[0] > 0.025:
                for face in ("-Y", "+Y"):
                    grid.roof_grid(p.key, face, schedule)
    for row in rows:
        row.update(details)
    table(out / "Manifest.csv", rows)
    return write_index(out, rows, parts, shifts)


def write_index(out, rows, parts, shifts):
    """Save the index page of the exported files with their counts and checks. [REF docs/source/components/ui/r90_revit.py.md]"""
    details = rows[0]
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
    trial = (
        '<a href="R90_RoofTrial_P25.ifc">Shifted trial IFC</a> · <a href="Trial_faces.csv">Trial faces</a>'
        if details["trial_ifc"]
        else "Trial withheld due to unresolved shifts"
    )
    back = (
        '<a href="../P25_matched/review/P25.html">P25 results</a>'
        if (out.parent / "P25_matched/review/P25.html").is_file()
        else ""
    )
    page.write_text(
        """<!doctype html><meta charset="utf-8"><title>R90 · Revit coordination</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>body{max-width:1070px;margin:3% auto;padding:0 18px;color:#183853;font:16px/1.55 Segoe UI,sans-serif}
table{width:100%;border-collapse:collapse}th,td{text-align:left;padding:10px;border-bottom:1px solid #d1e0eb}
th{background:#183853;color:white}a{color:#065b8d}select{padding:6px;font-size:16px}
svg{width:100%;margin-top:12px}.controls{display:flex;gap:15px;align-items:center;flex-wrap:wrap}
section{overflow-x:auto}aside{background:#fff4dc;padding:12px 18px;border-left:4px solid #c77a00}</style>
<h1>R90 · Revit coordination</h1>"""
        + back
        + """<p>In Revit 2027 use <b>Insert → Link IFC → Auto – IFC Origin to Internal Origin</b>.
Link one building, the roof bars and one stud layer. Hide the concrete to inspect steel.
Check the 95 m roof elevation and 600 mm composite wall. Use separate views for alternatives.</p>
<section>
<table><tr><th>IFC2x3</th><th>Braces</th><th>FVD</th><th>Source map</th><th>Supports</th><th>Review queue</th></tr>"""
        + "".join(links)
        + f"""</table></section>
<h2>Two-leaf option · use these two layers together</h2>
<p><a href="R90_BridgeBars_P25.ifc">Two-leaf bars IFC</a> ·
<a href="R90_BridgeStuds_P25.ifc">Matching studs IFC</a> ·
<a href="Bridge_studs.csv">Roof X positions</a> · <a href="Bridge_faces.csv">Face map</a> ·
<a href="Bridge_coordination.csv">Clearances by face</a></p>
<p>For the 360 two-leaf bar segments, the original grid flagged {details['bridge_before']} possible contacts.
With new stations and 32 extra studs at the roof, {details['bridge_after']} remain.
Minimum geometric gaps are {details['bridge_bar_clearance_mm']:.2f} mm to studs
and {details['bridge_plate_clearance_mm']:.1f} mm to plates. Links enclosing both leaves
still need a valid path. No perforations are assumed.</p>
<h2>Earlier single-leaf comparison · separate layers</h2>
<p><a href="R90_RoofBars_P25.ifc">Roof bars IFC</a> ·
<a href="R90_Studs_P25.ifc">Nominal studs IFC</a> · {trial} ·
<a href="Stud_faces.csv">Nominal faces</a> · <a href="Roof_stud_moves.csv">Roof movements</a></p>
<p>Each layout contains {details['stud_count']:,} proposed D{grid.STEM_MM} studs on 225 plates.
Conservative envelope gaps are {rows[0]['orthogonal_studs_mm']:g} mm at perpendicular studs,
{rows[0]['other_plate_mm']:g} mm to other plates and {rows[0]['opening_mm']:g} mm at clear openings.</p>
<aside><b>{details['nominal_conflicts']} → {details['trial_conflicts']} possible roof contacts</b>
against {details['roof_axis_count']} modelled bar segments after {details['shifts']} vertical moves.
The 5 mm screening allowance requires review. Slab bars, links, weld access, tolerances and lower-storey
reinforcement remain open. FVD axes are schematic. This is a coordination study only.</aside>"""
        + roof_view(roof_paths(parts), shifts, roof_paths(parts, bridge=True))
        + '<p><a href="Manifest.csv">Model and layer fingerprints</a></p>',
        encoding="utf8",
    )
    return page


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    print(generate(parser.parse_args().root.resolve()))
