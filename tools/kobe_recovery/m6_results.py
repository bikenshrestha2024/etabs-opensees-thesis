"""Read an accepted prefix consistently. Report interval extrema and keep trial forces separate."""

import json, csv, math
from collections import Counter
from pathlib import Path

if __package__:
    from .m6_live import read, write, sha, read_pair, check_recovery, REVISED
    from .m6_checks import (
        selected,
        terminal,
        piston_mm,
        rejected_count,
        verified_milestone,
    )
else:
    from m6_live import read, write, sha, read_pair, check_recovery, REVISED
    from m6_checks import (
        selected,
        terminal,
        piston_mm,
        rejected_count,
        verified_milestone,
    )


def require(test, reason):
    if not test:
        raise ValueError(reason)


def values(path, limit):
    with path.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            t = float(row["time_s"])
            if t > limit + 1e-9:
                break
            require(math.isfinite(t), "Time not finite")
            yield t, row


def scalar(r, k):
    v = float(r[k])
    require(math.isfinite(v), k)
    return v


def peak_owners(history, stats):
    """Keep the owner and signed value from the same step as each absolute residual peak."""
    for kind, allowed in (("force_kN", range(1, 4)), ("moment_kNm", range(4, 7))):
        prefix = "ASSEMBLED_EQUILIBRIUM/0/"
        value, t = stats[prefix + "max_" + kind]
        item = history[t]
        owner, dof, signed = (item[kind + "_" + s] for s in ("owner", "dof", "signed"))
        require(
            owner > 0
            and int(owner) == owner
            and dof in allowed
            and math.isclose(abs(signed), value, abs_tol=1e-12),
            "Inconsistent residual location",
        )
        for key, x in [("owner", owner), ("dof", dof), ("signed", signed)]:
            stats[prefix + kind + "_" + key] = [x, t]


def joint_extrema(path, times, watch):
    """Verify complete per-end records at each accepted time, preserving signed extrema."""
    from itertools import groupby, zip_longest

    actions = {}
    ends = None
    columns = ("Fx_kN", "Fy_kN", "Fz_kN", "Mx_kNm", "My_kNm", "Mz_kNm")
    groups = groupby(values(path, times[-1]), key=lambda x: x[0])
    for t, sample in zip_longest(times[1:], groups):
        require(sample is not None and t is not None and t == sample[0], "Joint clock")
        seen = set()
        for _, r in sample[1]:
            pair = int(r["node"]), int(r["element"])
            require(
                pair not in seen and r["source"], "Duplicate or unassigned joint end"
            )
            seen.add(pair)
            item = actions.setdefault(pair, [*pair, r["source"], *([None] * 6)])
            require(item[2] == r["source"], "Changed source")
            for i, k in enumerate(columns, 3):
                value = scalar(r, k)
                if item[i] is None or abs(value) > abs(item[i][0]):
                    item[i] = [value, t]
        if ends is None:
            require({n for n, e in seen} == watch, "Monitored nodes")
            ends = seen
        require(ends == seen, "Incomplete monitored joint")
    return [actions[k] for k in sorted(actions)]


def checked_algorithms(path, times):
    counts = Counter()
    events = list(values(path, times[-1]))
    require(len(events) == len(times) - 1, "Missing or duplicate algorithm receipt")
    for (t, row), expected in zip(events, times[1:]):
        name = row["algorithm"]
        require(
            name
            in {
                "Newton",
                "NewtonInitialThenCurrent",
                "NewtonLineSearch",
                "KrylovNewton",
                "ModifiedNewton",
            }
            and abs(t - expected) < 1e-9
            and float(row["tolerance"]) == 1e-8,
            "Unexpected M6 algorithm, tolerance or time",
        )
        counts[name] += 1
    return dict(counts)


