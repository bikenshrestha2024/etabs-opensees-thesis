"""Common column bars from both ends of every CHS457 M45 frame cut.
[REF docs/validation/CHS457_COLUMN_BARS.md]
"""

import math
from collections import defaultdict

import numpy as np

from components.nbc105 import chs457_frame as frame
from components.nbc105.chs457_frame import rc, rd, require, rows, save

COVER = rd.COVER["COLUMN"]
HOOP = 16
EDGE = COVER + HOOP
CENTRE = EDGE + 32 / 2
FCK = 45
FY = 500
HEIGHT = 3800
CLEAR = HEIGHT - 1000


def _detail(size, cage):
    # [REF NBC105-2025 Annex A §§4.2–4.5, printed pp. 64–75]
    db, n = cage.diameter, cage.per_side
    pitch = (size - 2 * CENTRE) / (n - 1)
    cover = CENTRE - db / 2 - HOOP
    core = size - 2 * cover
    require(
        cage.bundle == 1
        and cage.corner == 0
        and cage.count >= 8
        and db >= 12
        and cover >= COVER
        and 0.01 <= cage.area / size**2 <= 0.04
        and pitch - db >= max(db, 25)
        and pitch <= 300,
        "unsuitable column cage",
    )
    # Hook ties around every second bar if possible. Conservatively include a
    # full longitudinal diameter and two link diameters in each cell dimension.
    step = 2 if 2 * pitch + db + 2 * HOOP <= 300 else 1
    stops = [*range(0, n - 1, step), n - 1]
    h = step * pitch + db + 2 * HOOP
    s = 100
    ash = rc.link_area(s, h, size**2, core**2, FCK, FY)
    require(
        s <= min(size / 4, 8 * db, 100) and h <= 300 and rc.bar_area(HOOP) >= ash,
        "confinement",
    )
    return {
        "mark": f"C{size}-{db}",
        "size_mm": size,
        "fck_MPa": FCK,
        "fy_MPa": FY,
        "bars": cage.count,
        "bar_mm": db,
        "per_side": n,
        "As_mm2": cage.area,
        "rho_pct": 100 * cage.area / size**2,
        "cover_mm": cover,
        "centre_from_face_mm": CENTRE,
        "bar_pitch_mm": pitch,
        "clear_bar_gap_mm": pitch - db,
        "core_mm": core,
        "hoop_mm": HOOP,
        "pitch_mm": s,
        "legs": len(stops),
        "crossties_per_axis": len(stops) - 2,
        "tied_positions_1_based": " ".join(str(k + 1) for k in stops),
        "h_mm": h,
        "Ash_required_mm2": ash,
        "Ash_provided_mm2": rc.bar_area(HOOP),
        "hook_deg": 135,
        "hook_tail_mm": max(65, 6 * HOOP),
        "lo_min_mm": max(size, CLEAR / 6, 450),
        "lo_provided": "Full height and through joints",
        "footing_confine_min_mm": 300,
        "straight_Ld_mm": 36 * db,
        "clear_height_mm": CLEAR,
        "lap_window_mm": max(0, CLEAR - 4 * (size - CENTRE)),
        "splice": "No laps. Stagger qualified mechanical couplers A/B at 1100/1700 mm above lower face. Max 50% per station.",
        "termination": "OPEN - verify roof and foundation extension, coupler envelope and joint bar paths",
    }


def _joint_demand(sides, size):
    # [REF NBC105-2025 Annex A §§4.2.3 and 4.4.1, pp. 67, 70–72]
    def area(face):
        return face[0] * rc.bar_area(face[1])

    require(
        1 <= len(sides) <= 2
        and all(
            (r["width_mm"], r["depth_mm"]) == (480, 1000)
            and size >= 20 * max(r["top"][1], r["bottom"][1])
            for r in sides.values()
        ),
        "beam size or column minimum",
    )
    capacity = rd._beam_sum(sides)
    # Also retain a zero-column-shear upper bound for the tie selection.
    shears = []
    for side, beam in sides.items():
        opposite = sides.get(-side)
        tension = area(beam["top"]) + (area(opposite["bottom"]) if opposite else 0)
        m = beam["Mr_hogging_kNm"] + (opposite["Mr_sagging_kNm"] if opposite else 0)
        shears.append((1.25 * FY * tension / 1000, rc.OVERSTRENGTH * m * 1000 / HEIGHT))
    demand = max(t for t, _ in shears)
    paired = max(t - v for t, v in shears)
    nominal = min(480, size) * size * math.sqrt(FCK) / 1000
    vcol = rc.OVERSTRENGTH * capacity * 1000 / HEIGHT
    return {
        "beam_moment_kNm": capacity,
        "Vcol_kN": vcol,
        "joint_strength_kN": nominal,
        "joint_shear_kN": paired,
        "zero_credit_kN": demand,
        "joint_required_mm2": max(0, paired - nominal) * 1000 / FY,
        "zero_credit_required_mm2": max(0, demand - nominal) * 1000 / FY,
    }


