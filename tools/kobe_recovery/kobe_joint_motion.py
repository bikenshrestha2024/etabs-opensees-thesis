"""Biaxial M6 cut driven by paired screening deformations. [REF kobe_joint_motion.py.md]"""

import csv
import json
import math
from itertools import pairwise
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

from . import coupling_scan, sequence_inputs
from . import m6_joint_inertia as i
from .m6_wall_audit import digest, require
from .wall_scan import WallScan

DT = 0.01
HEIGHT = i.joint.HIGH - i.joint.LOW


def source(one, axis, *, selected=None):
    """Check both actual records and the M6 reduced-order response artifact before use."""
    require(axis in ("XY", "YX"), "Unknown orientation")
    motion = next(
        c
        for c in sequence_inputs.load_cases()
        if c.event == "Kobe" and c.orientation == axis
    )
    folder = (selected or one / "Layouts_Study" / "Runs") / ("M6_Kobe_" + axis)
    report = json.loads((folder / "Complete.json").read_bytes())
    identity = report["identity"]
    path = folder / "Response.csv"
    sha = digest(path)
    require(
        identity["layout"] == "M6"
        and identity["event"] == "Kobe"
        and identity["assignment"] == axis
        and identity["sensitivity"] is False
        and identity["duration_s"] == motion.duration_s == 40.94
        and identity["dt_s"] == motion.dt_s == DT
        and identity["x_sha256"] == motion.x_sha256
        and identity["y_sha256"] == motion.y_sha256
        and sha == report["artifacts"]["Response.csv"],
        "Wrong M6 screening case or changed response",
    )
    x, y = [], []
    with path.open(newline="") as f:
        for k, r in enumerate(csv.DictReader(f)):
            require(abs(float(r["time_s"]) - k * DT) < 1.0e-9, "Shifted screen clock")
            x.append(float(r["story13_X_deformation_mm"]) / 1000)
            y.append(float(r["story13_Y_deformation_mm"]) / 1000)
    require(
        len(x) == motion.steps + 1
        and x[0] == y[0] == 0
        and all(map(math.isfinite, x + y)),
        "Invalid motion",
    )
    return x, y, {"identity": identity, "response_sha256": sha}


def channels(u):
    """Differentiate on the source grid only. Every test ends before the last knot."""
    v = [0.0]
    a = [0.0]
    for left, middle, right in zip(u[:-2], u[1:-1], u[2:], strict=True):
        v.append((right - left) / (2 * DT))
        a.append((right - 2 * middle + left) / (DT * DT))
    return u, v, a


def quintic(u):
    """Return u, du/dt, d²u/dt² on every admissible tick of the dyadic grid."""
    u, v, a = channels(u)
    disp, vel, acc = ([], [], [])
    for k in range(len(v) - 1):
        du = u[k + 1] - u[k]
        c1 = DT * v[k]
        c2 = 0.5 * DT * DT * a[k]
        s = du - c1 - c2
        r = DT * v[k + 1] - c1 - 2 * c2
        q = DT * DT * a[k + 1] - 2 * c2
        c3 = 10 * s - 4 * r + 0.5 * q
        c4 = -15 * s + 7 * r - q
        c5 = 6 * s - 3 * r + 0.5 * q
        disp.append(u[k])
        vel.append(v[k])
        acc.append(a[k])
        for j in range(1, 128):
            z = j / 128
            disp.append(u[k] + z * (c1 + z * (c2 + z * (c3 + z * (c4 + z * c5)))))
            vel.append(
                (c1 + z * (2 * c2 + z * (3 * c3 + z * (4 * c4 + z * 5 * c5)))) / DT
            )
            acc.append(
                (2 * c2 + z * (6 * c3 + z * (12 * c4 + z * 20 * c5))) / (DT * DT)
            )
    disp.append(u[-2])
    vel.append(v[-1])
    acc.append(a[-1])
    require(
        disp[::128] == u[:-1] and vel[::128] == v and acc[::128] == a,
        "Changed source knots",
    )
    return disp, vel, acc


def interpolate(u, t, dt=DT):
    q = t / dt
    k = math.floor(q)
    if k == len(u) - 1 and abs(q - k) < 1e-9:
        return u[k]
    return u[k] + (u[k + 1] - u[k]) * (q - k)


