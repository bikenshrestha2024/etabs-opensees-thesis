"""Fresh replay of three incomplete M45 cut histories. [REF m6_joint_recovery.py.md]"""

import argparse
import csv
import json
import math
from pathlib import Path
from time import perf_counter

from . import m6_joint_equilibrium as eq
from . import m6_joint_trial as joint
from .m6_wall_audit import digest, require

METHODS = {
    "K3": ("KrylovNewton", "-maxDim", 3),
    "K2": ("KrylovNewton", "-maxDim", 2),
    "K4": ("KrylovNewton", "-maxDim", 4),
    "N": ("Newton",),
    "LS": ("NewtonLineSearch",),
    "BI": ("NewtonLineSearch", "-type", "Bisection", "-maxIter", 10, "-minEta", 0.05),
}
CHANNELS = ("shear_kN", "h462_mm", "h710_mm", "link105009_kN", "link105010_kN")
CASES = ("higher2p5", "stress10", "stress2p5")


def path(t, dt, drift):
    """Match the original piecewise-linear Path input between stations, mm."""
    i = math.floor(t / dt)
    t0 = i * dt
    a, b = (joint.motion(x, drift)[0] for x in (t0, t0 + dt))
    return 1000 * (a + (t - t0) / dt * (b - a))


def compare(coarse, fine, channels=CHANNELS):
    """Largest absolute signed difference, as a percentage of reference peak."""
    by_time = {round(float(row["t"]), 11): row for row in fine}
    require(len(by_time) == len(fine), "Duplicate times")
    subset = [by_time.get(round(float(row["t"]), 11)) for row in coarse]
    require(all(subset) and len(coarse) > 1, "Missing common station")
    result = {}
    for k in channels:
        pairs = [
            (float(a[k]), float(b[k])) for a, b in zip(coarse, subset, strict=True)
        ]
        peak = max(abs(a) for a, b in pairs)
        require(
            peak > 0 and all(math.isfinite(v) for p in pairs for v in p),
            "Invalid reference",
        )
        result[k] = 100 * max(abs(a - b) for a, b in pairs) / peak
    return result


def discover(attempt, count, dt, depth):
    """Explore subdivisions. Only the schedule crosses into the fresh domain."""
    plan = []

    def visit(h, level):
        methods = (
            ("N", "LS", "BI", "K2", "K3") if level else ("K3", "N", "LS", "BI", "K2")
        )
        for method in methods:
            if attempt(method, h):
                plan.append((method, h))
                return None
        if level == depth:
            return "N", h
        return visit(h / 2, level + 1) or visit(h / 2, level + 1)

    for _ in range(count):
        stop = visit(dt, 0)
        if stop:
            return plan, stop
    return plan, None


def build(op, data, dt, drift):
    base, top, hinges, total = joint.assemble(op, data, "fitted", 1.0)
    joint.setup(op, top, dt, drift)
    op.test(eq.DUAL, eq.DX, eq.MIXED, eq.speed.CAP, 0)
    args = (op, set(base), set(top), hinges, total, joint.interfaces(op, data))
    return args, eq.Cut(op, data, set(base), set(top), hinges)


def scout(op, data, dt, drift):
    build(op, data, dt, drift)
    log = []

    def attempt(method, h):
        t = op.getTime()
        op.algorithm(*METHODS[method])
        code = op.analyze(1, h)
        if code == 0:
            eq.accepted_norms(op.testNorm(), op.testIter(), True)
            return True
        require(
            abs(op.getTime() - t) < 1e-9 and len(log) < 90, "Rollback or search limit"
        )
        log.append((t, h, method, code))
        op.wipeAnalysis()
        op.constraints("Transformation")
        op.numberer("RCM")
        op.system("UmfPack")
        op.test(eq.DUAL, eq.DX, eq.MIXED, eq.speed.CAP, 0)
        op.algorithm("Newton")
        op.integrator("Newmark", 0.5, 0.25)
        op.analysis("Transient")
        return False

    try:
        return (*discover(attempt, round(joint.DURATION / dt), dt, 6), log)
    finally:
        op.wipe()


def measured(key, dt):
    """Schedules observed by the six-level local search on this pinned cut."""
    if key == "higher2p5":
        return (
            [("K3", dt)] * 94 + [("N", dt / 2), ("K2", dt / 2)] + [("K3", dt)] * 545,
            None,
            [],
        )
    plan = [("K3", dt)] * (22 if key == "stress10" else 92)
    if key == "stress10":
        plan.append(("N", dt))
    levels = (4, 5) if key == "stress10" else (2, 3, 5)
    plan.extend(("N", dt / 2**i) for i in levels)
    return plan, ("N", dt / 64), []


