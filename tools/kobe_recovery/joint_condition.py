"""Disposable M6 storey 13 tangent and mass probes. [REF joint_condition.py.md]"""

import argparse
import hashlib
import json
import math
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

from . import opening_reversal as study
from .m6_wall_audit import digest, require

i = study.i
EVENT = 0.35078125
GRIDS = {"gravity": 0.0, "coarse": 0.00015625, "mid": 0.000078125}
CONTROLS = {
    "Original": (0.0, "average", 0.35),
    "Partition": (0.9, "average", 0.35),
    "Series90": (0.9, "damped", 0.30),
}


def condition(matrix, owners):
    """SVD on the original matrix and after diagonal congruence scaling."""
    import numpy as np

    diag = abs(matrix.diagonal())
    require(
        matrix.shape == (len(owners), len(owners))
        and np.isfinite(matrix).all()
        and (diag > 0).all(),
        "Invalid matrix or zero scaling diagonal",
    )
    raw = np.linalg.svd(matrix, compute_uv=False)
    scale = np.sqrt(diag)
    scaled = matrix / scale[:, None] / scale[None, :]
    _, s, vh = np.linalg.svd(scaled)
    require(min(raw[-1], s[-1]) > 0, "Singular matrix")
    return {
        "raw": float(raw[0] / raw[-1]),
        "scaled": float(s[0] / s[-1]),
        "scaled_min": float(s[-1]),
        "scaled_max": float(s[0]),
        "weakest_direction": [owners[j] for j in np.argsort(-abs(vh[-1]))[:4]],
        "strongest_direction": [owners[j] for j in np.argsort(-abs(vh[0]))[:4]],
    }


def effective(k, m, c, h, gamma, beta):
    """Newmark residual linearization in displacements, with lumped mass."""
    import numpy as np

    return k + (gamma / (beta * h)) * c + np.diag(m / (beta * h**2))


def force_gain(matrix, pairs, springs):
    """Norm of each spring force row times the inverse, on the sampled branch."""
    import numpy as np

    unit = np.zeros((len(matrix), len(pairs)))
    for j, (left, right) in enumerate(pairs.values()):
        unit[left, j], unit[right, j] = -1, 1
    x = np.linalg.solve(matrix.T, unit)
    require(np.linalg.norm(matrix.T @ x - unit) < 1e-8, "Adjoint solve residual")
    return {
        key: float(abs(springs[key]) * np.linalg.norm(x[:, j]))
        for j, key in enumerate(pairs)
    }


def modes(k, m, centres):
    """Symmetric-work proxy. Eliminate zero-mass DOFs before normalization."""
    import numpy as np

    require(np.isfinite(m).all() and (m >= 0).all(), "Invalid nodal mass")
    matrix = 0.5 * (k + k.T)
    massive = np.flatnonzero(m)
    free = np.flatnonzero(m == 0)
    require(set(centres.values()) <= set(massive), "Centre without mass")
    phi = np.zeros((len(m), len(massive)))
    phi[massive] = np.diag(1 / np.sqrt(m[massive]))
    if len(free):
        phi[free] = np.linalg.solve(
            matrix[np.ix_(free, free)], -matrix[np.ix_(free, massive)] @ phi[massive]
        )
    w2, v = np.linalg.eigh(phi.T @ matrix @ phi)
    phi = phi @ v
    lhs = matrix @ phi
    rhs = m[:, None] * phi * w2
    residual = float(
        np.max(np.linalg.norm(lhs - rhs, axis=0) / np.linalg.norm(rhs, axis=0))
    )
    require(residual < 1e-6, "Inaccurate condensed eigenvectors")
    pos = np.flatnonzero(w2 > 0)
    periods = 1000 * math.tau / np.sqrt(w2[pos])
    result = {}
    for key, j in centres.items():
        share = m[j] * phi[j, pos] ** 2
        peak = int(share.argmax())
        result[key] = {
            "period_ms": float(periods[peak]),
            "share": float(share[peak]),
            "mode": int(pos[peak] + 1),
            "pair_share": float(np.sort(share)[-2:].sum()),
            "pair_periods_ms": periods[np.argsort(-share)[:2]].tolist(),
        }
    return {
        "massive": len(massive),
        "nonpositive": len(w2) - len(pos),
        "residual": residual,
        "fastest_ms": float(periods[-1]),
        "slowest_ms": float(periods[0]),
        "centres": result,
    }


def sparse_tangent(op, n):
    """Reassemble the original Newmark system with explicit row and column IDs."""
    import numpy as np

    coo = op.printA("-ret", "-sparse", 0)
    a = np.zeros((n, n))
    np.add.at(a, (coo["rowIndices"], coo["colIndices"]), coo["values"])
    return a