def setup(op, top, paths, dt):
    op.constraints("Transformation")
    op.numberer("RCM")
    op.system("UmfPack")
    op.test("NormDispIncr", 1e-9, 24)
    op.algorithm("Newton")
    op.integrator("LoadControl", 0.2)
    op.analysis("Static")
    require(op.analyze(5) == 0, "Gravity preload failed")
    op.loadConst("-time", 0.0)
    op.wipeAnalysis()
    for dof in (1, 2):
        for n in top:
            op.remove("sp", n, dof)
    for j, path in enumerate(paths):
        for tag, values in enumerate(path, 11 + 3 * j):
            op.timeSeries("Path", tag, "-dt", dt, "-values", *values)
    op.pattern("MultipleSupport", 2)
    for dof, tag in ((1, 11), (2, 14)):
        op.groundMotion(dof, "Plain", "-disp", tag, "-vel", tag + 1, "-accel", tag + 2)
        for n in top:
            op.imposedMotion(n, dof, dof)
    op.constraints("Transformation")
    op.numberer("RCM")
    op.system("UmfPack")
    op.test(i.eq.DUAL, i.eq.DX, i.eq.MIXED, i.eq.speed.CAP, 0)
    op.algorithm(*i.rec.METHODS["K3"])
    op.integrator("Newmark", 0.5, 0.25)
    op.analysis("Transient")