def _geometry(payload, design, beams):
    joints = rd._joints(payload, beams)
    columns = {}
    above = {}
    demands = {}
    for c in design["columns"]:
        idx = c["segment"]
        fc = payload["frames"][idx]
        a, b = fc["nodes"]
        x, y, z = payload["nodes"][str(a)]
        size = round(c["size_mm"])
        require(
            idx not in columns
            and a not in above
            and fc["category"] == "COLUMN"
            and fc["object"] == c["column"]
            and c["fck_MPa"] == rd._grade(fc["properties"]["E"]) == FCK
            and c["longitudinal_fy_MPa"] == FY
            and size in (1100, 1250)
            and fc["physical_width_m"] == fc["physical_depth_m"] == size / 1000
            and math.isclose(fc["length"] * 1000, HEIGHT)
            and np.allclose([x, y, z], [c["x_m"], c["y_m"], (c["storey"] - 1) * 3.8])
            and np.allclose([x, y, z + 3.8], payload["nodes"][str(b)])
            and set(joints[b]) == {0, 1},
            "column geometry or grade",
        )
        above[a] = idx
        columns[idx] = {
            "column": c["column"],
            "segment": idx,
            "storey": c["storey"],
            "x_m": x,
            "y_m": y,
            "lower_node": a,
            "upper_node": b,
            "size_mm": size,
        }
        for axis, sides in joints[b].items():
            demands[b, axis] = _joint_demand(sides, size)
    require(len(columns) == 450 and len(demands) == 900, "column count")
    for c in columns.values():
        up = above.get(c["upper_node"])
        require(
            (up is None and c["storey"] == 25)
            or (up is not None and columns[up]["size_mm"] == c["size_mm"]),
            "continuous column line",
        )
        c["V_capacity_kN"] = max(
            demands[node, axis]["Vcol_kN"]
            for node in (c["lower_node"], c["upper_node"])
            for axis in (0, 1)
            if (node, axis) in demands
        )
    return columns, above, demands


def _interaction(detail, cage, g, e):
    # Each static case has zero e. Check all eight MRSM sign combinations at
    # one end. A smaller moment can govern the minimum-eccentricity branch.
    size = detail["size_mm"]
    axial, y, z = (
        g[..., j, None] + e[..., j, None] * rd.SIGNS3[:, k]
        for k, j in enumerate((0, 4, 5))
    )
    n, my, mz = -axial, np.abs(y), np.abs(z)
    absolute = np.abs(g) + e
    edge = CENTRE - cage.diameter / 2
    args = {"size": size, "edge": edge, "fck": FCK, "fy": FY, "height_mm": HEIGHT}
    pm = rc.column_use(cage, n, my, mz, **args)
    # Supplementary IS 456 §41 beam analogy on both axes, independent of the
    # main section check. This is a sensitivity, not a column code interaction.
    mt = rc.torsion_moment(absolute[..., 3, None], size, size)
    combined = np.maximum(pm, rc.column_use(cage, n, my + mt, mz + mt, **args))
    moment = rc.moment_capacity(rc.column_curve(size, cage, edge, FCK, FY), n)
    return n, my, mz, absolute, pm, combined, np.nan_to_num(moment, nan=0.0)


