"""CHS406 net M45 coupling diagonals, signed face checks and P28 coordination.
[REF docs/validation/CHS406_ANCHORS.md]
"""

from __future__ import annotations

import math
from pathlib import Path

from components.nbc105 import chs457_coupling as cb
from components.nbc105 import chs457_coupling_bars as bars
from components.nbc105 import rc_section_design as rc
from components.nbc105 import reinforcement_design as rd
from components.nbc105.p28_linear import NAMES, require, rows, save

# At each diagonal, one column of bars in each concrete leaf.
# Rows, diameter, angle, two offsets measured from the nearest outside face.
_MARKS = {
    "CB1": (9, 32, 21.0, 111, 175),
    "CB2": (10, 25, 23.0, 117.5, 167.5),
    "CBR": (12, 25, 9.6, 117.5, 167.5),
}
_TITLES = ("Schedule", "Checks", "Interfaces", "Paths", "Summary")


def _detail(r):
    level = bars._level(r)
    require(
        1 <= level <= 25
        and r["wall_line"] in ("X6", "X12")
        and r["opening_m"] in ([8, 10], [14, 16])
        and r["wall_plate_mm"] == 28
        and r["span_m"] == 2
        and math.isclose(r["depth_m"], 1.5)
        and r["thickness_m"] == 0.6
        and math.isclose(1000 * r["z_m"] + 1500, 3800 * level),
        "P28 geometry changed",
    )
    mark = "CB1" if level <= 10 else "CB2" if level < 25 else "CBR"
    deep, d, angle, a, b = _MARKS[mark]
    t = math.radians(angle)
    target = max(d, 25)
    pitch = d + target
    w = 600 - a - b + d + 32
    h = 32 + d + (deep - 1) * pitch
    anchor = rd.diagonal_anchorage_mm(45, d)
    x = anchor * math.cos(t)
    face = 750 - 1000 * math.tan(t) - h / (2 * math.cos(t))
    # Include fictitious outer links on extension for the gross cover screen only.
    half = 750 - face + anchor * math.sin(t)
    z = level * 3800 - 750
    skin = face + 94 * math.tan(t) - 52
    back = 2000 - x - h / 2 * math.sin(t)
    area = 2 * deep * rc.bar_area(d)
    ref = math.radians(r["diagonal_angle_deg"])
    shear = area * math.sin(t) / (r["diagonal_provided_mm2"] * math.sin(ref))
    axial = area * math.cos(t) / (r["diagonal_provided_mm2"] * math.cos(ref))
    require(min(shear, axial) >= 1, "loss of projected strength")
    # Same Annex A §4.3 gross/core proxy as the source. Split width restraint
    # would be needed. Even the area proxy says nothing about actual hoop fit.
    leg = max(w / 2 + 16, 32 + d + 3 * pitch)
    ash = rc.link_area(50, leg, (w + 80) * (h + 80), w * h, 45, 500)
    require(
        math.isclose(anchor, 54 * d)
        and leg <= 300
        and 50 <= min(100, 8 * d, (w + 80) / 4, (h + 80) / 4)
        and ash <= rc.bar_area(16)
        and b - a >= pitch,
        "link or bar dimensions",
    )
    # A transverse leg of one diagonal crosses the inner bar line of the
    # other. Its centre advances normal to that line by ds sin(2 theta).
    # Even one such bar excludes an interval of longitudinal link stations.
    exclusion = (d + 16) / math.sin(2 * t)
    return {
        "member": r["beam"],
        "storey": level,
        "mark": mark,
        "each_diagonal_bars": 2 * deep,
        "db_mm": d,
        "across": 2,
        "deep": deep,
        "pitch_mm": pitch,
        "angle_deg": angle,
        "provided_mm2": area,
        "outer_lane_mm": a,
        "inner_lane_mm": b,
        "width_mm": w,
        "height_mm": h,
        "hoop_mm": 16,
        "spacing_mm": 50,
        "sets": math.ceil((deep - 1) / 3),
        "max_leg_mm": leg,
        "ash_mm2": ash,
        "hoop_area_mm2": rc.bar_area(16),
        "Ld_mm": 36 * d,
        "anchor_each_end_mm": anchor,
        "plate_gap_mm": 286 - b - d / 2,
        "face_cover_mm": face,
        "roof_clear_mm": 95000 - z - half,
        "base_clear_mm": z - half,
        "return_clear_mm": back,
        "half_envelope_mm": half,
        "skin_tie_clear_mm": skin,
        "side_skin_main_gap_mm": a - d / 2 - 64,
        "side_skin_link_gap_mm": a - d / 2 - 16 - 64,
        "crossover_main_gap_mm": b - a - d,
        "fig_5_1_half_width_mm": 300,
        "bar_centre_width_mm": 600 - a - b,
        "fig_5_1_width_ok": w >= 300,
        "projected_shear_ratio": shear,
        "projected_axial_ratio": axial,
        "gross_envelope_ok": min(face, 95000 - z - half, z - half, back, a - d / 2 - 16)
        >= 40
        and half <= 1875
        and min(skin, 286 - b - d / 2, b - a - d) >= target,
        "crossover_exclusion_mm": exclusion,
        "straight_hoop_path_ok": exclusion <= 50,
        "single_bar_excludes_100mm_pitch": exclusion > 100,
        "diagonal_volume_m3": 4
        * deep
        * rc.bar_area(d)
        * (2000 / math.cos(t) + 2 * anchor)
        * 1e-9,
        "release": "OPEN",
    }


