"""Replay accepted relative slips using standalone OpenSees hysteretic materials."""

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path


def require(ok, why):
    if not ok:
        raise ValueError(why)


def scaled_points(points, beam_k, factor):
    """Change elastic slip only. [REF components/sections/coupling_beam_hinge.py]"""
    slip, force = points[0]
    require(
        factor in (50, 100, 200)
        and beam_k > 0
        and slip > 0
        and math.isclose(force / slip, 200 * beam_k, rel_tol=1e-12),
        "Invalid reference stiffness",
    )
    shift = slip * (200 / factor - 1)
    return [(s + shift, f) for s, f in points]


def corner462(study, destination, source, worker):
    """Replay two observed cut slip histories with no structural feedback. [REF m6_hinge_replay.py.md]"""
    from . import m6_joint_inertia as cut

    direct = study / "Load_Path/Step_Trials/Direct"
    plan = cut.joint.source(direct, worker)["plans"]["462"]
    reference = source / "SelectiveTail"
    report = json.loads((reference / "Report.json").read_bytes())
    require(
        cut.digest(direct / "XY" / cut.eq.MODEL) == report["model_sha256"]
        and report["research_runtime"]
        and report["cases"]["stress2p5"]["complete"],
        "Changed parent model",
    )
    prefix, _ = cut.prefix(reference, "stress2p5", report)
    prefix = [r for r in prefix if float(r["t"]) < 0.350000001]
    op = cut.joint.walls.native()
    k = plan["k_beam_kN_per_m"]
    baseline = plan["backbone"]["points"]
    result = {
        "scope": "Prescribed local slip at opening 462",
        "model_sha256": report["model_sha256"],
        "beam_kN_m": k,
        "points_m_kN": baseline,
        "version": op.version(),
        "histories": {},
        "comparison": {},
    }
    outputs = {}
    for name, dt in (("Corner156", 0.00015625), ("Corner78", 0.000078125)):
        path = source / name / "stress2p5.csv"
        receipt = json.loads(path.with_suffix(".json").read_bytes())
        with path.open() as stream:
            rows = list(csv.DictReader(stream))
        require(
            receipt["parent_sha256"] == report["cases"]["stress2p5"]["sha256"]
            and receipt["balanced"]
            and receipt["replay_failure"] is None
            and abs(receipt["accepted_s"] - 0.42) < 1e-9
            and rows[: len(prefix)] == prefix
            and len(rows) == len(prefix) + round(0.07 / dt)
            and all(
                abs(float(r["t"]) - 0.35 - j * dt) < 1e-9
                and float(r["step_s"]) == dt
                and cut.eq.balanced({key: float(r[key]) for key in cut.eq.CHECKS})
                for j, r in enumerate(rows[len(prefix) :], 1)
            ),
            "Changed corner history",
        )
        # Include the gravity endpoint. The uniaxial tester uses only ordered slips.
        slips = [
            (i, float(r["h462_mm"]) / 1000, float(r["h462_kN"]))
            for i, r in enumerate(rows, 1)
        ]
        values = {
            round(float(r["t"]), 11): [u, v]
            for r, (_, u, v) in zip(rows, slips, strict=True)
        }
        require(len(values) == len(rows), "Duplicate corner station")
        for factor in (200, 100, 50):
            try:
                local = trace(op, scaled_points(baseline, k, factor), slips)
            finally:
                op.wipe()
            for v, sample in zip(values.values(), local, strict=True):
                v.append(sample[3])
        error = max(abs(v[2] - v[1]) for v in values.values())
        require(error < 1e-6, "Reference spring failed to reproduce observed shear")
        result["histories"][name] = {
            "rows": len(rows),
            "sha256": cut.digest(path),
            "max_error_kN": error,
        }
        outputs[name] = values
    a, b = outputs.values()
    require(a.keys() <= b.keys(), "Unmatched corner stations")
    for index, factor in enumerate((200, 100, 50), 2):
        worst = max(a, key=lambda t: abs(a[t][index] - b[t][index]))
        result["comparison"][factor] = {
            "max_difference_kN": abs(a[worst][index] - b[worst][index]),
            "at_s": worst,
            "pair_at_0.35078125_kN": [h[0.35078125][index] for h in (a, b)],
        }
    destination.mkdir(parents=True, exist_ok=False)
    path = destination / "Forces.csv"
    with path.open("x", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            (
                "history",
                "time_s",
                "slip_m",
                "recorded_kN",
                "factor200_kN",
                "factor100_kN",
                "factor50_kN",
            )
        )
        for name, values in outputs.items():
            writer.writerows((name, t, *v) for t, v in values.items())
    result["csv_sha256"] = cut.digest(path)
    (destination / "Replay.json").write_text(
        json.dumps(result, indent=2, allow_nan=False)
    )


