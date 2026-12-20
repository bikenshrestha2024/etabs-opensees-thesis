"""Apply the archived node masses only to a separate prescribed cut. [REF m6_joint_inertia.py.md]"""

import argparse
import csv
import json
import math
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

from . import m6_joint_recovery as rec
from . import m6_wall_law_calibration as calibration
from . import wall_runtime
from .m6_wall_audit import digest, require

eq = rec.eq
joint = rec.joint
DRIFT = 0.003


def net(gravity, masses, acceleration):
    """External loading excluding inertial demand in kN. Rotational masses are zero."""
    terms = {
        n: tuple(m * x for x in acceleration(n)[:3]) + (0.0, 0.0, 0.0)
        for n, m in masses.items()
    }
    loads = {n: eq._diff(force, terms[n]) for n, force in gravity.items()}
    return loads, terms


def assemble(op, data, dt):
    base, top, hinges, total = joint.assemble(op, data, "fitted", 1.0)
    b, t = set(base), set(top)
    args = (op, b, t, hinges, total, joint.interfaces(op, data))
    # Resolve the unloaded topology before adding point masses.
    cut = eq.Cut(op, data, b, t, hinges)
    gravity = cut.loads
    source = data["m"]["nodal_mass"]
    require(
        {n for n in cut.xyz if str(n) not in source} == {25038, 25039},
        "Unknown duplicate nodes",
    )
    masses = {n: float(source.get(str(n), 0.0)) for n in cut.xyz}
    for n, m in masses.items():
        require(
            m >= 0 and not any(data["m"]["supports"].get(str(n), [])),
            "Unexpected source support",
        )
        op.mass(n, m, m, m, 0.0, 0.0, 0.0)
        require(
            tuple(op.nodeMass(n)) == (m, m, m, 0.0, 0.0, 0.0), "Changed assigned mass"
        )
    joint.setup(op, top, dt, DRIFT)
    return args, cut, gravity, masses


def sample(args, cut, gravity, masses):
    op = args[0]
    row = joint.sample(*args)
    cut.loads, inertia = net(gravity, masses, op.nodeAccel)
    for n in joint.JOINTS:
        row[f"n{n}_error_kN"] += inertia[n][2]
    for i, axis in enumerate("xyz"):
        row[f"inertia_{axis}_kN"] = math.fsum(v[i] for v in inertia.values())
    row["balance_x_kN"] -= row["inertia_x_kN"]
    row["balance_z_kN"] -= row["inertia_z_kN"]
    row["inertia_3971_z_kN"] = inertia[3971][2]
    row.update(cut.sample(op))
    return row


def search(op, data, dt):
    """Krylov search for a subdivision schedule, discarded before reporting."""
    assemble(op, data, dt)
    plan = []
    rejects = []

    def advance(h, level):
        limit = 24 if level < 6 else eq.speed.CAP
        op.test(eq.DUAL, eq.DX, eq.MIXED, limit, 0)
        op.algorithm(*rec.METHODS["K3"])
        t = op.getTime()
        code = op.analyze(1, h)
        if code == 0:
            eq.check_norms(op.testNorm(), op.testIter(), limit, eq.DX, eq.MIXED)
            plan.append(h)
            return True
        require(abs(op.getTime() - t) < 1e-9, "No time rollback")
        rejects.append([t, h, level, code])
        return (
            level < 6
            and len(rejects) < 500
            and advance(h / 2, level + 1)
            and advance(h / 2, level + 1)
        )

    try:
        for i in range(round(joint.DURATION / dt)):
            if not advance(dt, 0):
                break
            if (i + 1) % round(0.2 / dt) == 0:
                print("searched", dt, op.getTime(), len(rejects), flush=True)
        return plan, rejects
    finally:
        op.wipe()


def tail(start, dt, h):
    """Align the first remainder with the fixed grid. Keep every Path station."""
    require(
        0 <= start <= joint.DURATION + 1e-9
        and 0 < h <= dt
        and abs(round(dt / h) * h - dt) < 1e-12,
        "Invalid subdivision",
    )
    start_tick = math.floor((start + 1e-9) / h)
    total = round(joint.DURATION / h)
    if start_tick >= total:
        return []
    first = (start_tick + 1) * h - start
    if abs(first - h) < 1e-9:
        first = h
    return [first] + [h] * (total - start_tick - 1)


