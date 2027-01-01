"""Size of the fluid viscous dampers against the largest force and stroke of the damper study and of saved nonlinear runs.

NBC 105:2025 has no design rules for dampers. The margins and the rated force and stroke are the project assumptions of the damper
study: 15% on the damper constant, 30% on the piston speed, 3,000 kN and 125 mm with 10 mm spare travel. A maker must confirm them.
[REF docs/source/components/sections/damper_sizing.py.md]
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path

from tools.kobe_recovery.diagonal_rating import ALLOWANCE, FORCE_LIMIT, STROKE_LIMIT
from tools.kobe_recovery.inverted_design import LENGTH as LEG_LENGTH, SPEED_SCENARIO

FILE = "Damper_Sizing.csv"
PROPERTY_MARGIN = 1.15
RUN, RISE = 3., 3.8                     # plan length and height of one leg in m


def piston_speed(force_kN, card):
    """Speed in m/s of the dashpot that gives this force, F = Cd v^alpha. [REF docs/source/components/sections/damper_sizing.py.md]"""
    return (abs(force_kN) / card["Cd"]) ** (1 / card["alpha"])


def design_force(force_kN, card):
    """Force in kN with a 15% stronger damper at 1.3 times the recorded piston speed. [REF tools/kobe_recovery/inverted_design.py.md]"""
    return max(abs(force_kN), PROPERTY_MARGIN * card["Cd"] * (SPEED_SCENARIO * piston_speed(force_kN, card)) ** card["alpha"])


def _row(layout, axis, legs, card, source, *, peak_force, peak_stroke, force, stroke, eligible=True, force_storey=None, stroke_storey=None):
    checks = dict(FORCE_ABOVE_RATING=force / FORCE_LIMIT, STROKE_ABOVE_RATING=stroke / STROKE_LIMIT)
    return dict(
        layout=layout, axis=axis, z_m=None, storey=" and ".join(map(str, sorted({leg["storey"] for leg in legs}))), legs=len(legs), Cd=card["Cd"], alpha=card["alpha"],
        K_kN_m=card["K"], demand_from=source, peak_force_kN=peak_force, peak_stroke_mm=peak_stroke, design_force_kN=force, rated_force_kN=FORCE_LIMIT,
        design_stroke_mm=stroke, rated_stroke_mm=STROKE_LIMIT, force_use=force / FORCE_LIMIT, stroke_use=stroke / STROKE_LIMIT, use=max(checks.values()),
        beam_pull_each_side_kN=force * RUN / LEG_LENGTH, floor_steel_mm2=force * RUN / LEG_LENGTH * 1e3 / (.87 * 500), post_axial_kN=force * RISE / LEG_LENGTH,
        reason=";".join([k for k, v in checks.items() if v > 1] + ([] if eligible else ["NOT_ELIGIBLE_IN_STUDY"])),
        force_storey=force_storey, stroke_storey=stroke_storey)


def demand_rows(layout, devices, demand, source):
    """One row per direction. ``demand`` is {device tag: (peak force kN, peak stroke m)}.

    Two legs meet at the middle of a beam. Under sway one pushes and the other pulls, so their horizontal parts add and each half of
    the beam takes the horizontal part of one leg. The vertical part of a leg goes to the joint at its foot.
    ``force_storey`` and ``stroke_storey`` name the storey of each largest value, because M6 has dampers in storeys 13 and 25.
    [REF docs/source/components/sections/damper_sizing.py.md]
    """
    missing = [d["tag"] for d in devices if d["tag"] not in demand]
    if missing:
        raise ValueError(f"No recorded force for damper legs {missing}.")
    rows = []
    for axis in sorted({d["axis"] for d in devices}):
        legs = [d for d in devices if d["axis"] == axis]
        hard = max(legs, key=lambda d: design_force(demand[d["tag"]][0], d["parameters"]))
        longest = max(legs, key=lambda d: demand[d["tag"]][1])
        force, stroke = demand[hard["tag"]][0], 1e3 * demand[longest["tag"]][1]
        rows.append(_row(layout, axis, legs, hard["parameters"], source, peak_force=force, peak_stroke=stroke,
                         force=design_force(force, hard["parameters"]), stroke=SPEED_SCENARIO * stroke + ALLOWANCE,
                         force_storey=hard["storey"], stroke_storey=longest["storey"]))
    return rows


def run_rows(run):
    """Rows of one saved nonlinear run. A layout without dampers gives none. [REF docs/source/components/sections/damper_sizing.py.md]"""
    run = Path(run)
    card = json.loads((run / "Inputs.json").read_bytes())
    if not card["devices"]:
        return []
    table, = run.glob("NONLINEAR_RC/*/Device_Demand_Summary.csv")
    plan = card["plan"]
    if table.parent.name != plan["orientation"]:
        raise ValueError("Damper results belong to another direction.")
    devices = {d["tag"]: d for d in card["devices"]}
    if len(devices) != len(card["devices"]):
        raise ValueError("Duplicate damper assignment.")
    summary = table.with_name("Case_Summary.json")
    case = json.loads(summary.read_bytes()) if summary.is_file() else {}
    if case.get("orientation", plan["orientation"]) != plan["orientation"] or case.get("pair_id", plan["event"]) != plan["event"]:
        raise ValueError("Damper results belong to another motion.")
    expected = case.get("completion_gate", {}).get("accepted_states")
    demand = {}
    with table.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            tag = int(row["element_tag"])
            if tag in demand or tag not in devices:
                raise ValueError(f"Duplicate or unexpected damper tag {tag}.")
            # Older tables only contain tags and peaks. Match the recorded identity
            # and all accepted states, including the initial state, when supplied.
            leg = devices[tag]
            if row.get("device_kind", "FVD") != "FVD" or (
                "source_frame" in row and row["source_frame"] != str(leg.get("source_frame"))
            ):
                raise ValueError(f"Wrong device type or source frame for damper {tag}.")
            if "samples" in row or expected is not None:
                count = int(row.get("samples") or "0")
                if count < 1 or (expected is not None and count != expected):
                    raise ValueError(f"Damper {tag} has {count} samples, expected {expected or 'a positive count'}.")
            peaks = float(row["peak_force_kN"]), float(row["peak_displacement_m"])
            if not all(math.isfinite(value) and value >= 0 for value in peaks):
                raise ValueError(f"Invalid force or travel peak for damper {tag}.")
            demand[tag] = peaks
    return demand_rows(card["layout"], card["devices"], demand, f"Nonlinear run, {plan['event']} {plan['orientation']} {plan['limit_state']}")


def study_rows(review):
    """Row of the chosen damper in the reduced study of eight motion pairs. [REF tools/kobe_recovery/inverted_design.py.md]"""
    if not review["proposed"]:
        return []
    card = review["selected"]
    row, = [r for r in review["grid"] if r["layout"] == review["layout"] and r["cd"] == card["Cd"]]
    peak = row["travel"] - ALLOWANCE
    return [_row(review["layout"], "X and Y", review["proposed"], card, "Damper study, eight motion pairs, XY and YX", peak_force=row["force"], peak_stroke=peak,
                 force=row["reserve"], stroke=SPEED_SCENARIO * peak + ALLOWANCE, eligible=row["eligible"])]


def case_rows(case, runs=(), *, include_latest=True):
    """Rows of one saved layout: the damper study, then each given nonlinear run, else the newest finished run inside the case.

    [REF docs/source/components/sections/damper_sizing.py.md]
    """
    from components.inputs.export_mirror import require_unlinked_export_path
    from components.model.damper_hosts import review_path
    from components.sections.retained_fvd import selection
    retained = selection(case)
    path = require_unlinked_export_path(review_path(case.root, case.model_sha256))
    if not path.is_file():
        return []
    review = json.loads(path.read_bytes())
    if retained and int(retained["legs"]):
        # The published envelope already includes property and speed scenarios and travel allowance.
        rows = [_row(retained["layout"], "X and Y", review["proposed"], review["selected"],
                     "R90 reduced sizing, eight pairs XY and YX, two time steps",
                     peak_force=float(retained["peak_kN"]), peak_stroke=float(retained["stroke_mm"]),
                     force=float(retained["design_kN"]), stroke=float(retained["travel_mm"]))]
    else:
        rows = study_rows(review)
    if not rows:
        return []
    if not runs and include_latest:
        done = [p.parents[2] for p in Path(case.root).glob("07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER/*/NONLINEAR_RC/*/Device_Demand_Summary.csv")]
        full = [r for r in done if (r / "Completed.json").is_file()]
        runs = sorted(full, key=lambda r: (r / "Completed.json").stat().st_mtime_ns)[-1:]
    for run in runs:
        found = run_rows(run)
        if {r["layout"] for r in found} != {review["layout"]}:
            raise ValueError(f"The run {Path(run).name} belongs to another layout.")
        rows += found
    level = min(case.payload["nodes"][str(leg["node_j"])][2] for leg in review["proposed"])
    return [dict(r, z_m=float(level)) for r in rows]


def write(rows, folder):
    """Save the table and return its path. [REF docs/source/components/sections/damper_sizing.py.md]"""
    from components.inputs.output_contract import write_table

    path = Path(folder) / FILE
    write_table(path, rows, columns=tuple(rows[0]))
    return path


def main(argv=None):
    """[REF docs/source/components/sections/damper_sizing.py.md]"""
    from components.ui.opensees_studio_case import load_case

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("export", type=Path, help="Saved layout, M2, M4 or M6")
    parser.add_argument("output", type=Path, help="Folder for the table")
    parser.add_argument("--run", type=Path, action="append", default=[], help="Saved nonlinear run folder; repeat for several")
    args = parser.parse_args(argv)
    rows = case_rows(load_case(args.export), args.run)
    if not rows:
        parser.exit(0, "This layout has no dampers.\n")
    args.output.mkdir(parents=True, exist_ok=True)
    for r in rows:
        print(f"{r['layout']} {r['axis']} | {r['legs']} legs | {r['demand_from']} | force {r['design_force_kN']:.0f} of {r['rated_force_kN']:.0f} kN | "
              f"stroke {r['design_stroke_mm']:.0f} of {r['rated_stroke_mm']:.0f} mm | use {r['use']:.2f}")
    print("[OUTPUT]", write(rows, args.output))


if __name__ == "__main__":
    main()
