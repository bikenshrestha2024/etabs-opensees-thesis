"""Local transfer control for shared XY, level 2. Run separately from the building."""

import argparse
import csv
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import sys

Z = 7.6
SOURCE = "Load_Path/SharedPair/XY"
PANELS = (118470, 118471)


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def join(centre, west):
    require(
        centre.model == west.model
        and centre.input_sha256 == west.input_sha256
        and centre.damping == west.damping,
        "Mismatched pier histories",
    )
    for attr in ("xyz", "masses", "loads", "tags"):
        left, right = getattr(centre, attr), getattr(west, attr)
        require(not left.keys() & right.keys(), "Duplicate cut data")
        left.update(right)
    for attr in ("top", "base", "panels"):
        getattr(centre, attr).extend(getattr(west, attr))
    return centre


def patch(m):
    def inside(n):
        x, y, z = m["nodes"][str(n)]
        return 8 <= x <= 10 and 5 <= y <= 7 and abs(z - Z) < 1e-7

    cells = [
        r
        for r in m["shells"]
        if r["category"] == "FLOOR" and all(map(inside, r["nodes"]))
    ]
    require(
        len(cells) == 8 and math.isclose(sum(r["area"] for r in cells), 4.0),
        "Incomplete slab patch",
    )
    return cells


class Attachment:
    def __init__(self, h, root, d, with_slab):
        from components.model import assembly, lintel_beam_hinge

        self.assembly, self.lh = assembly, lintel_beam_hinge
        demand = root / "M6_Coupling_Research_Demand.json"
        scope = h.read(root / "Native_Assembly_And_Gravity.json")["scope"]
        self.source = h.digest(demand)
        require(
            scope["input_sha256"] == self.source
            and scope["header_attachment"] == "SHARED_NODES",
            "Unmatched demand",
        )
        self.m = m = h.read(root / "model" / lintel_beam_hinge.DATA_FILENAME)
        self.floor = h.read(root / "Thin_Floor_Trial.json")
        require(
            self.floor == scope["slab_audit"]
            and self.floor["element"] == "ShellDKGQ"
            and self.floor["bending_factor"] == 0.25,
            "Floor",
        )
        self.plan = lintel_beam_hinge.lintel_beam_hinge_plan(
            m,
            "TBI",
            model_dir=root / "model",
            demand_path=demand,
            limit_state="ULS",
            support_case="PHYSICAL_32",
            mass_policy="SOURCE_DISTRIBUTED",
        )["473"]
        a, b, c = self.plan["header_stations"]
        require(
            set(a + c) <= d.xyz.keys() and 215 in c and b[1] == 16867, "Wrong opening"
        )
        self.cells = patch(m) if with_slab else []
        self.log = []
        self.extra_kN = 0.0

        def assign(n, w):
            coords = m["nodes"][str(n)]
            if n not in d.xyz:
                d.xyz[n] = coords
                if abs(coords[2] - Z) < 1e-7:
                    d.top.append(n)
            self.extra_kN += w
            d.masses[n] = d.masses.get(n, 0.0) + w / 9.81
            d.loads[n] = d.loads.get(n, 0.0) + w

        entries = [
            r
            for r in m["load_provenance"]
            if r["source"] == "AREA:473" and r["pattern"] == "Self Weight"
        ]
        require(
            len(entries) == 16 and {r["node"] for r in entries} == set(a + b + c),
            "Header weight",
        )
        for r in entries:
            assign(r["node"], r["downward_kN"])
        self.header_kN = self.extra_kN
        for cell in self.cells:
            for n in cell["nodes"]:
                assign(n, 9.81 * m["nodal_mass"]["12028"] * cell["area"] / 4.0)

    def build(self, api, d, confined):
        require(confined == 80 and len(d.panels) == 120, "Changed pier coverage")
        sections = {}
        for k, cell in enumerate(self.cells, 1):
            self.assembly._add_thin_floor_panel(api, k, cell, sections, self.floor)
        _, labels = self.lh.build_lintel_beam_hinges(api, self.m, {"473": self.plan})
        (self.hinge,) = [
            k for k, v in labels.items() if v["category"] == "LINTEL_SHEAR_HINGE"
        ]
        (dupe,) = set(api.getNodeTags()) - set(d.xyz)
        d.xyz[dupe] = api.nodeCoord(dupe)
        (self.arm,) = [t for t in labels if 215 in api.eleNodes(t)]
        self.ends = {}
        for tag in api.getEleTags():
            ends = api.eleNodes(tag)
            if 215 in ends:
                self.ends[tag] = ends.index(215) * 6 + 2
        require(
            set(self.ends) == {*PANELS, self.arm} and len(labels) == 9,
            "Unexpected joint connectivity",
        )
        self.mass = d.masses[215]

    def sample(self, api, t):
        forces = [api.eleForce(tag)[self.ends[tag]] for tag in (*PANELS, self.arm)]
        a, b = api.eleNodes(self.hinge)
        self.log.append(
            [
                t,
                *forces,
                sum(forces),
                self.mass * api.nodeAccel(215, 3),
                api.nodeReaction(215, 3),
                api.nodeReaction(18659, 3),
                api.eleForce(self.hinge)[8],
                api.nodeDisp(b, 3) - api.nodeDisp(a, 3),
            ]
        )


