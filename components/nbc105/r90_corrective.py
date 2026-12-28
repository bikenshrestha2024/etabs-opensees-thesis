"""Fixed-dimension R90 alternatives. No changes to an active analysis or its reinforcement.
[REF docs/validation/R90_PLATE_REVIEW.md]
"""

import math

import numpy as np

from components.nbc105 import rc_section_design as rc
from components.nbc105 import reinforcement_design as rd
from components.nbc105.combination_checks import pier_uses


def roof_case(beam, schedule):
    """Two opposite straight cages. Clear the full projected hoop depth, not only the last bar centre.
    [REF NBC 105:2025 Annex A §§4.3,5.5–5.6, pp.67–70,78–80, Fig.5-1]
    """
    if not np.allclose(
        [beam["depth_m"], beam["thickness_m"], beam["span_m"]],
        [1.5, 0.6, 2.0],
        rtol=0,
        atol=1e-6,
    ):
        raise ValueError("Roof trial needs the retained R90 opening")
    db, count = 20, 32
    cover = rd.COVER["WALL"]
    trim = schedule["bar_mm"]
    # Assume trim continues past both jambs. Keep one more clear diameter to the diagonal cage.
    reserved = cover + 16 + 2 * schedule["face_layers"] * trim
    width = (600 - 2 * max(beam["wall_bar_face_mm"], cover + 16 + trim) - 25) / 2
    groups = rc.diagonal_groups(
        db,
        count,
        width_limit=width,
        depth=1500 - 2 * (reserved - cover),
        span=2000,
        fck=45,
        fy=500,
        steepest=10,
    )
    if not groups:
        raise ValueError("Roof diagonal cage does not fit the section")
    angle, across, deep, wide, high, ash, pitch, leg, sets = groups[0]
    length = rd.diagonal_anchorage_mm(45, db)
    # Check shear AND the equivalent shear from the moment, with axial action.
    shear = max(beam["design_shear_kN"], 2 * beam["M_kNm"] / beam["span_m"])
    need = float(
        rc.diagonal_steel_mm2(
            shear, beam["N_kN"], fy=500, angle_deg=math.degrees(angle)
        )
    )
    use = need / (count * rc.bar_area(db))
    margin = (
        750
        - 1000 * math.tan(angle)
        - length * math.sin(angle)
        - high / (2 * math.cos(angle))
        - reserved
    )
    seat = (
        min(beam["seat_lengths_mm"])
        - cover
        - 16
        - length * math.cos(angle)
        - high * math.sin(angle) / 2
    )
    return {
        "layout": schedule["layout"],
        "member": beam["beam"],
        "bars": count,
        "db_mm": db,
        "angle_deg": math.degrees(angle),
        "across": across,
        "deep": deep,
        "cage_width_mm": wide,
        "cage_depth_mm": high,
        "hoops": sets,
        "hoop_mm": 16,
        "pitch_mm": pitch,
        "leg_mm": leg,
        "ash_mm2": ash,
        "development_mm": length,
        "roof_margin_mm": margin,
        "seat_margin_mm": seat,
        "use": use,
        "result": "ENVELOPE ONLY"
        if min(margin, seat) >= 0 and use <= 1 and ash <= rc.bar_area(16)
        else "REVIEW",
    }


def practical_wall(row):
    """Exchange two D32 per twelve for D28 in mirrored positions, leaving the 0.2L zone fixed.
    [REF NBC 105:2025 Annex A §5.3(2–5), p.78]
    """
    zone, t, length = row["end_zone_mm"], row["thickness_mm"], row["length_mm"]
    groups = int(zone / 400)
    if (
        row["end_bars"] != [12 * groups, 32]
        or zone != 0.2 * length
        or t != 600
        or not groups
    ):
        raise ValueError("Unexpected end cage")
    edge = groups * (10 * rc.bar_area(32) + 2 * rc.bar_area(28))
    ratio = edge / (zone * t)
    steel = 2 * edge + row["web_ratio"] * t * (length - 2 * zone)
    strength = (0.4 * row["fck_MPa"] * (zone * t - edge) + 0.67 * rd.FY * edge) / 1000
    return dict(
        row, end_ratio=ratio, vertical_steel_mm2=steel, end_zone_strength_kN=strength
    )


def wall_trials(name, actions, design):
    """Evaluate the same proposal against every layout's own combinations.

    [REF docs/validation/R90_PLATE_REVIEW.md]
    """
    from components.nbc105.r90_beam_review import pier_shear

    for row in design["walls"]:
        if row["end_ratio"] <= 0.04:
            continue
        trial = practical_wall(row)
        places = [
            i
            for i, w in enumerate(actions.walls)
            if w["kind"] == "PIER" and w["member"] == row["pier"]
        ]
        if not places:
            raise ValueError("Missing pier cuts")
        uses = pier_uses(trial, actions, places)
        shear = list(
            pier_shear(name, actions, {"walls": [trial], "steel_fy_MPa": rd.FY})
        )
        hoop = trial["end_hoops"]
        steel = trial["vertical_steel_mm2"]
        ok = (
            np.isfinite(uses).all()
            and max(uses) <= 1
            and 0.008 <= trial["end_ratio"] <= 0.04
            and all(item["result"] == "CHECKED" for item in shear)
            and steel >= row["joint_steel_needed_mm2"]
            and trial["end_zone_strength_kN"] >= row["end_zone_push_kN"]
            and hoop
            and hoop["ash_provided_mm2"] >= hoop["ash_needed_mm2"]
            and hoop["spacing_mm"] <= min(100, 8 * 28, trial["end_zone_mm"] / 4)
        )
        groups = int(trial["end_zone_mm"] / 400)
        yield {
            "layout": name,
            "pier": row["pier"],
            "D32": groups * 10,
            "D28": groups * 2,
            "ratio_pct": trial["end_ratio"] * 100,
            "steel_mm2": steel,
            "joint_required_mm2": row["joint_steel_needed_mm2"],
            "capacity_kN": trial["end_zone_strength_kN"],
            "compression_kN": row["end_zone_push_kN"],
            "peak": float(max(uses)),
            "pair": actions.names[int(np.argmax(uses))],
            "result": "LINEAR SCREEN ONLY" if ok else "REVIEW",
        }


