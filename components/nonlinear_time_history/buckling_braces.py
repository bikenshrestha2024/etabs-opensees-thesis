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
# Expected over nominal yield stress of plate and rolled steel with Fy 345 MPa, ANSI/AISC 341-22 Table A3.2, printed p. 9.1-6
EXPECTED_YIELD = 1.1
# ANSI/AISC 342-22 Table C3.4, rectangular HSS, printed pp. 38-39: factor and exponent of the slenderness, and the share for life safety
SHORTENING, EXTENSION, LIFE_SAFETY = (3., 1.), (4.7, .24), .7
WALL_WIDTH, RIB_WIDTH = .65, .30        # highly ductile braces, ANSI/AISC 341-22 Table D1.1a, printed p. 9.1-16
# Round tubes: factor, exponent of the width use and exponent of the slenderness in Table C3.4, row 4, and D/t over E / (Ry Fy) in Table D1.1a, printed p. 9.1-17
ROUND_SHORTENING, ROUND_EXTENSION, ROUND_WIDTH = (4.7, -1.7, .45), (2.8, -1.7, .45), .053
ROUND_FRACTURE = .0871, -.050             # strain range at fracture over D/t, slenderness 50 to 80, Ashwin Kumar and Sahoo 2018 Table 7, p. 358
ROUND_FIBRES = 24, 2                    # around the tube and through its wall


def square_tube(area, inertia):
    """Outer width and wall of the square tube that has exactly this area and second moment of area.

    [REF docs/source/components/nonlinear_time_history/buckling_braces.py.md]
    """
    outer2, inner2 = 6 * inertia / area + area / 2, 6 * inertia / area - area / 2
    if inner2 <= 0:
        raise ValueError("These properties do not belong to a square tube.")
    width = math.sqrt(outer2)
    return width, (width - math.sqrt(inner2)) / 2


def round_section(outer, wall):
    """Area and second moment of area of a round tube.

    [REF docs/source/components/nonlinear_time_history/buckling_braces.py.md]
    """
    if not (math.isfinite(outer) and math.isfinite(wall) and 0 < 2 * wall < outer):
        raise ValueError("Give the outer diameter and the wall of the round tube.")
    inner = outer - 2 * wall
    return math.pi / 4 * (outer ** 2 - inner ** 2), math.pi / 64 * (outer ** 4 - inner ** 4)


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