def prefix(folder, key, report):
    path = folder / (key + ".csv")
    source = json.loads((folder / "Report.json").read_bytes())
    require(
        report.get("research_runtime") == source.get("research_runtime")
        and not source.get("damage_only"),
        "Different runtime or experimental material",
    )
    for field in (
        "version",
        "model_sha256",
        "fitted_web",
        "test",
        "tol",
        "mixed_rhs",
        "cap",
    ):
        require(report[field] == source[field], "Different " + field)
    old = source["cases"][key]
    require(digest(path) == old["sha256"], "Unverified prefix")
    with path.open() as f:
        rows = list(csv.DictReader(f))
    steps = [float(r["step_s"]) for r in rows[1:]]
    require(
        all(h > 0 for h in steps) and abs(math.fsum(steps) - old["accepted_s"]) < 1e-9,
        "Invalid prefix",
    )
    for i, r in enumerate(rows):
        if not eq.balanced({k: float(r[k]) for k in eq.CHECKS}):
            require(i > 0 and not old["balanced"], "Broken equilibrium flag")
            return rows[:i], steps[: i - 1]
    return rows, steps


def replay(op, data, dt, plan, trbdf=False):
    args, cut, gravity, masses = assemble(op, data, dt)
    if trbdf:
        op.integrator("TRBDF2")
    rows = []
    stop = None
    op.test(eq.DUAL, eq.DX, eq.MIXED, eq.speed.CAP, 0)
    try:
        for h in [0.0, *plan]:
            count = 0
            dx = rhs = 0.0
            if h:
                op.algorithm(*rec.METHODS["K3"])
                code = op.analyze(1, h)
                if code:
                    stop = {"from_s": rows[-1]["t"], "step_s": h, "code": code}
                    break
                count = op.testIter()
                dx, rhs = eq.accepted_norms(op.testNorm(), count, True)
            row = sample(args, cut, gravity, masses)
            require(
                abs(row["dx_mm"] - rec.path(row["t"], dt, DRIFT)) < 1e-7,
                "Wrong prescribed displacement",
            )
            require(
                not rows or abs(row["t"] - rows[-1]["t"] - h) < 1e-9, "Changed step"
            )
            rows.append(dict(row, step_s=h, iterations=count, norm=dx, mixed_rhs=rhs))
            if not eq.balanced(row):
                require(h > 0, "Unbalanced gravity")
                stop = {
                    "unbalanced_s": row["t"],
                    "step_s": h,
                    "failed_state": rows.pop(),
                }
                break
            if len(rows) % 500 == 0:
                print("replayed", dt, row["t"], len(rows), flush=True)
        response = joint.describe(rows)
        return {
            "mass": math.fsum(masses.values()),
            "corner_mass": masses[3971],
            "accepted_s": rows[-1]["t"],
            "replay_failure": stop,
            "response": response,
            "complete": stop is None and abs(rows[-1]["t"] - joint.DURATION) < 1e-9,
            "balanced": eq.balanced(response["peak_abs"])
            and not (stop and "unbalanced_s" in stop),
        }, rows
    finally:
        op.wipe()


def damage_fit(common, fc, eps, *, all_cards, **kwargs):
    """Isolated negative controls. Preserve each target peak while suppressing plastic flow."""
    if fc == 36:
        with patch.object(calibration, "BETA", 0.0):
            return calibration.fit(common, fc, eps, **kwargs)
    if not all_cards:
        return calibration.fit(common, fc, eps, **kwargs)
    ratio = common[0] * eps / (1000 * fc)
    bn = 2 - math.log(ratio)
    require(0 < bn < 2, "Unfit damage-only boundary peak")
    return [*common, common[0] * eps * (bn / 2) ** 2, 0.0, calibration.AP, 1.0, bn]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("direct", "worker-repo", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--resume",
        type=Path,
        help="Rebuild the balanced prefix from this earlier output",
    )
    mode.add_argument(
        "--trbdf2-ms",
        type=float,
        help="Separate fresh TRBDF2 trial with fixed subdivisions",
    )
    mode.add_argument(
        "--damage-only",
        choices=("web", "all"),
        help="Diagnostic negative controls on the original solver only",
    )
    parser.add_argument("--tail-ms", type=float, default=0.3125)
    a = parser.parse_args()
    if a.damage_only:
        require(
            wall_runtime.identity() is None,
            "Keep solver and material experiments separate",
        )

        def fit(*args, **kwargs):
            return damage_fit(*args, all_cards=a.damage_only == "all", **kwargs)

        with patch.object(joint.walls, "fit", fit):
            run(a)
    else:
        run(a)