def trace(op, points, values):
    require(len(points) == 3, "three positive backbone points")
    vec = [x for s, f in points for x in [f, s]]
    require(
        all(math.isfinite(x) and x > 0 for x in vec) and 0 < vec[1] < vec[3] < vec[5],
        "backbone",
    )
    op.wipe()
    op.model("basic", "-ndm", 1)
    op.uniaxialMaterial(
        "Hysteretic", 1, *vec, *[-v for v in vec], 1.0, 1.0, 0.0, 0.0, 0.0
    )
    op.testUniaxialMaterial(1)
    rows = []
    prior = 0.0
    work = 0.0
    for t, u, v in values:
        require(
            all(map(math.isfinite, [t, u, v])) and t > 0, "nonfinite or invalid time"
        )
        op.setStrain(u)
        force = op.getStress()
        require(math.isfinite(force), "nonfinite native replay")
        reversal = False
        if rows:
            prev = rows[-1]
            require(t > prev[0], "clock")
            du = u - prev[1]
            work += 0.5 * (prev[2] + v) * du
            reversal = prior * du < 0
            prior = du or prior
        rows.append((t, u, v, force, force - v, work, int(reversal)))
    require(rows, "empty hinge history")
    return rows


def check_attachment(folder, p):
    direct = folder.parent.name == "Direct"
    if direct:
        if __package__:
            from .m6_direct_trial import PROFILE
        else:
            from m6_direct_trial import PROFILE

        require(
            p.get("orientation") == folder.name
            and folder.name in ("XY", "YX")
            and all(p.get("step_trial", {}).get(k) == v for k, v in PROFILE.items()),
            "Unexpected direct trial",
        )
    require(
        (p["scope"].get("header_attachment") == "SHARED_NODES")
        == (direct or folder.parent.name == "SharedPair"),
        "attachment",
    )


def read_case(folder, axis):
    import components.model.lintel_beam_hinge as lh

    p = json.loads((folder / "Progress.json").read_bytes())
    scope = p["scope"]
    require(
        p["layout"] == "M6"
        and p["orientation"] == axis
        and p["target_s"] == 40.94
        and scope["orientation"] == axis
        and len(set(scope["physical_supports"])) == 32
        and len(set(scope["active_fvd_tags"])) == 40
        and scope["shear_hinges"] == 100,
        "M6 inventory",
    )
    require(
        json.loads((folder / "Native_Assembly_And_Gravity.json").read_bytes())["scope"]
        == scope,
        "gravity identity",
    )
    check_attachment(folder, p)
    path = folder / "M6_Coupling_Research_Demand.json"
    model_path = folder / "model" / lh.DATA_FILENAME
    for f, k in [(path, "input_sha256"), (model_path, "model_sha256")]:
        require(
            hashlib.sha256(f.read_bytes()).hexdigest() == scope[k], "changed source"
        )
    model = json.loads(model_path.read_bytes())
    plan = lh.lintel_beam_hinge_plan(
        model,
        "TBI",
        model_dir=folder / "model",
        demand_path=path,
        limit_state="ULS",
        support_case="PHYSICAL_32",
        mass_policy="SOURCE_DISTRIBUTED",
    )
    tagmap = json.loads(
        (folder / "model/OpenSees_Complete_Element_Map_V118.json").read_bytes()
    )
    n = p["accepted_states"] - 1
    with (folder / "Committed_Iterations.csv").open() as stream:
        times = [
            float(row["time_s"])
            for i, row in enumerate(csv.DictReader(stream))
            if i < n
        ]
    require(
        n == len(times) > 0 and times[-1] == p["accepted_s"] and len(set(times)) == n,
        "accepted prefix",
    )
    data = {"474": {}, "722": {}}
    tags = {}
    with (folder / "Failure_Window_405_474.csv").open() as stream:
        for r in csv.DictReader(stream):
            t = float(r["time_s"])
            if t > times[-1]:
                break
            if r["group"] not in ("SPANDREL_474_HINGE", "SPANDREL_722_HINGE"):
                continue
            obj = r["group"].split("_")[1]
            tag = int(r["tag"])
            require(
                tag in tagmap["AREA:" + obj] and tags.setdefault(obj, tag) == tag,
                "wrong tag",
            )
            pair = data[obj].setdefault(t, {})
            key = r["response"]
            require(key not in pair, "duplicate sample")
            pair[key] = float(r["value"])
    for obj, pairs in data.items():
        require(list(pairs) == times, "clock mismatch")
        yield (
            obj,
            tags[obj],
            plan[obj]["backbone"]["points"],
            [(t, d["shear_slip_m"], d["shear_kN"]) for t, d in pairs.items()],
            scope,
            plan[obj]["k_beam_kN_per_m"],
        )


