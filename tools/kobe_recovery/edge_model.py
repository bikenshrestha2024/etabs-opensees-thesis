"""Persist the checked modal edge option as a separate OpenSees gravity assembly (kN, m, s)."""

import itertools
import json
import math
from collections import Counter, defaultdict

SW = "Self Weight"


def require(ok, what):
    if not ok:
        raise ValueError(what)


def close(a, b, label, tol=1e-6):
    require(math.isclose(a, b, rel_tol=0, abs_tol=tol), f"{label}: {a} vs {b}")


def integrate(xyz, vectors):
    """Sum signed forces and moments about the project global origin."""
    total = [0.0] * 6
    for n, (a, b, c, d, e, f) in vectors.items():
        x, y, z = xyz[str(n)]
        for i, q in enumerate(
            (a, b, c, d + y * c - z * b, e + z * a - x * c, f + x * b - y * a)
        ):
            total[i] += q
    return total


def edge_paths(chains, panels, frames):
    groups = {n: i for i, row in enumerate(chains) for n in row}
    require(
        len(groups) == 13 * len(chains) and all(len(row) == 13 for row in chains),
        "Duplicate or missing edge stations",
    )
    pairs = {
        tuple(sorted((a, b))) for row in chains for a, b in itertools.pairwise(row)
    }
    for frame in frames:
        a, b = frame["nodes"]
        require(a not in groups or groups[a] != groups.get(b), "Duplicate beam on edge")
    uses = Counter()
    for r in panels:
        if r["category"] == "FLOOR":
            v = r["nodes"]
            for a, b in zip(v, v[1:] + v[:1]):
                uses[tuple(sorted((a, b)))] += 1
    require(all(uses[p] == 1 for p in pairs), "Missing or duplicate slab contact")


def audit_weights(d):
    """Compare physical gross weights, provenance by object and every nodal vertical load."""
    expected = Counter()
    by_kind = Counter()
    for prefix, rows in (("FRAME:", d["frames"]), ("AREA:", d["shells"])):
        for row in rows:
            p = row["properties"]
            xyz = [d["nodes"][str(n)] for n in row["nodes"]]
            if prefix == "FRAME:":
                length = math.dist(*xyz)
                close(row["length"], length, "Frame length")
                v = length * p["A"]
            else:
                # Norm of vector area from diagonals of each planar quadrilateral.
                a, b, c, e = xyz
                u = [x - y for x, y in zip(c, a)]
                w = [x - y for x, y in zip(e, b)]
                area = (
                    math.sqrt(
                        sum((u[i] * w[i - 1] - u[i - 1] * w[i]) ** 2 for i in range(3))
                    )
                    / 2
                )
                close(row["area"], area, "Panel area")
                v = area * p["thickness"]
            expected[prefix + row["object"]] += v * p["weight"]
            by_kind[row["category"]] += v * p["weight"]
    actual = Counter()
    nodal = Counter()
    for r in d["load_provenance"]:
        if r["pattern"] == SW:
            actual[r["source"]] += r["downward_kN"]
        nodal[r["pattern"], str(r["node"])] += r["downward_kN"]
    require(expected.keys() == actual.keys(), "Unmatched self-weight sources")
    for k, w in expected.items():
        close(actual[k], w, k)
    for pat, vectors in d["unfactored_patterns"].items():
        for tag, v in vectors.items():
            close(nodal.pop((pat, tag), 0), -v[2], (pat, tag))
    require(not nodal, "Extra provenance entries")
    return dict(by_kind)


def patch(d, reference):
    """Replace only complete original area objects, conserving the parent load and moments."""
    import numpy as np
    from core_patch import check, template, weights

    cells = template()
    area = check(cells)
    xyz = d["nodes"]
    with np.load(reference / "Node_Map.npz") as m:
        slaves = {int(m["nodes"][j]): m["xyz"][j].tolist() for j in m["slab"]}
    old = {n for g in d["diaphragms"] for n in g["slave_node_tags"]}
    require(
        old <= slaves.keys() and all(xyz[str(n)] == slaves[n] for n in old),
        "Slab coordinates changed",
    )
    new = set(slaves) - old
    require(
        len(new) == 2950 and not new.intersection(map(int, xyz)), "Patch station IDs"
    )
    xyz.update({str(n): slaves[n] for n in new})
    lookup = {(round(x, 7), round(y, 7), z): n for n, (x, y, z) in slaves.items()}
    require(len(lookup) == len(slaves), "Coincident floor stations")
    patches = {}
    retained = []
    for r in d["shells"]:
        points = [xyz[str(n)] for n in r["nodes"]]
        if r["category"] == "FLOOR" and all(
            8 <= x <= 16 and 6 <= y <= 12 for x, y, z in points
        ):
            key = (
                round(min(p[0] for p in points)),
                round(min(p[1] for p in points)),
                points[0][2],
            )
            require(
                key not in patches and abs(r["area"] - 1) < 1e-7, "Original slab cells"
            )
            patches[key] = r
        else:
            retained.append(r)
    sources = {"AREA:" + r["object"] for r in patches.values()}
    require(
        len(patches) == 1200
        and len(sources) == 50
        and not any("AREA:" + r["object"] in sources for r in retained),
        "Partial slab object",
    )
    patterns = d["unfactored_patterns"]
    records = []
    prototypes = defaultdict(dict)
    count = Counter()
    for r in d["load_provenance"]:
        obj = r["source"]
        if obj not in sources:
            records.append(r)
            continue
        pat = r["pattern"]
        if pat in prototypes[obj]:
            close(
                r["downward_kN"],
                prototypes[obj][pat]["downward_kN"],
                "Nonuniform parent pressure",
            )
        prototypes[obj][pat] = r
        count[obj, pat] += 1
        patterns[pat][str(r["node"])][2] += r["downward_kN"]
    require(
        len(count) == 200
        and set(count.values()) == {96}
        and all(
            set(p) == {SW, "Live", "Partition", "Floor Finish"}
            for p in prototypes.values()
        ),
        "Patch load coverage",
    )
    for g in d["diaphragms"]:
        z = g["master_xyz"][2]
        added = [lookup[x, y, z] for x, y in area if lookup[x, y, z] in new]
        require(len(added) == 118, "Unexpected storey patch")
        g["slave_node_tags"].extend(added)
        for pts in cells:
            source = patches[
                math.floor(sum(x for x, y in pts) / 4),
                math.floor(sum(y for x, y in pts) / 4),
                z,
            ]
            ids = [lookup[x, y, z] for x, y in pts]
            w = weights(pts)
            retained.append(dict(source, nodes=ids, area=sum(w)))
            for pat, r in prototypes["AREA:" + source["object"]].items():
                for n, fraction in zip(ids, w):
                    down = r["downward_kN"] * 4 * fraction
                    patterns[pat].setdefault(str(n), [0.0] * 6)[2] -= down
                    records.append(dict(r, node=n, downward_kN=down))
    d["shells"] = retained
    d["load_provenance"] = records