def run(a):
    op = joint.walls.native()
    data = eq.cube_inputs(joint.source(a.direct, a.worker_repo))
    require(op.version() == "3.8.0", "Unexpected native build")
    a.out.mkdir(exist_ok=False, parents=True)
    op.logFile(str((a.out / "Native.log").resolve()), "-noEcho")
    report = {
        "version": op.version(),
        "research_runtime": wall_runtime.identity(),
        "damage_only": a.damage_only,
        "cases": {},
        "driver_sha256": digest(Path(__file__)),
        "model_sha256": digest(a.direct / "XY" / eq.MODEL),
        "fitted_web": data["assignment"]["wall_concrete"],
        "test": eq.DUAL,
        "tol": eq.DX,
        "mixed_rhs": eq.MIXED,
        "cap": eq.speed.CAP,
    }
    histories = {}
    if a.resume:
        report.update(prior_sha256=digest(a.resume / "Report.json"), tail_ms=a.tail_ms)
    if a.trbdf2_ms is not None:
        report.update(trbdf2_ms=a.trbdf2_ms)
    cases = (("stress10", 0.01), ("stress2p5", 0.0025))
    for key, dt in reversed(cases) if a.resume or a.trbdf2_ms is not None else cases:
        start = perf_counter()
        if a.resume:
            previous, steps = prefix(a.resume, key, report)
            plan = steps + tail(math.fsum(steps), dt, a.tail_ms / 1000)
            rejects = []
        elif a.trbdf2_ms is not None:
            plan = tail(0.0, dt, a.trbdf2_ms / 1000)
            rejects = []
        else:
            plan, rejects = search(op, data, dt)
        trace = a.out / (key + ".json")
        trace.write_text(
            json.dumps({"plan_s": plan, "rejects": rejects}, indent=2, allow_nan=False)
        )
        result, rows = replay(op, data, dt, plan, a.trbdf2_ms is not None)
        if a.resume:
            require(
                len(rows) >= len(previous)
                and all(
                    float(old[k]) == new[k]
                    for old, new in zip(previous, rows)
                    for k in old
                ),
                "Changed committed prefix",
            )
            result["prefix_s"] = float(previous[-1]["t"])
        dest = a.out / (key + ".csv")
        with dest.open("x", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        result.update(
            elapsed_s=perf_counter() - start,
            sha256=digest(dest),
            search_sha256=digest(trace),
            search_attempts=0
            if a.resume or a.trbdf2_ms is not None
            else len(plan) + len(rejects),
            search_rejections=len(rejects),
            replay_attempts=len(rows) - 1 + int(result["replay_failure"] is not None),
        )
        report["cases"][key] = result
        print(
            key,
            result["complete"],
            result["balanced"],
            result["accepted_s"],
            result["elapsed_s"],
            flush=True,
        )
        histories[key] = rows
        if len(histories) == 2 and all(
            x["balanced"] and x["complete"] for x in report["cases"].values()
        ):
            coarse = [
                r
                for r in histories["stress10"]
                if abs(r["t"] - round(r["t"] / 0.01) * 0.01) < 1e-8
            ]
            require(len(coarse) == 161, "Changed motion grid")
            report["relative_difference_percent"] = rec.compare(
                coarse, histories["stress2p5"]
            )
        (a.out / "Report.json").write_text(
            json.dumps(report, indent=2, allow_nan=False)
        )


if __name__ == "__main__":
    main()
