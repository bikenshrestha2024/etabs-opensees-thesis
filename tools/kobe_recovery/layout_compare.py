"""Compare aligned M6 Kobe pilot responses and measured effort. [REF layout_compare.py.md]"""

import argparse
import hashlib
import json
import math
import re
from pathlib import Path

from . import m6_member_history as members
from .m6_end_transfer import blocks, need, sample
from .m6_fitted_review import read, rows, stopped

EPS = 1e-10
GAUGES = {"lower_jamb", "upper_jamb", *(f"row_{i}" for i in range(1, 6))}
CUT = {"Fx_kN", "Fy_kN", "Fz_kN", "Mx_kNm", "My_kNm", "Mz_kNm"}


def _digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _case(folder, through):
    axis = folder.name
    p = read(folder / "Progress.json")
    scope = read(folder / "Native_Assembly_And_Gravity.json")["scope"]
    trial = read(folder / "Trial.json")
    card = _digest(folder / "Trial.json")
    worker = p["status"]
    end = p["accepted_s"]
    count = trial.get("bounded_intervals")
    need(
        count is None or (type(count) is int and 0 < count < 4094),
        "Invalid pilot extent",
    )
    target = 40.94 if count is None else count / 100
    need(
        p["scope"] == scope
        and p["orientation"] == scope["orientation"] == axis
        and trial["scope"] == scope["layout"] == p["layout"] == "M6"
        and not p.get("failure")
        and through <= end + EPS
        and end <= target + EPS
        and abs(target - p["target_s"]) < EPS
        and 0 < target <= 40.94
        and worker in ("DYNAMIC", "BOUNDED SOLVER COMPLETE", "FULL SOLVER COMPLETE")
        and (worker == "DYNAMIC" or abs(end - target) < EPS)
        and p["full_record"] is (worker == "FULL SOLVER COMPLETE")
        and (worker == "DYNAMIC" or p["full_record"] is (count is None)),
        f"Invalid {axis} worker or horizon",
    )
    if stopped(folder):
        need(worker == "DYNAMIC", "Unexpected stop marker")
        worker = "STOPPED"
    motion = scope["motion"]
    need(
        motion["event"] == "Kobe"
        and motion["runtime_dt_s"] == trial["dt_s"] == 0.01
        and motion["runtime_duration_s"] == 40.94
        and motion["additional_spectral_scale"] == 1
        and motion["opensees_path_unit_factor"] == 9.81
        and all(
            re.fullmatch("[0-9a-f]{64}", motion["source_sha256_" + s]) for s in "AB"
        ),
        "Unexpected motion",
    )
    hashes = {
        str(n): _digest(folder / n)
        for n in (
            members.MODEL,
            members.MAPPING,
            "M6_Coupling_Research_Demand.json",
            "Native_Device_Assignment.json",
            "FVD_Sizing.json",
            "Base_Transfer.json",
        )
    }
    model = hashes[str(members.MODEL)]
    demand = hashes["M6_Coupling_Research_Demand.json"]
    plan = read(folder / "Native_Device_Assignment.json")
    lintels = read(folder / "M6_Coupling_Research_Demand.json")
    need(
        model
        == scope["model_sha256"]
        == trial.get("model_sha256", model)
        == plan["model_sha256"]
        == lintels["model_data_sha256"]
        and demand == scope["input_sha256"] == trial.get("demand_sha256", demand)
        and scope["header_attachment"] == lintels["header_attachment"] == "SHARED_NODES"
        and trial["assignment"] == scope["wall_card_sha256"]
        and card == scope["fitted_trial_sha256"]
        and trial["trial_type"] == "FITTED_WALL_RESEARCH"
        and trial["cylinder_factor"] == 0.8
        and trial["wall_concrete"]["fpcc"] == -36
        and trial["test"] == "NormDispAndUnbalance"
        and 0 < trial["tolerance"] <= 1e-8
        and 0 < trial["mixed_rhs_limit"] <= 0.01,
        f"Changed {axis} model, assignment, demand or trial",
    )
    mapping = read(folder / members.MAPPING)
    links = {r["solver_tag"]: r["source_frame"] for r in plan["links"]}
    hinges = {
        mapping["AREA:" + r["object"]][2]: r["object"] for r in lintels["lintels"]
    }
    need(
        len(links) == len(plan["links"]) == plan["active"] == 40
        and plan["layout"] == "M6"
        and len(set(links.values())) == 40
        and sorted(links) == sorted(scope["active_fvd_tags"])
        and len(hinges) == len(lintels["lintels"]) == scope["shear_hinges"] == 100
        and len(scope["physical_supports"])
        == len(set(scope["physical_supports"]))
        == 32,
        "Incomplete M6 inventory",
    )
    inputs = {
        "sha256": hashes,
        "motion": motion,
        "wall_assignment_sha256": trial["assignment"],
        "wall_concrete": trial["wall_concrete"],
        "supports": scope["physical_supports"],
    }
    report = {
        "worker": worker,
        "receipt_s": end,
        "trial_sha256": card,
        "maximum_step_s": trial.get("maximum_step_s", trial["dt_s"]),
        "solver_sha256": (trial.get("research_runtime") or {}).get("pyd_sha256"),
        "correction_limit": trial["tolerance"],
        "mixed_rhs_limit": trial["mixed_rhs_limit"],
        "retries": 0,
        "rejected_s": 0.0,
        "solve_s": 0.0,
        "accepted_steps": 0,
    }
    return inputs, report, _stations(folder, through, links, hinges, trial, p, report)