def series_errors(op, slip_m, force_kN):
    """A loading plateau can hide a wrong displacement behind an exact force match."""
    shear = op.eleForce(1)[1]
    errors = (
        abs(shear - force_kN),
        abs(op.nodeDisp(2, 1) - slip_m),
        abs(shear - op.eleForce(2)[1]),
    )
    require(all(map(math.isfinite, errors)), "nonfinite series state")
    require(errors[0] < 1e-6, "unmatched shear force")
    require(errors[1] < 1e-10, "unmatched series slip")
    require(errors[2] < 1e-6, "unbalanced series springs")
    return errors


def control(
    op, points, values, k, method, branch, flag="-initialThenCurrent", *, test=None
):
    """Two springs in series. Relative time indexes static steps in this local control."""
    require(k > 0 and math.isfinite(k), "series stiffness")

    op.wipe()
    vec = [x for s, f in points for x in [f, s]]
    op.model("basic", "-ndm", 1, "-ndf", 1)
    for i in [1, 2, 3]:
        op.node(i, 0.0)
    op.fix(1, 1)
    op.uniaxialMaterial(
        "Hysteretic", 1, *vec, *[-v for v in vec], 1.0, 1.0, 0.0, 0.0, 0.0
    )
    op.uniaxialMaterial("Elastic", 2, k)
    for i in [1, 2]:
        op.element("zeroLength", i, i, i + 1, "-mat", i, "-dir", 1)
    ts = [0.0]
    us = [0.0]
    fs = []
    slips = []
    for t, u, v in values:
        if branch == "unsplit" and abs(t - 2.545) < 1e-6:
            continue
        if t > 2.5500001:
            break
        ts.append(t)
        fs.append(v)
        slips.append(u)
        us.append(u + v / k)
    require(
        abs(ts[-1] - 2.55) < 1e-9 and any(abs(t - 2.54) < 1e-9 for t in ts),
        "unload interval",
    )
    require(
        (branch == "half") == any(abs(t - 2.545) < 1e-9 for t in ts),
        "clock subdivision",
    )
    op.timeSeries("Path", 1, "-time", *ts, "-values", *us, "-useLast")
    op.pattern("Plain", 1, 1)
    op.sp(3, 1, 1.0)
    op.constraints("Transformation")
    op.numberer("Plain")
    op.system("BandGeneral")
    op.test("NormDispIncr", 1e-8, 48, 0)
    op.algorithm("Newton", flag)
    op.integrator("LoadControl", 0.01)
    op.analysis("Static")
    diffs = []
    history = []
    for t, f, u in zip(ts[1:], fs, slips):
        if t > 2.540001:
            (tangent,) = op.eleResponse(1, "material", 1, "tangent")
            if test is not None:
                op.test("NormDispIncr", *test, 0)
            op.algorithm(*method)
        op.integrator("LoadControl", t - op.getTime())
        code = op.analyze(1)
        if t > 2.540001:
            history.append(
                {
                    "end_s": t,
                    "prior_tangent_kN_m": tangent,
                    "code": code,
                    "iterations": op.testIter(),
                    "accepted_s": op.getTime(),
                    "force_kN": op.eleForce(1)[1] if not code else None,
                }
            )
        if code:
            require(
                code == -3 and history and abs(op.getTime() - 2.54) < 1e-9,
                "unexpected rejection",
            )
            break
        diffs.append(series_errors(op, u, f))
    require(history and diffs, "no matched prior state")
    return {
        "method": method,
        "branch": branch,
        "log": history,
        "max_accepted_difference_kN": max(d[0] for d in diffs),
        "max_slip_difference_m": max(d[1] for d in diffs),
        "max_series_imbalance_kN": max(d[2] for d in diffs),
    }


