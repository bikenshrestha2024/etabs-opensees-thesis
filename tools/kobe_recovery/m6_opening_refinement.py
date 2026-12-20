"""Static spatial sensitivity of the level 2 opening 473 cut, in m and kN."""

import argparse
import csv
from hashlib import sha256
import json
import math
from pathlib import Path
import sys
from types import SimpleNamespace


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def key(x):
    return tuple(round(float(v), 8) for v in x)


def grid(points, n):
    """Preserve each corner, ordering and all four edges under subdivision."""
    require(n >= 1 and len(points) == 4, "panel")

    def at(i, j):
        a, b = i / n, j / n
        w = ((1 - a) * (1 - b), a * (1 - b), a * b, (1 - a) * b)
        return key(
            [
                sum(u * v for u, v in zip(w, coords, strict=True))
                for coords in zip(*points, strict=True)
            ]
        )

    for j in range(n):
        for i in range(n):
            yield at(i, j), at(i + 1, j), at(i + 1, j + 1), at(i, j + 1)


def floor_shares(pts):
    """Integrate N_i det(J) in global XY for a horizontal Q4 slab."""
    require(
        len(pts) == 4 and all(math.isclose(p[2], pts[0][2]) for p in pts),
        "Horizontal slab",
    )
    weights = [0.0] * 4
    signs = ((-1, -1), (1, -1), (1, 1), (-1, 1))

    def jac(x, y):
        u, v = (
            [
                sum(
                    p[axis] * s * (1 + t * y) / 4
                    for p, (s, t) in zip(pts, signs, strict=True)
                )
                for axis in (0, 1)
            ],
            [
                sum(
                    p[axis] * t * (1 + s * x) / 4
                    for p, (s, t) in zip(pts, signs, strict=True)
                )
                for axis in (0, 1)
            ],
        )
        return u[0] * v[1] - u[1] * v[0]

    for i, j in signs:
        require(jac(i, j) > 0, "Inverted or collapsed floor")
        x, y = i / math.sqrt(3), j / math.sqrt(3)
        area = jac(x, y)
        for k, (s, t) in enumerate(signs):
            weights[k] += (1 + s * x) * (1 + t * y) * area / 4
    return weights


def verify_floor_ledger(m):
    """Rebuild the four independent Q4 floor distributions at every source node."""
    from collections import defaultdict

    expected = defaultdict(float)
    actual = defaultdict(float)
    counts = defaultdict(int)
    total = 0.0
    panels = 0
    for cell in m["shells"]:
        if cell["category"] != "FLOOR":
            continue
        panels += 1
        prop = cell["properties"]
        shares = floor_shares([m["nodes"][str(n)] for n in cell["nodes"]])
        require(
            math.isclose(sum(shares), cell["area"], abs_tol=1e-8), "Floor plan area"
        )
        rates = {
            "Self Weight": prop["weight"] * prop["thickness"],
            "Live": 4.0,
            "Floor Finish": 1.5,
            "Partition": 1.5,
        }
        total += sum(shares)
        for n, s in zip(cell["nodes"], shares, strict=True):
            for name, q in rates.items():
                k = ("AREA:" + cell["object"], n, name)
                expected[k] += q * s
                counts[k] += 1
    for r in m["load_provenance"]:
        if r["component"] in ("self_weight_floor", "area_load"):
            k = (r["source"], r["node"], r["pattern"])
            actual[k] += r["downward_kN"]
            counts[k] -= 1
    require(
        expected and actual.keys() == expected.keys() and not any(counts.values()),
        "Missing or duplicate floor allocations",
    )
    peak = max(abs(v - actual[k]) for k, v in expected.items())
    require(peak < 1e-7, f"Slab nodal load difference {peak}")
    return panels, total, len(actual), peak