def matrices(op, cut, h, gamma, beta):
    """Read only at the final observation. Verify state, equation order and mass."""
    import numpy as np

    def state():
        return np.asarray(
            [
                op.getTime(),
                *(
                    v
                    for n in cut.xyz
                    for f in (op.nodeDisp, op.nodeVel, op.nodeAccel)
                    for v in f(n)
                ),
                *(v for tag in cut.members for v in op.eleForce(tag)),
            ]
        )

    before = state()
    if h:
        native = sparse_tangent(op, op.systemSize())
        original = {n: tuple(op.nodeDOFs(n)) for n in cut.xyz}
    op.wipeAnalysis()
    op.constraints("Transformation")
    op.numberer("RCM")
    op.system("FullGeneral")
    op.algorithm("Linear")
    owners = []

    def form(mass, damping):
        op.integrator("GimmeMCK", mass, damping, 1.0)
        if not owners:
            op.analysis("Transient")
            # Advancing by dt=0 disturbed the rate-dependent state. Only initialize.
            op.initialize()
        n = op.systemSize()
        require(n == 840, "Unexpected cut size")
        equations = sorted(
            (idx, (node, dof))
            for node in cut.xyz
            for dof, idx in enumerate(op.nodeDOFs(node), 1)
            if idx >= 0
        )
        order = [owner for _, owner in equations]
        require(
            [idx for idx, _ in equations] == list(range(n))
            and set(order)
            == {
                (node, d)
                for node, mask in cut.fixed.items()
                for d, fixed in enumerate(mask, 1)
                if not fixed
            }
            and (not owners or owners == order),
            "Unmatched DOFs",
        )
        owners[:] = order
        # OPS_printA returns Matrix::data, column-major even for asymmetric K.
        matrix = np.array(op.printA("-ret")).reshape(n, n, order="F")
        require(np.array_equal(state(), before), "Probe perturbed the committed state")
        return matrix

    k = form(0.0, 0.0)
    m = np.array([op.nodeMass(n, d) for n, d in owners])
    error = float(abs((form(1e6, 0.0) - k) / 1e6 - np.diag(m)).max())
    require(error < 1e-10, "Assembled mass differs from nodal assignment")
    c = (form(0.0, 1e3) - k) / 1e3
    require(np.array_equal(k, form(0.0, 0.0)), "Tangent changed on reassembly")
    check = None
    if h:
        order = [original[node][d - 1] for node, d in owners]
        require(sorted(order) == list(range(len(m))), "Unmatched original equations")
        reference = native[np.ix_(order, order)]
        a = effective(k, m, c, h, gamma, beta)
        check = float(np.max(abs(a - reference) / np.maximum(abs(reference), 1)))
        require(check < 1e-10, f"Native Newmark matrix mismatch {check}")
    return (
        k,
        m,
        c,
        owners,
        {
            "mass_error": error,
            "newmark_error": check,
            "state_before_and_after_sha256": hashlib.sha256(
                before.tobytes()
            ).hexdigest(),
        },
    )


def measure(args, cut, data, method, h):
    import numpy as np

    op, _, _, hinges, *_ = args
    _, gamma, beta = study.METHODS[method]
    k, m, c, owners, checks = matrices(op, cut, h, gamma, beta)
    centres, springs, pairs = {}, {}, {}
    for key, tag in zip(i.joint.OPENINGS, hinges, strict=True):
        centres[key] = owners.index((data["plans"][key]["mid_bottom"], 3))
        a, b = [owners.index((node, 3)) for node in cut.members[tag]]
        require(
            sum(set(nodes) == set(cut.members[tag]) for nodes in cut.members.values())
            == 1,
            "Shared centre connection",
        )
        pairs[key] = (a, b)
        springs[key] = float(-k[a, b])
    diagonals = {}
    for dof in range(1, 7):
        entries = [
            (abs(float(k[j, j])), n) for j, (n, d) in enumerate(owners) if d == dof
        ]
        diagonals[dof] = {"min": min(entries), "max": max(entries)}
    steps = {}
    for ms in (10.0, 2.5, 0.15625, 0.078125, 0.0390625, 0.01953125):
        a = effective(k, m, c, ms / 1000, gamma, beta)
        steps[str(ms)] = dict(
            condition(a, owners), force_gain=force_gain(a, pairs, springs)
        )
    return {
        "size": len(m),
        **checks,
        "K_sha256": hashlib.sha256(k.tobytes()).hexdigest(),
        "M_diagonal_sha256": hashlib.sha256(m.tobytes()).hexdigest(),
        "equations_sha256": hashlib.sha256(json.dumps(owners).encode()).hexdigest(),
        "max_abs_C": float(abs(c).max()),
        "asymmetry": float(np.linalg.norm(k - k.T) / np.linalg.norm(k)),
        "spring_kN_m": springs,
        "diagonal": diagonals,
        "static": condition(k, owners),
        "modes": modes(k, m, centres),
        "steps": steps,
    }


