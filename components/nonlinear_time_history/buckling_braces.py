"""Steel braces that yield in tension and buckle in compression.

[REF docs/source/components/nonlinear_time_history/buckling_braces.py.md]
[REF L053 Uriz & Mahin (2008), PEER 2008/08, chapter 4 modelling recommendations]

Each hinged source brace becomes two force-based fibre members with a small midspan camber in corotational
geometry. Stiff springs at both ends pass forces and no bending, as the released source ends do.
Local wall buckling and fracture are not modelled.
"""
from __future__ import annotations

import math

import numpy as np

from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE
from components.sections import steel_brace_models as source

MODEL = "FIBRE_BRACE_WITH_BUCKLING"
source_value = source.vsv.value
CAMBER_RATIO = source_value("uriz2008.brace.camber_max")
PIN_FACTOR = 1000.0  # pin stiffness over EA/L
WALL_STRIPS = 4      # fibres along a wall, across the bending direction
KSI_MPA = 6.894757
# FEMA 356 (2000), Table 5-7, printed p. 5-44, life safety of primary braces. Plastic deformation as a multiple of the axial deformation
# at the buckling load (rectangular tubes, between d/t = 90 and 190 over the root of fy in ksi) and at tension yield.
TUBE_WALL_LIMITS, TUBE_SHORTENING, BRACE_EXTENSION = (90., 190.), (4., 1.), 7.


def square_tube(area, inertia):
    """Outer width and wall of the square tube that has exactly this area and second moment of area.

    [REF docs/source/components/nonlinear_time_history/buckling_braces.py.md]
    """
    outer2, inner2 = 6 * inertia / area + area / 2, 6 * inertia / area - area / 2
    if inner2 <= 0:
        raise ValueError("These properties do not belong to a square tube.")
    width = math.sqrt(outer2)
    return width, (width - math.sqrt(inner2)) / 2


def rib_section(width, ribs):
    """Area and second moment of area that flat ribs add to a square tube. One rib stands along the middle of each face over the full length.

    ``ribs`` is (depth, thickness) in m, or empty for a plain tube.
    [REF docs/source/components/nonlinear_time_history/buckling_braces.py.md]
    """
    if not ribs:
        return 0., 0.
    depth, thick = ribs
    return 4 * depth * thick, depth * thick * ((depth ** 2 + thick ** 2) / 6 + (width + depth) ** 2 / 2)


def source_tube(frame):
    """Area and second moment of area of the tube of a source brace, and its ribs, which the section of the model includes.

    [REF docs/source/components/nonlinear_time_history/buckling_braces.py.md]
    """
    p = frame["properties"]
    ribs = tuple(p.get("ribs_m") or ())
    area, inertia = rib_section(frame["physical_width_m"], ribs) if ribs else (0., 0.)
    return p["A"] - area, p["Iy"] - inertia, ribs


def add_brace(ops, tag, nodes, *, area, inertia, fy, e, g, first_node, first_element, camber_ratio=CAMBER_RATIO, ribs=()):
    """Build one brace between two existing nodes. The lower half keeps ``tag``. Units kN and m.

    ``area`` and ``inertia`` belong to the tube. ``ribs`` adds their steel to the fibres.

    [REF docs/source/components/nonlinear_time_history/buckling_braces.py.md]
    """
    lower, upper = sorted(nodes, key=lambda n: ops.nodeCoord(n)[2])
    a, b = np.array(ops.nodeCoord(lower)), np.array(ops.nodeCoord(upper))
    length = float(np.linalg.norm(b - a))
    axis = (b - a) / length
    side = np.cross(axis, (0., 0., 1.) if abs(axis[2]) < .999 else (1., 0., 0.))
    side /= np.linalg.norm(side)
    rule = source.discretisation(camber_ratio=camber_ratio)
    foot, head, mid = first_node, first_node + 1, first_node + 2
    ops.node(foot, *a.tolist())
    ops.node(head, *b.tolist())
    ops.node(mid, *((a + b) / 2 + rule["camber_ratio"] * length * side).tolist())
    width, wall = square_tube(area, inertia)
    card = source.steel02_parameters(fy / 1000, e / 1000)
    ops.uniaxialMaterial("Steel02", first_element, fy, e, *(card[k] for k in ("b", "R0", "cR1", "cR2", "a1", "a2", "a3", "a4")))
    ops.section("Fiber", first_element, "-GJ", g * (width - wall) ** 3 * wall)
    half, inner = width / 2, width / 2 - wall
    for y in (-half, inner):  # walls that carry the bending
        ops.patch("rect", first_element, rule["flange_layers_each"], WALL_STRIPS, y, -half, y + wall, half)
    for z in (-half, inner):
        ops.patch("rect", first_element, rule["web_layers"], 2, -inner, z, inner, z + wall)
    if ribs:
        deep, thick = ribs
        for y in (-half - deep, half):
            ops.patch("rect", first_element, rule["web_layers"], 2, y, -thick / 2, y + deep, thick / 2)
        for z in (-half - deep, half):
            ops.patch("rect", first_element, 2, WALL_STRIPS, -thick / 2, z, thick / 2, z + deep)
        area, inertia = (a + b for a, b in zip((area, inertia), rib_section(width, ribs)))
    ops.geomTransf("Corotational", first_element, *np.cross(axis, side).tolist())
    ops.beamIntegration("Lobatto", first_element, first_element, rule["integration_points"])
    ops.element("forceBeamColumn", tag, foot, mid, first_element, first_element, "-iter", 30, 1e-10)
    ops.element("forceBeamColumn", first_element, mid, head, first_element, first_element, "-iter", 30, 1e-10)
    stiff, twist = first_element + 1, first_element + 2
    ops.uniaxialMaterial("Elastic", stiff, PIN_FACTOR * e * area / length)
    ops.uniaxialMaterial("Elastic", twist, g * (width - wall) ** 3 * wall / length)
    orient = ("-orient", *axis.tolist(), *side.tolist())
    ops.element("zeroLength", first_element + 1, lower, foot, "-mat", stiff, stiff, stiff, twist, "-dir", 1, 2, 3, 4, *orient)
    ops.element("zeroLength", first_element + 2, head, upper, "-mat", stiff, stiff, stiff, "-dir", 1, 2, 3, *orient)
    slender = length / math.sqrt(inertia / area)
    return dict(tag=tag, elements=[tag, first_element, first_element + 1, first_element + 2], nodes=[foot, mid, head],
                ends=[lower, upper], length_m=length, camber_m=rule["camber_ratio"] * length, width_m=width, wall_m=wall, ribs_m=list(ribs),
                slenderness=slender, yield_kN=fy * area,
                buckling_kN=source.aisc1993_critical_stress(slender, fy, e) * area)


