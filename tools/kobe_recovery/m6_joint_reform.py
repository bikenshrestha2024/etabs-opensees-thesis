"""Replay the first post-commit stress change. [REF m6_joint_reform.py.md]"""

import argparse
import csv
import json
import math
from pathlib import Path
from unittest.mock import patch

from . import m6_joint_inertia as inertia
from . import wall_runtime
from .m6_wall_audit import digest, require

NODE = 3967
ADJACENT = (106043, 106044, 106048, 106049)
eq = inertia.eq
joint = inertia.joint


def capture(op):
    """Read cached layer data without asking for element force."""

    def record(e, g, layer):
        tag = (e, "material", g, "fiber", layer)
        return tuple(op.eleResponse(*tag, "strain")), tuple(
            op.eleResponse(*tag, "stress")
        )

    values = {
        (e, g, l): record(e, g, l)
        for e in ADJACENT
        for g in range(1, 5)
        for l in range(1, 8)
    }
    require(
        all(v and all(map(math.isfinite, v)) for pair in values.values() for v in pair),
        "Missing layer data",
    )
    return values


def compare(before, after):
    def delta(a, b):
        return max(abs(y - x) for x, y in zip(a, b, strict=True))

    force, key = max((delta(v[1], after[k][1]), k) for k, v in before.items())
    return {
        "changed_layers": sum(before[k][1] != after[k][1] for k in before),
        "max_strain_change": max(delta(v[0], after[k][0]) for k, v in before.items()),
        "max_stress_change_kPa": force,
        "layer": key,
        "strain": before[key][0],
        "before_kPa": before[key][1],
        "after_kPa": after[key][1],
    }


def observe(op, forces_first):
    def motion():
        return (op.nodeDisp(NODE), op.nodeVel(NODE), op.nodeAccel(NODE))

    start = motion()
    before = capture(op)
    if forces_first:
        for e in op.getEleTags():
            op.eleForce(e)
    else:
        op.reactions("-dynamic")
    first = capture(op)
    op.reactions("-dynamic")
    second = capture(op)
    require(start == motion(), "Node motion changed")
    return {
        "t": op.getTime(),
        "first": compare(before, first),
        "second": compare(first, second),
        "reaction": op.nodeReaction(NODE),
        "motion": start,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("direct", "worker-repo", "reference", "out"):
        p.add_argument("--" + name, type=Path, required=True)
    p.add_argument("--forces-first", action="store_true")
    a = p.parse_args()
    report = json.loads((a.reference / "Report.json").read_bytes())
    path = a.reference / "stress2p5.csv"
    require(
        digest(path) == report["cases"]["stress2p5"]["sha256"]
        and digest(a.direct / "XY" / eq.MODEL) == report["model_sha256"],
        "Unverified schedule",
    )
    with path.open() as f:
        rows = list(csv.DictReader(f))
    stop = report["cases"]["stress2p5"]["replay_failure"] or {}
    if "failed_state" in stop:
        rows.append(stop["failed_state"])
    op = joint.walls.native()
    data = eq.cube_inputs(joint.source(a.direct, a.worker_repo))
    require(
        op.version() == "3.8.0"
        and data["assignment"]["wall_concrete"] == report["fitted_web"],
        "Changed build or web",
    )
    a.out.mkdir(exist_ok=False, parents=True)
    op.logFile(str((a.out / "Native.log").resolve()), "-noEcho")
    results = []
    failed = None
    path_history = []
    point = (106048, "material", 4, "fiber", 1)

    def capture_point(stage):
        values = [list(op.eleResponse(*point, k))[:3] for k in ("strain", "stress")]
        require(
            all(len(x) == 3 and all(map(math.isfinite, x)) for x in values),
            "Invalid point trace",
        )
        path_history.append(
            {
                "stage": stage,
                "clock": op.getTime(),
                "strain": values[0],
                "stress_kPa": values[1],
            }
        )

    advance = op.analyze

    def gravity_steps(count):
        require(count == 5, "Unexpected gravity preload")
        for _ in range(count):
            require(advance(1) == 0, "Gravity failed")
            capture_point("gravity")
        return 0

    try:
        with patch.object(op, "analyze", gravity_steps):
            args, cut, gravity, masses = inertia.assemble(op, data, 0.0025)
        require(
            tuple(sorted(e for e in op.getEleTags() if NODE in op.eleNodes(e)))
            == ADJACENT,
            "Unexpected junction",
        )
        op.test(eq.DUAL, eq.DX, eq.MIXED, eq.speed.CAP, 0)
        for prior in rows:
            h = float(prior["step_s"])
            if h:
                op.algorithm(*inertia.rec.METHODS["K3"])
                code = op.analyze(1, h)
                if code:
                    failed = {"from_s": op.getTime(), "attempt_s": h, "code": code}
                    break
                dx, rhs = eq.accepted_norms(op.testNorm(), op.testIter(), True)
                capture_point("motion")
            check = round(op.getTime(), 10) in (0.83125, 0.8325)
            if check:
                results.append(
                    dict(observe(op, a.forces_first), increment=dx, mixed=rhs)
                )
            row = inertia.sample(args, cut, gravity, masses)
            if not eq.balanced(row) or len(results) == 2:
                break
    finally:
        op.wipe()
    content = {
        "forces_first": a.forces_first,
        "model_sha256": report["model_sha256"],
        "history_sha256": digest(path),
        "driver_sha256": digest(Path(__file__)),
        "results": results,
        "point_path": path_history,
        "last_balanced": eq.balanced(row),
        "failed_attempt": failed,
        "last_sample": row,
        "research_runtime": wall_runtime.identity(),
    }
    (a.out / "Report.json").write_text(json.dumps(content, indent=2, allow_nan=False))
    require(
        failed is None and len(results) == 2,
        "Failed to reach both stations. See Report.json",
    )


if __name__ == "__main__":
    main()