def apply(d, cfg, ref, p):
    from components.model.assembly import _consistent_segment_load

    info = json.loads((ref / "Edge_Beams.json").read_bytes())
    chains = info["member_nodes"]
    require(
        p == info["section"] and len(chains) == 50, "Main beam properties or span count"
    )
    base = audit_weights(d)
    patterns = d["unfactored_patterns"]
    before = {k: integrate(d["nodes"], v) for k, v in patterns.items()}
    patch(d, ref)
    edge_paths(chains, d["shells"], d["frames"])
    for k, v in patterns.items():
        for x, y in zip(before[k], integrate(d["nodes"], v)):
            close(x, y, "Conserve slab force/moment", 1e-4)
    beam = next(
        e for e in d["frames"] if e["category"] == "BEAM" and e["basis"][0] == [0, 1, 0]
    )
    start = len(d["frames"])
    ids = [str(8000001 + i) for i in range(len(chains))]
    require(
        not set(ids).intersection(e["object"] for e in d["frames"]),
        "Frame ID collision",
    )
    extra = defaultdict(lambda: [0.0] * 6)
    q = p["A"] * p["weight"]
    for i, row in enumerate(chains):
        z = d["diaphragms"][i // 2]["master_xyz"][2]
        for j, n in enumerate(row):
            close(
                math.dist(d["nodes"][str(n)], (8 + 8 * (i % 2), 6 + j * 0.5, z)),
                0,
                "Edge coordinates",
                1.0e-7,
            )
        for j, (a, b) in enumerate(itertools.pairwise(row)):
            length = math.dist(d["nodes"][str(a)], d["nodes"][str(b)])
            e = dict(
                beam,
                object=ids[i],
                nodes=[a, b],
                length=length,
                start=0.5 * j,
                end=0.5 * (j + 1),
                edge_beam=True,
            )
            d["frames"].append(e)
            w = [0, 0, -q]
            f = _consistent_segment_load(length, e["basis"], 0, length, w, w)
            for n, v in [(a, f[:6]), (b, f[6:])]:
                for k, x in enumerate(v):
                    patterns[SW][str(n)][k] += x
                    extra[str(n)][k] += x
                d["load_provenance"].append(
                    {
                        "source": "FRAME:" + ids[i],
                        "component": "self_weight_beam",
                        "joint_volume_retained_ratio": 1.0,
                        "beam_self_weight_policy": "GROSS_SECTION_LENGTH",
                        "pattern": SW,
                        "node": n,
                        "downward_kN": -v[2],
                    }
                )
    added = integrate(d["nodes"], extra)
    for a, b in zip(added, [0, 0, -300 * q, -2700 * q, 3600 * q, 0]):
        close(a, b, "Added force/moment", 1e-4)
    close(-added[2], info["added_weight_kN"], "Added weight")
    totals = audit_weights(d)
    for k, x in base.items():
        close(totals[k] - x, 300 * q if k == "BEAM" else 0, k)
    gravity = {}
    mass = dict.fromkeys(d["nodes"], 0.0)
    for k, values in patterns.items():
        gf = cfg["gravity_factors"][k]
        mf = cfg["mass_factors"][k]
        require(
            gf == mf == (0.3 if k == "Live" else 1.0),
            "Unexpected preload or mass factor",
        )
        gravity[k] = {n: [x * gf for x in v] for n, v in values.items()}
        for n, v in values.items():
            mass[n] -= v[2] * mf / 9.81
    close(
        math.fsum(mass.values()) - math.fsum(d["nodal_mass"].values()),
        info["added_mass_t"],
        "Added mass",
    )
    ledger = {k: -math.fsum(v[2] for v in vs.values()) for k, vs in gravity.items()}
    for k in list(d):
        if k.endswith("_audit"):
            d.pop(k)
    d.update(
        gravity=gravity,
        nodal_mass=mass,
        gravity_by_pattern_kN=ledger,
        total_downward_load_kN=sum(ledger.values()),
    )
    return {
        "first_tag": 100001 + start,
        "objects": ids,
        "chains": chains,
        "weights_kN": totals,
        "added_kN": -added[2],
        "added_mass_t": -added[2] / 9.81,
        "loads": extra,
        "original_kN": -before[SW][2],
    }
