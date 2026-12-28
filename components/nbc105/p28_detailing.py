"""P28 detail schedules keyed by member. [REF docs/validation/P28_DETAIL.md]"""

import json
from ast import literal_eval
from math import ceil, isclose, pi, sqrt

from components.nbc105 import rc_section_design as rc
from components.nbc105.p28_linear import NAMES, SLAB_MM, require, rows, save, schedule
from components.nbc105.reinforcement_design import diagonal_anchorage_mm
from components.ui.p28_anchorage import roof_trial


def special(gross, core, h, small, db, tie, pitch):
    """NBC 105:2025 Annex A 4.3.3, pp.68–69. One bar and actual outer link dimension. [REF docs/source/components/nbc105/p28_detailing.py.md]"""
    require(
        gross > core > 0 and min(h, small, db, tie, pitch) > 0,
        "invalid confining dimensions",
    )
    need = rc.link_area(pitch, h, gross, core, 45, 500)
    maximum = min(small / 4, 8 * db, 100)
    use = need / rc.bar_area(tie)
    return {
        "h_mm": h,
        "tie_mm": tie,
        "pitch_mm": pitch,
        "pitch_max_mm": maximum,
        "Ash_req_mm2": need,
        "Ash_one_bar_mm2": rc.bar_area(tie),
        "Ash_use": use,
        "hook_tail_mm": max(65, 6 * tie),
        "local_limits": h <= 300 and pitch <= maximum and use <= 1.0,
    }


def beam(r):
    """Close hoops and bar rules of one beam zone. [REF docs/source/components/nbc105/p28_detailing.py.md]"""
    top, bottom = (json.loads(r[k]) for k in ("top", "bottom"))
    tie = float(r["db_mm"])
    db = min(top[1], bottom[1])
    # Adopt close links throughout to eliminate overlap of the end zones.
    pitch = min(100, float(r["pitch_mm"]))
    areas = [v[0] * rc.bar_area(v[1]) for v in (top, bottom)]
    # Match the project face design basis b*d, including the 41 mm edge allowance.
    depths = [rc.effective_depth(1000, rc.Face(*v), 41.0) for v in (top, bottom)]
    ratios = [area / (480 * d) for area, d in zip(areas, depths, strict=True)]
    rho = min(ratios)
    ratio = max(ratios)
    min_rho = 0.24 * sqrt(45) / 500
    ok = (
        min(top[0], bottom[0]) >= 2
        and db >= 12
        and rho >= min_rho
        and ratio <= 0.025
        and (r["zone"] == "MIDDLE" or 2 * areas[1] >= areas[0])
    )
    return {
        "beam": r["beam"],
        "zone": r["zone"],
        "level": round(float(r["z_m"]) / 3.8),
        "top": r["top"],
        "bottom": r["bottom"],
        "top_d_mm": depths[0],
        "bottom_d_mm": depths[1],
        "gross_min_comparator": min(areas) / 480000,
        "rho_min": rho,
        "rho_max": ratio,
        "minimum_required": min_rho,
        "face_limits": ok,
        "legs": r["legs"],
        "tie_mm": tie,
        "trial_pitch_mm": r["pitch_mm"],
        "close_option_mm": pitch,
        "first_link_max_mm": 50,
        "tail_mm": max(65, 6 * tie),
        "straight_Ld_mm": 36 * max(top[1], bottom[1]),
        "stub_mm": r["stub_mm"],
        "beam_use": r["paired_use"],
        "shear_torsion_use": r["hoop_use"],
        "governing": r["governing"],
        "status": r["status"] or "FIT REVIEW",
    }