def _sections(c, detail, cage, g, e, labels, groups):
    n, my, mz, actions, pm, combined, moment = _interaction(detail, cage, g, e)
    size = detail["size_mm"]
    d = size - detail["centre_from_face_mm"]
    s = detail["pitch_mm"]
    # No concrete strength credited in the transverse steel check.
    steel = detail["legs"] * detail["Ash_provided_mm2"] / s
    vsteel = rc.STEEL_FACTOR * rc.STIRRUP_FY_LIMIT * steel * d / 1000
    vmax = rc.table_20(FCK) * size * d / 1000
    rows_out = []
    for (name, action), group in groups.items():
        j, end, pos = np.unravel_index(pm[group].argmax(), pm[group].shape)
        i = group.start + j
        v = actions[group, :, 1:3]
        k, ve, direction = np.unravel_index(v.argmax(), v.shape)
        ni = n[group]
        torque = actions[group, :, 3]
        low, le, _ = np.unravel_index(ni.argmin(), ni.shape)
        high, he, _ = np.unravel_index(ni.argmax(), ni.shape)
        twist, te = np.unravel_index(torque.argmax(), torque.shape)
        shear = max(c["V_capacity_kN"], v.max())
        vt = (v + 1600 * actions[group, :, 3, None] / size).max()
        shear_use = shear / vsteel
        rows_out.append(
            {
                "layout": name,
                "action": action,
                "column": c["column"],
                "storey": c["storey"],
                "mark": detail["mark"],
                "pm_case": labels[i][2],
                "pm_end": "IJ"[end],
                "N_at_pm_kN": n[i, end, pos],
                "My_abs_kNm": my[i, end, pos],
                "Mz_abs_kNm": mz[i, end, pos],
                "N_min_kN": n[group].min(),
                "N_min_case": labels[group.start + low][2],
                "N_min_end": "IJ"[le],
                "N_max_kN": n[group].max(),
                "N_max_case": labels[group.start + high][2],
                "N_max_end": "IJ"[he],
                "pm_use": pm[i, end, pos],
                "v_case": labels[group.start + k][2],
                "v_end": "IJ"[ve],
                "v_axis": "yz"[direction],
                "V_analysis_kN": v.max(),
                "V_capacity_kN": c["V_capacity_kN"],
                "V_design_kN": shear,
                "V_steel_kN": vsteel,
                "shear_use": shear_use,
                "T_abs_kNm": actions[group, :, 3].max(),
                "T_case": labels[group.start + twist][2],
                "T_end": "IJ"[te],
                "use": max(pm[i, end, pos], shear_use),
                "IS_stress_use": shear / vmax,
                "IS_T_bending_trial": combined[group].max(),
                "IS_T_shear_trial": vt / min(vsteel, vmax),
            }
        )
    return rows_out, moment.min()


def _joint_rows(columns, above, demands, details, strengths):
    for idx, c in columns.items():
        node = c["upper_node"]
        up = above.get(node)
        d = details[c["size_mm"], c["db"]]
        # Count no more than the complete pitches in the shallowest beam.
        layers = math.floor(1000 / d["pitch_mm"])
        provided = layers * d["legs"] * d["Ash_provided_mm2"]
        for axis in (0, 1):
            pair = demands[node, axis]
            # Check two central legs within a centred 480 mm strip. Add
            # ties symmetrically when they cannot resist the zero-credit case.
            per_leg = layers * d["Ash_provided_mm2"]
            extra = []
            if pair["zero_credit_required_mm2"] > 2 * per_leg:
                extra = (
                    [6]
                    if pair["zero_credit_required_mm2"] <= 3 * per_leg
                    else [4, 6, 8]
                )
                require(
                    max(abs(i - 6) for i in extra) * d["bar_pitch_mm"]
                    + d["bar_mm"] / 2
                    + HOOP
                    <= 240,
                    "projected strip",
                )
            strip = (2 + len(extra)) * per_leg
            mc = strengths[idx] + (strengths[up] if up is not None else 0)
            ratio = mc / pair["beam_moment_kNm"]
            yield dict(
                node=node,
                direction="XY"[axis],
                storey=c["storey"],
                column=c["column"],
                mark=d["mark"],
                **pair,
                column_moment_kNm=mc,
                ratio=ratio,
                strong_column=(
                    "ROOF WAIVER"
                    if up is None
                    else "OK"
                    if ratio > rc.COLUMN_BEAM_RATIO
                    else "CHECK"
                ),
                joint_levels=layers,
                joint_provided_mm2=provided + len(extra) * per_leg,
                strip_mm2=strip,
                additional_tie_positions=" ".join(map(str, extra)),
                joint_legs=d["legs"] + len(extra),
                joint_steel=(
                    "OK" if strip >= pair["zero_credit_required_mm2"] else "CHECK"
                ),
            )


