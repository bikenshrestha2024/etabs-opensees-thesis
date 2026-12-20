"""Disposable trial probes at the wall 13/496 junction. [REF m6_joint_tangent.py.md]"""

import argparse
import json
import math
from array import array
from pathlib import Path

from . import m6_joint_recovery as rec
from .m6_wall_audit import digest, require

NODE = 3971
SHIFTS = (0, -1, -5)


def equivalent(strain, ec, nu):
    """Effective tensile equivalent for elastic plane stress with no prior plastic strain."""
    x, y, shear = strain[:3]
    mean = (x + y) / 2
    radius = math.hypot(x - y, shear) / 2
    a, b = (max(0.0, ec * (mean / (1 - nu) + s * radius / (1 + nu))) for s in (1, -1))
    return math.sqrt(a * a + b * b - 2 * nu * a * b)


def reduce(matrix, index):
    """Unit-force flexibility in the free system. Keep numerical libraries out of OpenSees."""
    import numpy as np

    unit = np.zeros(len(matrix))
    unit[index] = 1.0
    response = np.linalg.solve(matrix, unit)
    error = float(np.linalg.norm(matrix @ response - unit))
    require(error < 1e-8, "Inaccurate flexibility solve")
    scales = np.sqrt(abs(matrix.diagonal()))
    scaled = matrix / scales[:, None] / scales[None, :]
    singular = np.linalg.svd(scaled, compute_uv=False)
    eigen = np.linalg.eigvalsh((scaled + scaled.T) / 2)
    return {
        "condensed_kN_m": float(1 / response[index]),
        "solve_error": error,
        "min_symmetric": float(eigen[0]),
        "singular_ratio": float(singular[-1] / singular[0]),
    }


def advance(op, data):
    args, cut = rec.build(op, data, 0.01, 0.003)
    op.algorithm(*rec.METHODS["K3"])
    for _ in range(22):
        require(op.analyze(1, 0.01) == 0, "Rejected prefix")
        rec.eq.accepted_norms(op.testNorm(), op.testIter(), True)
    op.wipeAnalysis()
    op.constraints("Transformation")
    op.numberer("RCM")
    op.system("FullGeneral")
    op.test(rec.eq.DUAL, rec.eq.DX, rec.eq.MIXED, rec.eq.speed.CAP, 0)
    op.algorithm("Newton")
    op.integrator("Newmark", 0.5, 0.25)
    op.analysis("Transient")
    for scale in (1, 16, 32, 128, 512):
        require(op.analyze(1, 0.01 / scale) == 0, "Probe station unavailable")
        rec.eq.accepted_norms(op.testNorm(), op.testIter(), True)
        row = rec.joint.sample(*args)
        row.update(cut.sample(op))
        require(rec.eq.balanced(row), "Unbalanced starting state")
    require(abs(op.getTime() - 0.23103515625) < 1e-10, "Unexpected station")
    return row


def evaluate(op, data, folder):
    initial = advance(op, data)
    z = op.nodeDisp(NODE, 3)
    index = op.nodeDOFs(NODE)[2]
    adjacent = {
        e: op.eleNodes(e).index(NODE) * 6 + 2
        for e in op.getEleTags()
        if NODE in op.eleNodes(e)
    }
    require(
        index >= 0 and set(adjacent) == {106048, 106049, 119118, 119119},
        "Unexpected junction",
    )
    material = data["assignment"]["wall_concrete"]
    require(
        data["shells"][106049]["properties"]["nu"] == 0.2, "Unsupported Poisson ratio"
    )

    def point(shift):
        # No -commit here. Do not advance this domain after these observations.
        op.setNodeDisp(NODE, 3, z + shift * 1e-9)
        net = (
            math.fsum(op.eleForce(e)[i] for e, i in adjacent.items())
            - rec.joint.gravity(data, NODE)[2]
        )
        target = (106049, "material", 3, "fiber", 1)
        v = op.eleResponse(*target, "strain")
        tangent = op.eleResponse(*target, "tangent")
        require(len(tangent) == 25, "Unexpected plate response")
        return {
            "net_kN": net,
            "effective_mpa": equivalent(v, material["Ec"], 0.2),
            "d22_kPa": tangent[6],
        }

    samples = {}
    for shift in SHIFTS:
        samples[shift] = point(shift)
        dest = folder / f"trial_{shift}.bin"
        values = op.printA("-ret")
        require(
            len(values) == op.systemSize() ** 2 and all(map(math.isfinite, values)),
            "Invalid matrix",
        )
        with dest.open("xb") as f:
            array("d", values).tofile(f)
        samples[shift]["sha256"] = digest(dest)
    reset = point(0)
    error = max(abs(v - samples[0][k]) for k, v in reset.items())
    require(error < 1e-9, "Nonrepeatable zero probe")
    report = {
        "at_s": op.getTime(),
        "index": index,
        "size": op.systemSize(),
        "ft_mpa": material["ft"],
        "node_force_kN": initial["node_force_kN"],
        "probes": samples,
        "return_error": error,
    }
    op.wipe()
    # The failed attempt uses an independently rebuilt, unperturbed domain.
    require(advance(op, data) == initial, "Different critical state")
    dt = 0.01 / 4096
    require(op.analyze(1, dt) != 0, "Unexpected continuation")
    norms = op.testNorm()
    n = rec.eq.speed.CAP
    require(len(norms) == 2 * n, "Missing dual norms")
    report.update(rejected_dt_s=dt, norms=norms)
    report["cycle_relative_error"] = max(
        abs(norms[k] / norms[k - 3] - 1)
        for last in (n, 2 * n)
        for k in range(last - 9, last)
    )
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--direct", type=Path)
    p.add_argument("--worker-repo", type=Path)
    p.add_argument("--reduce", action="store_true")
    a = p.parse_args()
    raw = a.out / "Probe.json"
    if a.reduce:
        import numpy as np

        report = json.loads(raw.read_bytes())
        for key, s in report["probes"].items():
            path = a.out / f"trial_{key}.bin"
            require(digest(path) == s["sha256"], "Changed tangent")
            matrix = np.fromfile(path, dtype="d").reshape(
                report["size"], report["size"]
            )
            s.update(reduce(matrix, report["index"]))
        dest = a.out / "Report.json"
    else:
        if not (a.worker_repo and a.direct):
            p.error("--direct and --worker-repo are required for native assembly")
        data = rec.eq.cube_inputs(rec.joint.source(a.direct, a.worker_repo))
        op = rec.joint.walls.native()
        require(op.version() == "3.8.0", "Unreviewed solver")
        a.out.mkdir(exist_ok=False, parents=True)
        op.logFile(str((a.out / "Native.log").resolve()), "-noEcho")
        try:
            report = evaluate(op, data, a.out)
            report.update(
                driver_sha256=digest(Path(__file__)),
                model_sha256=digest(a.direct / "XY" / rec.eq.MODEL),
            )
        finally:
            op.wipe()
        dest = raw
    with dest.open("x") as f:
        json.dump(report, f, allow_nan=False, indent=2)


if __name__ == "__main__":
    main()
