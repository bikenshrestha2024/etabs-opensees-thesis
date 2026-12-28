"""Trial common bars on the plated elastic envelope. Does not edit retained or nonlinear inputs.
[REF docs/validation/P25.md, NBC 105:2025 Annex A §§4–5]
"""

import json
import math

import numpy as np

from components.nbc105 import combination_checks as cc
from components.nbc105 import common_design
from components.nbc105 import rc_section_design as rc
from components.nbc105 import reinforcement_design as rd
from components.nbc105.p25 import require, sha256_file
from components.nbc105.r90_beam_review import pier_shear
from components.nbc105.r90_plate_detail import cage, roof_split


def compare_source(case, spec):
    """Compare each source node with the sibling P25 export if available, without reading active jobs. [REF docs/source/components/nbc105/p25_schedule.py.md]"""
    name = case.root.name
    root = case.root.parent
    other = (
        root.with_name(root.name + "_P25")
        / name
        / "OpenSees_Complete_Model_Data_V118.json"
    )
    row = {
        "layout": name,
        "sha256": "",
        "plated_panels": "",
        "nodes_match": "",
        "frame_map_match": "",
        "wall_map_match": "",
        "largest_mass_delta_t": "",
        "largest_self_weight_delta_kN": "",
        "status": "No P25 sibling",
    }
    if not other.is_file():
        return row
    y = json.loads(other.read_bytes())
    x = case.payload
    expected = {str(n): v for n, v in spec["delta_kN"].items()}

    def residual(a, b, scale):
        return max(
            abs(b.get(n, 0) - a.get(n, 0) - expected.get(n, 0) / scale)
            for n in set(a) | set(b) | set(expected)
        )

    def weight(m):
        return {n: -w[2] for n, w in m["unfactored_patterns"]["Self Weight"].items()}

    def frame(m):
        return [
            (
                f["nodes"],
                f["category"],
                f["physical_width_m"],
                f["physical_depth_m"],
                f["properties"].get("A"),
            )
            for f in m["frames"]
        ]

    def panels(m):
        return [
            (f["nodes"], f["object"], f["category"], f["properties"]["thickness"])
            for f in m["shells"]
        ]

    masses = residual(x["nodal_mass"], y["nodal_mass"], 9.81)
    loads = residual(weight(x), weight(y), 1.0)
    plated = [q for q in y["shells"] if q["properties"].get("steel_plate_m")]
    same = (
        panels(x) == panels(y)
        and len(plated) == 3200
        and all(
            q["properties"]["steel_plate_m"] == 0.025
            and q["category"] == "SHEAR WALL"
            and all(str(n) in expected for n in q["nodes"])
            for q in plated
        )
    )
    nodes = x["nodes"] == y["nodes"]
    frames = frame(x) == frame(y)
    return dict(
        row,
        sha256=sha256_file(other),
        plated_panels=len(plated),
        nodes_match=nodes,
        frame_map_match=frames,
        wall_map_match=same,
        largest_mass_delta_t=masses,
        largest_self_weight_delta_kN=loads,
        status="SOURCE MATCH"
        if nodes and frames and same and max(masses, loads) < 1e-7
        else "REVIEW",
    )


def gross_web_floor(row):
    """NBC Annex A 5.1(4) gross mesh floor with 5.2 shear evaluated on net RC. [REF docs/source/components/nbc105/p25_schedule.py.md]"""
    from components.nbc105.annex_a_rc_detailing import WALL_WEB_MIN_RATIO

    if row["required_mm2"] is None:
        return row
    floor = WALL_WEB_MIN_RATIO * 600 * row["spacing_mm"]
    result = dict(row, required_mm2=max(floor, row["required_mm2"]))
    if row["provided_mm2"] < floor and row["result"] == "CHECKED":
        result["result"] = "MESH REVIEW"
    return result


def net_wall(w):
    """Net RC section sensitivity. Preserve web steel and recheck mixed boundary on net area.
    [REF NBC 105:2025 Annex A §§5.1–5.3, pp. 76–78]
    """
    z = w["end_zone_mm"]
    require(
        w["thickness_mm"] == 600 and w["fck_MPa"] == 45 and z in (400, 800, 1200),
        "invalid R90 pier",
    )
    net = 575
    count, db = w["end_bars"]
    k = int(z / 400)
    if db == 32 and count == 12 * k:
        # Symmetric substitution. A 10 + 2 mix is below 4% gross but above 4% on net area.
        bars = [(8 * k, 32), (4 * k, 28)]
    else:
        require(db == 16 and count == 18 * k, "unexpected boundary steel")
        bars = [(count, db)]
    area = sum(q * rc.bar_area(d) for q, d in bars)
    ratio = area / (net * z)
    vertical = 2 * area + w["web_ratio"] * 600 * (w["length_mm"] - 2 * z)
    strength = (0.4 * w["fck_MPa"] * (net * z - area) + 0.67 * rd.FY * area) / 1000
    return dict(
        w,
        thickness_mm=net,
        web_ratio=w["web_ratio"] * 600 / net,
        end_ratio=ratio,
        end_schedule=" + ".join(f"{c:g}D{d:g}" for c, d in bars),
        vertical_steel_mm2=vertical,
        end_zone_strength_kN=strength,
    )


