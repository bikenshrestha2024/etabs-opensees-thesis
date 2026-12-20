"""Fixed-grid solver comparison on the isolated storey 13 joint. Fresh CLI process only.

[REF m6_joint_trial.py.md]
[REF m6_wall_trial.py.md]
"""

import argparse
import csv
import itertools
import json
import math
import statistics
from pathlib import Path
from time import perf_counter

from . import m6_joint_trial as joint
from .m6_wall_audit import LOCK, digest, require

TOL = 1.0e-11
CAP = 64
BALANCE = (
    "free_kN",
    "free_kNm",
    "balance_x_kN",
    "balance_z_kN",
    *(f"n{n}_error_kN" for n in joint.JOINTS),
)
WORK = {
    "cut": ("shear_kN", "dx_mm"),
    **{s: (s + "_kN", s + "_mm") for s in ("h462", "h710", "link105009", "link105010")},
}


def work(rows, force, disp):
    """Signed kN m from all accepted pairs. Includes recoverable energy."""
    return math.fsum(
        (a[force] + b[force]) * (b[disp] - a[disp]) / 2000
        for a, b in itertools.pairwise(rows)
    )


def balanced(peaks):
    """Fixed diagnostic limits applied to post-commit residuals, including joints."""
    return all(abs(peaks[k]) < (1e-3 if k.endswith("kNm") else 1e-4) for k in BALANCE)


def differences(coarse, fine):
    require(
        len(coarse) > 1
        and len(fine) >= len(coarse)
        and (len(fine) - 1) % (len(coarse) - 1) == 0
        and all(math.isclose(r[-1]["t"], joint.DURATION) for r in (coarse, fine)),
        "Incomplete runs",
    )
    stride = (len(fine) - 1) // (len(coarse) - 1)
    pairs = list(zip(coarse, fine[::stride], strict=True))
    require(
        all(
            abs(a["t"] - b["t"]) < 1e-9 and abs(a["dx_mm"] - b["dx_mm"]) < 1e-7
            for a, b in pairs
        ),
        "Different clocks or forcing",
    )
    return {
        k: max(abs(a[k] - b[k]) for a, b in pairs)
        for k in coarse[0]
        if k.endswith(("_mm", "_kN", "_kNm"))
    }


def run(op, data, wall, dt, drift, dim, exception=None):
    """A rejected attempt ends this domain. No retry or continuation in place."""
    require(
        dim in (0, 3, 4) and dt in (0.01, 0.005, 0.0025) and drift in (0.0002, 0.0006),
        "Unexpected control",
    )
    n = round(joint.DURATION / dt)
    require(
        exception is None or (dim == 3 and 1 <= exception <= n), "Bad replay station"
    )
    try:
        base, top, hinges, total = joint.assemble(op, data, wall, 1.0)
        require(
            [op.eleNodes(k)[0] for k in hinges] == [16823, 17030],
            "Changed opening order",
        )
        joint.setup(op, top, dt, drift)
        args = (op, set(base), set(top), hinges, total, joint.interfaces(op, data))
        op.test("NormDispIncr", TOL, CAP)
        if dim:
            op.algorithm("KrylovNewton", "-maxDim", dim)
        rows = [dict(joint.sample(*args), iterations=0, norm=0.0)]
        solve = 0.0
        failure = None
        start = perf_counter()
        for i in range(1, n + 1):
            if exception is not None and i in (exception, exception + 1):
                op.algorithm("KrylovNewton", "-maxDim", 4 if i == exception else dim)
            tic = perf_counter()
            code = op.analyze(1, dt)
            solve += perf_counter() - tic
            iterations = op.testIter()
            if code:
                failure = {
                    "step": i,
                    "code": code,
                    "test_counter": iterations,
                    "attempt_s": i * dt,
                }
                break
            row = joint.sample(*args)
            norm = op.testNorms()[iterations - 1]
            require(
                0 < iterations <= CAP
                and 0 <= norm <= TOL
                and abs(row["t"] - i * dt) < 1.0e-9
                and abs(row["dx_mm"] - 1000 * joint.motion(i * dt, drift)[0]) < 1.0e-7,
                "Bad committed station",
            )
            rows.append(dict(row, iterations=iterations, norm=norm))
        elapsed = perf_counter() - start
        worst = joint.describe(rows)
        return {
            "wall": wall,
            "dt": dt,
            "drift": drift,
            "algorithm": "KrylovNewton" if dim else "Newton",
            "max_dim": dim,
            "dim4_exception": exception,
            "preload_kN": -total,
            "complete": failure is None,
            "accepted_s": rows[-1]["t"],
            "failure": failure,
            "solve_s": solve,
            "sampled_s": elapsed,
            "iterations": sum(r["iterations"] for r in rows),
            "max_iterations": max(r["iterations"] for r in rows),
            "over_24": [i for i, r in enumerate(rows) if r["iterations"] > 24],
            "residual_screen": balanced(worst["peak_abs"]),
            "response": worst,
            "signed_work_kNm": {k: work(rows, *args) for k, args in WORK.items()},
        }, rows
    finally:
        op.wipe()