def _paths(r, detail):
    t = math.radians(detail["angle_deg"])
    xc = 1000 * (r["opening_m"][0] + 1)
    yc = 1000 * int(r["wall_line"][1:])
    zc = 3800 * detail["storey"] - 750
    dx = 1000 + detail["anchor_each_end_mm"] * math.cos(t)
    dz = dx * math.tan(t)
    a, b = detail["outer_lane_mm"], detail["inner_lane_mm"]
    for sign, lanes in ((1, (a, 600 - b)), (-1, (b, 600 - a))):
        for lane, y in enumerate(lanes, 1):
            for j in range(detail["deep"]):
                z = zc + (j - (detail["deep"] - 1) / 2) * detail["pitch_mm"] / math.cos(
                    t
                )
                yield {
                    "member": r["beam"],
                    "mark": detail["mark"],
                    "storey": detail["storey"],
                    "diagonal": sign,
                    "lane": lane,
                    "row": j + 1,
                    "db_mm": detail["db_mm"],
                    "x1_mm": xc - dx,
                    "x2_mm": xc + dx,
                    "y_mm": yc + y - 300,
                    "z1_mm": z - sign * dz,
                    "z2_mm": z + sign * dz,
                    "release": "OPEN",
                }


def _interface(detail, wall, face, ntrim, trim_pitch):
    a, b = detail["outer_lane_mm"], detail["inner_lane_mm"]
    d = detail["db_mm"]
    ed, extra, wd = (int(wall[k]) for k in ("end_mm", "extra_mm", "web_mm"))
    off = float(wall["end_offset_mm"])
    zone = int(wall["zone_mm"])
    far = detail["anchor_each_end_mm"] * math.cos(math.radians(detail["angle_deg"]))
    require(
        off == 40 + int(wall["hoop_mm"]) + ed / 2
        and zone * 5 == int(wall["length_mm"])
        and int(wall["extra_each_end"]) == (4 if extra else 0)
        and far >= zone + max(50, int(wall["spacing_mm"]) / 2)
        and 0 < ntrim
        and trim_pitch >= 50
        and zone + 100 + trim_pitch * (ntrim - 1) <= int(wall["length_mm"]) - zone
        and int(wall["horizontal_mm"]) == 20,
        "unexpected end/trim geometry",
    )

    def gap(y, diam):
        return min(abs(a - y), abs(b - y)) - (d + diam) / 2

    end = min(gap(off, ed), gap(286 - off, ed))
    if extra:
        end = min(end, gap(143, extra))
    # Reserve 40 mm cover plus the D20 horizontal curtain. Orthogonal
    # wall bars can touch at the crossing. No such credit at the diagonals.
    web_axis = max(70, 60 + wd / 2)
    web = gap(web_axis, wd)
    trim = gap(233, 25)
    trial = min(end, web, trim)
    target = max(25, d, ed, wd, extra)
    # A full-width hoop cannot follow the main bars through the wall. Keep
    # the original leaf-width check visible even for interleaved diagonals.
    lane = 286 - 2 * off - ed
    available = (lane - extra) / 2 if extra else lane
    return {
        "member": detail["member"],
        "storey": detail["storey"],
        "face": face,
        "wall": wall["pier"],
        "wall_storey": int(wall["storey"]),
        "outer_end_mm": off,
        "inner_end_mm": 286 - off,
        "end_db_mm": ed,
        "extra_db_mm": extra,
        "web_db_mm": wd,
        "vertical_trim_each_face": ntrim,
        "trim_pitch_mm": trim_pitch,
        "existing_web_mm": 100,
        "existing_trim_mm": 186,
        "trial_web_mm": web_axis,
        "trial_trim_mm": 233,
        "existing_vertical_gap_mm": min(end, gap(100, wd), gap(186, 25)),
        "end_gap_mm": end,
        "web_gap_mm": web,
        "trim_gap_mm": trim,
        "trial_vertical_gap_mm": trial,
        "target_mm": target,
        "target_ok": trial >= target,
        # Optimistic bound with no supplemental bars. The two crossing
        # lanes between wall rows must also clear each other by the target.
        "minimum_two_lane_deficit_mm": 2 * d + 3 * target - lane,
        "plate_hoop_gap_mm": 286 - detail["width_mm"],
        "intact_hoop_lane_deficit_mm": detail["width_mm"] + 2 * target - available,
        "release": "OPEN",
    }