def revise_header(row):
    """Coupling beam row with the angle and area of the proposed diagonals. [REF docs/source/components/nbc105/p25_schedule.py.md]"""
    c = roof_split() if math.isclose(row["z_m"], 93.5) else cage(False)
    return dict(
        row,
        diagonal_angle_deg=c["angle_deg"],
        diagonal_provided_mm2=c["diagonal_count"] * rc.bar_area(c["db_mm"]),
    )


def revised(tables, parts, designs):
    """Design once across seven layouts. Recheck each individually against its own action pairs. [REF docs/source/components/nbc105/p25_schedule.py.md]"""
    from copy import copy

    from components.model.core_review import adjacent_capacity, brace_neighbours

    combined, place = common_design.combine(parts)
    require(
        len(combined.names) == 175 and not combined.adjacent,
        "separate Annex B from common design",
    )
    payload = parts["M0"].payload
    minimum_faces = {
        (b["beam"], b["zone"]): tuple(
            rc.Face(*b[key]).area for key in ("top", "bottom")
        )
        for b in designs["M0"]["beams"]
    }
    beams = rd.design_beams(payload, combined, place, minimum_faces=minimum_faces)
    columns, joints = rd.design_columns(
        payload,
        combined,
        place,
        beams,
        fixed_cages={c["segment"]: c for c in designs["M0"]["columns"]},
    )
    require(
        (len(beams), len(columns), len(joints)) == (1750, 450, 900),
        "partial frame design",
    )
    tables["Proposed_beams"] = beams
    tables["Proposed_columns"] = columns
    tables["Proposed_joints"] = joints
    for name, part in parts.items():
        old = designs[name]
        design = dict(
            old,
            beams=beams,
            columns=columns,
            walls=[net_wall(w) for w in old["walls"]],
            coupling_beams=[revise_header(w) for w in old["coupling_beams"]],
        )
        a = part.actions
        checks = cc.member_uses(part.payload, design, a, part.place)
        for key, (members, values) in checks.items():
            require(
                values.shape == (len(members), 25) and np.isfinite(values).all(),
                "missing revised demand " + key,
            )
        for row in cc.table(part.payload, design, a, part.place, state="", uses=checks):
            pair = row["case"]
            row["state"] = "SLS" if "_SLS_" in pair else "ULS"
            method = "Gravity" if pair == "ULS_GRAVITY" else pair.split("_")[0]
            tables["Proposed_checks"].append(dict(layout=name, method=method, **row))
        from components.nbc105.r90_checks import shear_rows

        tables["Proposed_IS"].extend(
            shear_rows(name, a, design["coupling_beams"], excluded_mm=25)
        )
        tables["Proposed_net_shear"].extend(
            gross_web_floor(row) for row in pier_shear(name, a, design)
        )
        walls, values = checks["walls"]
        for w, force in zip(walls, values, strict=True):
            ratio = w["end_ratio"]
            vertical = w["vertical_steel_mm2"]
            tables["Proposed_boundary"].append(
                {
                    "layout": name,
                    "pier": w["pier"],
                    "bars": w["end_schedule"],
                    "net_mm": 575,
                    "end_ratio_pct": 100 * ratio,
                    "vertical_mm2": vertical,
                    "previous_joint_need_mm2": w["joint_steel_needed_mm2"],
                    "use": float(max(force)),
                    "ratio_and_steel_ok": 0.008 <= ratio <= 0.04
                    and vertical >= w["joint_steel_needed_mm2"],
                }
            )
        if not old["braces"]:
            continue
        for method in ("ESM", "MRSM"):
            # Same ULS pairs as the original adjacent-member comparison. No amplification in the other rows.
            chosen = [
                k
                for k, key in enumerate(a.names)
                if key == "ULS_GRAVITY" or key.startswith(method + "_ULS_")
            ]
            require(len(chosen) == 9, "incomplete Annex B comparison")
            act = copy(a)
            act.names = [a.names[i] for i in chosen]
            act.signed = [a.signed[i] for i in chosen]
            for field in ("frame_g", "frame_e", "wall_g", "wall_e"):
                setattr(act, field, getattr(a, field)[chosen])
            neighbours = brace_neighbours(name, method, part.payload, act)
            tables["Proposed_Annex_B"].extend(
                adjacent_capacity(name, method, part.payload, act, design, neighbours)
            )