def _tables(data, beams):
    payload, design, actions, place, labels = data
    groups = {}
    for name in frame.NAMES:
        for key in frame.ACTIONS:
            ix = [i for i, t in enumerate(labels) if t[:2] == (name, key)]
            require(ix and ix == list(range(ix[0], ix[-1] + 1)), "case order")
            groups[name, key] = slice(ix[0], ix[-1] + 1)
    require(len(labels) == 266 and np.all(actions.frame_e >= 0), "case shape or sign")
    columns, above, demands = _geometry(payload, design, beams)
    details = {
        (b, db): _detail(b, rc.Cage(11, db)) for b in (1100, 1250) for db in (32, 25)
    }
    checks = []
    schedule = []
    strengths = {}
    grouped = defaultdict(list)
    for idx, c in columns.items():
        c["db"] = 32 if c["storey"] <= 13 else 25
        cage = rc.Cage(11, c["db"])
        detail = details[c["size_mm"], c["db"]]
        at = place[idx]
        member, strengths[idx] = _sections(
            c,
            detail,
            cage,
            actions.frame_g[:, at],
            actions.frame_e[:, at],
            labels,
            groups,
        )
        worst = max(member, key=lambda r: r["pm_use"])
        low = min(member, key=lambda r: r["N_min_kN"])
        high = max(member, key=lambda r: r["N_max_kN"])
        twist = max(member, key=lambda r: r["T_abs_kNm"])
        shear = max(member, key=lambda r: r["V_analysis_kN"])
        schedule.append(
            dict(
                **{k: v for k, v in c.items() if k != "db"},
                transition="32 to 25 at 1100 and 1700 mm" if c["storey"] == 14 else "",
                roof_straight_available_mm=1000 - COVER if c["storey"] == 25 else "",
                base_straight_required_mm=detail["straight_Ld_mm"]
                if c["storey"] == 1
                else "",
                mark=detail["mark"],
                bars=cage.count,
                bar_mm=cage.diameter,
                hoop_mm=HOOP,
                legs=detail["legs"],
                pitch_mm=detail["pitch_mm"],
                pm_layout=worst["layout"],
                pm_case=worst["pm_case"],
                pm_end=worst["pm_end"],
                pm_use=worst["pm_use"],
                N_at_pm_kN=worst["N_at_pm_kN"],
                My_abs_kNm=worst["My_abs_kNm"],
                Mz_abs_kNm=worst["Mz_abs_kNm"],
                N_min_kN=low["N_min_kN"],
                N_min_source=f"{low['layout']} {low['N_min_case']} {low['N_min_end']}",
                N_max_kN=high["N_max_kN"],
                N_max_source=f"{high['layout']} {high['N_max_case']} {high['N_max_end']}",
                v_layout=shear["layout"],
                v_case=shear["v_case"],
                v_end=shear["v_end"],
                V_analysis_kN=shear["V_analysis_kN"],
                V_design_kN=shear["V_design_kN"],
                T_abs_kNm=twist["T_abs_kNm"],
                T_source=f"{twist['layout']} {twist['T_case']} {twist['T_end']}",
                shear_use=shear["shear_use"],
                use=max(r["use"] for r in member),
            )
        )
        for r in member:
            grouped[r["layout"], r["action"]].append(r)
        checks.extend(member)
    summary = []
    for (name, action), group in grouped.items():
        require(
            len(group) == len({r["column"] for r in group}) == 450, "column coverage"
        )
        critical = max(group, key=lambda r: r["use"])
        summary.append(
            {
                "layout": name,
                "action": action,
                "checked": len(group),
                "over": sum(r["use"] > 1 for r in group),
                "peak": critical["use"],
                "column": critical["column"],
                "storey": critical["storey"],
                "pm_peak": max(r["pm_use"] for r in group),
                "shear_peak": max(r["shear_use"] for r in group),
                "IS_stress_peak": max(r["IS_stress_use"] for r in group),
                "IS_T_bending_peak": max(r["IS_T_bending_trial"] for r in group),
                "IS_T_shear_peak": max(r["IS_T_shear_trial"] for r in group),
            }
        )
    joints = list(_joint_rows(columns, above, demands, details, strengths))
    additions = {
        (r["column"], r["direction"]): r["additional_tie_positions"] for r in joints
    }
    for r in schedule:
        for direction in "XY":
            r[f"top_joint_extra_{direction}_positions"] = additions[
                r["column"], direction
            ]
    return {
        "Types": list(details.values()),
        "Schedule": schedule,
        "Summary": summary,
        "Checks": checks,
        "Joints": joints,
    }


def build(source, study, out, *,net45=False):
    """Recheck the shared M45 cages using the revised beam schedule.
    [REF docs/validation/CHS457_COLUMN_BARS.md]
    """
    from components.nbc105.chs457_beam_bars import apply_schedule

    data = frame._load(source, study,net45=net45)
    beams = apply_schedule(data[1]["beams"], rows(study / "BeamBars/Schedule.csv"))
    tables = _tables(data, beams)
    for name, table in tables.items():
        save(out / f"{name}.csv", table)
    return tables
