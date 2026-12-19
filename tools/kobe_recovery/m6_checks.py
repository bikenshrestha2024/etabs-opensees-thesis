"""Pure checks for the 40-device M6 edge-beam trial, kN, m and s."""

from collections import Counter
import csv
import json
import math


def piston_mm(delta_m, force_kN, stiffness):
    """Zero-gap Maxwell series from the zero-force gravity reference."""
    if (
        not all(math.isfinite(x) for x in (delta_m, force_kN, stiffness))
        or stiffness <= 0
    ):
        raise ValueError("Invalid Maxwell sample")
    return 1000 * (delta_m - force_kN / stiffness)


def terminal(receipt, checks):
    return (
        receipt.get("status") == "FULL SOLVER COMPLETE"
        and receipt.get("full_record") is True
        and not receipt.get("failure")
        and abs(receipt.get("accepted_s", 0) - 40.94) < 1.0e-8
        and receipt.get("energy", {}).get("status") == "PASS"
        and sorted(round(r.get("time_s", 0), 8) for r in checks) == [3.31, 5.0, 40.94]
        and all(
            c.get("energy", {}).get("status") == "PASS"
            and c.get("motion_checked") is True
            for c in checks
        )
    )


def screen_group(p, rows, cd):
    speed = max(float(r["speed_mps"]) for r in rows)
    peak = max(float(r["force_kN"]) for r in rows)
    force = max(peak, cd * 1.15 * speed ** p["alpha"])
    travel = max(float(r["stroke_mm"]) for r in rows) + p["allowance_mm"]
    return dict(
        count=p["total_units"],
        Cd=cd,
        K=p["K"],
        alpha=p["alpha"],
        speed_mps=speed,
        peak_force_kN=peak,
        screen_force_kN=force,
        screen_travel_mm=travel,
        force_limit_kN=p["force_limit_kN"],
        travel_limit_mm=p["stroke_limit_mm"],
        within_limits=bool(
            0 < force <= p["force_limit_kN"] and 0 < travel <= p["stroke_limit_mm"]
        ),
    )


def validate(plan, original, rows):
    if (
        plan["bound"] != "nominal"
        or json.loads(json.dumps(plan["links"], allow_nan=False)) != original["links"]
    ):
        raise ValueError("M6 layout differs from the screened nominal assembly")
    tags = {r["tag"]: r["group"] for r in plan["links"]}
    counts = dict(C=8, D=12, E=8, F=12)
    if (
        Counter(tags.values()) != counts
        or len(plan["links"]) != 40
        or set(plan["groups"]) != set(counts)
    ):
        raise ValueError("M6 requires four complete groups and 40 unique links")
    if any(
        (r["level"], r["axis"])
        != {"C": (13, "X"), "D": (13, "Y"), "E": (25, "X"), "F": (25, "Y")}[r["group"]]
        for r in plan["links"]
    ):
        raise ValueError("M6 group, level or axis mismatch")
    keys = Counter(
        (int(r["tag"]), r["direction"], float(r["coefficient_scale"])) for r in rows
    )
    if keys != Counter(
        (t, a, s) for t in tags for a in ("XY", "YX") for s in (0.85, 1.0, 1.15)
    ):
        raise ValueError(
            "Expected one measurement per link, orientation and damping bound"
        )
    for r in rows:
        if (
            r["group"] != tags[int(r["tag"])]
            or float(r["alpha"]) != 0.4
            or float(r["Cd"]) != 5471 * float(r["coefficient_scale"])
            or float(r["stiffness"]) != plan["groups"][r["group"]]["K"]
            or not 0 <= float(r["max_step_force_diff_ratio"]) <= 0.005
            or not all(
                math.isfinite(float(r[k])) and float(r[k]) >= 0
                for k in ("speed_mps", "force_kN", "stroke_mm")
            )
        ):
            raise ValueError(
                "Inconsistent or nonfinite M6 screen, or step sensitivity exceeds 0.5%"
            )
    expected = {}
    for name, g in plan["groups"].items():
        if (
            g["total_units"] != counts[name]
            or g["model"] != 20870
            or g["alpha"] != 0.4
            or g["allowance_mm"] != 10
            or g["force_limit_kN"] != 3000
            or g["stroke_limit_mm"] != 125
            or not 0 < g["K"] < math.inf
            or g["Cd"] != (6283 if name == "C" else 5471)
        ):
            raise ValueError("Review the original Taylor schedule")
        expected[name] = screen_group(g, [r for r in rows if r["group"] == name], 5471)
        if not expected[name]["within_limits"]:
            raise ValueError(f"Group {name} exceeds the research screen")
    return expected


def selected(folder, plan, digest):
    def read(p):
        return json.loads(p.read_bytes())

    root = folder / "Selected"
    screen = read(root / "Sizing.json")
    links = root / "Link_Screen.csv"
    if (
        screen["model"] != plan["model_sha256"]
        or screen["source"] != plan["workbook_sha256"]
        or screen["plan"] != digest(folder / "Plan.json")
        or screen["basis"] != digest(folder / "Modes.npz")
        or screen["links"] != digest(links)
        or screen["mode_count"] != 96
        or len(screen["modal_mass_pct"]) != 2
        or not all(90 <= x <= 100.00001 for x in screen["modal_mass_pct"])
    ):
        raise ValueError("Screen, modal basis or source changed")
    with links.open(encoding="utf8", newline="") as f:
        groups = validate(plan, read(folder / "Plan.json"), list(csv.DictReader(f)))
    if groups != screen["groups"]:
        raise ValueError("M6 screen cannot be reproduced from device histories")
    return screen


def rejected_count(folder, receipt):
    """The progress counter stops advancing if the last attempted interval fails."""
    count = receipt.get("failed_attempts", 0)
    if receipt["status"] not in ("FAILED", "DYNAMIC"):
        return count
    log = folder / "Rejected_Iterations.csv"
    if not log.is_file():
        return count
    with log.open(encoding="utf-8-sig", newline="") as f:
        indices = [
            int(r["failure_index"])
            for r in csv.DictReader(
                line
                for line in f
                if line.endswith("\n") or receipt["status"] == "FAILED"
            )
        ]
    if indices != list(range(1, len(indices) + 1)) or len(indices) < count:
        raise ValueError("Check rejected iteration log against solver receipt")
    return len(indices)


def verified_milestone(folder, receipt):
    """Progress is written before native checkpoint verification. Wait for both."""
    accepted = receipt["accepted_s"]
    candidate = max(
        x for x in [0, 1, 3.31, 5, *range(10, 41, 5), 40.94] if x <= accepted + 1e-8
    )
    if candidate < 3.31:
        return candidate
    path = folder / "Kobe_Checkpoints.json"
    checkpoints = json.loads(path.read_bytes()) if path.exists() else {}
    for t, prior in [(3.31, 1), (5.0, 3.31), (40.94, 40)]:
        if candidate < t:
            break
        r = checkpoints.get(str(t), {})
        if not (
            abs(r.get("time_s", 0) - t) < 1e-8
            and r.get("samples", 0) >= round(t * 100) + 1
            and r.get("motion_checked") is True
            and r.get("energy", {}).get("status") == "PASS"
        ):
            return prior
    if candidate == 40.94 and not terminal(receipt, list(checkpoints.values())):
        return 40
    return candidate