def study(op, data, writer, suite):
    results = {}
    records = {}

    def record(key, *args):
        print("Running", key, flush=True)
        report, rows = run(op, data, *args)
        if key in records:
            require(
                rows == records[key] and report["complete"], "Repeated history changed"
            )
        else:
            if not records:
                writer.writerow(["case", *rows[0]])
            for r in rows:
                writer.writerow([key, *r.values()])
            results[key] = dict(report, solve_times_s=[], sampled_times_s=[])
            records[key] = rows
        for stem in ("solve", "sampled"):
            results[key][stem + "_times_s"].append(report[stem + "_s"])

    checks = {}

    def pair(a, b):
        ra, rb = results[a], results[b]
        require(
            ra["wall"] == rb["wall"] and ra["drift"] == rb["drift"], "Unmatched cases"
        )
        if not (ra["complete"] and rb["complete"]):
            return
        diff = differences(records[a], records[b])
        passes = ra["residual_screen"] and rb["residual_screen"]
        entry = {
            "max_signed_history_difference": diff,
            "both_residual_screens": passes,
            "work_change_kNm": {
                k: rb["signed_work_kNm"][k] - v
                for k, v in ra["signed_work_kNm"].items()
            },
        }
        if passes and ra["dt"] == rb["dt"] and len(ra["solve_times_s"]) >= 3:
            for stem in ("solve", "sampled"):
                times = stem + "_times_s"
                entry[stem + "_speed_ratio"] = statistics.median(
                    ra[times]
                ) / statistics.median(rb[times])
        checks[a + "_to_" + b] = entry

    if suite == "speed":
        for order in ((0, 3), (3, 0), (0, 3)):
            for dim in order:
                record("N" if dim == 0 else "K", "fitted", 0.01, 0.0002, dim)
        pair("N", "K")
    else:
        record("fit10", "fitted", 0.01, 0.0006, 3)
        record("fit5", "fitted", 0.005, 0.0006, 3)
        pair("fit10", "fit5")
        record("fit2p5", "fitted", 0.0025, 0.0006, 3)
        fine = "fit2p5"
        failed = results[fine]["failure"]
        if failed:
            fine = "replay2p5"
            record(fine, "fitted", 0.0025, 0.0006, 3, failed["step"])
        pair("fit5", fine)
        pair("fit10", fine)
        record("direct10", "direct", 0.01, 0.0006, 3)
        record("direct5", "direct", 0.005, 0.0006, 3)
        pair("direct10", "direct5")
    return {"results": results, "comparison": checks}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("direct", type=Path)
    p.add_argument("--worker-repo", type=Path, required=True)
    p.add_argument("--suite", choices=("speed", "reversal"), required=True)
    p.add_argument("--run-name", required=True)
    a = p.parse_args()
    require(
        a.run_name.isalnum() and len(a.run_name) <= 20, "Expected a short new run name"
    )
    direct = a.direct.resolve()
    out = direct / "Window_245_345" / "JointSpeed" / a.run_name
    require(out.resolve() == out, "Redirected output")
    op = joint.walls.native()
    require(str(op.version()) == "3.8.0", "Unreviewed solver")
    data = joint.source(direct, a.worker_repo)
    out.mkdir(parents=True, exist_ok=False)
    with (out / "History.csv").open("x", newline="", encoding="utf-8") as f:
        report = study(op, data, csv.writer(f), a.suite)
    report.update(
        scope="Isolated prescribed reversal. No dynamic tower qualification.",
        version=op.version(),
        wall_audit_sha256=LOCK,
        driver_sha256=digest(Path(__file__)),
        joint_sha256=digest(Path(joint.__file__)),
        wall_sha256=digest(Path(joint.walls.__file__)),
        device_sha256=digest(direct / "XY/Native_Device_Assignment.json"),
        tolerance=TOL,
        cap=CAP,
        suite=a.suite,
        history_sha256=digest(out / "History.csv"),
    )
    with (out / "Report.json").open("x", encoding="utf-8") as f:
        json.dump(report, f, indent=2, allow_nan=False)
    print(out / "Report.json")


if __name__ == "__main__":
    main()
