"""Conforming local slab refinement for Export 5. No site supports, springs or edge beams added."""

from collections import Counter, defaultdict
import math


def template():
    """Preserve all stations on wall and lintel lines. Split only shared interior edges or free edges."""
    cells = []
    for i in range(4):
        for j in range(6):
            if i < 3 and 0 < j < 5:
                split = {0, 1, 2, 3}
            elif i < 3:
                split = {2 if j == 0 else 0, 3 if i % 2 == 0 else 1}
            elif 0 < j < 5:
                split = {3, 2 if j % 2 else 0}
            else:
                split = set()
            v = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            mid = [
                ((a + c) / 2, (b + d) / 2) for (a, b), (c, d) in zip(v, v[1:] + v[:1])
            ]
            centre = (i + 0.5, j + 0.5)
            if not split:
                cells.append(v)
            elif len(split) == 4:
                for k in range(4):
                    cells.append([v[k], mid[k], centre, mid[k - 1]])
            else:
                (k,) = [k for k in split if (k - 1) % 4 in split]
                ring = [v[(k + t) % 4] for t in range(4)]
                cells.extend(
                    [
                        [ring[0], mid[k], centre, mid[k - 1]],
                        [mid[k], ring[1], ring[2], centre],
                        [centre, ring[2], ring[3], mid[k - 1]],
                    ]
                )
    return [[(8 + x, y + 6) for x, y in c] for c in cells] + [
        [(16 - x, y + 6) for x, y in reversed(c)] for c in cells
    ]


def weights(points):
    """Exact bilinear area weights via 2x2 Gauss integration. Four equal quarters would bias transitions."""
    w = [0.0] * 4
    signs = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
    for a, b in signs:
        r, s = a / math.sqrt(3), b / math.sqrt(3)

        def grad(idx):
            return (
                sum(p[idx] * i * (1 + j * s) / 4 for p, (i, j) in zip(points, signs)),
                sum(p[idx] * j * (1 + i * r) / 4 for p, (i, j) in zip(points, signs)),
            )

        xr, xs = grad(0)
        yr, ys = grad(1)
        jac = xr * ys - xs * yr
        if jac <= 0:
            raise ValueError("Invalid patch Jacobian")
        for k, (i, j) in enumerate(signs):
            w[k] += jac * (1 + i * r) * (1 + j * s) / 4
    return w


def check(cells):
    uses = Counter()
    nodal = defaultdict(float)
    for c in cells:
        for a, b in zip(c, c[1:] + c[:1]):
            uses[tuple(sorted((a, b)))] += 1
        for p, w in zip(c, weights(c)):
            nodal[p] += w
    if not set(uses.values()) <= {1, 2}:
        raise ValueError("Nonmanifold patch")
    boundary = {edge for edge, n in uses.items() if n == 1}
    expected = {((x, y), (x + 1, y)) for x in range(8, 16) for y in (6, 12)}
    expected.update(
        ((x, 6 + j / 2), (x, 6 + (j + 1) / 2)) for x in (8, 16) for j in range(12)
    )
    if boundary != expected or any(
        uses[((12, j), (12, j + 1))] != 2 for j in range(6, 12)
    ):
        raise ValueError("Check all interface edges")
    if not math.isclose(math.fsum(nodal.values()), 48.0, abs_tol=1.0e-10):
        raise ValueError("Patch area")
    return dict(nodal)


def deploy(op, case, dest):
    """Fresh elastic modal domain only, after removal of load patterns, before eigensolution."""
    import json

    if op.getPatterns() or op.getTime() != 0:
        raise ValueError("Requires unloaded elastic modal domain")
    mesh = template()
    area = check(mesh)
    before = defaultdict(float)
    for x in range(8, 16):
        for y in range(6, 12):
            for p in [(x, y), (x + 1, y), (x, y + 1), (x + 1, y + 1)]:
                before[p] += 0.25
    slaves = [int(n) for d in case.payload["diaphragms"] for n in d["slave_node_tags"]]
    # Source node 123 is nanometres off the ideal intersection. Match only, never move it.
    nodes = {
        (round(x, 7), round(y, 7), z): n
        for n in slaves
        for x, y, z in [op.nodeCoord(n)]
    }
    if len(nodes) != len(slaves):
        raise ValueError("Coincident floor nodes")
    old = {}
    for t in op.getEleTags():
        if op.eleType(t) != "ShellMITC4":
            continue
        pts = [op.nodeCoord(n) for n in op.eleNodes(t)]
        if len({p[2] for p in pts}) == 1 and all(
            8 <= x <= 16 and 6 <= y <= 12 for x, y, z in pts
        ):
            old[t] = pts
    if len(old) != 1200:
        raise ValueError("Expected 48 quadrilaterals on each of 25 levels")
    for t in old:
        op.remove("element", t)
    etag = max(op.getEleTags()) + 1
    ntag = max(op.getNodeTags()) + 1
    # Match the existing modal reference's membrane and flexural stiffness exactly.
    p = next(e["properties"] for e in case.payload["shells"] if e["object"] == "866")
    factor = json.loads(
        (case.root / "OpenSees_Complete_Model_Config_V118.json").read_bytes()
    )["slab_bending_factor"]
    root = math.sqrt(factor)
    op.section(
        "ElasticMembranePlateSection",
        985001,
        p["E"] / root,
        p["nu"],
        p["thickness"] * root,
        0.0,
    )
    stats = []
    added = {}
    for d in case.payload["diaphragms"]:
        z = op.nodeCoord(int(d["master_tag"]))[2]
        if any((x, y, z) not in nodes for x, y in before):
            raise ValueError("Missing source slab node")
        mu = op.nodeMass(nodes[9, 9, z], 3)
        assert math.isclose(mu, op.nodeMass(nodes[8, 9, z], 3) * 2, rel_tol=1e-8)
        new = []
        change = []
        for (x, y), w in area.items():
            key = (x, y, z)
            if key not in nodes:
                op.node(ntag, *key)
                new.append(ntag)
                nodes[key] = ntag
                ntag += 1
            n = nodes[key]
            delta = (w - before.get((x, y), 0)) * mu
            vec = op.nodeMass(n)
            assert (
                abs(vec[0] - vec[2]) < 1.0e-8
                and abs(vec[1] - vec[2]) < 1.0e-8
                and vec[2] + delta > 0
            )
            op.mass(n, *[v + delta if i < 3 else v for i, v in enumerate(vec)])
            change.append((x, y, delta))
        if len(new) != 118:
            raise ValueError("Unexpected new floor node count")
        added.update({n: int(d["master_tag"]) for n in new})
        op.rigidDiaphragm(3, int(d["master_tag"]), *new)
        for c in mesh:
            op.element("ShellMITC4", etag, *[nodes[x, y, z] for x, y in c], 985001)
            etag += 1
        diff = [
            math.fsum(dm * fun(x, y) for x, y, dm in change)
            for fun in (
                lambda x, y: 1,
                lambda x, y: x,
                lambda x, y: y,
                lambda x, y: (x - 12) ** 2 + (y - 9) ** 2,
            )
        ]
        assert max(map(abs, diff[:3])) < 1.0e-8
        stats.append(
            dict(z=z, added=len(new), mass_change_t=diff[0], polar_change_tm2=diff[3])
        )
    (dest / "Patch.json").write_text(
        json.dumps(dict(levels=stats, panels=len(mesh)), indent=2)
    )
    return added
