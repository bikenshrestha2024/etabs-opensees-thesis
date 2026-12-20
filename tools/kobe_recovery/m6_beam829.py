"""Reversal test with the actual two beam halves, six connection arms and optional slab."""

import argparse
import csv
import json
import math
import hashlib
from pathlib import Path

# Object, lower X/Y of the local floor patch, floor elevation, check node and hinge I.
PATCHES = {"829": (14, 11, 72.2, 24291, 17106), "473": (8, 5, 7.6, 22228, 16867)}
METHODS = {
    "newton": ("Newton",),
    "search": ("NewtonLineSearch",),
    "initial_current": ("Newton", "-initialThenCurrent"),
}
FIELDS = "time_s displacement_m shear_kN slip_m iterations RY_rad right_Z_kN left_Z_kN free_force_kN free_moment_kNm balance_kN work_kJ".split()


def probe(
    op,
    asm,
    lh,
    m,
    plan,
    slab,
    floor,
    method,
    steps,
    dynamic,
    attach,
    smooth,
    methods=METHODS,
    oid="829",
):
    p = plan
    left, mid, right = p["header_stations"]
    scale = 0.005
    period = 0.4
    dt = period / steps

    op.wipe()
    op.model("basic", "-ndm", 3, "-ndf", 6)
    cells = slab if attach else []
    snodes = {n for s in cells for n in s["nodes"]}
    for n in sorted(snodes.union(left, mid, right)):
        op.node(n, *m["nodes"][str(n)])
        if dynamic and n not in left and n not in right:
            op.mass(n, *([m["nodal_mass"].get(str(n), 0.0)] * 3), 0.0, 0.0, 0.0)
        if n in left or n in right:
            op.fix(n, 1, 1, int(n in left), 1, 1, 1)
        elif n in snodes:
            op.fix(n, 1, 1, 0, 0, 0, 1)
    secs = {}
    for i, s in enumerate(cells, 1):
        asm._add_thin_floor_panel(op, i, s, secs, floor)
    _, labels = lh.build_lintel_beam_hinges(op, m, {oid: p})
    (ele,) = [k for k, e in labels.items() if e["category"] == "LINTEL_SHEAR_HINGE"]
    a, b = op.eleNodes(ele)
    points = (0.0, scale, -scale, scale, 0.0)
    path = [0.0]
    for u, v in zip(points, points[1:]):
        for i in range(1, steps + 1):
            theta = i / steps
            frac = 0.5 * (1 - math.cos(math.pi * theta)) if smooth else theta
            path.append(u + (v - u) * frac)
    if smooth:
        op.timeSeries("Path", 1, "-dt", dt, "-values", *path, "-useLast")
    else:
        op.timeSeries("Path", 1, "-dt", period, "-values", *points, "-useLast")
    op.pattern("Plain", 1, 1)
    for n in right:
        op.sp(n, 3, 1.0)
    op.constraints("Transformation")
    op.numberer("RCM")
    op.system("BandGeneral")
    op.test("NormDispIncr", 1e-8, 48)
    fallback = method == "fallback"
    op.algorithm(*methods["newton" if fallback else method])
    if dynamic:
        op.integrator("Newmark", 0.5, 0.25)
        op.analysis("Transient")
    else:
        op.integrator("LoadControl", dt)
        op.analysis("Static")

    if a != PATCHES[oid][4] or op.nodeCoord(a) != op.nodeCoord(b) or len(labels) != 9:
        raise ValueError("Mismatched hinge topology")
    rows = []
    prev_v = prev_u = work = 0.0
    free = [n for n in op.getNodeTags() if n not in left and n not in right]
    for i in range(steps * 4):
        if fallback:
            op.algorithm("Newton")
        code = op.analyze(1, dt) if dynamic else op.analyze(1)
        decision = "newton"
        if code and fallback:
            for decision in ("initial_current", "search"):
                if abs(op.getTime() - dt * i) > 1e-8:
                    raise ValueError("Clock rollback")
                op.algorithm(*methods[decision])
                code = op.analyze(1, dt) if dynamic else op.analyze(1)
                if not code:
                    break
        if code:
            if abs(op.getTime() - dt * i) > 1e-8:
                raise ValueError("Clock rollback")
            return rows, code
        if dynamic:
            op.reactions("-dynamic")
        else:
            op.reactions()
        reactions = {n: op.nodeReaction(n) for n in op.getNodeTags()}
        force = max(
            abs(reactions[n][j])
            for n in free
            for j in range(3)
            if n not in snodes or j == 2
        )
        moment = max(
            abs(reactions[n][j])
            for n in free
            for j in range(3, 6)
            if n not in snodes or j != 5
        )
        L, R = [math.fsum(reactions[n][2] for n in group) for group in (left, right)]
        inertia = (
            math.fsum(op.nodeMass(n, 3) * op.nodeAccel(n, 3) for n in free)
            if dynamic
            else 0.0
        )
        v, u = op.eleForce(ele)[8], op.nodeDisp(b, 3) - op.nodeDisp(a, 3)
        work += 0.5 * (prev_v + v) * (u - prev_u)
        prev_v, prev_u = v, u
        t = op.getTime()
        expected = path[i + 1]
        if (
            abs(t - (i + 1) * dt) > 1e-8
            or max(abs(op.nodeDisp(n, 3) - expected) for n in right) > 1e-10
        ):
            raise ValueError("Imposed motion")
        row = [
            t,
            op.nodeDisp(right[0], 3),
            v,
            u,
            op.testIter(),
            op.nodeDisp(PATCHES[oid][3], 5) if attach else 0.0,
            R,
            L,
            force,
            moment,
            L + R - inertia,
            work,
        ]
        if not all(map(math.isfinite, row)):
            raise ValueError("Nonfinite reversal")
        rows.append(row + [decision] if fallback else row)
    return rows, 0