def direct_unload_event(events, tag, values):
    """Require the observed reversal and a matched rejection, not an attempt number."""
    matches = [
        e
        for e in events
        if abs(e["start_s"] - 2.54) < 1e-9
        and abs(e["target_s"] - 2.55) < 1e-9
        and e["next_s"] is not None
        and abs(e["next_s"] - 2.545) < 1e-9
        and e["algorithm"] == "Newton"
        and e["code"] == -3
        and e["exhausted"]
        and e["recovered"]
        and e.get("header", {}).get("object") == "722"
        and e["header"]["element"] == tag
    ]
    require(len(matches) == 1, "unverified direct W42 rejection")
    i = next((i for i, row in enumerate(values) if abs(row[0] - 2.54) < 1e-9), 0)
    require(i > 0 and i + 2 < len(values), "missing W42 history")
    prev, start, half, end = values[i - 1 : i + 3]
    require(
        abs(half[0] - 2.545) < 1e-9
        and abs(end[0] - 2.55) < 1e-9
        and prev[1] > start[1] < half[1] < end[1]
        and math.isclose(prev[2], start[2])
        and start[2] < half[2] < end[2],
        "expected W42 plateau reversal",
    )
    return matches[0]


def unload(op, dest, folder, points, values, k, *, direct_tag=None):
    event = None
    test = None
    if direct_tag is not None:
        if __package__:
            from . import m6_header_corrections as hc
            from . import m6_retry_audit
        else:
            import m6_header_corrections as hc
            import m6_retry_audit
        headers, _ = hc.inventory(folder)
        report = m6_retry_audit.audit(folder, "XY", headers=headers)
        event = direct_unload_event(report["events"], direct_tag, values)
        hit = event["header"]
        test = (event["limit"], event["iterations"])
    else:
        if __package__:
            from .m6_header_corrections import report as corrections
        else:
            from m6_header_corrections import report as corrections
        (hit,) = [
            r
            for r in corrections(folder)["rows"]
            if r["attempt"] == 282 and r["object"] == "722"
        ]
    require(
        hit["both_ends"]
        and hit["adjacent_node"] == 22167
        and hit["adjacent_rank"] == 1,
        "different rejection",
    )
    if __package__:
        from .m6_newton_probe import verify_newton
    else:
        from m6_newton_probe import verify_newton
    flag = verify_newton(op)["flag"]
    trials = []
    try:
        for method in [
            ("Newton",),
            ("NewtonLineSearch",),
            ("Newton", flag),
        ]:
            for branch in ["unsplit", "half"]:
                trials.append(
                    control(op, points, values, k, method, branch, flag, test=test)
                )
    finally:
        op.wipe()
    result = {
        "scope": "Local series control driven by u + V/k. The input incorporates the recorded output. It cannot predict independent building demand.",
        "rejected": hit,
        "direct_event": event,
        "reversal_test": test or (1e-8, 48),
        "history_test": (1e-8, 48),
        "elastic_kN_m": k,
        "accepted": [r for r in values if 2.529999 <= r[0] <= 2.550001],
        "trials": trials,
    }
    (dest / "W42.json").write_text(json.dumps(result, allow_nan=False, indent=2))