def schedule(steps, through, divisions):
    """Validate a complete accepted path with exact dyadic integer coordinates."""
    plan = []
    tick = 0
    for h in steps:
        require(math.isfinite(h) and h > 0, "Invalid step")
        ticks = round(h * 128 / DT)
        require(
            1 <= ticks <= 128 // divisions
            and ticks & (ticks - 1) == 0
            and tick % ticks == 0
            and abs(ticks * DT / 128 - h) < 1.0e-12,
            "Not a dyadic step",
        )
        tick += ticks
        plan.append((h, (128 // divisions).bit_length() - ticks.bit_length()))
    require(abs(tick * DT / 128 - through) < 1.0e-10, "Partial schedule")
    return plan


def replay_plan(path, r):
    prior = json.loads((path / "Report.json").read_bytes())
    history = path / "History.csv"
    require(
        prior["complete"]
        and prior["balanced"]
        and prior.get("smooth", False) == r.get("smooth", False)
        and prior["sha256"] == digest(history)
        and all(
            prior[k] == r[k]
            for k in (
                "scope",
                "axis",
                "input",
                "research_runtime",
                "through_s",
                "divisions",
                "dt_s",
                "test",
                "tol",
                "mixed_rhs",
            )
        ),
        "Invalid replay source or changed inputs",
    )
    with history.open(newline="") as f:
        rows = list(csv.DictReader(f))
    require(
        len(rows) == prior["states"]
        and float(rows[0]["step_s"]) == float(rows[0]["t"]) == 0
        and all(
            abs(float(b["t"]) - float(a["t"]) - float(b["step_s"])) < 1.0e-9
            for a, b in pairwise(rows)
        ),
        "Invalid source clocks",
    )
    r["replay_source_sha256"] = prior["sha256"]
    return schedule(
        [float(a["step_s"]) for a in rows[1:]], r["through_s"], r["divisions"]
    )


def run(
    op,
    data,
    one: Path,
    out: Path,
    axis: str,
    divisions: int,
    through=3.6,
    *,
    replay_from=None,
    progress=True,
    smooth=False,
):
    """One fresh isolated domain. Keep every committed state and all failed attempts."""
    require(
        type(divisions) is int and divisions in (1, 2, 4, 8, 16, 32, 64),
        "Invalid divisions",
    )
    require(type(smooth) is bool, "Invalid interpolation choice")
    count = round(through / DT)
    require(0 < count <= 4092 and abs(through - count * DT) < 1.0e-10, "Invalid prefix")
    x, y, provenance = source(one, axis)
    out.mkdir(parents=True)
    op.logFile(str((out / "Native.log").resolve()), "-noEcho")
    r = {
        "scope": "Prescribed M6 screening response, storey 13 cut only",
        "axis": axis,
        "smooth": smooth,
        "input": provenance,
        "research_runtime": i.wall_runtime.identity(),
        "driver_sha256": digest(Path(__file__)),
        "divisions": divisions,
        "through_s": through,
        "dt_s": DT / divisions,
        "test": i.eq.DUAL,
        "tol": i.eq.DX,
        "mixed_rhs": i.eq.MIXED,
        "complete": False,
        "balanced": False,
        "accepted_s": 0.0,
        "attempts": 0,
        "retries": 0,
        "solve_s": 0.0,
        "iterations": 0,
        "rejected": [],
    }
    tick = perf_counter()
    rows = []
    r["peak_drift_pct"] = 0.0
    last = -1

    def publish(status):
        nonlocal last
        if not progress:
            return
        last = round(r["accepted_s"] * 1000000)
        metrics = {
            k: r[k]
            for k in (
                "scope",
                "axis",
                "divisions",
                "through_s",
                "accepted_s",
                "peak_drift_pct",
                "retries",
            )
        }
        metrics.update(states=len(rows), elapsed_s=perf_counter() - tick, status=status)
        temp = out / "Progress.tmp"
        try:
            temp.write_text(json.dumps(metrics, allow_nan=False))
            temp.replace(out / "Progress.json")
        except PermissionError:
            # Another process may be reading the previous receipt on Windows.
            pass

    try:
        plan = None if replay_from is None else replay_plan(replay_from, r)
        publish("GRAVITY")

        path_dt = DT / 128 if smooth else DT
        build = quintic if smooth else channels
        paths = [build(u[: count + 3]) for u in (x, y)]

        def impose(api, top, dt, drift):
            setup(api, top, paths, path_dt)

        with patch.object(i.joint, "setup", impose):
            args, cut, gravity, masses = i.assemble(op, data, DT)
        wall = WallScan(op, out, tags=data["shells"])
        groups = coupling_scan.inventory(
            op, dict(zip(i.joint.OPENINGS, args[3], strict=True))
        )
        require(len(wall.tags) == 100 and len(groups) == 18, "Incomplete local domain")
        r["mass"] = math.fsum(masses.values())
        r["setup_s"] = perf_counter() - tick

        def observe(h, iterations=0, dx=0.0, rhs=0.0):
            row = i.scan_sample(args, cut, gravity, masses, wall, groups)
            t = row["t"]
            row["dy_mm"] = op.nodeDisp(1308, 2) * 1000
            row["shear_y_kN"] = -math.fsum(op.nodeReaction(n, 2) for n in args[1])
            row["drift_pct"] = math.hypot(row["dx_mm"], row["dy_mm"]) / (10 * HEIGHT)
            require(
                abs(row["dx_mm"] - 1000 * interpolate(paths[0][0], t, path_dt)) < 1.0e-7
                and abs(row["dy_mm"] - 1000 * interpolate(paths[1][0], t, path_dt))
                < 1.0e-7
                and abs(t - r["accepted_s"] - h) < 1.0e-9,
                "Wrong imposed path or clock",
            )
            if not i.eq.balanced(row):
                r["failed_state"] = row
                raise ValueError(f"Unbalanced state at {t} s")
            row.update(step_s=h, iterations=iterations, norm=dx, mixed_rhs=rhs)
            rows.append(row)
            r["accepted_s"] = t
            r["peak_drift_pct"] = max(r["peak_drift_pct"], row["drift_pct"])
            if h == 0 or len(rows) % 30 == 0 or round(t * 1000000) - last >= 100000:
                publish("DYNAMIC")

        def advance(h, depth):
            cap = 24 if depth < 6 else i.eq.speed.CAP
            op.test(i.eq.DUAL, i.eq.DX, i.eq.MIXED, cap, 0)
            op.algorithm(*i.rec.METHODS["K3"])
            before = op.getTime()
            start = perf_counter()
            code = op.analyze(1, h)
            r["solve_s"] += perf_counter() - start
            r["attempts"] += 1
            n = op.testIter()
            r["iterations"] += n
            if code:
                r["retries"] += 1
                r["rejected"].append([before, h, code, n])
                require(
                    code == -3 and abs(op.getTime() - before) < 1.0e-9,
                    "Solver or rollback failure",
                )
                if plan is not None:
                    return False
                if h <= DT / 128 + 1.0e-12 or r["retries"] > 600:
                    return False
                return advance(h / 2, depth + 1) and advance(h / 2, depth + 1)
            observe(h, n, *i.eq.check_norms(op.testNorm(), n, cap, i.eq.DX, i.eq.MIXED))
            return True

        observe(0.0)
        steps = (
            plan if plan is not None else [(DT / divisions, 0)] * (count * divisions)
        )
        for k, (h, depth) in enumerate(steps):
            if not advance(h, depth):
                r["failure"] = (
                    "Replay rejected"
                    if plan is not None
                    else "Minimum step or retry limit"
                )
                break
            if (k + 1) % (50 * divisions) == 0:
                print(
                    axis,
                    divisions,
                    "time",
                    round(op.getTime(), 6),
                    "retries",
                    r["retries"],
                    flush=True,
                )
        r["complete"] = abs(r["accepted_s"] - through) < 1.0e-9
        r["response"] = i.joint.describe(rows)
        r["balanced"] = i.eq.balanced(r["response"]["peak_abs"])
        r["peak_drift_pct"] = max(row["drift_pct"] for row in rows)
    except Exception as exc:
        r["failure"] = str(exc)
        raise
    finally:
        op.wipe()
        r["elapsed_s"] = perf_counter() - tick
        r["states"] = len(rows)
        if rows:
            history = out / "History.csv"
            with history.open("x", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
            r["sha256"] = digest(history)
        if replay_from is not None:
            r["replay_identical"] = bool(
                r["complete"] and r["sha256"] == r["replay_source_sha256"]
            )
        (out / "Report.json").write_text(json.dumps(r, indent=2, allow_nan=False))
        publish("COMPLETE" if r["complete"] and r["balanced"] else "STOPPED")
    return r