def analyse(root, axis, folder, screen, plan):
    d = root / folder
    p = read(d / "Progress.json")
    g = read(d / "Native_Assembly_And_Gravity.json")
    a = read(d / "Native_Device_Assignment.json")
    s = g["scope"]
    check_recovery(root, s)
    if root.name == "PeakPair":
        require(
            s.get("wall_control") == "COMPRESSION_PEAK_FIT"
            and s["wall_fit_sha256"] == sha(root / "Wall_Fit.json")
            and s["wall_cards_sha256"] == sha(d / "Wall_Cards_Used.json"),
            "Peak study identity",
        )
    else:
        require("wall_control" not in s, "Wrong wall variant")
    links = {l["tag"]: l for l in plan["links"]}
    require(
        (
            s["layout"],
            s["edge_members"],
            s["boundary_panels"],
            s["wall_panels"],
            s["slab_panels"],
            s["shear_hinges"],
        )
        == ("M6", 50, 3000, 4250, 14800, 100),
        "Assembly inventory",
    )
    tags = {r["tag"] for r in plan["links"]}
    lim = p["accepted_s"]
    require(
        p["layout"] == "M6"
        and p["orientation"] == s["orientation"] == axis
        and p["target_s"] == 40.94
        and 0 < lim <= 40.94000001,
        "clock",
    )
    require(
        s == p["scope"]
        and s["model_sha256"] == screen["model"] == a["model_sha256"]
        and s["input_sha256"] == sha(root / "Modal_96/Demand.json"),
        "model or demand",
    )
    require(
        a["workbook_sha256"] == screen["source"]
        and a["links"] == plan["links"]
        and a["selected"] == screen["groups"]
        and read(d / "FVD_Sizing.json") == screen,
        "FVD",
    )
    require(
        set(s["active_fvd_tags"]) == set(g["damping"]["active_fvd_tags"]) == tags
        and len(tags) == 40
        and len(set(s["physical_supports"])) == 32,
        "inventory",
    )
    require(
        g["gravity"]["gravity_frozen"]
        and abs(g["gravity"]["equilibrium_error_percent"]) < 0.5
        and g["wall_slab"]["max_base_gap"] < 1e-10,
        "preload",
    )
    events = list(values(d / "Committed_Iterations.csv", lim))
    times = [0.0] + [t for t, r in events]
    require(
        len(times) == p["accepted_states"] and abs(times[-1] - lim) < 1e-8,
        "accepted states",
    )
    require(
        all(
            0 < t - prev <= 0.01000001
            and abs(t - prev - scalar(r, "dt_s")) < 1e-8
            and 0 < scalar(r, "tolerance") <= 1e-8
            for prev, (t, r) in zip(times, events)
        ),
        "step gap or tolerance",
    )
    building = list(values(d / "Building_History.csv", lim))
    energy = list(values(d / "Accepted_Energy.csv", lim))
    motion = list(values(d / "Ground_Acceleration.csv", lim))
    require(
        all([t for t, r in seq] == times for seq in (building, energy, motion)),
        "history clock",
    )
    peaks = {
        key: max(abs(scalar(r, key)) for t, r in building)
        for key in building[0][1]
        if key != "time_s"
    }
    pin = max(abs(scalar(r, "input_kJ")) for t, r in energy)
    err = max(abs(scalar(r, "error_kJ")) for t, r in energy)
    stats = {}
    counts = Counter()
    drifts = {}

    def observe(store, key, t, v):
        if key not in store or abs(v) > abs(store[key][0]):
            store[key] = [v, t]

    stations = {tag: {} for tag in tags}
    for file, column, ids in [
        ("Native_Device_History.csv", "element_tag", tags),
        ("Physical_32_Reactions.csv", "support_tag", set(s["physical_supports"])),
        ("Storey_Centre_History.csv", "storey", set(range(1, 26))),
    ]:
        seen = set()
        i = 0
        for t, r in values(d / file, lim):
            if len(seen) == len(ids):
                seen.clear()
                i += 1
            key = int(r[column])
            require(
                i < len(times) and times[i] == t and key in ids and key not in seen,
                "Missing or duplicate " + file,
            )
            seen.add(key)
            if column == "element_tag":
                link = links[key]
                require(
                    r["force_response_type"] == "basicForce"
                    and r["device_kind"] == "FVD"
                    and str(link["source_frame"]) == r["source_frame"],
                    "Device sign/source",
                )
                f = scalar(r, "signed_force_kN")
                x = scalar(r, "relative_displacement_m")
                require(t > 0 or (x == 0 and f == 0), "FVD preload offset")
                gk = screen["groups"][link["group"]]
                observe(stations[key], "piston_mm", t, piston_mm(x, f, gk["K"]))
                for k in (
                    "signed_force_kN",
                    "relative_displacement_m",
                    "relative_velocity_m_s",
                ):
                    observe(stations[key], k, t, scalar(r, k))
            elif column == "storey":
                for k in (
                    "drift_X",
                    "drift_Y",
                    "absolute_accel_X_m_s2",
                    "absolute_accel_Y_m_s2",
                ):
                    observe(drifts.setdefault(key, {}), k, t, scalar(r, k))
            else:
                for k in ("Fx_kN", "Fy_kN", "Fz_kN", "Mx_kNm", "My_kNm", "Mz_kNm"):
                    scalar(r, k)
        require(i + 1 == len(times) and seen == ids, file)
    if root.name == "FallbackPair":
        checked_algorithms(d / "Accepted_Algorithms.csv", times)
    joint_forces = []
    if root.name in REVISED:
        if __package__:
            from .m6_joint_checks import WATCH_NODES
        else:
            from m6_joint_checks import WATCH_NODES
        require(s.get("header_attachment") == "SHARED_NODES", "Wrong attachment")
        joint_forces = joint_extrema(d / "Joint_Actions.csv", times, WATCH_NODES)
    else:
        require(s.get("header_attachment") != "SHARED_NODES", "Wrong attachment")
    gauges = [
        "ASSEMBLED_EQUILIBRIUM",
        "WALL_405_BOTTOM_CUT",
        "WALL_405_STRAIN_GAUGE",
        "SPANDREL_474_HINGE",
        "SOLVER_TEST",
    ]
    history = {}
    for t, r in values(d / "Failure_Window_405_474.csv", lim):
        if r["group"] not in gauges:
            continue
        key = "/".join(r[k] for k in ("group", "tag", "response"))
        require(
            counts[key] + 1 < len(times) and times[counts[key] + 1] == t,
            "Unmatched gauge " + key,
        )
        counts[key] += 1
        value = scalar(r, "value")
        if r["group"] == "ASSEMBLED_EQUILIBRIUM":
            history.setdefault(t, {})[r["response"]] = value
        observe(stats, key, t, value)
    require(
        set(k.split("/")[0] for k in counts) == set(gauges)
        and set(counts.values()) == {len(events)},
        "Gauge coverage",
    )
    require(
        not any(
            v[0] for k, v in stats.items() if k.endswith(("_count", "query_failures"))
        ),
        "Residual ownership",
    )
    require(
        0 <= stats["SOLVER_TEST/0/displacement_increment_norm"][0] <= 1e-8,
        "displacement test",
    )
    if root.name in REVISED or "force_kN_owner" in history[times[1]]:
        peak_owners(history, stats)
    checks = d / "Kobe_Checkpoints.json"
    done = checks.exists() and terminal(p, list(read(checks).values()))
    if p["status"] == "FULL SOLVER COMPLETE":
        require(done, "Terminal evidence missing")
    if done:
        grid = {round(x, 8) for x in times}
        require(
            err <= 0.05 * pin
            and pin > 0
            and all(round(i * 0.01, 8) in grid for i in range(4095)),
            "Full record validation",
        )
    peak_mm = max(abs(st["piston_mm"][0]) for st in stations.values())
    demand = max(abs(st["signed_force_kN"][0]) for st in stations.values())
    return dict(
        max_piston_mm=peak_mm,
        force_ratio=demand / 3000,
        travel_ratio=(peak_mm + 10) / 125,
        axis=axis,
        folder=folder,
        stage=p["status"],
        full=done and not (d / "Residual_Review.json").exists(),
        accepted_s=lim,
        elapsed=p["elapsed_dynamic_s"],
        peaks=peaks,
        input_energy_peak=pin,
        error_peak=err,
        closure=err / pin if pin else None,
        device_work=scalar(energy[-1][1], "device_kJ"),
        steps=len(events),
        retries=rejected_count(d, p),
        checked_through=verified_milestone(d, p),
        min_dt=min(scalar(r, "dt_s") for t, r in events),
        max_iter=max(int(r["iterations"]) for t, r in events),
        max_force=demand,
        gravity=g["gravity"],
        wall_slab=g["wall_slab"],
        gauges=stats,
        joint_forces=joint_forces,
        devices=stations,
        floors=drifts,
        records=[
            [t]
            + [
                scalar(r, k)
                for k in (
                    "roof_X_m",
                    "roof_Y_m",
                    "max_drift_X",
                    "max_drift_Y",
                    "base_Fx_kN",
                    "base_Fy_kN",
                )
            ]
            + [scalar(e, k) for k in ("input_kJ", "device_kJ", "error_kJ")]
            + [scalar(y, k) for k in ("ag_X_m_s2", "ag_Y_m_s2")]
            for (t, r), (_, e), (_, y) in zip(building, energy, motion)
        ],
    )


