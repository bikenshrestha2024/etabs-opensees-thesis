"""Read existing nonlinear evidence without modifying the solver, run folders or caches.

[REF docs/source/components/nbc105/p28_history.py.md]
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from collections import defaultdict
from pathlib import Path

from components.nbc105.rc_section_design import E_STEEL
from components.nonlinear_time_history import (
    aci_wall_shear as aci,
)
from components.nonlinear_time_history import (
    buckling_braces as braces,
)
from components.nonlinear_time_history import (
    record_demands as demands,
)
from components.nonlinear_time_history import (
    report_tables,
    result_book,
)
from components.nonlinear_time_history import (
    wall_steel_plates as plates,
)
from components.shared.file_hashing import sha256_file
from components.ui.opensees_studio_case import load_case
from components.ui.r90_plated_ifc import PINS
from components.validation import report_folder as reports

# These are one-variable screens at fixed response, never additional solved cases.
RIBS_MM = ((90, 14), (70, 18), (100, 14), (70, 20), (60, 21))
PLATES_MM = (25, 28, 30, 32)


def require(value, reason):
    """Stop with the reason when a check does not hold. [REF docs/source/components/nbc105/p28_history.py.md]"""
    if not value:
        raise ValueError(reason)


def duration_class(gate, start, status):
    """Require a genuine completed window. Incomplete steps never count. [REF docs/source/components/nbc105/p28_history.py.md]"""
    actual = gate["achieved_time_s"]
    duration = gate["full_record_duration_s"]
    require(
        gate["time_monotonic"]
        and gate["accepted_channels_finite"]
        and actual > 0
        and math.isclose(actual, gate["requested_duration_s"], abs_tol=1e-7)
        and 0 <= start
        and start + actual <= duration + 1e-7,
        "invalid time evidence",
    )
    if gate["full_record_completed"]:
        require(
            start == 0
            and math.isclose(actual, duration, abs_tol=1e-7)
            and status == "COMPLETED_FULL_RECORD",
            "invalid full record",
        )
        return "FULL"
    require(status == "COMPLETED_TRUNCATED_TRIAL", "not a completed trial")
    return "WINDOW"


def rib_check(brace, clear, shorter, longer, depth, thick):
    """Recompute the two plastic limits in mm at fixed measured end motions.

    [REF AISC 342-22 Table C3.4 pp. 38–39, note f. Rib restraint is a hypothesis.]
    """
    width, wall = brace["width_m"], brace["wall_m"]
    inside = width - 2 * wall
    ribs = depth / 1e3, thick / 1e3
    extra_area, extra_i = braces.rib_section(width, ribs)
    tube = width**2 - inside**2
    area = tube + extra_area
    fy = (
        brace["yield_kN"] / (tube + braces.rib_section(width, brace["ribs_m"])[0]) / 1e3
    )
    alternate = dict(brace, ribs_m=ribs, yield_kN=area * fy * 1e3)
    require(0 < clear <= brace["length_m"], "invalid clear brace length")
    limits = braces.deformation_limits(alternate, clear)
    pin = braces.deformation_limits(alternate)
    shortening = max(0.0, shorter - limits["buckling_mm"]) / limits["shortening_mm"]
    extension = max(0.0, longer - limits["yield_mm"]) / limits["extension_mm"]
    # Retain gross I, vary only the local flat-restraint assumption. The adopted
    # rectangular-HSS n in each direction is inversely proportional to width_use.
    root = math.sqrt(E_STEEL / (braces.EXPECTED_YIELD * fy))
    unrestrained = max(
        (width - 3 * wall) / wall / (braces.WALL_WIDTH * root),
        depth / thick / (braces.RIB_WIDTH * root),
    )
    return {
        "projection_mm": depth,
        "rib_mm": thick,
        "area_mm2": area * 1e6,
        "inertia_mm4": ((width**4 - inside**4) / 12 + extra_i) * 1e12,
        "clear_m": clear,
        "full_length_m": brace["length_m"],
        "shortening_full_length_side": max(0.0, shorter - pin["buckling_mm"])
        / pin["shortening_mm"],
        "extension_full_length_side": max(0.0, longer - pin["yield_mm"])
        / pin["extension_mm"],
        "shorter_mm": shorter,
        "longer_mm": longer,
        "buckling_mm": limits["buckling_mm"],
        "plastic_limit_mm": limits["shortening_mm"],
        "width_use": limits["width_use"],
        "unrestrained_use": unrestrained,
        "shortening_use": shortening,
        "extension_use": extension,
        "shortening_no_restraint": shortening * unrestrained / limits["width_use"],
        "extension_no_restraint": extension * unrestrained / limits["width_use"],
    }


def envelope(rows):
    """One peak per check per run. Keep every individual exceedance. [REF docs/source/components/nbc105/p28_history.py.md]"""
    groups = defaultdict(list)
    flags = []
    for r in rows:
        require(
            all(math.isfinite(r[k]) for k in ("demand", "limit", "use"))
            and r["limit"] > 0,
            "nonfinite result or bad limit",
        )
        rule = demands.CHECKS[r["check"]]
        entry = dict(r, unit=rule.unit, side=rule.side)
        groups[r["check"]].append(entry)
        if r["use"] > 1:
            flags.append(entry)
    peaks = [
        dict(
            max(group, key=lambda m: m["use"]),
            checked_rows=len(group),
            over=sum(m["use"] > 1 for m in group),
        )
        for group in groups.values()
    ]
    return peaks, flags


def sensitivity(run, design, rows):
    """Replay saved axial excursions and compare pier and storey shear at fixed MPa. [REF docs/source/components/nbc105/p28_history.py.md]"""
    rib_rows = []
    lengths = {
        str(b["brace"]): b["effective_length_m"] for b in design.get("braces") or ()
    }
    if lengths:
        table = report_tables._braces(run)
        bodies = {
            str(v["source"]): v
            for v in _json(run["data"] / report_tables.BRACES)["braces"]
        }
        require(
            table and len(table.rows) == len(lengths) and set(lengths) == set(bodies),
            "missing brace response",
        )
        for b in table.rows:
            key = str(b["brace"])
            raw = bodies[key]
            require(
                all(
                    math.isclose(v, t)
                    for v, t in zip(raw["ribs_m"], (0.09, 0.014), strict=True)
                ),
                "different rib geometry",
            )
            for depth, t in RIBS_MM:
                rib_rows.append(
                    dict(
                        storey=b["storey"],
                        member=key,
                        **rib_check(
                            raw, lengths[key], b["shorter_mm"], b["longer_mm"], depth, t
                        ),
                    )
                )
    wall_rows = []
    for check, expected in (("wall_shear_pier", 225), ("wall_shear_storey", 50)):
        values = [r for r in rows if r["check"] == check]
        require(
            len(values) == expected
            and all(
                math.isclose(
                    r["limit"], plates.strength_stress(28, 600) / aci.DEMAND_FACTOR
                )
                for r in values
            ),
            "incomplete or different plate basis",
        )
        peak = max(values, key=lambda v: v["demand"])
        for t in PLATES_MM:
            capacity = plates.strength_stress(t, 600) / aci.DEMAND_FACTOR
            wall_rows.append(
                {
                    "check": check,
                    "plate_mm": t,
                    "member": peak["member"],
                    "storey": peak["storey"],
                    "stress_MPa": peak["demand"],
                    "limit_MPa": capacity,
                    "use": peak["demand"] / capacity,
                    "over": sum(v["demand"] > capacity for v in values),
                    "checked_rows": expected,
                }
            )
    return rib_rows, wall_rows


def _json(path):
    return json.loads(path.read_bytes())


def review(folder, case, info):
    """Re-read the actual saved recorders with their own reinforcement, never the last linear design. [REF docs/source/components/nbc105/p28_history.py.md]"""
    saved = _json(folder / "Inputs.json")
    p = saved["plan"]
    completed = _json(folder / "Completed.json")
    cfg = _json(folder / "Nonlinear_RC_Config.json")
    data = folder / "NONLINEAR_RC" / p["orientation"]
    summary = _json(data / "Case_Summary.json")
    gate = summary["completion_gate"]
    require(
        completed["status"] == "NONLINEAR_RC_PROCESS_FINISHED"
        and completed["summary"]["cases"] == [summary]
        and gate == _json(data / "Accepted_History_Completion_Gate.json"),
        "different solver summaries",
    )
    reinforcement = folder / "Reinforcement_Design.json"
    design = _json(reinforcement)
    require(
        case.model_sha256
        == completed["model_sha256"]
        == cfg["expected_model_sha256"]
        == summary["model_sha256"]
        == design["model_sha256"]
        and p["event"] == summary["pair_id"] == completed["event"]
        and p["orientation"] == summary["orientation"] == completed["orientation"]
        and p["limit_state"] == summary["limit_state"] == completed["limit_state"]
        and cfg["expected_reinforcement_sha256"] == sha256_file(reinforcement)
        and cfg["expected_boundary_sha256"]
        == sha256_file(folder / "Wall_Boundary_Zones.json"),
        "mixed run files",
    )
    require(
        len(design["walls"]) == 225
        and all(w["plate_mm"] == 28 for w in design["walls"]),
        "different wall plate",
    )
    supports = _json(data / "NLTHA_Active_Foundation_Supports.json")
    require(
        supports["selected_case"] == "PHYSICAL_32" and supports["active_count"] == 32,
        "different supports",
    )
    pair = {
        v["component"]: v["source_sha256"]
        for v in saved["records"]
        if v["event"] == p["event"]
    }
    require(set(pair) == {"A", "B"} and len(saved["records"]) == 2, "invalid pair")
    for key, axis in zip("AB", p["orientation"].lower(), strict=True):
        require(
            pair[key] == sha256_file(Path(cfg[axis + "_path"])), "motion hash mismatch"
        )
    start = summary["record_start_s"]
    kind = duration_class(gate, start, summary["status"])
    run = result_book.load_run(folder)
    require(
        len(run["time"]) == gate["accepted_states"]
        and math.isclose(run["time"][-1], gate["achieved_time_s"]),
        "different saved steps",
    )
    info.update(
        achieved_s=gate["achieved_time_s"],
        full_s=gate["full_record_duration_s"],
        start_s=start,
        accepted_states=gate["accepted_states"],
        energy=summary["energy_balance_status"],
        inputs_sha256=sha256_file(folder / "Inputs.json"),
        completed_sha256=sha256_file(folder / "Completed.json"),
        steel_sha256=cfg["expected_reinforcement_sha256"],
        record_A=pair["A"],
        record_B=pair["B"],
        solver=summary["transient_system"],
        recovery=summary["recovery_strategy"],
        damping=summary["inherent_damping_ratio"],
        scale=cfg["scale"],
        pinching=p["hinge_pinching"],
        braces=cfg["brace_model"],
        devices=len(saved["devices"]),
    )
    rows = demands.member_rows(run, design)
    peaks, flags = envelope(rows)
    rib_rows, wall_rows = sensitivity(run, design, rows)
    info.update(
        status=kind,
        rows=len(rows),
        main_over=sum(not r["side"] for r in flags),
        side_over=sum(r["side"] for r in flags),
    )
    return peaks, flags, rib_rows, wall_rows


def _write(path, rows):
    columns = list(dict.fromkeys(k for row in rows for k in row))
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(
            stream, columns or ["layout", "status"], lineterminator="\n"
        )
        writer.writeheader()
        writer.writerows(rows)


def build(root, out):
    """Inventory each attempt. No averaging of windows, full records, or repeated starts. [REF docs/source/components/nbc105/p28_history.py.md]"""
    root, out = Path(root).resolve(), Path(out).resolve()
    require(
        out.is_relative_to(reports.reports_root(root / "M0") / reports.TOGETHER),
        "use the common report folder",
    )
    tables = {
        k: []
        for k in (
            "Runs",
            "Coverage",
            "Peaks",
            "Flags",
            "Rib_sensitivity",
            "Plate_sensitivity",
        )
    }
    for name, pins in PINS.items():
        case = load_case(root / name)
        require(
            (case.model_sha256, case.config_sha256) == pins[:2], "different P28 case"
        )
        attempts = []
        for card in sorted((case.root / reports.NONLINEAR).glob("*/Inputs.json")):
            folder = card.parent
            info = {"layout": name, "run": folder.name, "status": "UNFINISHED"}
            attempts.append(info)
            try:
                saved = _json(card)
                p = saved["plan"]
                require(
                    saved["layout"] == name
                    and (saved["model_sha256"], saved["config_sha256"]) == pins[:2],
                    "foreign case",
                )
                info.update(
                    event=p["event"],
                    orientation=p["orientation"],
                    state=p["limit_state"],
                    requested_s=p["duration_s"],
                    start_s=p["start_s"],
                    dt_s=p["dt_s"],
                )
                if (folder / "Failed.json").is_file():
                    info.update(status="FAILED")
                    continue
                if p["level"] != "NONLINEAR_RC":
                    info.update(status="OTHER_MODEL")
                    continue
                if not (folder / "Completed.json").is_file():
                    continue
                require(p["orientation"] in ("XY", "YX"), "different orientation")
                groups = review(folder, case, info)
                for table, rows in zip(
                    ("Peaks", "Flags", "Rib_sensitivity", "Plate_sensitivity"),
                    groups,
                    strict=True,
                ):
                    key = {
                        k: info[k]
                        for k in (
                            "layout",
                            "event",
                            "orientation",
                            "state",
                            "run",
                            "status",
                        )
                    }
                    tables[table].extend({**key, **v} for v in rows)
            except (
                ValueError,
                KeyError,
                OSError,
                TypeError,
                IndexError,
                RuntimeError,
            ) as error:
                # Avoid exposing native paths in the public inventory.
                reason = str(error)
                info.update(
                    status="REJECTED",
                    reason=type(error).__name__
                    if any(c in reason for c in "\\/")
                    else reason[:100],
                )
        tables["Runs"].extend(attempts)
        tables["Coverage"].append(
            {
                "layout": name,
                "model_sha256": pins[0],
                "config_sha256": pins[1],
                "attempts": len(attempts),
                **{
                    s.lower(): sum(v["status"] == s for v in attempts)
                    for s in (
                        "FULL",
                        "WINDOW",
                        "UNFINISHED",
                        "FAILED",
                        "OTHER_MODEL",
                        "REJECTED",
                    )
                },
                "release": "UNVERIFIED",
            }
        )
    out.mkdir(parents=True, exist_ok=True)
    for name, rows in tables.items():
        _write(out / (name + ".csv"), rows)
    return tables["Coverage"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    target = (
        reports.reports_root(args.root.resolve() / "M0")
        / reports.TOGETHER
        / "P28_history"
    )
    build(args.root, target)
    print(target)