def run(home, slab, split, fit, end):
    import numpy as np
    import history as h

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import m6_pier as pier
    import m6_pier_dynamic as dyn
    import m6_peak_control as control

    folder = (
        home
        / "Load_Path"
        / "Joint215"
        / f"{'slab' if slab else 'header'}_{fit}_{split}_{round(end * 1e7)}"
    )
    require(not folder.exists(), "Output already exists")
    d = join(
        *(
            dyn.inputs(h, pier, home, SOURCE, 2, side, end, committed=True)
            for side in ("centre", False)
        )
    )
    joint = Attachment(h, home / SOURCE, d, slab)
    d.xyz = {n: np.array(x) for n, x in d.xyz.items()}
    env, changes, files = control.prepare(h, home, fit)
    try:
        rows, rejected = dyn.replay(
            env,
            pier,
            d,
            None,
            True,
            215,
            split=split,
            component=2,
            gross_force_kN=1.0e5,
            attachment=joint,
        )
    finally:
        h.ops.wipe()
    require(
        rows
        and len(rows) == len(joint.log)
        and len(changes) == (80 if fit == "core" else 0),
        "Control coverage",
    )
    require(all(math.isfinite(x) for r in rows + joint.log for x in r), "Nonfinite cut")
    require(
        all(
            abs(r[7] - v[6]) < 1e-7 and r[0] == v[0]
            for r, v in zip(rows, joint.log, strict=True)
        ),
        "Dynamic reaction",
    )
    folder.mkdir(parents=True)
    path = folder / "Transfer.csv"
    with path.open("x", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            "time_s wall118470_kN wall118471_kN arm_kN resisting_sum_kN inertia_kN dynamic_residual215_kN dynamic_residual18659_kN shear_kN slip_m dt_s iterations max_free_kN".split()
        )
        for r, v in zip(rows, joint.log, strict=True):
            w.writerow([*v, r[1], r[3], r[5]])
    peak = max(r[5] for r in rows)
    result = dict(
        accepted=rows[-1][0],
        rejected=rejected,
        end=end,
        split=split,
        fit=fit,
        slab=slab,
        model=d.model,
        motion=d.input_sha256,
        demand=joint.source,
        inputs=files,
        peak_free_kN=peak,
        peak_215_kN=max((r[6] for r in joint.log), key=abs),
        peak_18659_kN=max((r[7] for r in joint.log), key=abs),
        header_kN=joint.header_kN,
        additional_kN=joint.extra_kN,
        unreliable=peak > 1e5 or abs(rows[-1][0] - end) > 1e-8,
        csv_sha256=sha256(path.read_bytes()).hexdigest(),
    )
    (folder / "Review.json").write_text(json.dumps(result, indent=2, allow_nan=False))
    print(folder.name, result["accepted"], len(rejected), peak, result["peak_215_kN"])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--end", type=float, default=2.8375)
    p.add_argument("--slab", action="store_true")
    p.add_argument("--split", type=int, choices=(1, 2), default=1)
    p.add_argument("--fit", choices=("original", "core"), default="original")
    args = p.parse_args()
    import psutil

    require(psutil.virtual_memory().available > 2**31, "Memory")
    proc = psutil.Process()
    proc.nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
    proc.cpu_affinity([proc.cpu_affinity()[-1]])
    for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[key] = "1"
    sys.path.insert(0, str(Path.cwd()))
    sys.path.insert(0, str(Path("RevisionDriver").resolve()))
    run(Path.cwd() / "M6_Edge_Kobe", args.slab, args.split, args.fit, args.end)