def _cost(attempts, commit, prior, step, trial, report):
    """Include the rejected attempts immediately preceding each committed step."""
    t = float(commit["time_s"])
    need(
        prior < t <= step / 100 + EPS and abs(t - prior - float(commit["dt_s"])) < EPS,
        f"Missing or reordered step at {t:g} s",
    )
    for a in attempts:
        sec = float(a["solve_s"])
        dt = float(a["dt_s"])
        need(
            abs(float(a["from_s"]) - prior) < EPS
            and 0 < dt <= report["maximum_step_s"] + EPS
            and prior + dt <= step / 100 + EPS
            and math.isfinite(sec)
            and sec >= 0,
            f"Invalid attempt or timing at {prior:g} s",
        )
        report["solve_s"] += sec
        if int(a["result"]):
            report["retries"] += 1
            report["rejected_s"] += sec
            continue
        need(
            abs(prior + dt - t) < EPS
            and int(a["iterations"]) == int(commit["iterations"]) > 0
            and report["retries"] == int(commit["failed_attempts"])
            and 0 <= float(a["correction_norm"]) <= trial["tolerance"]
            and 0 <= float(a["mixed_rhs_norm"]) <= trial["mixed_rhs_limit"],
            f"Attempt differs from commitment at {t:g} s",
        )
        report["accepted_steps"] += 1
        return t
    raise ValueError(f"Missing solver attempt at {prior:g} s")


def _group(data, expected, field, t):
    found = {int(r[field]): r for r in data}
    need(
        len(data) == len(found) and found.keys() == expected.keys(),
        f"Missing or duplicate {field} at {t:g} s",
    )
    return found


def _responses(building, devices, springs, wall):
    """Keep individual device, opening and wall gauge identities for pointwise errors."""
    values = {}
    for d in "XY":
        values[f"roof_{d}_mm"] = {"roof": 1000 * float(building[f"roof_{d}_m"])}
        values[f"base_F{d.lower()}_kN"] = {
            "supports": float(building[f"base_F{d.lower()}_kN"])
        }
        values[f"max_drift_{d}_pct"] = {
            "centre": 100 * float(building[f"max_drift_{d}"])
        }
    for key, data, field, factor in (
        ("fvd_force_kN", devices, "signed_force_kN", 1),
        ("fvd_displacement_mm", devices, "relative_displacement_m", 1000),
        ("fvd_velocity_m_s", devices, "relative_velocity_m_s", 1),
        ("coupling_shear_kN", springs, "shear_kN", 1),
        ("coupling_slip_mm", springs, "slip_m", 1000),
    ):
        values[key] = {
            r.get("object", k): factor * float(r[field]) for k, r in data.items()
        }
    if wall:
        cut = [r for r in wall if r["group"] == "WALL_405_BOTTOM_CUT"]
        gauges = [r for r in wall if r["group"] == "WALL_405_STRAIN_GAUGE"]
        need(
            len(cut) == len(CUT)
            and {r["response"] for r in cut} == CUT
            and all(r["tag"] == "405" for r in cut)
            and len(gauges) == len(GAUGES)
            and {r["tag"] for r in gauges} == GAUGES
            and all(r["response"] == "vertical_strain" for r in gauges),
            "Changed wall 405 gauges",
        )
        for r in cut:
            values["wall405_" + r["response"]] = {"405": float(r["value"])}
        values["wall405_vertical_microstrain"] = {
            r["tag"]: 1e6 * float(r["value"]) for r in gauges
        }
    need(
        all(math.isfinite(x) for v in values.values() for x in v.values()),
        "Nonfinite M6 response",
    )
    return values


