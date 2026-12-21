"""Execute reproducible opening 462 tests on a local M6 cut. [REF opening_reversal.py.md]"""

import argparse
import csv
import json
import math
from contextlib import contextmanager
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

from . import kobe_joint_motion as motion
from . import m6_joint_inertia as i
from . import shear_partition as sp
from .m6_wall_audit import digest, require

METHODS = {
    "average": ("Newmark", 0.5, 0.25),
    "damped": ("Newmark", 0.55, 0.275625),
    "composite": ("TRBDF2",),
}


def centre_balance(spring, right, weight, mass, az):
    """Vertical equilibrium including the offset below the massless duplicate."""
    require(
        mass > 0 and all(map(math.isfinite, (spring, right, weight, mass, az))),
        "Invalid centre inertia",
    )
    return spring - right - weight + mass * az


@contextmanager
def control(data, fraction, method, monitor=True):
    original, sample = i.assemble, i.sample

    def assemble(op, *args):
        result = original(op, *args)
        if method != "average":
            op.integrator(*METHODS[method])
        return result

    def checked(args, cut, gravity, masses):
        r = sample(args, cut, gravity, masses)
        op = args[0]
        for oid in i.joint.OPENINGS:
            node = data["plans"][oid]["mid_bottom"]
            az = op.nodeAccel(node, 3)
            err = centre_balance(
                r[f"h{oid}_kN"],
                r[f"opening{oid}_right_Fz_kN"],
                gravity[node][2] - r.get(f"n{node}_damping_kN", 0.0),
                masses[node],
                az,
            )
            require(abs(err) < 1.0e-4, "Unbalanced lower spring assembly")
            if monitor:
                r[f"n{node}_az"] = az
                r[f"h{oid}_error"] = err
        return r

    with (
        sp.transfer(fraction),
        patch.object(i, "assemble", assemble),
        patch.object(i, "sample", checked),
    ):
        yield


def corner(
    op, data, root, out, fraction, method, step, start, smoothed=False, scan=False
):
    require(
        math.isfinite(start)
        and 0 < start < 0.42
        and math.isfinite(step)
        and 1.0e-7 <= step <= 0.42 - start,
        "Bad plan",
    )
    source = root / "SelectiveTail"
    baseline = json.loads((source / "Report.json").read_bytes())
    key = "stress2p5"
    require(
        baseline["research_runtime"] == i.wall_runtime.identity()
        and baseline["cases"][key]["complete"],
        "Invalid parent",
    )
    parent, steps = i.prefix(source, key, baseline)
    n = next(
        (k for k, row in enumerate(parent) if abs(float(row["t"]) - start) < 1.0e-9),
        None,
    )
    require(n is not None, "Refinement must begin at an accepted station")
    plan = steps[:n] + [step] * round((0.42 - start) / step)
    require(abs(math.fsum(plan) - 0.42) < 1.0e-9 and step > 0, "Bad plan")
    dt = 0.000078125 if smoothed else 0.0025
    out.mkdir(parents=True)
    op.logFile(str((out / "Native.log").resolve()), "-noEcho")
    tick = perf_counter()
    with control(data, fraction, method):
        res, rows = i.replay(
            op, data, dt, plan, scan_folder=out / "Scan" if scan else None
        )
    res.update(
        window_complete=(
            res["replay_failure"] is None
            and res["balanced"]
            and abs(rows[-1]["t"] - 0.42) < 1.0e-9
        ),
        seconds=perf_counter() - tick,
        transfer=fraction,
        step_ms=step * 1000,
        start=start,
        through=rows[-1]["t"],
        method=METHODS[method],
        input_s=dt,
        baseline=digest(source / (key + ".csv")),
        research_runtime=i.wall_runtime.identity(),
    )
    path = out / (key + ".csv")
    with path.open("x", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    res["history_sha256"] = digest(path)
    (out / (key + ".json")).write_text(json.dumps(res, indent=2, allow_nan=False))
    return res


def kobe(
    op,
    data,
    one,
    out,
    axis,
    divisions,
    through,
    fraction,
    method,
    replay=None,
    smooth=False,
):
    settings = {
        "fraction": fraction,
        "method": METHODS[method],
        "solver": i.wall_runtime.identity(),
        "partition_sha256": digest(Path(sp.__file__)),
        "module_sha256": digest(Path(__file__)),
    }
    if replay:
        config = replay / "Experiment.json"
        if config.is_file():
            prior = json.loads(config.read_bytes())
            require(
                prior["fraction"] == fraction
                and prior["method"] == list(METHODS[method])
                and prior["solver"] == settings["solver"],
                "Changed replay controls",
            )
        else:
            require(
                fraction == 0
                and method == "average"
                and replay.parent.name == "Original",
                "Unknown original run",
            )
    require(not out.exists(), "Occupied output")
    try:
        with control(
            data,
            fraction,
            method,
            monitor=not (replay and not (replay / "Experiment.json").exists()),
        ):
            return motion.run(
                op,
                data,
                one,
                out,
                axis,
                divisions,
                through,
                replay_from=replay,
                smooth=smooth,
            )
    finally:
        if out.is_dir():
            with (out / "Experiment.json").open("x") as f:
                json.dump(settings, f, indent=2, allow_nan=False)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("direct", "worker-repo", "out"):
        p.add_argument("--" + name, type=Path, required=True)
    p.add_argument("--fraction", type=float, default=0.0)
    p.add_argument("--method", choices=METHODS, default="average")
    sub = p.add_subparsers(dest="test", required=True)
    a = sub.add_parser("corner")
    a.add_argument("--step-ms", type=float, required=True)
    a.add_argument("--start", type=float, default=0.35)
    a.add_argument("--smooth", action="store_true")
    a.add_argument("--scan", action="store_true")
    b = sub.add_parser("kobe")
    b.add_argument("axis", choices=("XY", "YX"))
    b.add_argument("divisions", type=int)
    b.add_argument("--smooth", action="store_true")
    b.add_argument("--through", type=float, default=3.6)
    b.add_argument("--replay", type=Path)
    args = p.parse_args()
    require(i.wall_runtime.identity(), "Use the separate verified research extension")
    op = i.joint.walls.native()
    data = i.eq.cube_inputs(i.joint.source(args.direct, args.worker_repo))
    if args.test == "corner":
        r = corner(
            op,
            data,
            Path("Joint_Review/Consistency"),
            args.out,
            args.fraction,
            args.method,
            args.step_ms / 1000,
            args.start,
            args.smooth,
            args.scan,
        )
        require(r["window_complete"], "Review incomplete reversal")
    else:
        r = kobe(
            op,
            data,
            Path.cwd(),
            args.out,
            args.axis,
            args.divisions,
            args.through,
            args.fraction,
            args.method,
            args.replay,
            args.smooth,
        )
        require(r["complete"] and r["balanced"], "Review incomplete prescribed history")
    print(
        args.out,
        r.get("elapsed_s", r.get("seconds")),
        r.get("retries"),
        r.get("replay_identical"),
        flush=True,
    )


if __name__ == "__main__":
    main()
