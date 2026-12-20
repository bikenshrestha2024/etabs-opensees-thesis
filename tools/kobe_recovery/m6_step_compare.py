"""Compare matched prefixes of two direct M6 Kobe integrations. Diagnostic only."""

import argparse
import csv
import hashlib
import json
import math
import re
from contextlib import ExitStack
from pathlib import Path

EPS = 1e-8
FILES = (
    "Committed_Iterations",
    "Ground_Acceleration",
    "Building_History",
    "Native_Device_History",
    "Failure_Window_405_474",
    "Accepted_Energy",
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def number(row, field):
    result = float(row[field])
    require(math.isfinite(result), f"Nonfinite {field}")
    return result


def digest(file):
    with file.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def direct_settings(progress, assembly, candidate):
    settings = progress.get("step_trial")
    require(
        isinstance(settings, dict)
        and settings == assembly.get("step_trial")
        and assembly["scope"].get("shear_hinges") == 100
        and settings.get("algorithm") == "Newton"
        and settings.get("test") == "NormDispIncr"
        and settings.get("dt_s") == 0.01
        and settings.get("tolerance") == 1e-7
        and settings.get("max_iterations") == 24
        and settings.get("max_depth") == 7
        and settings.get("adaptive_halving") is True
        and settings.get("forced_microsteps") is False,
        "Expected matching Direct settings in progress and assembly receipts",
    )
    if candidate:
        require(
            settings.get("full_step_max_iterations") in (7, 8, 10)
            and settings.get("opening_history_file") == "Opening_Shears.csv"
            and isinstance(settings.get("opening_recorder_sha256"), str)
            and re.fullmatch("[a-f0-9]{64}", settings["opening_recorder_sha256"]),
            "Expected cutback cap and opening recorder metadata",
        )
    else:
        require(
            "full_step_max_iterations" not in settings
            and "carry_halves" not in settings
            and "planned_grid" not in settings
            and "plan_policy" not in settings,
            "Expected a Direct reference",
        )


def identity(folder, end, trial, *, early_cutback=False):
    progress = json.loads((folder / "Progress.json").read_bytes())
    assembly = json.loads((folder / "Native_Assembly_And_Gravity.json").read_bytes())
    assignment = json.loads((folder / "Native_Device_Assignment.json").read_bytes())
    scope = assembly["scope"]
    require(
        progress["layout"] == scope["layout"] == assignment["layout"] == "M6"
        and progress["orientation"] == scope["orientation"]
        and (
            scope["orientation"] == "XY"
            or (early_cutback and scope["orientation"] == "YX")
        )
        and progress["target_s"] == 40.94
        and end - EPS <= number(progress, "accepted_s") <= 40.94 + EPS
        and scope["motion"]["event"] == "Kobe"
        and scope["motion"]["runtime_dt_s"] == 0.01
        and scope["motion"]["additional_spectral_scale"] == 1
        and scope["motion"]["opensees_path_unit_factor"] == 9.81
        and scope["header_attachment"] == "SHARED_NODES"
        and not scope.get("wall_control")
        and not scope.get("wall_fit_sha256")
        and not (folder / "Wall_Cards_Used.json").exists()
        and scope["model_sha256"] == assignment["model_sha256"]
        and assembly["gravity"]["gravity_frozen"] is True
        and scope["input_sha256"]
        == digest(folder / "M6_Coupling_Research_Demand.json"),
        f"Expected a committed shared-header original-matrix M6 prefix in {folder}",
    )
    settings = progress.get("step_trial")
    seven = folder.parent.name == "SevenCutback"
    seven_cap = (
        isinstance(settings, dict) and settings.get("full_step_max_iterations") == 7
    )
    if seven or seven_cap:
        require(
            early_cutback
            and trial
            and seven
            and seven_cap
            and "planned_grid" not in settings
            and "carry_halves" not in settings,
            "Expected a separate unplanned SevenCutback trial with --early-cutback",
        )
    if early_cutback:
        direct_settings(progress, assembly, trial)
        if trial:
            guarded = settings["full_step_max_iterations"] == 10
            planned = folder.parent.name == "GuardedPlan"
            if planned:
                if __package__:
                    from .m6_substep_plan import verify_guarded
                else:
                    from m6_substep_plan import verify_guarded
                verify_guarded(settings, scope["orientation"])
            require(
                guarded
                == (
                    folder.parent.name
                    in ("GuardedCutback", "CarryHalves", "GuardedPlan")
                )
                and settings.get("carry_halves", False)
                is (folder.parent.name == "CarryHalves")
                and ("plan_policy" in settings) == planned
                and (not guarded or ("planned_grid" in settings) == planned),
                "Wrong cutback policy or grid",
            )
    else:
        require(
            (settings is not None) == trial, "Unexpected or missing step_trial metadata"
        )
    if settings is None:
        settings = {"dt_s": 0.01, "tolerance": 1e-8, "max_iterations": 48}
    require(
        settings["dt_s"] == 0.01
        and number(settings, "tolerance") > 0
        and int(settings["max_iterations"]) > 0,
        "Invalid trial settings",
    )
    stiffness = {
        r["tag"]: number(assignment["selected"][r["group"]], "K")
        for r in assignment["links"]
    }
    require(
        len(stiffness) == len(assignment["links"]) == 40
        and sorted(stiffness) == sorted(scope["active_fvd_tags"])
        and min(stiffness.values()) > 0,
        "Invalid FVD schedule",
    )
    binding = {
        k: scope[k]
        for k in (
            "model_sha256",
            "motion",
            "slab_audit",
            "physical_supports",
            "formulation",
            "input_sha256",
            "wall_405_panel_tags",
            "boundary_panels",
            "grid_m",
        )
    }
    if early_cutback:
        binding.update(orientation=scope["orientation"], damping=assembly["damping"])
    for name in (
        "Native_Device_Assignment",
        "Confined_Wall_Panels",
        "Layered_Core_Transfer",
    ):
        binding[name] = digest(folder / (name + ".json"))
    return binding, settings, stiffness


def take(reader, t):
    row = next(reader, None)
    require(
        row is not None and abs(number(row, "time_s") - t) < EPS,
        f"Incomplete or mismatched records at {t:g} s",
    )
    return row


def gauge(reader, t, *, tolerance=None):
    """The direct recorder finishes each positive accepted state with SOLVER_TEST."""
    result = {}
    for _ in range(200):
        r = take(reader, t)
        group, key, tag = r["group"], r["response"], r["tag"]
        if group == "SOLVER_TEST":
            break
        if group == "STORY_CENTRE" and key in ("drift_X", "drift_Y"):
            label = (key, int(tag))
        elif group == "WALL_405_BOTTOM_CUT" and tag == "405":
            label = ("wall_405_" + key, 405)
        elif group == "WALL_405_STRAIN_GAUGE" and key == "vertical_strain":
            label = ("wall_405_vertical_strain", tag)
        elif group == "ASSEMBLED_EQUILIBRIUM" and key in (
            "max_force_kN",
            "max_moment_kNm",
        ):
            label = ("residual_" + key, 0)
        else:
            continue
        require(label not in result, f"Duplicate gauge {label}")
        result[label] = number(r, "value")
    else:
        raise ValueError("Missing solver test")
    expected = {(axis, i) for axis in ("drift_X", "drift_Y") for i in range(1, 26)}
    expected.update(
        ("wall_405_" + key, 405)
        for key in ("Fx_kN", "Fy_kN", "Fz_kN", "Mx_kNm", "My_kNm", "Mz_kNm")
    )
    expected.update(
        ("wall_405_vertical_strain", key)
        for key in (
            "lower_jamb",
            "upper_jamb",
            "row_1",
            "row_2",
            "row_3",
            "row_4",
            "row_5",
        )
    )
    expected.update({("residual_max_force_kN", 0), ("residual_max_moment_kNm", 0)})
    require(
        result.keys() == expected,
        f"Incomplete drift, wall or residual gauges at {t:g} s",
    )
    if tolerance is not None:
        require(
            tag == "0"
            and key == "displacement_increment_norm"
            and 0 <= number(r, "value") <= tolerance,
            f"Missing or out-of-range accepted solver norm at {t:g} s",
        )
        result[key, 0] = number(r, "value")
    return result


def guarded_leaf(step, prior, t, dt, target, stats):
    """Reconcile planned and actual cuts on the seven-level 10 ms tree."""
    units = 1 << 7
    scale = 100 * units
    start, width = round(prior * scale), round(dt * scale)
    require(
        1 <= width <= units
        and not width & (width - 1)
        and start % width == 0
        and abs(dt - width / scale) <= 1e-9
        and abs(t - (start + width) / scale) <= 1e-9,
        f"Misaligned binary subdivision at {t:g} s",
    )
    # The largest available subtree starts here. A planned endpoint may
    # reduce it before the first native attempt, without any rejection.
    cursor = start % units
    natural = cursor & -cursor if cursor else units
    root = natural if target is None else min(natural, round(target * scale) - start)
    require(root >= width and not root & (root - 1), "Invalid planned subtree")
    cuts = root.bit_length() - width.bit_length()
    planned = natural.bit_length() - root.bit_length()
    require(
        {"failed_attempts", "bisections", "rollback_recoveries"} <= step.keys(),
        "Missing subdivision counters",
    )
    failed = int(step["failed_attempts"])
    rejected = failed - stats.get("failed_attempts", 0)
    # Only a full interval and a depth-seven leaf permit same-dt fallbacks.
    extra = (2 if root == units else 0) + (3 if width == 1 else 0)
    bisections = stats.get("bisections", 0) + cuts
    recoveries = int(step["rollback_recoveries"])
    require(
        int(step["bisections"]) == bisections
        and cuts <= rejected <= cuts + extra
        and 0 <= recoveries - stats.get("rollback_recoveries", 0) <= int(rejected > 0),
        f"Inconsistent subdivision or rollback counters at {t:g} s",
    )
    stats.update(
        bisections=bisections,
        rollback_recoveries=recoveries,
        planned_splits=stats.get("planned_splits", 0) + planned,
        failed_attempts=failed,
    )


def peak(items, key, v, t, location):
    if key not in items or abs(v) > items[key]["peak_abs"]:
        items[key] = {
            "peak_abs": abs(v),
            "signed": v,
            "time_s": t,
            "location": location,
        }


def states(streams, n, settings, stiffness, stats, *, planned=None, guarded_plan=False):
    steps, ground, roof, devices, gauges, energy = streams
    prior = 0.0
    tick = 0
    stats.update(
        accepted_increments=0, total_iterations=0, peak_error_kJ=0.0, peak_input_kJ=0.0
    )
    targets = iter(planned or ())
    target = next(targets, None)
    while tick <= n:
        values = {}
        t = 0.0
        if tick:
            step = next(steps, None)
            require(step is not None, "Incomplete committed clock")
            t = number(step, "time_s")
            dt = number(step, "dt_s")
            limit = settings["max_iterations"]
            if abs(dt - 0.01) < EPS:
                limit = min(limit, settings.get("full_step_max_iterations", limit))
            require(
                prior < t <= tick / 100 + EPS
                and dt > 0
                and abs(t - prior - dt) < EPS
                and number(step, "tolerance") == settings["tolerance"]
                and 0 < int(step["iterations"]) <= limit,
                f"Clock or test mismatch at {t:g} s",
            )
            if target is not None:
                require(t <= target + EPS, "Skipped a planned subdivision")
            if guarded_plan:
                guarded_leaf(step, prior, t, dt, target, stats)
            else:
                stats["failed_attempts"] = int(step["failed_attempts"])
            if target is not None and abs(t - target) <= EPS:
                target = next(targets, None)
            values.update(
                gauge(
                    gauges, t, tolerance=settings["tolerance"] if guarded_plan else None
                )
            )
            stats["accepted_increments"] += 1
            stats["min_dt_s"] = min(stats.get("min_dt_s", dt), dt)
            stats["total_iterations"] += int(step["iterations"])
            for key in ("residual_max_force_kN", "residual_max_moment_kNm"):
                if key not in stats or abs(values[key, 0]) > stats[key]:
                    stats[key] = abs(values[key, 0])
                    stats[key + "_time_s"] = t
        ag = take(ground, t)
        motion = tuple(number(ag, f"ag_{a}_m_s2") for a in "XY")
        top = take(roof, t)
        for a in "XY":
            key = f"roof_{a}_m"
            values[key, 25] = number(top, key)
            require(t or abs(values[key, 25]) < EPS, "Nonzero roof baseline")
        e = take(energy, t)
        for key in ("input_kJ", "device_kJ", "error_kJ", "gravity_work_kJ", "sum_kJ"):
            values[key, 0] = number(e, key)
        stats["peak_error_kJ"] = max(stats["peak_error_kJ"], abs(values["error_kJ", 0]))
        stats["peak_input_kJ"] = max(stats["peak_input_kJ"], abs(values["input_kJ", 0]))
        for _ in stiffness:
            r = take(devices, t)
            tag = int(r["element_tag"])
            require(
                tag in stiffness
                and ("force_kN", tag) not in values
                and r["device_kind"] == "FVD",
                f"Invalid or duplicate device {tag} at {t:g} s",
            )
            force = number(r, "signed_force_kN")
            stroke = 1000 * (
                number(r, "relative_displacement_m") - force / stiffness[tag]
            )
            require(t or max(abs(force), abs(stroke)) < EPS, "Nonzero damper baseline")
            values["force_kN", tag] = force
            values["piston_mm", tag] = stroke
        if guarded_plan:
            peaks = stats.setdefault("accepted_peaks", {})
            for (key, location), v in values.items():
                peak(peaks, key, v, t, location)
        prior = t
        if abs(t - tick / 100) <= EPS:
            if tick == n:
                stats["peak_error_pct_of_peak_input"] = (
                    100 * stats["peak_error_kJ"] / stats["peak_input_kJ"]
                    if stats["peak_input_kJ"]
                    else None
                )
                stats["end_energy"] = {
                    k: v for (k, _), v in values.items() if k.endswith("_kJ")
                }
            yield tick / 100, motion, values
            tick += 1


def summarize(a, b):
    result = {}
    for (t, ag, left), (u, bg, right) in zip(a, b, strict=True):
        require(
            t == u
            and left.keys() == right.keys()
            and all(abs(x - y) < EPS for x, y in zip(ag, bg, strict=True)),
            f"Different clocks, excitation or channels at {t:g} s",
        )
        for (key, location), x in left.items():
            y = right[key, location]
            item = result.setdefault(key, {})
            for label, v in (("reference", x), ("trial", y), ("difference", y - x)):
                peak(item, label, v, t, location)
    for item in result.values():
        r, t = item["reference"], item["trial"]
        level = r["peak_abs"]
        item["peak_change_pct"] = (
            100 * (t["peak_abs"] - level) / level if level else None
        )
        item["peak_time_shift_s"] = round(t["time_s"] - r["time_s"], 8)
        item["max_difference_pct_of_reference_peak"] = (
            100 * item["difference"]["peak_abs"] / level if level else None
        )
    return result


def compare(reference, trial, end, *, early_cutback=False):
    require(math.isfinite(end), "Nonfinite endpoint")
    n = round(end * 100)
    require(
        0 < n <= 4094 and abs(end - n / 100) < EPS, "Choose a positive 10 ms endpoint"
    )
    self_check = trial is None
    require(
        not (self_check and early_cutback), "Cutback comparison needs a separate trial"
    )
    trial = reference if self_check else trial
    lhs, settings, stiffness = identity(
        reference, end, False, early_cutback=early_cutback
    )
    rhs, other, _ = identity(trial, end, not self_check, early_cutback=early_cutback)
    require(
        lhs == rhs,
        "Different orientation, building, materials, damping, devices or earthquake",
    )
    report = {
        "self_check": self_check,
        "engineering_acceptance": False,
        "end_s": end,
        "samples": n + 1,
    }
    clocks = []
    validate_tree = early_cutback and (
        "plan_policy" in other or other["full_step_max_iterations"] == 7
    )
    if early_cutback:
        report.update(early_cutback=True, orientation=lhs["orientation"])
        if other["full_step_max_iterations"] == 7:
            report.update(
                effective_policy={
                    "reference": "Direct, Newton first at 10 ms, up to 24 iterations",
                    "trial": "SevenCutback, Newton first at 10 ms, up to 7 iterations per full attempt",
                    "substeps": "NewtonLineSearch first, up to 24 iterations",
                    "depth": "Maximum 7 from the original 10 ms interval",
                    "counts": "No preselected subdivisions",
                },
                aligned_clock="Common 10 ms source samples only",
                accepted_peaks_clock="All accepted times of each run separately",
            )
        if "planned_grid" in other:
            if __package__:
                from .m6_substep_plan import guarded_schedule, schedule
            else:
                from m6_substep_plan import guarded_schedule, schedule
            saved = other["planned_grid"]
            if "plan_policy" in other:
                grid, matched = guarded_schedule(
                    reference, lhs["orientation"], saved["through_s"]
                )
                report.update(
                    plan_policy=other["plan_policy"],
                    independent_timing=False,
                    effective_policy={
                        "reference": "Direct, Newton first at 10 ms, up to 24 iterations",
                        "trial": "GuardedPlan, Newton first at unplanned 10 ms, up to 10 iterations",
                        "substeps": "NewtonLineSearch first, up to 24 iterations, including planned leaves",
                        "depth": "Maximum 7 from the original 10 ms interval",
                        "counts": "Only solver-triggered cuts count as bisections",
                    },
                    aligned_clock="Common 10 ms source samples only",
                    accepted_peaks_clock="All accepted times of each run separately",
                )
            else:
                grid, matched = schedule(
                    reference, lhs["orientation"], saved["through_s"]
                )
            for tick, levels in sorted(grid.items()):
                if tick > n:
                    break
                clock = (tick - 1) / 100
                for depth in levels:
                    clock += 0.01 / 2**depth
                    clocks.append(clock)
            require(saved == matched, "Changed M6 subdivision reference")
            report["planned_grid"] = saved
    with ExitStack() as stack:

        def series(label, folder, params):
            streams = [
                csv.DictReader(
                    stack.enter_context(
                        (folder / (name + ".csv")).open(
                            newline="", encoding="utf-8-sig"
                        )
                    )
                )
                for name in FILES
            ]
            report[label] = {"settings": params, "folder": str(folder)}
            return states(
                streams,
                n,
                params,
                stiffness,
                report[label],
                planned=clocks if label == "trial" else None,
                guarded_plan=validate_tree,
            )

        report["aligned"] = summarize(
            series("reference", reference, settings), series("trial", trial, other)
        )
    return report


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--reference", type=Path, required=True)
    source = cli.add_mutually_exclusive_group(required=True)
    source.add_argument("--trial", type=Path)
    source.add_argument("--self-check", action="store_true")
    cli.add_argument(
        "--early-cutback",
        action="store_true",
        help="Compare Direct against SevenCutback, EarlyCutback, GuardedCutback, GuardedPlan or CarryHalves with matching XY or YX orientation",
    )
    cli.add_argument("--end", type=float, required=True)
    cli.add_argument("--out", type=Path)
    args = cli.parse_args()
    if args.early_cutback and args.self_check:
        cli.error("--early-cutback requires --trial")
    data = json.dumps(
        compare(args.reference, args.trial, args.end, early_cutback=args.early_cutback),
        indent=2,
        allow_nan=False,
    )
    if args.out:
        with args.out.open("x", encoding="utf-8") as stream:
            stream.write(data + "\n")
    else:
        print(data)


if __name__ == "__main__":
    main()
