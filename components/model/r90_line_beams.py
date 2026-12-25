"""R90 line-member identities for direct OpenSees and Studio geometry review.

[REF docs/source/components/model/r90_line_beams.py.md]
"""

import math

from . import lintel_beam_hinge as hinge


def line_inventory(model, wall_plan):
    """Independently predict the two beam halves, elastic spring and load transfers.

    [REF docs/source/components/model/r90_line_beams.py.md]
    """
    plan = hinge.lintel_beam_hinge_plan(model, "TBI", with_demand=False)
    sides = ("left", "right")
    edges = {(p[s + "_bottom"], p[s + "_top"]) for p in plan.values() for s in sides}
    ties = hinge._jamb_tie_nodes(model, plan, edges, set(map(int, model["nodes"])))
    if len(plan) != 100 or set(ties) != edges:
        raise ValueError("R90 needs all 100 beams with both pier ties")
    last = max(
        [
            *map(int, model["nodes"]),
            *map(int, wall_plan["new_nodes"]),
            *(g["master_tag"] for g in model["diaphragms"]),
        ]
    )
    nodes, members = {}, {}
    for i, (oid, p) in enumerate(plan.items()):
        if p.get("header_stations") or not all(
            math.isclose(p[k], v)
            for k, v in (("ln_m", 2.0), ("depth_m", 1.5), ("tw_m", 0.6))
        ):
            raise ValueError(f"Unexpected coupling geometry at {oid}")
        left, right, m1, m2 = range(last + 4 * i + 1, last + 4 * i + 5)
        for n, s in ((left, "left"), (right, "right"), (m1, "mid"), (m2, "mid")):
            a, b = (model["nodes"][str(p[s + k])] for k in ("_bottom", "_top"))
            nodes[n] = [(u + v) / 2 for u, v in zip(a, b, strict=True)]
        if any(
            not math.isclose(math.dist(nodes[end], nodes[m1]), 1.0)
            for end in (left, right)
        ):
            raise ValueError(f"Unexpected coupling midpoint at {oid}")
        tag = hinge.ELEMENT_TAG_BASE + 3 * i
        members[tag + 1] = ("COUPLING BEAM", oid, [left, m1])
        members[tag + 2] = ("COUPLING BEAM", oid, [m2, right])
        members[tag + 3] = ("elastic joint", oid, [m1, m2])
        tag = hinge.RIGID_LINK_TAG_BASE + 8 * i
        for j, (n, s) in enumerate(zip((left, right), sides)):
            a, b = p[s + "_bottom"], p[s + "_top"]
            members[tag + j + 1] = ("jamb tie", oid, [n, *ties[a, b]])
            members[tag + 3 + j * 2] = ("transfer arm", oid, [a, n])
            members[tag + 4 + j * 2] = ("transfer arm", oid, [n, b])
        members[tag + 7] = ("transfer arm", oid, [m1, p["mid_top"]])
        members[tag + 8] = ("transfer arm", oid, [p["mid_bottom"], m2])
    return nodes, members, set(plan)