def install_buckling_braces(ops, payload, *, fy):
    """Replace every axial steel brace that is still in the assembled model. Call before gravity.

    [REF docs/source/components/nonlinear_time_history/buckling_braces.py.md]
    """
    present = {int(t) for t in ops.getEleTags()}
    # Beam and column tags stay as they are, so saved element maps remain valid.
    found = [(tag, f) for tag, f in enumerate(payload["frames"], FRAME_SOLVER_TAG_BASE)
             if f["category"] == "BRACE" and tag in present]
    node, element = 10 * (max(ops.getNodeTags()) // 10 + 1), 10 * (max(present) // 10 + 1)
    element = max(element, 1_000_000)
    out = []
    for tag, frame in found:
        p = frame["properties"]
        if ops.eleType(tag) != "CorotTruss" or not frame.get("hinged_brace"):
            raise ValueError(f"Brace {frame['object']} is not a hinged axial brace.")
        if not math.isclose(p["Iy"], p["Iz"], rel_tol=.01):
            raise ValueError(f"Brace {frame['object']} is not a square tube.")
        area, inertia, ribs = source_tube(frame)
        ops.remove("element", tag)
        out.append(dict(add_brace(ops, tag, frame["nodes"], area=area, inertia=inertia, ribs=ribs, fy=fy, e=p["E"], g=p["G"],
                                  first_node=node, first_element=element), source=str(frame["object"])))
        node, element = node + 10, element + 10
    return out


def deformation_limits(brace):
    """Buckling and yield deformation of one saved brace and how far it may go beyond them, in mm.

    ``brace`` is a row of Buckling_Braces.json. A rib along the middle of a face halves the free width of that wall, so the ratio of
    width to wall is halved too. FEMA 356 does not name ribs. NBC 105:2025 §9.3.3.2, printed p. 48, asks for the limits of a material standard and names none.
    [REF FEMA 356 (2000) Table 5-7, p. 5-44, and §5.5.2.3.2, p. 5-28; docs/source/components/nonlinear_time_history/buckling_braces.py.md]
    """
    from components.nbc105.rc_section_design import E_STEEL

    width, wall, length = brace["width_m"], brace["wall_m"], 1e3 * brace["length_m"]
    ribs = brace.get("ribs_m") or ()
    area = 1e6 * (width ** 2 - (width - 2 * wall) ** 2 + rib_section(width, ribs)[0])
    free = width / 2 if ribs else width
    fy = 1e3 * brace["yield_kN"] / area
    buckling, yielding = (1e3 * brace[k] / area / E_STEEL * length for k in ("buckling_kN", "yield_kN"))
    root = math.sqrt(fy / KSI_MPA)
    times = float(np.interp(free / wall, [v / root for v in TUBE_WALL_LIMITS], TUBE_SHORTENING))
    return dict(buckling_mm=buckling, yield_mm=yielding, shortening_mm=times * buckling, extension_mm=BRACE_EXTENSION * yielding,
                width_over_wall=free / wall, shortening_times=times)


def extension(ops, brace):
    """Change of the distance between the two source end nodes, in metres.

    [REF docs/source/components/nonlinear_time_history/buckling_braces.py.md]
    """
    a, b = (np.array(ops.nodeCoord(n)) + np.array(ops.nodeDisp(n)[:3]) for n in brace["ends"])
    return float(np.linalg.norm(b - a)) - brace["length_m"]