def add_brace(ops, tag, nodes, *, area, inertia, fy, e, g, first_node, first_element, camber_ratio=CAMBER_RATIO, ribs=(), round_m=(),
              nominal_compression_kN=None):
    """Build one brace between two existing nodes. The lower half keeps ``tag``. Units kN and m.

    ``area`` and ``inertia`` belong to the tube. ``ribs`` adds their steel to the fibres.
    ``round_m`` is the outer diameter and the wall of a round tube, which has no ribs.
    ``nominal_compression_kN`` supplies the matching IS 800 comparison for a tagged leg. No force cap is imposed.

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
    width, wall = round_m or square_tube(area, inertia)
    twisting = 2 * inertia if round_m else (width - wall) ** 3 * wall
    card = source.steel02_parameters(fy / 1000, e / 1000)
    ops.uniaxialMaterial("Steel02", first_element, fy, e, *(card[k] for k in ("b", "R0", "cR1", "cR2", "a1", "a2", "a3", "a4")))
    ops.section("Fiber", first_element, "-GJ", g * twisting)
    half, inner = width / 2, width / 2 - wall
    if round_m:
        ops.patch("circ", first_element, *ROUND_FIBRES, 0., 0., inner, half, 0., 360.)
    else:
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
    ops.uniaxialMaterial("Elastic", twist, g * twisting / length)
    orient = ("-orient", *axis.tolist(), *side.tolist())
    ops.element("zeroLength", first_element + 1, lower, foot, "-mat", stiff, stiff, stiff, twist, "-dir", 1, 2, 3, 4, *orient)
    ops.element("zeroLength", first_element + 2, head, upper, "-mat", stiff, stiff, stiff, "-dir", 1, 2, 3, *orient)
    slender = length / math.sqrt(inertia / area)
    return dict(tag=tag, elements=[tag, first_element, first_element + 1, first_element + 2], nodes=[foot, mid, head],
                ends=[lower, upper], length_m=length, camber_m=rule["camber_ratio"] * length, width_m=width, wall_m=wall, ribs_m=list(ribs), round=bool(round_m),
                slenderness=slender, yield_kN=fy * area,
                buckling_kN=source.aisc1993_critical_stress(slender, fy, e) * area if nominal_compression_kN is None else nominal_compression_kN)


def install_buckling_braces(ops, payload, *, fy):
    """Replace every axial steel brace that is still in the assembled model. Call before gravity.

    [REF docs/source/components/nonlinear_time_history/buckling_braces.py.md]
    """
    present = {int(t) for t in ops.getEleTags()}
    # Beam and column tags stay as they are, so saved element maps remain valid.
    found = [(tag, f) for tag, f in enumerate(payload["frames"], FRAME_SOLVER_TAG_BASE)
             if f["category"] == "BRACE" and tag in present]
    bases = {f["properties"].get("chs_basis") for _, f in found}
    if len(bases) > 1:
        raise ValueError("Mixed CHS bases or unreplaced FVD hosts in the active steel.")
    node, element = 10 * (max(ops.getNodeTags()) // 10 + 1), 10 * (max(present) // 10 + 1)
    element = max(element, 1_000_000)
    out = []
    for tag, frame in found:
        p = frame["properties"]
        details = {}
        if "chs_basis" in p:
            from components.nbc105.reinforcement_design import chs_resistance
            coords = {str(n): ops.nodeCoord(n) for n in frame["nodes"]}
            details = chs_resistance(frame, coords, fy_kPa=fy)
        if ops.eleType(tag) != "CorotTruss" or not frame.get("hinged_brace"):
            raise ValueError(f"Brace {frame['object']} is not a hinged axial brace.")
        if not math.isclose(p["Iy"], p["Iz"], rel_tol=.01):
            raise ValueError(f"Brace {frame['object']} is neither a square tube nor a round one.")
        area, inertia, ribs = source_tube(frame)
        round_m = tuple(p.get("round_m") or ())
        ops.remove("element", tag)
        out.append(dict(add_brace(ops, tag, frame["nodes"], area=area, inertia=inertia, ribs=ribs, round_m=round_m, fy=fy, e=p["E"], g=p["G"],
                                  first_node=node, first_element=element, nominal_compression_kN=details.get("nominal_compression_kN")),
                        source=str(frame["object"]), **details))
        node, element = node + 10, element + 10
    return out


def fracture_range(brace, length_m, slender, expected):
    """Way from the longest to the shortest state at which a hollow brace is expected to fracture, in mm.

    The model has no fracture, so a run is compared with this value afterwards. The tests and analyses behind it have a slenderness of 50 to 200.
    Shorter braces are read from the edge of that range. For a square tube the authors call the result very conservative there. Ribs were not
    tested and add nothing here. ``expected`` is the expected yield stress in kPa, ``slender`` is KL/r.
    [REF L323 Ashwin Kumar and Sahoo 2018, DOI 10.1016/j.tws.2018.06.005, Eq. 2 with Table 7, pp. 358-359, and Eq. 3, p. 359]
    [REF docs/source/components/nonlinear_time_history/buckling_braces.py.md]
    """
    from components.nbc105.rc_section_design import E_STEEL

    ratio = brace["width_m"] / brace["wall_m"]
    strain = (ROUND_FRACTURE[0] * math.exp(ROUND_FRACTURE[1] * ratio) if brace.get("round") else
              2 * (expected / (2 * E_STEEL) + (.046 * (ratio - 4) ** -.2 * slender ** .3) ** 2))
    return 1e3 * length_m * strain


def deformation_limits(brace, clear_m=None):
    """Deformation of one saved brace at buckling and at yield, and how far it may go beyond them at life safety, in mm.

    ``brace`` is a row of Buckling_Braces.json. ``clear_m`` is its length between the beams that hold it. Without it the length of the model counts.
    ``width_use`` is the largest of the widths of tube wall and rib over their limit. The table does not name ribs: a rib along the middle of a face
    counts as an edge that holds the wall, and the rib itself as a free flange. ``whole_section_use`` tests that reading. It is the width over the
    limit of a plain wall that buckles at the same stress as tube and ribs together. A round tube follows its own row of the table, with the diameter
    over the wall as width. ``shortening_at_width_limit_mm`` gives a section below the width limit no extra room. NBC 105:2025 §9.3.3.2, printed p. 48, names no limits of its own.
    [REF ANSI/AISC 342-22 Table C3.4, printed pp. 38-39, §C3.3a.1, printed p. 32, §C3.4a.1b, printed p. 34]
    [REF ANSI/AISC 341-22 Table D1.1a, printed pp. 9.1-16 to 17; ANSI/AISC 360-22 §B4.1b(d), printed p. 16.1-22, §E3, printed pp. 16.1-40 to 41]
    [REF docs/source/components/nonlinear_time_history/buckling_braces.py.md]
    """
    from components.nbc105.rc_section_design import E_STEEL

    width, wall, length, ribs = brace["width_m"], brace["wall_m"], float(clear_m or brace["length_m"]), tuple(brace.get("ribs_m") or ())
    more_area, more_inertia = rib_section(width, ribs)
    inside = width - 2 * wall
    area, inertia = (round_section(width, wall) if brace.get("round") else
                     (width ** 2 - inside ** 2 + more_area, (width ** 4 - inside ** 4) / 12 + more_inertia))
    fy = brace["yield_kN"] / area / 1e3
    factor = EXPECTED_YIELD
    if "chs_basis" in brace:
        from components.nbc105.reinforcement_design import CHS_BASIS, CHS_OVERSTRENGTH
        if (brace["chs_basis"] != CHS_BASIS or not brace.get("round") or ribs
                or brace["expected_factor"] != CHS_OVERSTRENGTH or brace["E_MPa"] != E_STEEL
                or (clear_m is not None and float(clear_m) <= 0) or not math.isclose(fy, brace["fy_MPa"])
                or not math.isclose(length, brace["length_m"]) or not math.isclose(length, brace["effective_length_m"])):
            raise ValueError("CHS material or effective length differs from the recorded workpoints.")
        factor = brace["expected_factor"]
    expected, slender = factor * fy, length / math.sqrt(inertia / area)
    root, flat = math.sqrt(E_STEEL / expected), width - 3 * wall
    whole = None
    if ribs:
        from components.sections import strip_buckling

        whole = math.sqrt(4 * math.pi ** 2 * E_STEEL / 12 / (1 - strip_buckling.POISSON ** 2)
                          / strip_buckling.square_tube(round(width, 6), round(wall, 6), tuple(round(v, 6) for v in ribs))[0]) / (WALL_WIDTH * root)
    use = width / wall / (ROUND_WIDTH * root ** 2) if brace.get("round") else max((flat - ribs[1]) / 2 / wall / (WALL_WIDTH * root), ribs[0] / ribs[1] / (RIB_WIDTH * root), whole) if ribs else flat / wall / (WALL_WIDTH * root)
    elastic = math.pi ** 2 * E_STEEL / slender ** 2
    strength = .658 ** (expected / elastic) * expected if expected <= 2.25 * elastic else .877 * elastic
    buckling, yielding = (1e3 * length * stress / E_STEEL for stress in (strength, expected))
    shorter, longer = (ROUND_SHORTENING, ROUND_EXTENSION) if brace.get("round") else ((SHORTENING[0], -1., SHORTENING[1]), (EXTENSION[0], -1., EXTENSION[1]))
    beyond = lambda rule, start, width_use: LIFE_SAFETY * rule[0] * width_use ** rule[1] * (slender * math.sqrt(fy / E_STEEL)) ** rule[2] * start
    return dict(length_m=length, buckling_mm=buckling, yield_mm=yielding, shortening_mm=beyond(shorter, buckling, use), extension_mm=beyond(longer, yielding, use),
                fracture_range_mm=fracture_range(brace, length, slender, expected),
                shortening_at_width_limit_mm=beyond(shorter, buckling, max(use, 1.)), width_use=use, whole_section_use=whole)


def extension(ops, brace):
    """Change of the distance between the two source end nodes, in metres.

    [REF docs/source/components/nonlinear_time_history/buckling_braces.py.md]
    """
    a, b = (np.array(ops.nodeCoord(n)) + np.array(ops.nodeDisp(n)[:3]) for n in brace["ends"])
    return float(np.linalg.norm(b - a)) - brace["length_m"]