class Jamb:
    """Split only the four existing jamb arms, preserving section and endpoints."""

    def __init__(self, api, lookup, divisions):
        self.api, self.lookup, self.n = api, lookup, divisions
        self.tags = []

    def __getattr__(self, name):
        return getattr(self.api, name)

    def element(self, kind, tag, a, b, *args):
        if kind == "elasticBeamColumn":
            u, v = map(self.api.nodeCoord, (a, b))
            if u[0] in (8.0, 10.0):
                require(
                    u[:2] == v[:2] and u[1] == 6.0 and math.isclose(v[2] - u[2], 0.75),
                    "Unexpected arm",
                )
                prev = a
                for j in range(1, self.n + 1):
                    p = key([*u[:2], u[2] + (v[2] - u[2]) * j / self.n])
                    nxt = self.lookup[p]
                    t = tag if j == 1 else 29000000 + len(self.tags)
                    self.api.element(kind, t, prev, nxt, *args)
                    self.tags.append(t)
                    prev = nxt
                require(prev == b, "Arm coverage")
                return
        self.api.element(kind, tag, a, b, *args)


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def source(root):
    import m6_pier as pier
    import m6_joint215 as joint
    from components.model.lintel_beam_hinge import DATA_FILENAME

    path = root / "model" / DATA_FILENAME
    require(
        read(root / "Native_Assembly_And_Gravity.json")["scope"]["model_sha256"]
        == digest(path),
        "Model changed",
    )
    m = read(path)
    low, high, panels = pier.cross_section(m, 2, False)
    panels = panels + pier.cross_section(m, 2, "centre")[2]
    require(
        math.isclose(low, 3.8) and math.isclose(high, 7.6) and len(panels) == 120,
        "Storey",
    )
    xyz = {n: m["nodes"][str(n)] for cell in panels for n in cell["nodes"]}
    d = SimpleNamespace(xyz=xyz, top=[], masses={}, loads={})
    a = joint.Attachment(SimpleNamespace(read=read, digest=digest), root, d, True)
    require(
        a.plan["backbone"] is not None and a.plan["axis"] == 0, "Expected shear hinge"
    )
    return a, panels, xyz, digest(path)