def summarize(method, count, dynamic, slab, rows, code):
    if not rows or ((code == 0) != (len(rows) == 4 * count)):
        raise ValueError("Incomplete record")
    return dict(
        method=method,
        steps_per_leg=count,
        transient=dynamic,
        slab=slab,
        code=code,
        accepted=len(rows),
        time_s=rows[-1][0],
        iterations=sum(x[4] for x in rows),
        max_iter=max(r[4] for r in rows),
        work_kJ=rows[-1][11],
        **{FIELDS[j]: max(abs(r[j]) for r in rows) for j in (2, 3, 5, 8, 9, 10)},
    )


def run(study, dest, smooth=False, fallback=False, oid="829"):
    from components.model import assembly as asm
    from components.model import lintel_beam_hinge as lh
    import openseespy.opensees as op

    if __package__:
        from .m6_newton_probe import verify_newton
    else:
        from m6_newton_probe import verify_newton
    flag = verify_newton(op)["flag"]
    methods = {**METHODS, "initial_current": ("Newton", flag)}
    d = study / "Load_Path/SharedPair/XY"
    hashes = {}

    def read(name):
        b = (d / name).read_bytes()
        hashes[name] = hashlib.sha256(b).hexdigest()
        return json.loads(b)

    m = read("model/" + lh.DATA_FILENAME)
    scope = read("Native_Assembly_And_Gravity.json")["scope"]
    name = "M6_Coupling_Research_Demand.json"
    demand = read(name)
    if (
        scope["model_sha256"] != hashes["model/" + lh.DATA_FILENAME]
        or scope["input_sha256"] != hashes[name]
        or demand["header_attachment"] != "SHARED_NODES"
    ):
        raise ValueError("Unmatched model or demand")
    plans = lh.lintel_beam_hinge_plan(
        m,
        "TBI",
        model_dir=d / "model",
        demand_path=d / name,
        limit_state="ULS",
        support_case="PHYSICAL_32",
        mass_policy="SOURCE_DISTRIBUTED",
    )
    p = plans[oid]
    x0, y0, top, check, _ = PATCHES[oid]

    def inpatch(n):
        x, y, z = m["nodes"][str(n)]
        return x0 <= x <= x0 + 2 and y0 <= y <= y0 + 2 and abs(z - p["z_top"]) < 1e-6

    slab = [
        s
        for s in m["shells"]
        if s["category"] == "FLOOR" and all(inpatch(n) for n in s["nodes"])
    ]
    floor = read("Thin_Floor_Trial.json")
    if (
        len(slab) != 8
        or floor["element"] != "ShellDKGQ"
        or abs(p["z_top"] - top) > 1e-8
        or not any(check in s["nodes"] for s in slab)
    ):
        raise ValueError("Wrong attachment")
    dest.mkdir(exist_ok=False, parents=True)
    results = []
    path = dest / "History.csv"
    with path.open("x", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            ["method", "steps_per_leg", "transient", "slab", *FIELDS]
            + (["accepted_method"] if fallback else [])
        )
        for dynamic in [False, True]:
            for attach in [True, False]:
                for count in (40, 80, 160, 320) if dynamic else (10, 40, 100):
                    for method in ("fallback",) if fallback else METHODS:
                        try:
                            rows, code = probe(
                                op,
                                asm,
                                lh,
                                m,
                                p,
                                slab,
                                floor,
                                method,
                                count,
                                dynamic,
                                attach,
                                smooth,
                                methods,
                                oid,
                            )
                        finally:
                            op.wipe()
                        w.writerows([method, count, dynamic, attach, *r] for r in rows)
                        s = summarize(method, count, dynamic, attach, rows, code)
                        if fallback:
                            s["recoveries"] = {
                                k: sum(r[-1] == k for r in rows) for k in METHODS
                            }
                        results.append(s)
                        print(
                            method,
                            count,
                            dynamic,
                            attach,
                            s["accepted"],
                            s["max_iter"],
                            round(s["work_kJ"], 6),
                            format(s["free_force_kN"], ".2g"),
                            format(s["balance_kN"], ".2g"),
                            flush=True,
                        )
    receipt = dict(
        smooth=smooth,
        verified_flag=flag,
        hashes=hashes,
        native=op.version(),
        case=oid,
        sy_m=p["backbone"]["points"][0][0],
        vn_kN=p["vn_kN"],
        cases=results,
        history_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
    )
    (dest / "Results.json").write_text(
        json.dumps(receipt, indent=2, allow_nan=False), encoding="utf8"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", type=Path)
    parser.add_argument("dest", type=Path)
    parser.add_argument("--opening", choices=tuple(PATCHES), default="829")
    parser.add_argument("--fallback", action="store_true")
    parser.add_argument("--smooth", action="store_true")
    args = parser.parse_args()
    run(args.study, args.dest, args.smooth, args.fallback, args.opening)