def _jambs(study, schedule):
    openings = rows(study / "WallBars" / "Openings.csv")
    trim = {(int(v["storey"]), v["line"], v["opening_m"]): v for v in openings}
    walls = [
        v
        for v in rows(study / "WallBars" / "Schedule.csv")
        if v["pier"].startswith(("X6_", "X12_"))
    ]
    pier = {
        (int(v["storey"]), v["pier"].split("_")[0], v["pier"].split("_")[-1]): v
        for v in walls
    }
    require(
        len(trim) == len(openings) == 100 and len(pier) == len(walls) == 150,
        "incomplete jamb set",
    )
    interfaces = []
    for d in schedule:
        line, _, suffix = d["member"].split("_")
        gap = suffix.removeprefix("gap")
        left, right = {"8-10": ("X6-8", "X10-14"), "14-16": ("X10-14", "X16-18")}[gap]
        level = d["storey"]
        group = []
        # Carry both storeys' full projected rows where a top tip passes the floor.
        for k in range(level, min(25, level + 1) + 1):
            edge = trim[k, line, gap]
            require(
                int(edge["width_mm"]) == 2000
                and int(edge["height_mm"]) == 2300
                and int(edge["jamb_strip_mm"])
                == 100
                + int(edge["jamb_pitch_mm"])
                * (int(edge["jamb_full_height_25_each_face"]) - 1),
                "opening geometry",
            )
            for side, key in (("LEFT", left), ("RIGHT", right)):
                group.append(
                    _interface(
                        d,
                        pier[k, line, key],
                        side,
                        int(edge["jamb_full_height_25_each_face"]),
                        int(edge["jamb_pitch_mm"]),
                    )
                )
        interfaces.extend(group)
        d.update(
            existing_vertical_gap_mm=min(
                row["existing_vertical_gap_mm"] for row in group
            ),
            trial_vertical_gap_mm=min(row["trial_vertical_gap_mm"] for row in group),
            vertical_target_ok=all(row["target_ok"] for row in group),
            intact_hoop_lane_deficit_mm=max(
                row["intact_hoop_lane_deficit_mm"] for row in group
            ),
            trim_horizontal_25_per_face=int(
                trim[level, line, gap]["head_sill_25_each_face"]
            ),
            trim_horizontal_Ld_mm=900,
        )
    return interfaces