def solve(api, data, n, slab, tied):
    import time

    started = time.perf_counter()
    a, panels, xyz, model_hash = data
    api.wipe()
    api.model("basic", "-ndm", 3, "-ndf", 6)
    stations = a.plan["header_stations"]
    original = {p for r in panels for p in r["nodes"]} | {
        p for s in stations for p in s
    }
    cells = panels + (a.cells if slab else [])
    original.update(p for cell in cells for p in cell["nodes"])
    lookup = {key(xyz[p]): p for p in sorted(original)}
    require(len(lookup) == len(original), "Coincident source nodes")
    for pt, p in lookup.items():
        api.node(p, *pt)
    floors = {}
    walls = {}
    tag = 0
    for parent in cells:
        prop = parent["properties"]
        floor = parent["category"] == "FLOOR"
        if not floor:
            material = tuple(prop[k] for k in ("E", "nu", "thickness"))
            if material not in walls:
                walls[material] = 100 + len(walls)
                api.section(
                    "ElasticMembranePlateSection", walls[material], *material, 0.0
                )
        for corners in grid([xyz[p] for p in parent["nodes"]], n):
            tag += 1
            for pt in corners:
                if pt not in lookup:
                    p = 1000000 + len(lookup)
                    api.node(p, *pt)
                    lookup[pt] = p
            nodes = [lookup[c] for c in corners]
            require(len(set(nodes)) == 4, "Collapsed cell")
            if floor:
                a.assembly._add_thin_floor_panel(
                    api,
                    tag,
                    dict(parent, nodes=nodes, area=sum(floor_shares(corners))),
                    floors,
                    a.floor,
                )
            else:
                api.element("ShellMITC4", tag, *nodes, walls[material])
    proxy = Jamb(api, lookup, n if tied else 1)
    _, labels = a.lh.build_lintel_beam_hinges(proxy, a.m, {"473": a.plan})
    (hinge,) = [t for t, v in labels.items() if v["category"] == "LINTEL_SHEAR_HINGE"]
    require(
        len(proxy.tags) == 4 * proxy.n
        and len(labels) == 9
        and tag == len(cells) * n * n,
        "Attachment coverage",
    )
    api.timeSeries("Linear", 1)
    api.pattern("Plain", 1, 1)
    base = []
    top = []
    for (x, y, z), p in lookup.items():
        if z == 3.8:
            api.fix(p, 1, 1, 1, 1, 1, 1)
            base.append(p)
        if z == 7.6:
            api.fix(p, 0, 1, 0, 0, 0, 1)
            api.sp(p, 1, 0.001)
            top.append(p)
    api.constraints("Transformation")
    api.numberer("RCM")
    api.system("UmfPack")
    api.test("NormDispIncr", 1e-11, 12)
    api.algorithm("Newton")
    api.integrator("LoadControl", 1.0)
    api.analysis("Static")
    require(
        api.analyze(1) == 0 and abs(api.getTime() - 1) < 1e-10, "Static equilibrium"
    )
    api.reactions()
    require(all(abs(api.nodeDisp(p, 1) - 0.001) < 1e-10 for p in top), "Top motion")
    fixed = set(base)
    guided = set(top)
    free = max(
        abs(api.nodeReaction(p, k))
        for p in api.getNodeTags()
        if p not in fixed
        for k in (range(1, 7) if p not in guided else (3, 4, 5))
    )
    import numpy as np

    resultant = np.zeros(6)
    for p in base + top:
        reaction = np.asarray(api.nodeReaction(p))
        resultant += reaction
        resultant[3:] += np.cross(api.nodeCoord(p), reaction[:3])
    require(
        np.max(abs(resultant[:3])) < 0.001 and np.max(abs(resultant[3:])) < 0.01,
        "Resultant imbalance",
    )
    shear = -sum(api.nodeReaction(p, 1) for p in base)
    balance = sum(api.nodeReaction(p, 1) for p in top) - shear
    vertical = sum(api.nodeReaction(p, 3) for p in base)
    axial = sum(api.nodeReaction(p, 3) for p in base if api.nodeCoord(p, 1) <= 8.0)
    force = api.eleForce(hinge)[8]
    i, j = api.eleNodes(hinge)
    slip = api.nodeDisp(j, 3) - api.nodeDisp(i, 3)
    chord = (api.nodeDisp(stations[-1][1], 3) - api.nodeDisp(stations[0][1], 3)) / 2
    require(abs(slip) < a.plan["backbone"]["points"][0][0], "Beyond first branch")
    require(
        all(
            math.isfinite(v)
            for v in [shear, axial, force, slip, free, chord, balance, vertical]
        )
        and shear > 0,
        "Response",
    )
    require(max(abs(balance), abs(vertical), free) < 0.001, "Unbalanced cut")
    return dict(
        slab=slab,
        conforming_arms=tied,
        division=n,
        panels=tag,
        base_shear_kN=shear,
        west_axial_kN=axial,
        hinge_shear_kN=force,
        slip_mm=slip * 1000,
        chord_mrad=chord * 1000,
        base_x_error_kN=balance,
        base_z_error_kN=vertical,
        max_free_component_kN_or_kNm=free,
        force_error_kN=max(abs(resultant[:3])),
        moment_error_kNm=max(abs(resultant[3:])),
        elapsed_s=time.perf_counter() - started,
        model_sha256=model_hash,
        demand_sha256=a.source,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path, help="SharedPair/XY run directory")
    p.add_argument("output", type=Path)
    args = p.parse_args()
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    import openseespy.opensees as api

    require(not args.output.exists(), "Output exists")
    data = source(args.root)
    ledger = verify_floor_ledger(data[0].m)
    require(
        ledger[0] == 14800 and math.isclose(ledger[1], 12000.0), "M6 floor coverage"
    )
    print("Integrated floors, area, allocations, max kN error:", ledger, flush=True)
    rows = []
    try:
        for slab in (False, True):
            for n in (1, 2, 4, 8):
                for tied in (True,) if n == 1 else (True, False):
                    row = solve(api, data, n, slab, tied)
                    print(
                        slab,
                        n,
                        tied,
                        *[round(v, 6) for v in list(row.values())[4:13]],
                        flush=True,
                    )
                    rows.append(row)
    finally:
        api.wipe()
    with args.output.open("x", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