def replay(op, data, dt, drift, plan, stop):
    """Rebuild from gravity. Any rejection in the candidate prefix invalidates it."""
    args, cut = build(op, data, dt, drift)
    rows = []

    def record(method, h, n, norm, rhs):
        row = joint.sample(*args)
        require(
            abs(row["dx_mm"] - path(row["t"], dt, drift)) < 1e-7,
            "Different imposed motion",
        )
        rows.append(
            dict(
                row,
                **cut.sample(op),
                method=method,
                step_s=h,
                iterations=n,
                norm=norm,
                mixed_rhs=rhs,
            )
        )

    try:
        record("gravity", 0, 0, 0, 0)
        for method, h in plan:
            op.algorithm(*METHODS[method])
            require(op.analyze(1, h) == 0, "Recovered schedule failed on fresh replay")
            n = op.testIter()
            record(method, h, n, *eq.accepted_norms(op.testNorm(), n, True))
            require(abs(rows[-1]["t"] - rows[-2]["t"] - h) < 1e-9, "Wrong step size")
        failure = None
        if stop:
            method, h = stop
            op.algorithm(*METHODS[method])
            code = op.analyze(1, h)
            require(
                code != 0 and abs(op.getTime() - rows[-1]["t"]) < 1e-9,
                "Changed stopping point",
            )
            failure = {
                "method": method,
                "target_s": rows[-1]["t"] + h,
                "code": code,
                "retained": eq.retained(op, cut.xyz, data["shells"]),
            }
        else:
            require(abs(rows[-1]["t"] - joint.DURATION) < 1e-9, "Incomplete schedule")
        return rows, failure
    finally:
        op.wipe()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("direct", type=Path)
    for name in ("worker-repo", "reference", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument(
        "--discover",
        action="store_true",
        help="Repeat adaptive search before clean replay",
    )
    a = parser.parse_args()
    source = a.reference / "Report.json"
    prior = json.loads(source.read_bytes())
    require(
        prior["cube"]
        and prior["extended"]
        and prior["test"] == eq.DUAL
        and prior["tol"] == eq.DX
        and prior["mixed_rhs"] == eq.MIXED
        and prior["cap"] == eq.speed.CAP
        and prior["history_sha256"] == digest(a.reference / "History.csv")
        and prior["model_sha256"] == digest(a.direct / "XY" / eq.MODEL),
        "Different baseline",
    )
    with (a.reference / "History.csv").open() as f:
        history = list(csv.DictReader(f))
    op = joint.walls.native()
    data = eq.cube_inputs(joint.source(a.direct, a.worker_repo))
    require(
        op.version() == prior["version"] == "3.8.0"
        and data["assignment"]["wall_concrete"] == prior["fitted_web"],
        "Changed cut",
    )
    a.out.mkdir(exist_ok=False, parents=True)
    op.logFile(str((a.out / "Native.log").resolve()), "-noEcho")
    report = {
        "reference_sha256": digest(source),
        "driver_sha256": digest(Path(__file__)),
        "equilibrium_sha256": digest(Path(eq.__file__)),
        "discover": a.discover,
        "cases": {},
    }
    for key in CASES:
        old = prior["results"][key]
        dt, drift = old["dt"], old["drift"]
        start = perf_counter()
        plan, stop, log = (
            scout(op, data, dt, drift) if a.discover else measured(key, dt)
        )
        rows, failure = replay(op, data, dt, drift, plan, stop)
        elapsed = perf_counter() - start
        dest = a.out / (key + ".csv")
        with dest.open("x", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        response = joint.describe(rows)
        result = {
            "complete": failure is None,
            "balanced": eq.balanced(response["peak_abs"]),
            "accepted_s": rows[-1]["t"],
            "elapsed_s": elapsed,
            "rejected_search": log,
            "plan": plan,
            "failure": failure,
            "response": response,
            "sha256": digest(dest),
        }
        report["cases"][key] = result
        print(
            key,
            result["complete"],
            result["balanced"],
            result["accepted_s"],
            elapsed,
            flush=True,
        )
        if result["complete"] and result["balanced"] and key == "higher2p5":
            result["relative_difference_percent"] = {
                ref: compare([r for r in history if r["case"] == ref], rows)
                for ref in ("higher10", "higher5", "higher2p5")
            }
    with (a.out / "Report.json").open("x") as f:
        json.dump(report, f, indent=2, allow_nan=False)


if __name__ == "__main__":
    main()
