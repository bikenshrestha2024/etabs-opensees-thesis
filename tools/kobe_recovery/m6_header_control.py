"""Opt-in W22 header 586 reversal control in a dedicated small native domain.

[REF m6_beam829.py.md] [REF m6_slab_patch.py.md] [REF m6_direct_trial.py.md]
Run from the repository root with python -m tools.kobe_recovery.m6_header_control.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from itertools import pairwise
from pathlib import Path

from .m6_beam829 import FIELDS, summarize
from .m6_direct_trial import PROFILE
from .m6_step_compare import digest, require

OBJECT = "586"
SEAT, CENTER = 8806, 23446


class ShearControl:
    """Pass the staged material through or substitute its uncapped initial tangent."""

    def __init__(self, ops, constant, first):
        self.ops, self.constant, self.first = ops, constant, first
        self.seen = False

    def __getattr__(self, name):
        return getattr(self.ops, name)

    def uniaxialMaterial(self, kind, tag, *args):
        if kind == "Hysteretic":
            sy, vy = self.first
            require(
                not self.seen and args[:2] == (vy, sy) and args[6:8] == (-vy, -sy),
                "Unexpected shear material",
            )
            self.seen = True
            if self.constant:
                return self.ops.uniaxialMaterial("Elastic", tag, vy / sy)
        return self.ops.uniaxialMaterial(kind, tag, *args)


def commands(amplitude_m, steps, smooth):
    points = (0.0, amplitude_m, -amplitude_m, amplitude_m, 0.0)
    path = [0.0]
    for start, end in pairwise(points):
        for i in range(1, steps + 1):
            u = i / steps
            fraction = (1 - math.cos(math.pi * u)) / 2 if smooth else u
            path.append(start + (end - start) * fraction)
    return path


def inputs(folder):
    from components.model import lintel_beam_hinge as lh

    proof = json.loads((folder / "Native_Assembly_And_Gravity.json").read_bytes())
    scope = proof["scope"]
    require(
        folder.name in ("XY", "YX") and scope["orientation"] == folder.name,
        "Wrong orientation",
    )
    require(
        scope["layout"] == "M6"
        and scope["header_attachment"] == "SHARED_NODES"
        and not scope.get("wall_control")
        and all(proof["step_trial"][k] == v for k, v in PROFILE.items()),
        "Expected an optimized Direct assembly",
    )
    source = folder / "model" / lh.DATA_FILENAME
    demand = folder / "M6_Coupling_Research_Demand.json"
    floor_file = folder / "Thin_Floor_Trial.json"
    files = [source, demand, floor_file, folder / "Native_Assembly_And_Gravity.json"]
    hashes = {f.name: digest(f) for f in files}
    require(
        hashes[source.name] == scope["model_sha256"]
        and hashes[demand.name] == scope["input_sha256"],
        "Model or demand hash changed",
    )
    model = json.loads(source.read_bytes())
    floor = json.loads(floor_file.read_bytes())
    plan = lh.lintel_beam_hinge_plan(
        model,
        "TBI",
        model_dir=folder / "model",
        demand_path=demand,
        limit_state="ULS",
        support_case="PHYSICAL_32",
        mass_policy="SOURCE_DISTRIBUTED",
    )[OBJECT]
    require(
        plan["story"] == "Story12"
        and plan["bay"] == "W22"
        and not plan.get("top_edge")
        and tuple(plan["header_stations"][1]) == (16933, 16934, SEAT)
        and abs(plan["z_top"] - 45.6) < 1e-8,
        "Wrong W22 shared-node header",
    )

    def in_patch(n):
        x, y, z = model["nodes"][str(n)]
        return 14 <= x <= 16 and 5 <= y <= 7 and abs(z - plan["z_top"]) < 1e-8

    slab = [
        s
        for s in model["shells"]
        if s["category"] == "FLOOR" and all(map(in_patch, s["nodes"]))
    ]
    require(
        len(slab) == 8
        and sum(CENTER in s["nodes"] for s in slab) == 3
        and floor["element"] == "ShellDKGQ"
        and floor["section"] == "ElasticMembranePlateSection"
        and floor["bending_factor"] == 0.25,
        "Unexpected floor attachment",
    )
    return model, plan, slab, floor, hashes


def build(ops, data, attach, constant):
    from components.model import assembly
    from components.model import lintel_beam_hinge as lh

    model, plan, slab, floor, _ = data
    controls = ShearControl(ops, constant, plan["backbone"]["points"][0])
    left, mid, right = plan["header_stations"]
    cells = slab if attach else []
    snodes = {n for s in cells for n in s["nodes"]}
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    for n in sorted(snodes.union(left, mid, right)):
        ops.node(n, *model["nodes"][str(n)])
        if n in left or n in right:
            ops.fix(n, 1, 1, int(n in left), 1, 1, 1)
        else:
            mass = model["nodal_mass"].get(str(n), 0.0)
            ops.mass(n, mass, mass, mass, 0.0, 0.0, 0.0)
            if n in snodes:
                ops.fix(n, 1, 1, 0, 0, 0, 1)
    sections = {}
    for tag, cell in enumerate(cells, 1):
        assembly._add_thin_floor_panel(ops, tag, cell, sections, floor)
    _, labels = lh.build_lintel_beam_hinges(controls, model, {OBJECT: plan})
    (element,) = [
        tag for tag, d in labels.items() if d["category"] == "LINTEL_SHEAR_HINGE"
    ]
    i, j = ops.eleNodes(element)
    require(
        controls.seen
        and len(labels) == 9
        and i == 16934
        and ops.nodeCoord(i) == ops.nodeCoord(j),
        "Changed hinge topology",
    )
    return left, right, snodes, element, i, j


def failure(ops, i, j, attach):
    vector = ops.printX("-ret")
    iterations = int(ops.testIter())
    # In OpenSees 3.8.0 an exhausted 24-iteration test reports 25 here.
    norms = list(ops.testNorm()[:iterations])
    require(
        norms and all(math.isfinite(v) and v >= 0 for v in norms),
        "Missing or nonfinite rejected convergence trace",
    )

    def value(n, dof):
        eq = ops.nodeDOFs(n)[dof - 1]
        require(0 <= eq < len(vector), "Unmapped free equation")
        return vector[eq]

    return {
        "t_s": ops.getTime(),
        "i_UZ_m": value(i, 3),
        "j_UZ_m": value(j, 3),
        "seat_UZ_m": value(SEAT, 3),
        "center_RY_rad": value(CENTER, 5) if attach else None,
        "last_increment_norm": math.hypot(*vector),
        "native_test_counter": iterations,
        "norm_disp_incr": norms,
    }


def advance(ops, dt, retry, capture):
    """Retry only a rolled-back rejection. No step or convergence test changes."""
    start = ops.getTime()
    code = ops.analyze(1, dt)
    rejected = []
    if code:
        require(
            code == -3 and abs(ops.getTime() - start) < 1e-9,
            "Unexpected failure or rollback",
        )
        rejected.append({**capture(), "algorithm": ["Newton"]})
        if retry:
            ops.algorithm(*retry)
            try:
                code = ops.analyze(1, dt)
                if code:
                    require(
                        code == -3 and abs(ops.getTime() - start) < 1e-9,
                        "Unexpected retry or rollback",
                    )
                    rejected.append({**capture(), "algorithm": list(retry)})
            finally:
                ops.algorithm(PROFILE["algorithm"])
    return code, rejected


def kinematics(ops):
    return tuple(
        v
        for n in sorted(ops.getNodeTags())
        for query in (ops.nodeDisp, ops.nodeVel, ops.nodeAccel)
        for v in query(n)
    )


def probe(
    ops,
    data,
    *,
    steps,
    amplitude_mm,
    attach,
    constant,
    smooth,
    method="newton",
    retry=None,
    diagnostic_cap=None,
):
    require(not (constant and retry), "Solver comparison requires the nonlinear hinge")
    if diagnostic_cap is not None:
        require(
            diagnostic_cap in (22, 23)
            and not constant
            and not retry
            and not smooth
            and steps == 40
            and amplitude_mm == 5.0,
            "Unexpected adjacent-iteration control",
        )
    left, right, snodes, element, i, j = build(ops, data, attach, constant)
    dt = 0.4 / steps
    path = commands(amplitude_mm / 1000, steps, smooth)
    if smooth:
        ops.timeSeries("Path", 1, "-dt", dt, "-values", *path, "-useLast")
    else:
        ops.timeSeries("Path", 1, "-dt", 0.4, "-values", *path[::steps], "-useLast")
    ops.pattern("Plain", 1, 1)
    for n in right:
        ops.sp(n, 3, 1.0)
    ops.constraints("Transformation")
    ops.numberer("RCM")
    ops.system("UmfPack")
    ops.test(PROFILE["test"], PROFILE["tolerance"], PROFILE["max_iterations"], 0)
    ops.algorithm(PROFILE["algorithm"])
    ops.integrator("Newmark", 0.5, 0.25)
    ops.analysis("Transient")
    free = [n for n in ops.getNodeTags() if n not in left and n not in right]
    rows = []
    work = last_v = last_u = 0.0
    failures = []
    recovered = []
    for k, target in enumerate(path[1:]):
        if diagnostic_cap is not None and k == 40:
            # A separate run, stopped early only at the rejected step. Never used for recovery.
            ops.test(PROFILE["test"], PROFILE["tolerance"], diagnostic_cap, 0)
        before = kinematics(ops) if retry else None

        def capture(before=before):
            require(
                before is None or kinematics(ops) == before,
                "Nodal state changed during rollback",
            )
            return failure(ops, i, j, attach)

        code, attempts = advance(ops, dt, retry, capture)
        failures.extend(attempts)
        if code:
            break
        if attempts:
            recovered.append(k + 1)
        require(
            abs(ops.getTime() - (k + 1) * dt) < 1e-9
            and all(abs(ops.nodeDisp(n, 3) - target) < 1e-10 for n in right),
            "Imposed motion or clock mismatch",
        )
        ops.reactions("-dynamic")
        forces = {n: ops.nodeReaction(n) for n in ops.getNodeTags()}
        lz, rz = (math.fsum(forces[n][2] for n in side) for side in (left, right))
        inertia = math.fsum(ops.nodeMass(n, 3) * ops.nodeAccel(n, 3) for n in free)
        force = max(
            abs(forces[n][d])
            for n in free
            for d in range(3)
            if n not in snodes or d == 2
        )
        moment = max(
            abs(forces[n][d])
            for n in free
            for d in range(3, 6)
            if n not in snodes or d != 5
        )
        v, u = ops.eleForce(element)[8], ops.nodeDisp(j, 3) - ops.nodeDisp(i, 3)
        work += 0.5 * (last_v + v) * (u - last_u)
        last_v, last_u = v, u
        row = [
            ops.getTime(),
            ops.nodeDisp(right[0], 3),
            v,
            u,
            ops.testIter(),
            ops.nodeDisp(CENTER, 5) if attach else 0.0,
            rz,
            lz,
            force,
            moment,
            lz + rz - inertia,
            work,
        ]
        require(
            all(map(math.isfinite, row)) and 0 < row[4] <= PROFILE["max_iterations"],
            "Invalid accepted local history",
        )
        rows.append(row)
    info = summarize(method, steps, True, attach, rows, code)
    info.update(
        amplitude_mm=amplitude_mm,
        constant=constant,
        dt_s=dt,
        failure=failures[-1] if code else None,
    )
    if retry:
        info.update(
            rejected_attempts=failures, recovered_steps=recovered, retry=list(retry)
        )
    return info, rows


def vector_check(vectors):
    a, b, c = vectors
    return {
        "first_pair_sum_norm": math.hypot(*(x + y for x, y in zip(a, b, strict=True))),
        "last_pair_sum_norm": math.hypot(*(x + y for x, y in zip(b, c, strict=True))),
        "two_apart_difference_norm": math.hypot(
            *(x - y for x, y in zip(a, c, strict=True))
        ),
    }


def adjacent_iterations(ops, data, reference, accepted):
    """Rebuild to observe signed corrections unavailable from scalar norms alone."""

    def numbering():
        return [(n, tuple(ops.nodeDOFs(n))) for n in sorted(ops.getNodeTags())]

    order = numbering()
    final = list(ops.printX("-ret"))
    vectors, observations = [], []
    trace = reference["failure"]["norm_disp_incr"]
    require(len(trace) == 24 and len(accepted) == 40, "Unexpected reference rejection")
    for cap in (22, 23):
        info, rows = probe(
            ops,
            data,
            steps=40,
            amplitude_mm=5.0,
            attach=reference["slab"],
            constant=False,
            smooth=False,
            diagnostic_cap=cap,
        )
        require(
            rows == accepted
            and numbering() == order
            and info["code"] == -3
            and info["failure"]["norm_disp_incr"] == trace[:cap],
            "The adjacent-iteration runs do not reproduce the rejected prefix",
        )
        observations.append(info["failure"])
        vectors.append(list(ops.printX("-ret")))
    vectors.append(final)
    for v, norm in zip(vectors, trace[-3:], strict=True):
        require(
            math.isclose(math.hypot(*v), norm, rel_tol=1e-10, abs_tol=1e-15),
            "Native correction and convergence norm disagree",
        )
    return {
        "caps": [22, 23, 24],
        "dimension": len(final),
        "early_stops": observations,
        **vector_check(vectors),
    }


def run(folder, dest, smooth=False, solvers=False):
    """This executable owns its isolated native process and never joins a running solver."""
    import openseespy.opensees as ops

    require(not ops.getNodeTags() and not ops.getEleTags(), "Use a dedicated process")
    require(
        all(
            not dest.resolve().is_relative_to(folder.resolve().parent / a)
            for a in ("XY", "YX")
        ),
        "Choose a separate destination",
    )
    data = inputs(folder)
    sy, vy = data[1]["backbone"]["points"][0]
    methods = {"newton": None}
    if solvers:
        from .m6_newton_probe import verify_newton

        verification = verify_newton(ops)
        methods.update(
            line_search=("NewtonLineSearch",),
            initial_current=("Newton", verification["flag"]),
        )
    dest.mkdir(parents=True, exist_ok=False)
    history = dest / "History.csv"
    runs = []
    try:
        with history.open("x", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            columns = ["amplitude_mm", "steps_per_leg", "slab", "constant", *FIELDS]
            writer.writerow(columns + (["policy", "accepted_by"] if solvers else []))
            for amplitude in (5.0,) if solvers else (0.05, 5.0):
                for steps in (40, 80):
                    for attach in (True, False):
                        cases = [(False, m, algo) for m, algo in methods.items()]
                        if not solvers:
                            cases.append((True, "newton", None))
                        for constant, method, algo in cases:
                            info, rows = probe(
                                ops,
                                data,
                                steps=steps,
                                amplitude_mm=amplitude,
                                attach=attach,
                                constant=constant,
                                smooth=smooth,
                                method=method,
                                retry=algo,
                            )
                            if (
                                solvers
                                and not smooth
                                and steps == 40
                                and method == "newton"
                                and info["accepted"] == 40
                            ):
                                info["adjacent_iterations"] = adjacent_iterations(
                                    ops, data, info, rows
                                )
                            runs.append(info)
                            recovered = set(info.get("recovered_steps", []))
                            for k, row in enumerate(rows, 1):
                                labels = (
                                    [method, method if k in recovered else "newton"]
                                    if solvers
                                    else []
                                )
                                writer.writerow(
                                    [amplitude, steps, attach, constant, *row, *labels]
                                )
    finally:
        ops.wipe()
    report = {
        "object": OBJECT,
        "axis": folder.name,
        "native": ops.version(),
        "smooth": smooth,
        "source_sha256": data[-1],
        "script_sha256": digest(Path(__file__)),
        "history_sha256": digest(history),
        "sy_m": sy,
        "vy_kN": vy,
        "constant_kN_m": vy / sy,
        "runs": runs,
        "engineering_acceptance": False,
        "scope": "Prescribed local displacements. Uncapped stiffness is a diagnostic only. No earthquake history.",
    }
    if solvers:
        report.update(
            newton_probe=verification,
            scope="Fixed-step nonlinear local controls only. One same-step retry after Newton rejection.",
            convergence={
                k: PROFILE[k] for k in ("test", "tolerance", "max_iterations")
            },
        )
    with (dest / "Results.json").open("x", encoding="utf-8") as stream:
        json.dump(report, stream, allow_nan=False, indent=2)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("direct_axis", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--smooth", action="store_true")
    parser.add_argument(
        "--solvers",
        action="store_true",
        help="Compare same-step Newton retries on the nonlinear 5 mm trials",
    )
    args = parser.parse_args()
    report = run(
        args.direct_axis.resolve(),
        args.destination.resolve(),
        args.smooth,
        args.solvers,
    )
    print(f"{len(report['runs'])} local controls recorded in {args.destination}")


if __name__ == "__main__":
    main()