def joint_option(trial, design, joints):
    """NBC 105:2025 Annex A §§4.3,4.4.1.1–3, pp.67–72. No beneficial column shear.
    Bound developed tension by counting all side bars at both ends simultaneously.

    [REF docs/validation/R90_PLATE_REVIEW.md]
    """
    node, direction = trial["node"], trial["direction"]
    (saved,) = [
        row
        for row in design["joints"]
        if (row["node"], row["direction"]) == (node, direction)
    ]
    sides = joints[node]["XY".index(direction)]
    if len(sides) != 2 or not all(
        b["depth_mm"] == 1000 and b["side"] == [2, 16] for b in sides.values()
    ):
        raise ValueError("Review joint dimensions or developed bars")
    side = sum(2 * b["side"][0] * rc.bar_area(b["side"][1]) for b in sides.values())
    force = 1.25 * 500 / 1000
    tension = max(
        sum(
            rc.Face(*b["top" if k == sign else "bottom"]).area for k, b in sides.items()
        )
        for sign in (-1, 1)
    )
    retained = (
        max(0, (tension + side) * force - saved["joint_strength_kN"]) * 1000 / 500
    )
    alt = trial["required_mm2"] + 1.25 * side
    ties = math.floor(1000 / 75) * 8 * rc.bar_area(12)
    available = saved["joint_steel_provided_mm2"]
    if not math.isclose(available, 10 * 8 * rc.bar_area(10)):
        raise ValueError("Check existing confinement")
    return {
        "node": node,
        "direction": direction,
        "beams": " / ".join(sorted(b["beam"] for b in sides.values())),
        "saved_ratio": saved["ratio"],
        "saved_mm2": available,
        "retained_required_mm2": retained,
        "rejected_trial_face_mm2": trial["required_mm2"],
        "trial_incl_sides_mm2": alt,
        "legs": 8,
        "db_mm": 12,
        "pitch_mm": 75,
        "provided_mm2": ties,
        "result": "AREA ONLY"
        if saved["ratio"] >= saved["needed"] and ties >= max(available, alt, retained)
        else "REVIEW",
    }


def roof_trials(tables, design, actions, name):
    """Pair N, V and M at the same face and in the same combination using the shared design function.

    [REF docs/validation/R90_PLATE_REVIEW.md]
    """
    headers = {b["beam"]: b for b in design["coupling_beams"]}
    for row in tables["Schedule"]:
        if row["layout"] != name:
            continue
        beam = headers[row["member"]]
        if not math.isclose(beam["z_m"], 93.5):
            continue
        option = roof_case(beam, row)
        (i,) = [i for i, w in enumerate(actions.walls) if w["member"] == row["member"]]
        total = np.abs(actions.wall_g[:, i]) + np.abs(actions.wall_e[:, i])
        shear, axial = rd.diagonal_forces(total, beam["span_m"])
        use = rc.diagonal_steel_mm2(
            shear, axial, fy=500, angle_deg=option["angle_deg"]
        ) / (option["bars"] * rc.bar_area(option["db_mm"]))
        if not np.isfinite(use).all():
            raise ValueError("Invalid paired roof forces")
        case, face = np.unravel_index(use.argmax(), use.shape)
        option.update(
            paired_use=float(use.max()),
            pair=actions.names[case],
            face=("LEFT", "RIGHT")[face],
        )
        if option["paired_use"] > 1:
            option["result"] = "REVIEW"
        tables["Roof_option"].append(option)


def details(tables, design, payload):
    """Keep original trial failures visible. Never combine unrelated capacity and interaction trials.

    [REF docs/validation/R90_PLATE_REVIEW.md]
    """
    joints = rd._joints(payload, design["beams"])
    for trial in tables["Joint_detail"]:
        if trial["steel_screen"] != "REVIEW":
            continue
        tables["Joint_option"].append(joint_option(trial, design, joints))
    for trial in tables["Beam_detail"]:
        if trial["capacity_shear"] != "FLAG":
            continue
        # Increased end moments can exceed the concrete shear ceiling. More stirrups cannot cure this.
        zones = [b for b in design["beams"] if b["beam"] == str(trial["member"])]
        if not zones:
            raise ValueError("Missing retained beam")
        saved = max(zones, key=lambda b: b["hoops"]["use"])
        ok = all(
            not b["hoops"]["reason"]
            and b["hoops"]["use"] <= 1
            and b["hoops"]["stress_MPa"] <= b["hoops"]["stress_limit_MPa"]
            for b in zones
        )
        tables["Beam_decision"].append(
            {
                "layout": trial["layout"],
                "member": trial["member"],
                "trial_MPa": trial["stress_MPa"],
                "limit_MPa": trial["limit_MPa"],
                "retained_peak_MPa": max(b["hoops"]["stress_MPa"] for b in zones),
                "retained_hoop_use": saved["hoops"]["use"],
                "decision": "REJECT TRIAL / RETAIN RC" if ok else "REVIEW BOTH",
                "annex_B": "Separate interaction check remains",
            }
        )