def probe(op, data, prefix, case):
    control, grid = case.split("_")
    fraction, method, start = CONTROLS[control]
    h = GRIDS[grid]
    target = EVENT if h else 0.0
    plan = []
    if h:
        n = next(j for j, r in enumerate(prefix) if abs(float(r["t"]) - start) < 1e-9)
        plan = [float(r["step_s"]) for r in prefix[1 : n + 1]]
        plan.extend([h] * round((target - start) / h))
        require(abs(math.fsum(plan) - target) < 1e-10, "Incomplete prefix")
    measured = {}
    with study.control(data, fraction, method):
        sample = i.sample

        def observe(args, cut, gravity, masses):
            row = sample(args, cut, gravity, masses)
            if abs(row["t"] - target) < 1e-9:
                require(i.eq.balanced(row), "Unbalanced target")
                measured.update(measure(args, cut, data, method, h))
            return row

        with patch.object(i, "sample", observe):
            res, rows = i.replay(op, data, 0.0025, plan)
    require(
        res["balanced"] and not res["replay_failure"] and measured, "Incomplete probe"
    )
    measured.update(
        station=rows[-1],
        transfer=fraction,
        method=study.METHODS[method],
        start_s=start if h else None,
        accepted_steps=len(plan),
    )
    return measured


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("direct", "worker-repo", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    cases = [
        f"{c}_{g}"
        for g in GRIDS
        for c in CONTROLS
        if not (c == "Partition" and g == "gravity")
    ]
    parser.add_argument("--cases", nargs="+", choices=cases, default=cases)
    a = parser.parse_args()
    require(i.wall_runtime.identity(), "Require isolated research build")
    op = i.joint.walls.native()
    data = i.eq.cube_inputs(i.joint.source(a.direct, a.worker_repo))
    parent = Path("Joint_Review/Consistency/SelectiveTail")
    baseline = json.loads((parent / "Report.json").read_bytes())
    model = digest(a.direct / "XY" / i.eq.MODEL)
    require(
        baseline["research_runtime"] == i.wall_runtime.identity()
        and baseline["model_sha256"] == model
        and baseline["cases"]["stress2p5"]["complete"]
        and baseline["cases"]["stress2p5"]["balanced"]
        and baseline["test"] == i.eq.DUAL
        and baseline["tol"] == i.eq.DX
        and baseline["mixed_rhs"] == i.eq.MIXED
        and baseline["cap"] == i.eq.speed.CAP,
        "Changed reference",
    )
    prefix, _ = i.prefix(parent, "stress2p5", baseline)
    a.out.mkdir(parents=True, exist_ok=False)
    op.logFile(str((a.out / "Native.log").resolve()), "-noEcho")
    report = {
        "scope": "Prescribed storey 13 cut only. Diagnostic frozen tangents.",
        "started_utc": datetime.now(UTC).isoformat(),
        "version": op.version(),
        "research_runtime": i.wall_runtime.identity(),
        "driver_sha256": digest(Path(__file__)),
        "dependencies": {
            p.name: digest(p)
            for p in map(
                Path,
                (
                    study.__file__,
                    study.sp.__file__,
                    i.__file__,
                    i.eq.__file__,
                    i.joint.__file__,
                ),
            )
        },
        "wall_audit_sha256": i.eq.LOCK,
        "model_sha256": model,
        "schedule_sha256": digest(parent / "stress2p5.csv"),
        "requested": a.cases,
        "test": [i.eq.DUAL, i.eq.DX, i.eq.MIXED, i.eq.speed.CAP],
        "cases": {},
    }
    for case in a.cases:
        print(case, flush=True)
        start = perf_counter()
        measured = probe(op, data, prefix, case)
        measured["elapsed_s"] = perf_counter() - start
        report["cases"][case] = measured
        print(
            measured["spring_kN_m"], measured["static"], measured["modes"], flush=True
        )
        with (a.out / f"{case}.json").open("x") as f:
            json.dump(measured, f, indent=2, allow_nan=False)
    with (a.out / "Report.json").open("x") as f:
        json.dump(report, f, indent=2, allow_nan=False)


if __name__ == "__main__":
    main()