def check_extender(folder, plan, screen):
    from math import isclose

    if __package__:
        from .m6_checks import screen_group
    else:
        from m6_checks import screen_group
    trial = folder / "Sensitivity"
    data = read(trial / "Extender.json")
    records = trial / "Extender_Trials.csv"
    require(
        data["screen"] == sha(folder / "Selected/Sizing.json")
        and data["data"] == sha(records),
        "Changed extender inputs",
    )
    with records.open(encoding="utf8", newline="") as f:
        rows = list(csv.DictReader(f))
    require(
        len(rows) == 960
        and [s["length_mm"] for s in data["cases"]]
        == [data["trial_mm"] - data["cb_mm"], 5000.0, 4000.0, 0.0],
        "Extender scenarios",
    )
    require(
        isclose(
            screen["groups"]["C"]["K"],
            1 / (1 / data["k_device"] + data["trial_mm"] / data["ea"]),
        ),
        "Original K",
    )
    for scenario in data["cases"]:
        K = 1 / (1 / data["k_device"] + scenario["length_mm"] / data["ea"])
        require(isclose(K, scenario["K"]), "Series stiffness")
        sample = [r for r in rows if r["scenario"] == scenario["label"]]
        require(
            Counter(
                (r["axis"], float(r["scale"]), int(r["tag"]), r["group"])
                for r in sample
            )
            == Counter(
                (axis, scale, l["tag"], l["group"])
                for axis in ["XY", "YX"]
                for scale in [0.85, 1.0, 1.15]
                for l in plan["links"]
            ),
            "Incomplete extender trial",
        )
        require(
            all(
                isclose(scalar(r, "K"), K)
                and 0 <= scalar(r, "step_diff") <= 0.005
                and all(
                    scalar(r, k) >= 0 for k in ("speed_mps", "force_kN", "stroke_mm")
                )
                for r in sample
            ),
            "Extender responses",
        )
        require(
            max(float(r["step_diff"]) for r in sample) == scenario["step_diff"],
            "Refinement comparison",
        )
        for name, p in plan["groups"].items():
            require(
                screen_group(
                    dict(p, K=K), [r for r in sample if r["group"] == name], 5471
                )
                == scenario["groups"][name],
                "Extender envelope",
            )
    return data