def column(r):
    """Bars and hoops of one column. [REF docs/source/components/nbc105/p28_detailing.py.md]"""
    b = float(r["size_mm"])
    db = float(r["bar_mm"])
    h = literal_eval(r["hoops"])
    # Full height instead of taking credit for the ordinary middle spacing.
    check = special(
        b * b, (b - 80) ** 2, h["link_mm"], b, db, h["hoop_mm"], h["spacing_mm"]
    )
    ratio = float(r["steel_ratio"])
    return {
        "column": r["column"],
        "level": r["storey"],
        "square_mm": b,
        "bars": r["bars"],
        "longitudinal_mm": db,
        "bundle": r["bundle"],
        "corner_extras": r["corner_bars"],
        "ratio": ratio,
        "longitudinal_limits": 0.01 <= ratio <= 0.04
        and db >= 12
        and int(r["bars"]) >= 8,
        "end_length_min_mm": max(b, 3800 / 6, 450),
        "extent": "FULL STOREY + JOINT",
        "foundation_extension_mm": 300 if int(r["storey"]) == 1 else 0,
        "legs": h["legs"],
        "longitudinal_Ld_mm": 36 * db,
        **check,
    }


def wall(name, r):
    """Split closed loops around each leaf. No transverse bar passes through the web. [REF docs/source/components/nbc105/p28_detailing.py.md]"""
    zone = r["end_zone_mm"]
    count, db = r["end_bars"]
    require(
        isclose(zone, 0.2 * r["length_mm"])
        and count >= 6
        and count % 2 == 0
        and r["thickness_mm"] == 600
        and r["plate_mm"] == 28,
        "wall geometry",
    )
    leaf = 286
    core = (zone - 80) * (leaf - 80)
    tie = 16
    # Two rows of vertical bars per leaf at each end. Subdivide the long direction with overlapping ties.
    n = ceil(count / 4)
    step = (zone - 80 - 2 * tie - db) / (n - 1)
    require(step > db, "overlapping boundary bars")
    steps = int((300 - 2 * tie - db) // step)
    require(steps >= 1, "boundary cross tie required")
    h = max(leaf - 80, steps * step + 2 * tie + db)
    for spacing in (70, 65, 60, 55, 50, 45, 40):
        check = special(zone * leaf, core, h, min(zone, leaf), db, tie, spacing)
        if check["local_limits"]:
            break
    ratio = count * rc.bar_area(db) / (zone * 2 * leaf)
    return {
        "layout": name,
        "pier": r["pier"],
        "base_m": r["z_m"],
        "length_mm": r["length_mm"],
        "zone_mm": zone,
        "L_t": r["length_mm"] / 600,
        "short": r["length_mm"] < 2400,
        "per_leaf_per_end": count // 2,
        "bar_mm": db,
        "per_row": f"{n} + {count // 2 - n}",
        "clear_along_mm": step - db,
        "clear_across_mm": leaf - 80 - 2 * tie - 2 * db,
        "subdivisions": ceil((n - 1) / steps),
        "gross_end_ratio": r["end_ratio"],
        "net_RC_ratio": ratio,
        "guidance_over_4pct": ratio > 0.04,
        "net_ratio_limits": 0.008 <= ratio <= 0.06,
        "web_vertical": r["web_bars"],
        "web_horizontal": r["horizontal_bars"],
        "edge_MPa": r["edge_stress_MPa"],
        "full_height_each_end": True,
        "interface": "OPEN - studs, web bars, hooks and diagonal crossings",
        **check,
    }


def coupling(name, current):
    """Diagonal bars of one coupling beam, with the revised roof detail. [REF docs/source/components/nbc105/p28_detailing.py.md]"""
    roof = current["z_m"] > 93
    r = roof_trial(current) if roof else current
    count, db = r["diagonal_bars"]
    tie, s, sets = r["diagonal_hoops_mm"]
    w, h = r["diagonal_cage_mm"]
    cols = r["diagonal_columns"]
    require(count % cols == 0, "diagonal rows")
    leg = max(
        w, h if sets == 1 else (count // cols // 2) * (db + max(25, db)) + 2 * tie + db
    )
    check = special((w + 80) * (h + 80), w * h, leg, min(w, h) + 80, db, tie, s)
    ld = diagonal_anchorage_mm(45, db)
    margin = min(r["seat_lengths_mm"]) - ld - 40 - tie - db / 2
    return {
        "layout": name,
        "beam": r["beam"],
        "z_m": r["z_m"],
        "diagonal_required": r["diagonals_required"],
        "roof_proposal": roof,
        "count_each": count,
        "bar_mm": db,
        "angle_deg": r["diagonal_angle_deg"],
        "columns": cols,
        "rows": count // cols,
        "cage_width_mm": w,
        "cage_height_mm": h,
        "overlapping_links": sets,
        "required_1p5Ld_mm": ld,
        "straight_seat_margin_mm": margin,
        "seat_length_ok": margin >= 0,
        "interface": "OPEN - check actual cage and wall coordinates",
        **check,
    }


def build(root, out):
    """Write the bar and hoop schedules of all members. [REF docs/source/components/nbc105/p28_detailing.py.md]"""
    out.mkdir(exist_ok=True, parents=True)
    beams = [beam(r) for r in rows(out.parent / "Beam/Reserve_Beams.csv")]
    cols = [column(r) for r in rows(out.parent / "Beam/Reserve_Columns.csv")]
    require(
        len(beams) == len({(r["beam"], r["zone"]) for r in beams}) == 1750
        and len(cols) == 450,
        "frame coverage",
    )
    # Face continuity relative to the larger top support requirement at the two ends.
    ends = {}

    def area(text):
        n, d, _ = json.loads(text)
        return n * pi * d * d / 4

    for r in beams:
        if r["zone"] != "MIDDLE":
            ends[r["beam"]] = max(ends.get(r["beam"], 0), area(r["top"]))
    for r in beams:
        r["quarter_continuity"] = (
            min(area(r["top"]), area(r["bottom"])) >= 0.25 * ends[r["beam"]]
        )
    walls = []
    coupled = []
    layouts = []
    assignments = []
    faces = []
    changed = size_trials(out, beams)
    for n in NAMES:
        case, d, meta = schedule(root, n)
        faces.extend(clear_spans(n, case.payload, changed))
        require(
            d["steel_fy_MPa"] == 500
            and all(
                v["fck_MPa"] == 45
                for kind in ("beams", "columns", "coupling_beams", "walls")
                for v in d[kind]
            ),
            "unknown materials",
        )
        require(
            {(str(r["beam"]), r["zone"]) for r in d["beams"]}
            == {(r["beam"], r["zone"]) for r in beams}
            and {str(r["column"]) for r in d["columns"]} == {r["column"] for r in cols},
            "schedule ID drift",
        )
        wall_rows = [wall(n, r) for r in d["walls"]]
        cb = [coupling(n, r) for r in d["coupling_beams"]]
        walls.extend(wall_rows)
        coupled.extend(cb)
        layouts.append(
            {
                "layout": n,
                "beam_mm": "480 x 1000",
                "column_mm": "1100 or 1250 square",
                "slab_mm": SLAB_MM,
                "wall_mm": 600,
                "plate_mm": 28,
                "RC_leaf_mm": 286,
                "coupling_mm": "600 x 1500",
                "openings_mm": 2000,
                "steel_legs": meta["steel"],
                "FVD": meta["dampers"],
                "Cd": 5200 if meta["dampers"] else "",
                "alpha": 0.4 if meta["dampers"] else "",
                "RC": "M45 / Fe500",
                "short_piers": sum(v["short"] for v in wall_rows),
                "above_guidance": sum(v["guidance_over_4pct"] for v in wall_rows),
                "boundary_flags": sum(
                    not v["local_limits"] or not v["net_ratio_limits"]
                    for v in wall_rows
                ),
                "diagonal_flags": sum(
                    not v["local_limits"] or not v["seat_length_ok"] for v in cb
                ),
                "model": case.model_sha256,
                "design": meta["design"],
            }
        )
        for r in d["braces"]:
            assignments.append(
                {
                    "layout": n,
                    "member": r["brace"],
                    "z_m": r["z_m"],
                    "reference": r["section"],
                    "candidate": "CHS 323.9 x 35 feasibility only",
                }
            )
    for file, data in (
        ("Layouts", layouts),
        ("Beams", beams),
        ("Columns", cols),
        ("Boundary", walls),
        ("Diagonals", coupled),
        ("Steel", assignments),
    ):
        save(out / (file + ".csv"), data)
    if faces:
        save(out / "Spans.csv", faces)
    return layouts


def size_trials(out, beams):
    """Retain the 480 mm width. Only vary depth at members flagged in saved windows. [REF docs/source/components/nbc105/p28_detailing.py.md]"""
    from collections import defaultdict

    import numpy as np

    from components.nbc105.p28_window_check import utilization

    samples = defaultdict(list)
    for r in rows(out.parent / "Window/Beam.csv"):
        samples[r["beam"], r["zone"]].append(
            (float(r["upper_V_kN"]), abs(float(r["upper_T_kNm"])))
        )
    options = {(r["beam"], r["zone"]): r for r in rows(out.parent / "Window/Hoops.csv")}
    require(
        set(samples) == {(r["beam"], r["zone"]) for r in beams},
        "incomplete window coverage",
    )
    members = {k[0] for k in options}
    report = []
    for r in beams:
        if r["beam"] not in members:
            continue
        k = r["beam"], r["zone"]
        trial = options.get(k)
        db = float(trial["db_mm"] if trial else r["tie_mm"])
        legs = float(trial["legs"] if trial else r["legs"])
        pitch = min(float(trial["pitch_mm"]) if trial else 100, r["close_option_mm"])
        v, t = np.array(samples[k]).T
        for depth in (1000, 1100, 1150, 1200, 1250):
            data = {
                "width_mm": 480,
                "depth_mm": depth,
                "fck_MPa": 45,
                "hoops": {"hoop_mm": db, "spacing_mm": pitch, "legs": legs},
                "top": json.loads(r["top"]),
                "bottom": json.loads(r["bottom"]),
            }
            use = float(utilization(data, v, t).max())
            short = max(
                0,
                max(
                    480 * (r[side + "_d_mm"] + depth - 1000) * r["minimum_required"]
                    - rc.Face(*data[side]).area
                    for side in ("top", "bottom")
                ),
            )
            report.append(
                {
                    "beam": k[0],
                    "zone": k[1],
                    "depth_mm": depth,
                    "legs": legs,
                    "db_mm": db,
                    "pitch_mm": pitch,
                    "upper_use": use,
                    "missing_min_area_mm2": short,
                    "added_gross_kN_m": 0.48 * (depth - 1000) * 0.025,
                    "status": "FROZEN ACTIONS ONLY",
                }
            )
    if report:
        save(out / "Depth.csv", report)
        high = {
            v["beam"] for v in report if v["depth_mm"] == 1000 and v["upper_use"] > 1
        }
        candidate = [
            v for v in report if v["depth_mm"] == (1200 if v["beam"] in high else 1000)
        ]
        save(out / "Selective.csv", candidate)
        return high
    return set()


def clear_spans(layout, payload, changed):
    """§4.1.1(c), base face allowance. Wall ends reserve half the full thickness. [REF docs/source/components/nbc105/p28_detailing.py.md]"""
    from components.nbc105.reinforcement_design import beam_zones

    walls = {}
    for p in payload["shells"]:
        if p["category"] == "SHEAR WALL":
            for t in p["nodes"]:
                walls[t] = max(walls.get(t, 0), p["properties"]["thickness"] / 2)
    group = [r for r in beam_zones(payload) if r["beam"] in changed]
    require(len(group) == len(changed), "unknown beam")
    for r in group:
        i, j = [payload["frames"][r["segments"][k]]["nodes"][k] for k in (0, -1)]
        x, y, z = payload["nodes"][str(i)]
        ends = [
            max(h, walls.get(t, 0))
            for h, t in zip(r["half_width_m"], (i, j), strict=True)
        ]
        clear = 1000 * (r["end_m"] - r["start_m"] - sum(ends))
        known = min(ends) > 0
        yield {
            "layout": layout,
            "beam": r["beam"],
            "i": i,
            "j": j,
            "x_i_m": x,
            "y_i_m": y,
            "z_m": z,
            "start_deduction_mm": 1000 * ends[0],
            "end_deduction_mm": 1000 * ends[1],
            "clear_mm": clear if known else "",
            "quarter_mm": clear / 4 if known else "",
            "depth_mm": 1200,
            "depth_limit": clear >= 4800 if known else "UNKNOWN",
            "remarks": "Check real wall return, embedment and collector faces before sizing.",
        }
