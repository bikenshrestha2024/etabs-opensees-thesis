"""Spatial control for the nonlinear M6 level 2 cut. Uses only committed XY motion."""

import os, sys, math, json, csv, argparse
from pathlib import Path
from types import SimpleNamespace
from hashlib import sha256


def run(root, split, subdivide, size, trial=None):
    import time
    import numpy as np
    import history as h

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import m6_joint215 as joint
    import m6_pier as pier
    import m6_pier_dynamic as dyn
    from m6_opening_refinement import Jamb, grid, key, require, floor_shares

    home = root / "M6_Edge_Kobe"
    target = 2.8375
    folder = (
        home
        / "Load_Path"
        / "Joint215"
        / f"integrated{size}_{'continuous' if subdivide else 'stations'}_{split}"
    )
    if trial is not None:
        require(
            size == split == 1 and subdivide, "Use original mesh and shared attachments"
        )
        folder = (
            home / "Load_Path" / "Step_Trials" / ("Joint_" + "_".join(map(str, trial)))
        )
        folder.parent.mkdir(exist_ok=True, parents=True)
    require(not folder.exists(), "Run exists")
    d = joint.join(
        *(
            dyn.inputs(h, pier, home, joint.SOURCE, 2, side, target, committed=True)
            for side in ("centre", False)
        )
    )
    a = joint.Attachment(h, home / joint.SOURCE, d, True)
    lookup = {key(x): n for n, x in d.xyz.items()}
    require(len(lookup) == len(d.xyz), "Coincident source nodes")
    d.xyz = {n: np.array(x) for n, x in d.xyz.items()}
    with (root / "Edge_Beams/Gravity/M6/Seismic_Storeys.csv").open(
        encoding="utf-8-sig"
    ) as f:
        force = next(r for r in csv.DictReader(f) if int(r["storey"]) == 2)

    def totals(q):
        return np.sum([np.r_[1, d.xyz[n]] * v for n, v in q.items()], axis=0)

    area_mass = a.m["nodal_mass"]["12028"]
    for cell in a.cells:
        ns = cell["nodes"]
        shares = floor_shares([d.xyz[n] for n in ns])
        require(math.isclose(sum(shares), cell["area"], abs_tol=1e-9), "Slab area")
        for n, area in zip(ns, shares, strict=True):
            correction = area_mass * (area - cell["area"] / 4)
            d.masses[n] += correction
            d.loads[n] += 9.81 * correction
    before = [totals(q) for q in (d.masses, d.loads)]
    children = {}
    slabs = []
    for p in d.panels + a.cells:
        nodes = tuple(p["nodes"])
        floor = p["category"] == "FLOOR"
        prop = p["properties"]
        mass = p["area"] * (
            a.m["nodal_mass"]["12028"]
            if floor
            else prop["thickness"] * prop["weight"] / 9.81
        )
        parts = []
        for corners in grid([d.xyz[n] for n in nodes], size):
            for pt in corners:
                if pt not in lookup:
                    n = 1000000 + len(lookup)
                    lookup[pt] = n
                    d.xyz[n] = np.array(pt)
                    if pt[2] == 3.8:
                        d.base.append(n)
                    if pt[2] == 7.6:
                        d.top.append(n)
            parts.append(tuple(lookup[x] for x in corners))
        for cell in [nodes] + parts:
            scale = -1 if cell is nodes else 1 / size**2
            if floor:
                shares = floor_shares([d.xyz[n] for n in cell])
                contributions = [
                    v * area_mass * (-1 if cell is nodes else 1) for v in shares
                ]
            else:
                contributions = [mass * scale / 4] * 4
            for n, dm in zip(cell, contributions, strict=True):
                d.masses[n] = d.masses.get(n, 0.0) + dm
                if floor:
                    d.loads[n] = d.loads.get(n, 0.0) + 9.81 * dm
        if floor:
            slabs.extend(
                dict(p, nodes=list(c), area=sum(floor_shares([d.xyz[n] for n in c])))
                for c in parts
            )
        else:
            children[d.tags[nodes]] = parts
            i, j = nodes[2:]
            x, y, z = key(d.xyz[i])
            if z == 7.6 and size == 2:
                mid = lookup[key((d.xyz[i] + d.xyz[j]) / 2)]
                axis = "X" if abs(x - d.xyz[j][0]) > 1e-6 else "Y"
                w = (
                    np.linalg.norm(d.xyz[i] - d.xyz[j])
                    * float(force["wall_" + axis + "_kN"])
                    / (16 if axis == "X" else 18)
                )
                for k in (i, j):
                    d.loads[k] -= w / 4
                d.loads[mid] = d.loads.get(mid, 0.0) + w / 2
    for q, orig in zip((d.masses, d.loads), before, strict=True):
        require(
            min(q.values()) > 0 and np.allclose(totals(q), orig, rtol=1e-8, atol=1e-6),
            "Load or first moment mismatch",
        )
    require(len(slabs) == 8 * size**2 and len(children) == 120, "Panel coverage")

    class Refined:
        def __init__(self):
            self.count = 0
            self.log = []
            self.parent = {}

        def __getattr__(self, name):
            return getattr(h.ops, name)

        def element(self, kind, tag, *args):
            require(kind == "ShellMITC4" and tag in children, "Unexpected cut element")
            for row in children[tag]:
                self.count += 1
                self.parent[3000000 + self.count] = tag
                h.ops.element(kind, 3000000 + self.count, *row, args[-1])

        def build(self, api, d, confined):
            require(
                confined == 80 and self.count == 120 * size**2, "Changed confinement"
            )
            sections = {}
            for k, cell in enumerate(slabs, 1):
                a.assembly._add_thin_floor_panel(h.ops, k, cell, sections, a.floor)
            proxy = Jamb(h.ops, lookup, size if subdivide else 1)
            _, labels = a.lh.build_lintel_beam_hinges(proxy, a.m, {"473": a.plan})
            (self.hinge,) = [
                t for t, v in labels.items() if v["category"] == "LINTEL_SHEAR_HINGE"
            ]
            (dupe,) = set(h.ops.getNodeTags()) - set(d.xyz)
            d.xyz[dupe] = np.array(h.ops.nodeCoord(dupe))
            require(len(proxy.tags) == 4 * proxy.n and len(labels) == 9, "Arm coverage")
            self.incident = {
                t: h.ops.eleNodes(t).index(215) * 6 + 2
                for t in h.ops.getEleTags()
                if 215 in h.ops.eleNodes(t)
            }
            require(
                len(self.incident) == 3
                and {self.parent.get(t, 0) for t in self.incident}
                == {118470, 118471, 0},
                "Joint 215 connectivity",
            )

        def sample(self, api, t):
            i, j = api.eleNodes(self.hinge)
            f = {
                self.parent.get(t, 0): api.eleForce(t)[k]
                for t, k in self.incident.items()
            }
            self.log.append(
                [
                    t,
                    api.eleForce(self.hinge)[8],
                    api.nodeDisp(j, 3) - api.nodeDisp(i, 3),
                    api.nodeReaction(215, 3),
                    api.nodeReaction(18659, 3),
                    sum(f.values()),
                    d.masses[215] * api.nodeAccel(215, 3),
                    f[118470],
                    f[118471],
                    f[0],
                    d.loads[215],
                ]
            )

    cut = Refined()
    env = SimpleNamespace(
        ops=cut, layered=h.layered, confined=h.confined, driver=h.driver
    )
    try:
        started = time.perf_counter()
        rows, reject = dyn.replay(
            env,
            pier,
            d,
            None,
            True,
            215,
            split=split,
            component=2,
            gross_force_kN=1e5,
            attachment=cut,
            step_trial=trial,
        )
    finally:
        h.ops.wipe()
    require(
        rows
        and len(rows) == len(cut.log)
        and all(math.isfinite(x) for r in rows + cut.log for x in r),
        "Response",
    )
    require(
        all(
            v[0] == r[0] and abs(v[3] - r[7]) < 1e-7
            for v, r in zip(cut.log, rows, strict=True)
        ),
        "Unmatched reaction",
    )
    status = (
        "GROSS_FORCE_STOP"
        if max(r[5] for r in rows) > 1e5
        else "INCOMPLETE"
        if abs(rows[-1][0] - target) > 1e-8
        else "TARGET_REACHED_REVIEW_RESIDUALS"
    )
    folder.mkdir()
    file = folder / "Transfer.csv"
    with file.open("x", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            "time_s shear_kN slip_m residual215_kN residual18659_kN resistance215_kN inertia215_kN parent118470_kN parent118471_kN arm_kN gravity215_down_kN dt_s iter max_free_kN".split()
        )
        w.writerows([*v, r[1], r[3], r[5]] for v, r in zip(cut.log, rows, strict=True))
    summary = dict(
        split=split,
        division=size,
        continuous_arms=subdivide,
        accepted=rows[-1][0],
        target=target,
        status=status,
        rejections=len(reject),
        trial=trial,
        elapsed_s=time.perf_counter() - started,
        accepted_iterations=sum(r[3] for r in rows),
        peak_free_kN=max(r[5] for r in rows),
        peak215_kN=max((v[3] for v in cut.log), key=abs),
        peak18659_kN=max((v[4] for v in cut.log), key=abs),
        peak_hinge_kN=max((v[1] for v in cut.log), key=abs),
        mass_t=before[0][0],
        weight_kN=before[1][0],
        model=d.model,
        motion=d.input_sha256,
        demand=a.source,
        csv_sha256=sha256(file.read_bytes()).hexdigest(),
        rejected=reject,
    )
    (folder / "Review.json").write_text(json.dumps(summary, indent=2, allow_nan=False))
    print(folder.name, *list(summary.values())[2:9], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", type=int, choices=(1, 2), default=1)
    parser.add_argument("--division", type=int, choices=(1, 2), default=2)
    parser.add_argument("--stations", action="store_true")
    parser.add_argument("--clock", nargs=3, metavar=("SECONDS", "TOL", "LIMIT"))
    parser.add_argument("--cpu", type=int)
    args = parser.parse_args()
    import psutil

    if psutil.virtual_memory().available < 2**31:
        raise RuntimeError("Low memory")
    if os.name == "nt":
        proc = psutil.Process()
        proc.nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
        cores = proc.cpu_affinity()
        proc.cpu_affinity(
            [
                cores[
                    (
                        -2
                        * (
                            1
                            + int(args.stations)
                            + 2 * int(args.division == 1)
                            + 3 * (args.split - 1)
                        )
                    )
                    % len(cores)
                ]
            ]
        )
        if args.cpu is not None:
            proc.cpu_affinity([cores[args.cpu]])
    for k in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
        os.environ[k] = "1"
    sys.path.insert(0, str(Path.cwd()))
    sys.path.insert(0, str(Path("RevisionDriver").resolve()))
    trial = (
        None
        if not args.clock
        else (float(args.clock[0]), float(args.clock[1]), int(args.clock[2]))
    )
    run(Path.cwd(), args.split, not args.stations, args.division, trial)