def snapshot(root):
    folder = root / "Sizing"
    plan = read(folder / "Plan.json")
    screen = selected(folder, plan, sha)
    benchmark = read(root / "Maxwell_Check.json")
    require(
        benchmark["screen"] == sha(folder / "Selected/Sizing.json")
        and benchmark["sign_reversal"]
        and benchmark["steps"] == 800
        and benchmark["max_stroke_difference_mm"] < 0.01
        and benchmark["max_force_difference_kN"] < 0.001 * benchmark["peak_kN"],
        "Device benchmark",
    )
    baseline = read(folder / "Baseline/Sizing.json")
    require(
        baseline["model"] == screen["model"]
        and baseline["basis"] == screen["basis"]
        and baseline["links"] == sha(folder / "Baseline/Link_Screen.csv"),
        "baseline",
    )
    runs = [
        analyse(root, a, f, screen, plan) for a, f in sorted(read_pair(root).items())
    ]
    xy, yx = runs
    first = read(root / xy["folder"] / "Progress.json")["scope"]
    second = read(root / yx["folder"] / "Progress.json")["scope"]
    require(
        {k: v for k, v in first.items() if k != "orientation"}
        == {k: v for k, v in second.items() if k != "orientation"},
        "XY/YX assembly or settings mismatch",
    )
    motion = first["motion"]
    require(
        (
            motion["event"],
            motion["target_soil"],
            motion["source_sample_counts"],
            motion["runtime_dt_s"],
            motion["runtime_duration_s"],
            motion["opensees_path_unit_factor"],
            motion["additional_spectral_scale"],
        )
        == ("Kobe", "C", [4095, 4095], 0.01, 40.94, 9.81, 1),
        "Motion or factor",
    )
    track = {round(r[0], 8): r[-2:] for r in xy["records"]}
    common = 0
    for row in yx["records"]:
        if (other := track.get(round(row[0], 8))) is not None:
            require(
                all(abs(i - j) < 1e-7 for i, j in zip(other, row[-2:][::-1])),
                "Ground motion reversal",
            )
            common += 1
    require(
        common >= math.floor(min(r["accepted_s"] for r in runs) * 100 + 1e-7) + 1,
        "Motion samples",
    )
    demand = read(root / "Modal_96/Demand.json")
    if root.name in REVISED:
        if __package__:
            from .m6_joint_checks import verify_revision
        else:
            from m6_joint_checks import verify_revision
        verify_revision(root / "Modal_96/Demand.json", screen["model"])
        grav = read(root.parent / "SharedGravity/M6/Verified.json")
        require(
            [r[:3] for r in xy["joint_forces"]] == [r[:3] for r in yx["joint_forces"]],
            "Joint manifests differ",
        )
    else:
        grav = read(root.parent / "Edge_Beams/Gravity/M6/Verified.json")
    require(grav["model_sha256"] == screen["model"], "Gravity model")
    with (folder / "Selected/Link_Screen.csv").open(encoding="utf8", newline="") as f:
        trials = list(csv.DictReader(f))
    require(
        all(
            abs(
                r["gravity"]["applied_vertical_load_kN"]
                - grav["states"]["Seismic"]["applied_kN"]
            )
            < 1.0e-4
            for r in runs
        ),
        "Different seismic load",
    )
    state = dict(
        steel_mass=demand["effective_modal_mass_ratio"],
        attachment="Shared, peak fit (diagnostic)"
        if root.name == "PeakPair"
        else "Shared, reversal retry (diagnostic)"
        if root.name == "FallbackPair"
        else "Shared joints"
        if root.name in REVISED
        else "Four interpolated attachments",
        sensitivity=check_extender(folder, plan, screen),
        benchmark=benchmark,
        complete=all(r["full"] for r in runs),
        runs=runs,
        common=common,
        scope=first,
        model=screen["model"],
        baseline=baseline,
        selected=screen,
        trials=trials,
        links=plan["links"],
        gravity=grav["states"],
        damping=read(root / xy["folder"] / "Native_Assembly_And_Gravity.json")[
            "damping"
        ],
    )
    write(root / "Results.json", json.dumps(state, allow_nan=False))
    print(
        [
            (r["axis"], r["accepted_s"], r["steps"], r["closure"], r["max_force"])
            for r in runs
        ],
        flush=True,
    )
    return state


if __name__ == "__main__":
    snapshot(Path(__file__).resolve().parent / "M6_Edge_Kobe")