def _evaluate(study, data):
    require(
        len(data) == 7 and all(a[:3] == data[0][:3] for a in data),
        "inconsistent common coupling source",
    )
    members, labels, groups = data[0][:3]
    require(
        len(labels) == len(set(labels)) == 46
        and set(groups)
        == {
            "gravity",
            "ULS_gravity",
            "ESM_ULS",
            "MRSM_ULS",
            "ESM_SLS",
            "MRSM_SLS",
            "IS_INITIAL",
        }
        and sorted(k for s in groups.values() for k in range(s.start, s.stop))
        == list(range(46))
        and len(members) == 100
        and {(bars._level(r), r["wall_line"], tuple(r["opening_m"])) for r in members}
        == {
            (k, line, gap)
            for k in range(1, 26)
            for line in ("X6", "X12")
            for gap in ((8, 10), (14, 16))
        },
        "incomplete action or opening inventory",
    )
    records = rows(study / "Forces" / "Coupling.csv")
    baseline = {(v["layout"], v["member"]): v for v in records}
    require(len(baseline) == len(records) == 700, "baseline coverage")
    schedule, checks, paths, summary = [], [], [], []
    for i, r in enumerate(members):
        detail = _detail(r)
        paths.extend(_paths(r, detail))
        cohort = []
        for name, (_, _, _, g, e, trial) in zip(NAMES, data, strict=True):
            cohort.append(
                bars._check(
                    name,
                    trial,
                    r,
                    detail,
                    labels,
                    groups,
                    g[:, i],
                    e[:, i],
                    baseline[name, r["beam"]],
                )
            )
        worst = max(cohort, key=lambda row: row["peak"])
        detail.update(
            {k: worst[k] for k in ("layout", "case", "face", "peak", "required_mm2")}
        )
        schedule.append(detail)
        checks.extend(cohort)
    interfaces = _jambs(study, schedule)
    for name in NAMES:
        subset = [r for r in checks if r["layout"] == name]
        worst = max(subset, key=lambda row: row["peak"])
        record = {
            "layout": name,
            "trial_sha256": worst["trial_sha256"],
            "checked": len(subset),
            "diagonal_over": sum(r["peak"] > 1 for r in subset),
            "member": worst["member"],
            "case": worst["case"],
            "face": worst["face"],
            "peak": worst["peak"],
            "gross_envelope_flags": sum(not r["gross_envelope_ok"] for r in schedule),
            "figure_width_flags": sum(not r["fig_5_1_width_ok"] for r in schedule),
            "existing_vertical_contacts": sum(
                r["existing_vertical_gap_mm"] <= 0 for r in schedule
            ),
            "trial_vertical_contacts": sum(
                r["trial_vertical_gap_mm"] <= 0 for r in schedule
            ),
            "trial_vertical_spacing_flags": sum(
                not r["vertical_target_ok"] for r in schedule
            ),
            "straight_hoop_flags": sum(
                not r["straight_hoop_path_ok"] for r in schedule
            ),
            "release": "OPEN",
        }
        for key in groups:
            record[key + "_peak"] = max(row[key] for row in subset)
            record[key + "_over"] = sum(row[key] > 1 for row in subset)
        summary.append(record)
    return {
        "Schedule": schedule,
        "Checks": checks,
        "Interfaces": interfaces,
        "Paths": paths,
        "Summary": summary,
    }


def build(study: Path):
    """Reconcile the seven net M45 layouts and export provisional bar paths.
    [REF docs/validation/CHS406_ANCHORS.md]
    """
    study = Path(study).resolve()
    out = study / "Anchors"
    require(
        not out.is_symlink()
        and out.resolve().parent == study
        and all(not (out / (key + ".csv")).is_symlink() for key in _TITLES),
        "output directory",
    )
    for relative in (
        "Forces/Coupling.csv",
        "WallBars/Schedule.csv",
        "WallBars/Openings.csv",
    ):
        require((study / relative).is_file(), f"missing input {relative}")
    result = _evaluate(study, [cb._read(study, name, net45=True) for name in NAMES])
    for title, records in result.items():
        save(out / (title + ".csv"), records)
    return result
