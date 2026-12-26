"""OpenSees shear-transfer coupon. Linear sensitivity only, N and mm.
[REF docs/validation/P25_BOUNDARY.md] Do not run in a live solver process.
"""

import itertools
from math import hypot, isclose

from components.nbc105.p25 import require
from components.nbc105.p25_restraint import T, grid, h


def coupon(width, height, k, refine=1):
    """Transfer the whole upper target between two different platens.

    Apply horizontal shear at the RC top, supported only by the steel base.
    Symmetry condenses the two equal concrete leaves and stud pairs. Both
    spring directions lie IN the plane, neither represents stud uplift.
    [REF docs/source/components/nbc105/p25_slip.py.md]"""
    import openseespy.opensees as ops

    require(k > 0 and refine in (1, 2, 4), "invalid coupon")
    pairs = grid(width, height)

    def axis(length, dim):
        keys = sorted({p[dim] for p in pairs} | {0.0, float(length)})
        return [
            a + (b - a) * i / refine
            for a, b in itertools.pairwise(keys)
            for i in range(refine)
        ] + [float(length)]

    x, y = axis(width, 0), axis(height, 1)
    nx, ny = len(x), len(y)
    target = 0.6 * h.RY * h.FY * T * width
    ns = nx * ny
    # Keep the FE mesh identical at the two surfaces. Vertical translation
    # on the loaded RC edge is fixed to model a rigid non-rotating platen.
    ops.wipe()
    try:
        ops.model("basic", "-ndm", 2, "-ndf", 2)
        eid = 0
        for offset, mat, e, nu, thick in [
            (0, 1, h.ES, 0.3, T),
            (ns, 2, 0.5 * 33541.02, 0.2, 600 - T),
        ]:
            ops.nDMaterial("ElasticIsotropic", mat, e, nu)
            for j, v in enumerate(y):
                for i, u in enumerate(x):
                    node = offset + j * nx + i + 1
                    ops.node(node, u, v)
                    if not j and not offset:
                        ops.fix(node, 1, 1)
                    if j == ny - 1 and offset:
                        ops.fix(node, 0, 1)
                        if i:
                            ops.equalDOF(node - i, node, 1)
                    if i and j:
                        eid += 1
                        ops.element(
                            "quad",
                            eid,
                            node - nx - 1,
                            node - nx,
                            node,
                            node - 1,
                            thick,
                            "PlaneStress",
                            mat,
                        )
        ops.uniaxialMaterial("Elastic", 3, 2 * k * 1000.0)
        connectors = []
        for u, v in pairs:
            tag = 1 + x.index(u) + nx * y.index(v)
            eid += 1
            ops.element("zeroLength", eid, tag, tag + ns, "-mat", 3, 3, "-dir", 1, 2)
            connectors.append((u, v, tag, eid))
        ops.timeSeries("Linear", 1)
        ops.pattern("Plain", 1, 1)
        control = 2 * ns - nx + 1
        ops.load(control, target, 0.0)
        ops.constraints("Transformation")
        ops.numberer("RCM")
        ops.system("BandSPD")
        ops.integrator("LoadControl", 1.0)
        ops.algorithm("Linear")
        ops.analysis("Static")
        require(ops.analyze(1) == 0, "unstable transfer coupon")
        ops.reactions()
        reaction = sum(ops.nodeReaction(tag, 1) for tag in range(1, nx + 1))
        demands = []
        for u, v, n, e in connectors:
            a, b = ops.nodeDisp(n), ops.nodeDisp(n + ns)
            s = hypot(a[0] - b[0], a[1] - b[1])
            fx, fy = ops.eleForce(e)[:2]
            require(isclose(hypot(fx, fy), 2000 * k * s, abs_tol=1e-5), "spring force")
            demands.append((s, u, v, fx))
        require(
            isclose(-reaction, target, rel_tol=1e-7)
            and isclose(-sum(q[3] for q in demands), target, rel_tol=1e-7),
            "transfer imbalance",
        )
        s, u, v, _ = max(demands)
        load = k * s
        capacity = h.steel_limits(19)[0]
        return {
            "width_mm": width,
            "height_mm": height,
            "k_kN_mm_per_stud": k,
            "mesh": refine,
            "nodes": 2 * ns,
            "studs": len(pairs) * 2,
            "target_kN": target / 1000,
            "base_kN": -reaction / 1000,
            "travel_mm": ops.nodeDisp(control, 1),
            "slip_mm": s,
            "x_mm": u,
            "z_mm": v,
            "peak_stud_kN": load,
            "peak_to_mean": load * 2000 * len(pairs) / target,
            "steel_shear_use": load / capacity,
            "release": "OPEN",
        }
    finally:
        ops.wipe()


def write(out):
    """Run the shear transfer coupons and write their table. [REF docs/source/components/nbc105/p25_slip.py.md]"""
    import csv

    out.mkdir(exist_ok=True, parents=True)
    rows = [
        coupon(w, h, k, r)
        for w in (1250, 1550)
        for h in (1180, 1480)
        for k in (25, 100, 400)
        for r in (1, 2, 4)
    ]
    with (out / "Slip.csv").open("w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return rows