def render(dest, variant="Shared"):
    """Show actual accepted W42 slip and force with the rejected interval labelled separately."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import MaxNLocator

    with (dest / "Hinges.csv").open() as f:
        rows = [
            r
            for r in csv.DictReader(f)
            if r["model"] == variant
            and r["case"] == "XY"
            and 2.20 <= float(r["t_s"]) <= 2.560001
        ]
    fig, axes = plt.subplots(2, 1, figsize=(10, 6), sharex=True)
    fig.subplots_adjust(top=0.80, bottom=0.20, left=0.115, right=0.95, hspace=0.30)
    fig.text(
        0.055,
        0.935,
        "M6   /   Opening W42 unloads at 2.54 s",
        fontsize=17,
        color="#132f49",
        weight="bold",
    )
    fig.text(
        0.055,
        0.875,
        "Kobe XY   •   Storey 1   •   Shared slab joints   •   Accepted building steps only",
        color="#416273",
    )
    for obj, col, label in (
        ("474", "#087b74", "474   W22"),
        ("722", "#ae491d", "722   W42"),
    ):
        series = [r for r in rows if r["object"] == obj]
        x = [float(r["t_s"]) for r in series]
        for ax, key, factor, ylabel in zip(
            axes, ["slip_m", "recorded_kN"], [1000, 1], ["Slip (mm)", "Shear (kN)"]
        ):
            y = [float(r[key]) * factor for r in series]
            ax.plot(x, y, ".-", color=col, lw=2, label=label, ms=4)
            ax.set_ylabel(ylabel)
            ax.spines[:].set_visible(False)
            ax.tick_params(length=0, pad=7)
            ax.yaxis.set_major_locator(MaxNLocator(5))
    for ax in axes:
        ax.grid(axis="y", color="#d9e2e5")
        ax.axvspan(2.54, 2.55, color="#dbbf80", alpha=0.36)
        ax.set_xlim(2.2, 2.56)
    axes[0].legend(frameon=False, ncol=2, loc="upper left", bbox_to_anchor=(0, 1.24))
    axes[1].set_xlabel("Kobe time (s)")
    fig.text(
        0.055,
        0.055,
        "Shading marks the rejected 10 ms interval. Two accepted 5 ms increments crossed it.",
        fontsize=10,
        color="#414f5d",
    )
    fig.savefig(dest / "W42.png", dpi=119)
    plt.close(fig)


def review(study, dest, *, direct=False, direct_unload=False):
    import openseespy.opensees as op

    if __package__:
        from .m6_live import read_pair
    else:
        from m6_live import read_pair
    direct = direct or direct_unload
    trial = study / "Load_Path/Step_Trials/Direct"
    if direct:
        require(
            not dest.resolve().is_relative_to(trial.resolve()), "Write outside Direct"
        )
        require(
            all(
                (trial / a / "Committed_Iterations.csv").is_file() for a in ("XY", "YX")
            ),
            "Need both trial histories",
        )
    dest.mkdir(parents=True, exist_ok=False)
    summary = []
    with (dest / "Hinges.csv").open("x", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "model",
                "case",
                "object",
                "tag",
                "t_s",
                "slip_m",
                "recorded_kN",
                "replay_kN",
                "difference_kN",
                "partial_work_kJ",
                "reversal",
            ]
        )
        cases = (
            [(trial, "Direct")]
            if direct
            else [
                (study, "Original"),
                (study / "Load_Path/SharedPair", "Shared"),
            ]
        )
        for home, variant in cases:
            orientations = {"XY": "XY", "YX": "YX"} if direct else read_pair(home)
            for axis, name in orientations.items():
                folder = home / name
                if not (folder / "Committed_Iterations.csv").is_file():
                    continue
                for obj, tag, pts, values, scope, stiffness in read_case(folder, axis):
                    try:
                        rows = trace(op, pts, values)
                    finally:
                        op.wipe()
                    if (
                        obj == "722"
                        and (variant == "Shared" or direct_unload)
                        and axis == "XY"
                        and rows[-1][0] >= 2.55 - 1e-9
                    ):
                        unload(
                            op,
                            dest,
                            folder,
                            pts,
                            values,
                            stiffness,
                            direct_tag=tag if direct_unload else None,
                        )
                    w.writerows([variant, axis, obj, tag, *r] for r in rows)
                    summary.append(
                        {
                            "model": variant,
                            "case": axis,
                            "object": obj,
                            "tag": tag,
                            "samples": len(rows),
                            "last_s": rows[-1][0],
                            "slip_reversals": sum(r[-1] for r in rows),
                            "max_force_kN": max(abs(r[2]) for r in rows),
                            "max_error_kN": max(abs(r[4]) for r in rows),
                            "peak_slip_over_first": max(abs(r[1]) for r in rows)
                            / pts[0][0],
                            "partial_work_kJ": rows[-1][-2],
                            "points": pts,
                            "demand": scope["input_sha256"],
                            "geometry": scope["model_sha256"],
                        }
                    )
    digest = hashlib.sha256((dest / "Hinges.csv").read_bytes()).hexdigest()
    require(summary, "no records")
    (dest / "Replay.json").write_text(
        json.dumps(
            {"native": op.version(), "summary": summary, "csv_sha256": digest},
            allow_nan=False,
            indent=2,
        )
    )
    if (dest / "W42.json").exists():
        render(dest, "Direct" if direct else "Shared")
    elif direct_unload:
        raise ValueError("Direct XY has not completed the W42 reversal")
    print(
        "Accepted samples",
        sum(r["samples"] for r in summary),
        "max difference (kN)",
        max(r["max_error_kN"] for r in summary),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("study", type=Path)
    p.add_argument("destination", type=Path)
    p.add_argument(
        "--corner462",
        type=Path,
        help="Prescribed cut replay directory containing SelectiveTail, Corner156 and Corner78",
    )
    p.add_argument("--worker-repo", type=Path)
    p.add_argument(
        "--direct",
        action="store_true",
        help="Only optimized M6 shared header histories",
    )
    p.add_argument(
        "--direct-unload",
        action="store_true",
        help="Replay the optimized histories and isolate the verified XY W42 reversal",
    )
    args = p.parse_args()
    if args.corner462:
        require(
            args.worker_repo and not (args.direct or args.direct_unload),
            "Supply only the cut and reference worker",
        )
        corner462(args.study, args.destination, args.corner462, args.worker_repo)
        raise SystemExit(0)
    require(not args.worker_repo, "--worker-repo applies only to --corner462")
    review(
        args.study.resolve(),
        args.destination,
        direct=args.direct,
        direct_unload=args.direct_unload,
    )
