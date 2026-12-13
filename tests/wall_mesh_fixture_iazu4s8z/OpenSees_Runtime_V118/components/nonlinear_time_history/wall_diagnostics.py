"""Read-only preflight for nonlinear wall geometry and first-step failure suspects.

The audit cannot establish constitutive stability or the first failing element:
it checks source quadruple geometry prior to calling OpenSees. Wall model:
Kolozvari, Lopez & Massone (2023), doi:10.1016/j.engstruct.2023.116700.
All lengths are meters; numerical tolerances are geometric, not acceptance
limits for cyclic displacement or structural capacity.
[REF L007 Kolozvari, Lopez & Massone (2023) doi:10.1016/j.engstruct.2023.116700 (E-SFI-MVLEM-3D wall element)]
"""
from __future__ import annotations
import json
import math
from pathlib import Path

SUSPECT_SOURCE_OBJECTS = ("354", "482")


def _sub(a, b):
    return tuple(float(x) - float(y) for x, y in zip(a, b))


def _cross(a, b):
    return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2],
            a[0]*b[1]-a[1]*b[0])


def _norm(v):
    length = math.sqrt(sum(x*x for x in v))
    if not math.isfinite(length):
        raise ValueError("Nonfinite derived wall geometry")
    return length


def inspect_wall_geometry(model_data, *, tolerance_m=1e-7):
    """Inspect every source wall quad, record suspect objects and invalid cells.

    This audit expects the *assembled* model data with 3D nodal coordinates.
    Adjacent wall panels, openings and confinement are not validated here.

    Args:
        model_data: Assembled source mesh, unchanged during this call.
        tolerance_m: Existing finite positive geometry tolerance in metres.

    Returns:
        Geometry screening report, including per-panel errors and source IDs.

    References:
        [REF docs/source/components/nonlinear_time_history/wall_diagnostics.py.md]

    Limitations:
        Coordinate conversion cache is local; not a material or solver check.
    """
    if (isinstance(tolerance_m, bool) or not isinstance(tolerance_m, (int, float))
            or not math.isfinite(tolerance_m) or tolerance_m <= 0):
        raise ValueError("tolerance_m must be finite and positive")
    nodes = model_data.get("nodes", {})
    # Source coordinates are immutable during this synchronous audit.
    points_by_tag = {}

    def point(tag):
        key = str(tag)
        if key not in points_by_tag:
            points_by_tag[key] = tuple(float(x) for x in nodes[key])
        return points_by_tag[key]
    rows = []
    for index, element in enumerate(model_data.get("shells", [])):
        if element.get("category") != "SHEAR WALL":
            continue
        obj = str(element.get("object"))
        record = {"source_area": obj,
                  "estimated_solver_tag": 100001+len(model_data.get("frames", []))+index,
                  "node_tags": element.get("nodes"),
                  "suspected_from_v168": obj in SUSPECT_SOURCE_OBJECTS,
                  "status": "REVIEW_REQUIRED", "errors": []}
        tags = element.get("nodes", [])
        try:
            if len(tags) != 4 or len(set(map(str, tags))) != 4:
                raise ValueError("Wall element requires four distinct nodes")
            points = [point(n) for n in tags]
            if any(len(p) != 3 or any(not math.isfinite(x) for x in p) for p in points):
                raise ValueError("Nonfinite/invalid 3D node coordinates")
            a, b = _sub(points[1], points[0]), _sub(points[3], points[0])
            cross = _cross(a, b)
            area = _norm(cross)
            if area <= tolerance_m*tolerance_m:
                raise ValueError("Degenerate wall quad has near-zero area")
            width = _norm(a)
            height = _norm(b)
            # Source-specific E-SFI-MVLEM-3D panel orientation gate:
            # i->j must be the HORIZONTAL bottom wall width and i->l
            # the VERTICAL height. Otherwise the assembled solver uses
            # length(i,j) as the macro-fiber width, even if geometry is a
            # mathematically valid vertical quadrilateral.
            horizontal_edge_dz = abs(a[2])
            vertical_edge_plan_m = math.hypot(b[0], b[1])
            if horizontal_edge_dz > tolerance_m:
                raise ValueError("E-SFI wall i-j bottom width edge must be horizontal")
            if vertical_edge_plan_m > tolerance_m or b[2] <= tolerance_m:
                raise ValueError("E-SFI wall i-l height edge must rise vertically")
            if width <= tolerance_m or height <= tolerance_m:
                raise ValueError("E-SFI panel has zero or near-zero fiber width/height")
            close = _norm(_sub(points[2],
                              tuple(points[1][k]+points[3][k]-points[0][k] for k in range(3))))
            if close > tolerance_m:
                raise ValueError("Quad is not a parallelogram")
            normal = tuple(c/area for c in cross)
            if abs(normal[2]) > 0.1:
                raise ValueError("Expected vertical wall; quad has significant Z normal component")
            thickness = float(element.get("properties", {}).get("thickness", 0))
            if not math.isfinite(thickness) or thickness <= 0:
                raise ValueError("Nonpositive wall thickness")
            record.update(area_m2=area, edge01_m=width, edge03_m=height,
                          esfi_panel_bottom_width_m=width,
                          esfi_panel_vertical_height_m=height,
                          thickness_m=thickness, normal=normal,
                          z_extent_m=max(p[2] for p in points)-min(p[2] for p in points),
                          status="GEOMETRY_SCREEN_PASSED")
        except (ValueError, TypeError, KeyError, IndexError) as exc:
            record["status"] = "INVALID_GEOMETRY"
            record["errors"].append(str(exc))
        rows.append(record)
    return {"status": "INVALID" if any(r["status"] == "INVALID_GEOMETRY" for r in rows)
            else "REVIEW_REQUIRED" if rows else "MISSING_WALLS",
            "wall_quads": len(rows),
            "suspect_source_areas": list(SUSPECT_SOURCE_OBJECTS),
            "panels": rows,
            "limitations": [
                "E-SFI macrofibers use i-j horizontal wall width; i-l vertical height, verified geometrically in this audit.",
                "A geometry screen is not a material convergence test.",
                "Wall openings, adjacent mesh continuity, connected coupling beams, axial load and reinforcement require separate verification.",
                "Estimated element tags are only valid for the unchanged assembly tag ordering.",
                "Post-failure NaN does not establish the initiating element.",
            ]}


def write_wall_audit(model_data, target):
    """Write the strict JSON wall screen and reject invalid or missing walls.

    Args:
        model_data: Assembled source mesh.
        target: Destination JSON path.

    References:
        [REF components/nonlinear_time_history/wall_diagnostics.py inspect_wall_geometry]
    """
    report = inspect_wall_geometry(model_data)
    path = Path(target)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")
    if report["status"] in ("INVALID", "MISSING_WALLS"):
        raise ValueError(f"Wall preflight {report['status']}: inspect {path}")
    return report
