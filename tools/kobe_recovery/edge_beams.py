"""Separate main-beam alternative at the two free slab edges, on the refined mesh only."""

from collections import defaultdict
import json, math


def plan(case):
    """Require the original main beam properties, material and weight policy."""
    frames = [e for e in case.payload["frames"] if e["category"] == "BEAM"]
    cfg = json.loads(
        (case.root / "OpenSees_Complete_Model_Config_V118.json").read_bytes()
    )
    if cfg.get("etabs_beam_weight_policy") != "GROSS_SECTION_LENGTH":
        raise ValueError("Review edge weight convention")
    if not frames or case.payload.get("elastic_etabs_comparison", {}).get("ULS"):
        raise ValueError("Review main beam formulation and offsets")
    p = frames[0]["properties"]
    if p["section"] != "Beam 600*800" or any(
        e["properties"] != p
        or e.get("release_i")
        or e.get("release_j")
        or e.get("hinged_brace")
        for e in frames
    ):
        raise ValueError("Ambiguous main beam selection")
    if not math.isclose(p["A"], 0.48) or not all(
        math.isfinite(p[k]) and p[k] > 0 for k in ("weight", "J", "E", "G", "Iy", "Iz")
    ):
        raise ValueError("Invalid main beam section")
    return p


def install(op, case, dest, added):
    """Attach linear ULS beam segments to the same slab nodes. Add member mass exactly once."""
    p = plan(case)
    nodes = {}
    for n in [
        int(n) for d in case.payload["diaphragms"] for n in d["slave_node_tags"]
    ] + list(added):
        x, y, z = op.nodeCoord(n)
        key = (round(x, 7), round(y, 7), z)
        if key in nodes:
            raise ValueError("Ambiguous edge node")
        nodes[key] = n
    segments = []
    for d in case.payload["diaphragms"]:
        z = op.nodeCoord(int(d["master_tag"]))[2]
        for x in [8, 16]:
            tags = [nodes[x, 6 + j * 0.5, z] for j in range(13)]
            segments.append(tags)
    pairs = {(a, b) for tags in segments for a, b in zip(tags, tags[1:])}
    groups = {n: i for i, tags in enumerate(segments) for n in tags}
    if len(segments) != 50 or len(groups) != 650 or len(pairs) != 600:
        raise ValueError("Edge mesh cardinality")
    shared = defaultdict(int)
    for tag in op.getEleTags():
        ends = op.eleNodes(tag)
        if (
            len(ends) == 2
            and ends[0] in groups
            and groups[ends[0]] == groups.get(ends[1])
        ):
            raise ValueError("Existing beam along edge")
        if (
            op.eleType(tag) == "ShellMITC4"
            and len({op.nodeCoord(n)[2] for n in ends}) == 1
        ):
            for a, b in zip(ends, ends[1:] + ends[:1]):
                if (a, b) in pairs:
                    shared[a, b] += 1
                if (b, a) in pairs:
                    shared[b, a] += 1
    if set(shared) != pairs or set(shared.values()) != {1}:
        raise ValueError("Expected one slab panel per edge segment")
    # Same ULS .35 flexural modifiers, full torsion and linear transform as assembly.py.
    trans = 984002
    op.geomTransf("Linear", trans, 0.0, 0.0, 1.0)
    first = max(op.getEleTags()) + 1
    dm = defaultdict(float)
    for i, (a, b) in enumerate(sorted(pairs)):
        length = math.dist(op.nodeCoord(a), op.nodeCoord(b))
        if not math.isclose(length, 0.5, abs_tol=1.0e-7):
            raise ValueError("Invalid beam span")
        op.element(
            "elasticBeamColumn",
            first + i,
            a,
            b,
            p["A"],
            p["E"],
            p["G"],
            p["J"],
            0.35 * p["Iy"],
            0.35 * p["Iz"],
            trans,
        )
        for n in (a, b):
            dm[n] += length * p["A"] * p["weight"] / (2 * 9.81)
    for n, m in dm.items():
        v = op.nodeMass(n)
        op.mass(n, *[q + m if j < 3 else q for j, q in enumerate(v)])
    total = math.fsum(dm.values())
    if not math.isclose(total * 9.81, 300 * p["A"] * p["weight"], rel_tol=1.0e-9):
        raise ValueError("Edge mass")
    info = dict(
        section=p,
        source="main beam, gross section length",
        ULS_I_factor=0.35,
        members=len(segments),
        segments=len(pairs),
        first_element=first,
        member_nodes=segments,
        added_mass_t=total,
        added_weight_kN=total * 9.81,
        added_mass_by_node_t=dm,
        scope="Elastic modal alternative only. No existing supports, wall elements or slab loads changed.",
    )
    (dest / "Edge_Beams.json").write_text(json.dumps(info, indent=2))
    return total
