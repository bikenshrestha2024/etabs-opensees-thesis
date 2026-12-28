"""Common CHS457 M45 diagonal bars and opening coordination using both recorded faces.
[REF docs/validation/CHS457_COUPLING_BARS.md]
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np

from components.nbc105 import chs457_coupling as cb
from components.nbc105 import rc_section_design as rc
from components.nbc105 import reinforcement_design as rd
from components.nbc105.p28_linear import NAMES, require, rows, save
from components.ui.p28_anchorage import envelopes, geometry

# n, diameter, columns across leaf, angle, link sets, largest interval in rows.
# Keep the top sloping extension in concrete. All dimensions here are mm.
_DETAILS = {
    "CB1": (18, 32, 2, 21.0, 3, 3),
    "CB2": (12, 32, 2, 24.0, 2, 3),
    "CBR": (27, 20, 3, 13.5, 2, 4),
}


def _level(r):
    return round((r["z_m"] + 1.5) / 3.8)


def _detail(r, mark):
    n, db, across, angle, sets, intervals = _DETAILS[mark]
    pitch = db + max(db, 25)
    w, h = (32 + db + (k - 1) * pitch for k in (across, n // across))
    leg = max(w, 32 + db + intervals * pitch)
    ash = rc.link_area(50, leg, (w + 80) * (h + 80), w * h, 45, 500)
    require(
        n >= 4
        and db >= 8
        and n % across == 0
        and (n // across - 1) <= intervals * sets
        and leg <= 300
        and 50 <= min(100, 8 * db, (w + 80) / 4, (h + 80) / 4)
        and ash <= rc.bar_area(16),
        "diagonal confinement",
    )
    trial = dict(
        r,
        diagonal_bars=[n, db],
        diagonal_columns=across,
        diagonal_angle_deg=angle,
        diagonal_cage_mm=[w, h],
        diagonal_hoops_mm=[16, 50, sets],
        anchorage_mm=rd.diagonal_anchorage_mm(45, db),
    )
    # The old outer-row allowance sets one repeatable cage centre per mark.
    # The actual two-row wall and trim obstruction is checked independently.
    trial["wall_bar_face_mm"] = 92 if db == 32 else 80
    cages = list(envelopes(trial))
    c = cages[0]
    m = geometry(c)[0]
    t = math.radians(angle)
    # Closed skin ties start at 100 and end at 1900. Allow half a D12 at the closest tie.
    skin_gap = m["face_mm"] + 94 * math.tan(t) - 40 - 12
    back = m["return_gap_mm"] - h / 2 * math.sin(t)
    half = abs(c["b"][2] - c["a"][2]) / 2 + h / (2 * math.cos(t))
    provided = n * rc.bar_area(db)
    old_a = r["diagonal_provided_mm2"]
    old_t = math.radians(r["diagonal_angle_deg"])
    return {
        "member": r["beam"],
        "storey": _level(r),
        "mark": mark,
        "each_diagonal_bars": n,
        "db_mm": db,
        "across": across,
        "deep": n // across,
        "pitch_mm": pitch,
        "angle_deg": angle,
        "provided_mm2": provided,
        "width_mm": w,
        "height_mm": h,
        "hoop_mm": 16,
        "spacing_mm": 50,
        "sets": sets,
        "shared_row_stagger_clear_mm": 9,
        "max_leg_mm": leg,
        "ash_mm2": ash,
        "hoop_area_mm2": rc.bar_area(16),
        "Ld_mm": 36 * db,
        "anchor_each_end_mm": c["anchor_mm"],
        "plate_gap_mm": c["plate_gap_mm"],
        "face_cover_mm": m["face_mm"],
        "roof_clear_mm": m["top_mm"],
        "base_clear_mm": m["bottom_mm"],
        "return_clear_mm": back,
        "half_envelope_mm": half,
        "skin_tie_clear_mm": skin_gap,
        "skin_tie_mm": 12,
        "skin_pitch_mm": 150,
        "skin_first_last_mm": 100,
        "side_count_per_face": 8,
        "side_db_mm": 12,
        "side_low_mm": 450,
        "side_high_mm": 1440,
        "fig_5_1_half_width_mm": 300,
        "fig_5_1_width_ok": w >= 300,
        "projected_shear_ratio": provided * math.sin(t) / (old_a * math.sin(old_t)),
        "projected_axial_ratio": provided * math.cos(t) / (old_a * math.cos(old_t)),
        "gross_envelope_ok": not any(geometry(z)[0]["geometry_flags"] for z in cages)
        and back >= 25
        and half <= 1875
        and skin_gap >= max(25, db),
        "diagonal_volume_m3": 2 * m["steel_m3"],
    }


def _check(layout, trial, r, detail, labels, groups, g, e, previous):
    # Signed static cases. For spectra bound each component by |preload| + CQC.
    # Keep each paired P, V and M on the same face and load row.
    demand = abs(g) + e
    use = cb._area(demand, detail["angle_deg"]) / detail["provided_mm2"]
    baseline = cb._area(demand, r["diagonal_angle_deg"]) / r["diagonal_provided_mm2"]
    record = {
        "layout": layout,
        "trial_sha256": trial,
        "member": r["beam"],
        "storey": detail["storey"],
        "mark": detail["mark"],
    }
    selection = []
    for group, sl in groups.items():
        b, side = cb._peak(baseline, sl)
        require(
            math.isclose(float(previous[group]), baseline[b, side], abs_tol=1e-10)
            and previous[group + "_case"] == labels[b],
            "recorded force reconciliation",
        )
        i, j = cb._peak(use, sl)
        record.update(
            {
                group: use[i, j],
                group + "_case": labels[i],
                group + "_face": ("LEFT", "RIGHT")[j],
            }
        )
        if group != "IS_INITIAL":
            selection.append((use[i, j], group, i, j))
    peak, action, i, j = max(selection, key=lambda item: item[0])
    record.update(
        action=action,
        case=labels[i],
        face=("LEFT", "RIGHT")[j],
        peak=peak,
        required_mm2=peak * detail["provided_mm2"],
    )
    include = np.ones(len(labels), dtype=bool)
    include[groups["IS_INITIAL"]] = False
    for k, component in enumerate(
        ("P_kN", "V_kN", "V_out_kN", "T_kNm", "M_kNm", "M_out_kNm")
    ):
        record[component] = g[i, j, k]
        record["CQC_" + component] = e[i, j, k]
        record["maximum_abs_" + component] = demand[include, :, k].max()
    record["basis"] = "preload and CQC bound" if action.startswith("MRSM") else "signed"
    return record


def _bar_gap(detail, y, diameter):
    # y runs in from either outside face through its own 286 mm leaf.
    first = detail["plate_gap_mm"] + 16 + detail["db_mm"] / 2
    return (
        min(
            abs(286 - first - j * detail["pitch_mm"] - y)
            for j in range(detail["across"])
        )
        - (detail["db_mm"] + diameter) / 2
    )


def _jamb(detail):
    # Nominal straight paths through both adjoining boundaries, including all
    # vertical bars at the first strip of jamb trim. These are plan projections.
    level = detail["storey"]
    outer, centre = _wall_ends(level)
    t = math.radians(detail["angle_deg"])
    # All bars reach the first vertical trim (x=850 for the longer boundary).
    nearest_tip = detail["anchor_each_end_mm"] * math.cos(t) - detail[
        "height_mm"
    ] / 2 * math.sin(t)
    require(nearest_tip >= 850, "first jamb trim outside anchorage")
    result = {}
    db = detail["db_mm"]
    gap = max(25, db)
    for label, (diam, tie, extra) in (("end", outer), ("centre", centre)):
        offset = 40 + tie + diam / 2
        lane = 286 - 2 * offset - diam
        available = (lane - extra) / 2 if extra else lane
        clear = min(_bar_gap(detail, y, diam) for y in (offset, 286 - offset))
        if extra:
            clear = min(clear, _bar_gap(detail, 143, extra))
        result.update(
            {
                label + "_offset_mm": offset,
                label + "_inside_row_mm": 286 - offset,
                label + "_db_mm": diam,
                label + "_lane_mm": available,
                label + "_bar_gap_mm": clear,
                label + "_lane_deficit_mm": detail["width_mm"] + 2 * gap - available,
            }
        )
    result["nearest_tip_mm"] = nearest_tip
    result["trim_vertical_per_jamb_face"] = 7
    result["trim_horizontal_per_edge_face"] = (
        6 if level <= 5 else 5 if level <= 13 else 4
    )
    result["trim_db_mm"] = 25
    result["trim_horizontal_Ld_mm"] = 900
    result["trim_axis_mm"] = 186
    result["trim_bar_gap_mm"] = _bar_gap(
        detail, result["trim_axis_mm"], result["trim_db_mm"]
    )
    result["jamb_clear"] = (
        max(result[k + "_lane_deficit_mm"] for k in ("end", "centre")) <= 0
        and result["trim_bar_gap_mm"] >= gap
    )
    # One millimetre increments. Omit the vertical trim in the first sweep to
    # distinguish intrinsic boundary conflicts from optional sideways movement.
    # Skin first layer outer cover 40, D12 tie, D25 trim and clear spacing.
    last = int(286 - detail["width_mm"] - 40 - 12 - 25 - gap)
    choices = []
    for a in range(gap, last + 1):
        shifted = dict(detail, plate_gap_mm=a)
        values = []
        for diam, tie, extra in (outer, centre):
            centreline = 40 + tie + diam / 2
            values.extend(
                _bar_gap(shifted, y, diam) for y in (centreline, 286 - centreline)
            )
            if extra:
                values.append(_bar_gap(shifted, 143, extra))
        best = min(values)
        choices.append(
            (min(best, _bar_gap(shifted, result["trim_axis_mm"], 25)), best, a)
        )
    require(choices, "no room for skin bars")
    best, _, a = max(choices)
    result.update(
        sweep_count=len(choices),
        best_plate_gap_mm=a,
        best_jamb_bar_gap_mm=best,
        best_ignoring_trim_mm=max(z[1] for z in choices),
        target_bar_gap_mm=gap,
    )
    return result


def _wall_ends(level):
    # M45 common wall schedule. Diameter, hoop and additional midpoint bar.
    outer = (32, 16, 16) if level <= 5 else (16, 16, 0)
    centre = (20, 12, 0) if level <= 13 else (16, 12, 0)
    return outer, centre


def _check_walls(study, details):
    walls = rows(study / "WallBars" / "Schedule.csv")
    openings = rows(study / "WallBars" / "Openings.csv")
    by_gap = {(int(v["storey"]), v["line"], v["opening_m"]): v for v in openings}
    require(len(by_gap) == len(openings) == 100, "wall opening coverage")
    for d in details:
        line, _, gap = d["member"].split("_")
        trim = by_gap[d["storey"], line, gap.removeprefix("gap")]
        require(
            int(trim["jamb_full_height_25_each_face"])
            == d["trim_vertical_per_jamb_face"]
            and int(trim["head_sill_25_each_face"])
            == d["trim_horizontal_per_edge_face"]
            and int(trim["width_mm"]) == 2000
            and int(trim["height_mm"]) == 2300,
            "M45 trim schedule changed",
        )
    seen = set()
    for row in walls:
        if not row["pier"].startswith(("X6_", "X12_")):
            continue
        level, length = int(row["storey"]), int(row["length_mm"])
        diam, tie, extra = _wall_ends(level)[0 if length == 2000 else 1]
        require(
            int(row["end_mm"]) == diam
            and int(row["hoop_mm"]) == tie
            and float(row["end_offset_mm"]) == 40 + tie + diam / 2
            and int(row["extra_mm"]) == extra
            and int(row["extra_each_end"]) == (4 if extra else 0)
            and int(row["zone_mm"]) == length // 5,
            "M45 end schedule changed",
        )
        key = (level, row["pier"].split("_")[0], row["pier"].split("_")[-1], length)
        require(key not in seen, "duplicate jamb pier")
        seen.add(key)
    require(
        seen
        == {
            (level, line, span, length)
            for level in range(1, 26)
            for line in ("X6", "X12")
            for span, length in (("X6-8", 2000), ("X10-14", 4000), ("X16-18", 2000))
        },
        "M45 jamb inventory",
    )


def _evaluate(study, data):
    require(
        len(data) == 7 and all(a[:3] == data[0][:3] for a in data),
        "inconsistent common coupling source",
    )
    bars, labels, groups = data[0][:3]
    require(
        len(labels) == 46
        and len(set(labels)) == 46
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
        == list(range(46)),
        "incomplete force groups",
    )
    records = rows(study / "Forces" / "Coupling.csv")
    baseline = {(v["layout"], v["member"]): v for v in records}
    require(
        len(records) == len(baseline) == 700
        and {(_level(r), r["wall_line"], tuple(r["opening_m"])) for r in bars}
        == {
            (k, line, gap)
            for k in range(1, 26)
            for line in ("X6", "X12")
            for gap in ((8, 10), (14, 16))
        },
        "position inventory",
    )
    schedule, checks, summary = [], [], []
    for index, r in enumerate(bars):
        level = _level(r)
        detail = _detail(r, "CB1" if level <= 10 else "CB2" if level < 25 else "CBR")
        alternate = _detail(r, "CB1")
        cohort = []
        for name, (_, _, _, g, e, trial) in zip(NAMES, data, strict=True):
            row = _check(
                name,
                trial,
                r,
                detail,
                labels,
                groups,
                g[:, index],
                e[:, index],
                baseline[name, r["beam"]],
            )
            demand = abs(g[:, index]) + e[:, index]
            alt = cb._area(demand, alternate["angle_deg"]) / alternate["provided_mm2"]
            row["all_storeys_CB1"] = max(
                alt[v].max() for k, v in groups.items() if k != "IS_INITIAL"
            )
            cohort.append(row)
        worst = max(cohort, key=lambda z: z["peak"])
        detail.update(
            layout=worst["layout"],
            case=worst["case"],
            face=worst["face"],
            peak=worst["peak"],
            required_mm2=worst["required_mm2"],
            uniform_CB1_roof_clear_mm=alternate["roof_clear_mm"],
            uniform_CB1_m3=alternate["diagonal_volume_m3"],
            uniform_CB1_peak=max(z["all_storeys_CB1"] for z in cohort),
        )
        require(
            min(detail["projected_shear_ratio"], detail["projected_axial_ratio"]) >= 1,
            "loss of nominal projected strength",
        )
        detail.update(_jamb(detail))
        detail["release"] = "OPEN"
        schedule.append(detail)
        checks.extend(cohort)
    require(len(checks) == 700, "layout coverage")
    _check_walls(study, schedule)
    for name in NAMES:
        subset = [z for z in checks if z["layout"] == name]
        worst = max(subset, key=lambda z: z["peak"])
        record = {
            "layout": name,
            "checked": len(subset),
            "diagonal_over": sum(row["peak"] > 1 for row in subset),
            "member": worst["member"],
            "case": worst["case"],
            "face": worst["face"],
            "peak": worst["peak"],
            "release": "OPEN",
        }
        for key in groups:
            record[key + "_peak"] = max(z[key] for z in subset)
            record[key + "_over"] = sum(z[key] > 1 for z in subset)
        record.update(
            gross_envelope_flags=sum(not v["gross_envelope_ok"] for v in schedule),
            jamb_flags=sum(not v["jamb_clear"] for v in schedule),
            figure_width_flags=sum(not v["fig_5_1_width_ok"] for v in schedule),
            upsize_m3_per_tower=sum(
                v["uniform_CB1_m3"] - v["diagonal_volume_m3"]
                for v in schedule
                if v["storey"] < 25
            ),
        )
        summary.append(record)
    return {"Schedule": schedule, "Checks": checks, "Summary": summary}


def build(study: Path):
    """Reconcile the M45 records before publishing a common research schedule.
    [REF docs/validation/CHS457_COUPLING_BARS.md]
    """
    study = Path(study).resolve()
    out = study / "CouplingBars"
    require(
        not out.is_symlink()
        and out.resolve().parent == study
        and all(
            not (out / (title + ".csv")).is_symlink()
            for title in ("Schedule", "Checks", "Summary")
        ),
        "output directory",
    )
    result = _evaluate(study, [cb._read(study, name) for name in NAMES])
    for title, table in result.items():
        save(out / (title + ".csv"), table)
    return result