def _stations(folder, through, links, hinges, trial, progress, report):
    stamps = {}

    def stream(name):
        return blocks(folder / (name + ".csv"), through, stamps)

    commits = stream("Committed_Iterations")
    attempts = rows(folder.parent / (folder.name + "_attempts.csv"))
    building, ground, device, spring, wall = streams = [
        stream(n)
        for n in (
            "Building_History",
            "Ground_Acceleration",
            "Native_Device_History",
            "Opening_Shears",
            "Failure_Window_405_474",
        )
    ]
    t = 0.0
    step = 0
    while True:
        b = sample(building, t)
        g = sample(ground, t)
        d = _group(sample(device, t), links, "element_tag", t)
        h = _group(sample(spring, t), hinges, "tag", t)
        need(
            len(b) == len(g) == 1
            and all(
                r["device_kind"] == "FVD" and r["source_frame"] == links[k]
                for k, r in d.items()
            )
            and all(r["object"] == hinges[k] for k, r in h.items()),
            f"Changed recorder identity at {t:g} s",
        )
        acceleration = tuple(float(g[0]["ag_" + a + "_m_s2"]) for a in "XY")
        need(all(map(math.isfinite, acceleration)), "Nonfinite motion")
        values = _responses(b[0], d, h, sample(wall, t) if t else None)
        if abs(t - step / 100) < EPS:
            yield step, acceleration, values
            step += 1
        if abs(t - through) < EPS:
            break
        _stamp, block = next(commits, (None, []))
        need(len(block) == 1, f"Missing or duplicate commitment after {t:g} s")
        t = _cost(attempts, block[0], t, step, trial, report)
    need(
        all(next(s, None) is None for s in [commits, *streams]),
        "Extra sample within comparison",
    )
    report["elapsed_dynamic_s"] = None
    if abs(through - progress["accepted_s"]) < EPS:
        elapsed = progress["elapsed_dynamic_s"]
        need(
            progress["accepted_states"] == report["accepted_steps"] + 1
            and progress["failed_attempts"] == report["retries"]
            and math.isfinite(elapsed)
            and elapsed > 0,
            "Progress and timing differ",
        )
        report["elapsed_dynamic_s"] = elapsed
    report["solve_s_per_step"] = report["solve_s"] / report["accepted_steps"]
    report["solve_s_per_10ms"] = report["solve_s"] / (step - 1)
    report["csv_prefixes"] = stamps


def _update(result, ref, pilot, time):
    for name, original in ref.items():
        item = result.setdefault(name, {})
        for tag, x in original.items():
            y = pilot[name][tag]
            for side, value in (("reference", x), ("pilot", y)):
                if side not in item or abs(value) > abs(item[side]["signed"]):
                    item[side] = {"signed": value, "time_s": time, "channel": tag}
            if abs(y - x) > item.get("max_abs_difference", -1):
                item.update(
                    max_abs_difference=abs(y - x),
                    difference_time_s=time,
                    difference_channel=tag,
                )


def compare(reference: Path, pilot: Path, through: float):
    """Compare the same positive 10 ms source knots, retaining all attempt costs."""
    need(
        math.isfinite(through)
        and 0 < through <= 40.94
        and abs(through * 100 - round(through * 100)) < EPS,
        "Use a positive multiple of 0.01 s through 40.94 s",
    )
    end = round(through * 100)
    need(end > 0, "No source knot")
    cases = {}
    inputs = None
    ground = []
    for axis in ("XY", "YX"):
        a, ref, original = _case(reference / "Cube" / axis, through)
        b, new, candidate = _case(pilot / "Cube" / axis, through)
        if inputs is None:
            inputs = a
        need(a == b == inputs, "Different M6 inputs or motion hashes")
        if axis == "YX":
            for side, report in (("reference", ref), ("pilot", new)):
                need(
                    all(
                        report[k] == cases["XY"][side][k]
                        for k in (
                            "maximum_step_s",
                            "solver_sha256",
                            "correction_limit",
                            "mixed_rhs_limit",
                        )
                    ),
                    f"Different XY and YX solver settings in {side}",
                )
        values = {}
        for k, left, right in zip(range(end + 1), original, candidate, strict=True):
            need(left[0] == right[0] == k, "Missing source knot")
            if axis == "XY":
                ground.append(left[1])
            expected = ground[k] if axis == "XY" else ground[k][::-1]
            need(
                max(math.dist(v[1], expected) for v in (left, right)) <= EPS,
                f"Different ground motion at {k / 100:g} s",
            )
            if k:
                _update(values, left[2], right[2], k / 100)
        for item in values.values():
            base = abs(item["reference"]["signed"])
            item["peak_change_pct"] = (
                100 * (abs(item["pilot"]["signed"]) - base) / base if base else None
            )
        cost = ref["solve_s"]
        cases[axis] = {
            "reference": ref,
            "pilot": new,
            "responses": values,
            "solve_time_change_pct": 100 * (new["solve_s"] - cost) / cost
            if cost
            else None,
        }
    return {
        "status": "BOUNDED_DIAGNOSTIC_ONLY",
        "engineering_acceptance": "NOT_EVALUATED",
        "self_check": reference.resolve() == pilot.resolve(),
        "through_s": through,
        "source_knots": end,
        "inputs": inputs,
        "cases": cases,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("pilot", type=Path)
    parser.add_argument("--through", required=True, type=float)
    args = parser.parse_args()
    print(
        json.dumps(
            compare(args.reference, args.pilot, args.through), indent=2, allow_nan=False
        )
    )
