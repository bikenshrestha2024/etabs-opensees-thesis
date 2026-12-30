"""Fixed-action diagonal-cage comparisons for the existing 600 mm wall.
[REF docs/source/docs/validation/20261230_REVIEW55/diagonal55.py.md]
"""

import math
import os
from functools import cache

for key in (
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "OMP_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
):
    os.environ[key] = "1"
os.environ["MKL_THREADING_LAYER"] = "SEQUENTIAL"
from coupling55 import (
    L,
    archive,
    check,
    common,
    depths,
    fy,
    np,
    plates,
    read,
    schedule,
    write,
)

retained = [55] * 5 + [36] * 20
candidate = [145, 110, 75, 55, 55] + [45] * 9 + [36] * 11
TOL = math.radians(0.1)
BARS = (16, 20, 22, 25, 28, 32, 36, 40)


def area(d):
    return math.pi * d * d / 4


def ledger():
    face, vertical = {}, {}
    for i in range(7):
        layout = f"M{i}"
        table = read(common / "Linear" / f"T1_{layout}_AISC.json")["coupling_beams"]
        for x in table:
            level = next(
                s
                for s in range(1, 26)
                if abs((4 * s - 0.2 * (s >= 13) - 0.2 * (s == 25)) - 1.5 - x["z_m"])
                < 1e-5
            )
            check(
                x["seat_lengths_mm"] == [2000, 2000] and x["fck_MPa"] == 45, x["beam"]
            )
            face[level] = max(face.get(level, 0), x["wall_bar_face_mm"])
        walls = read(common / "Bars" / layout / "Reinforcement_Design.json")["walls"]
        for x in walls:
            if x["stack"].startswith("X"):
                check(x["horizontal_bars"] == [20.0, 125.0], x["pier"])
                level = round(x["z_m"] / 4) + 1
                d, pitch = x["web_bars"]
                vertical[level] = max(
                    vertical.get(level, 0), math.ceil(2000 / pitch) * area(d)
                )
    check(len(face) == len(vertical) == 25 and max(face.values()) == 92, "T1 cage map")
    return face, vertical


def cases(env, el, samples):
    def array(df):
        return df[["V_kN", "N_kN", "M_face_kNm"]].to_numpy()

    by = {j: [] for j in range(1, 26)}
    labels = {j: [] for j in by}
    for job, tags, time, values in samples:
        for i, tag in enumerate(tags):
            floor = schedule[tag]
            v, n, m = values[:, i, :].T
            by[floor].append(np.column_stack([v, n, v + m]))
            labels[floor].append((job, tag, time))
    for level, blocks in by.items():
        a = env[env.storey == level]
        b = el[el.storey == level]
        check(len(a) == 236 and len(b) == 1848 and len(labels[level]) == 236, level)
        limits = a[["Vo_kN", "T_kNm", "Mo_face_kNm"]].max().to_numpy()
        dyn = array(a)
        stat = array(b)
        measured = np.vstack(blocks)
        check(len(measured) == 4 * sum(len(x[2]) for x in samples), level)
        yield level, dyn, stat, measured, labels[level], limits


def trim(storey, depth, space, vertical, horizontal_pitch):
    # Horizontal steel removed across the previous opening height, two curtains.
    height = 3800 if storey in (13, 25) else 4000
    # Reserve half of both curtains on each edge. Do not reduce for a deeper header.
    removed = math.ceil((height - 1500) / horizontal_pitch) * area(20)
    bars = math.ceil(removed / area(25))
    per = max(1, math.floor((space + 25) / 50))
    layers = math.ceil(bars / (2 * per))
    side = math.ceil((depth - 2 * 56) / 200) + 1
    reserve = 40 + 10 + layers * (25 + 25)
    check(
        side * area(12) * 2 >= 0.001 * 600 * depth
        and 2 * layers * per * area(25) >= removed,
        storey,
    )
    return {
        "opening_mm": height - depth,
        "trim_each_edge_mm2": removed,
        "trim_d25_each_edge": bars,
        "trim_rows": layers,
        "trim_per_strip": per,
        "trim_reserve_mm": reserve,
        "edge_vertical_proxy_mm2": vertical,
        "side_d12_each_face": side,
        "side_M_reference_kNm": side * area(12) * 0.87 * fy * 488 / 1e6,
    }


@cache
def angles(depth, top, height, db, roof):
    # Parallel bars, sharp end projection. Include the full cage, rather than
    # only the centre line. b is the available vertical distance from mid-depth.
    b = depth / 2 - top
    if b <= height / 2:
        return ()
    upper = math.atan2(b, 1000) - math.asin(0.5 * height / math.hypot(b, 1000))
    anchorage = 59.4 * db

    def projection(a):
        return 1000 * math.tan(a) + 0.5 * height / math.cos(a) + anchorage * math.sin(a)

    # 3.8 m less the largest head-to-head centroid offset from changed depths.
    edge = depth / 2 - 40 if roof else 1775.0
    if projection(0) >= edge:
        return ()
    if projection(upper) > edge:
        lo, hi = 0.0, upper
        for _ in range(30):
            mid = (lo + hi) / 2
            if projection(mid) > edge:
                hi = mid
            else:
                lo = mid
        upper = lo
    # Inadmissible angular interval for the rectangular anchorage envelope.
    radius = math.hypot(anchorage, height / 2)
    parts = [(0.0, upper)]
    if radius > L:
        centre = math.atan2(height / 2, anchorage)
        spread = math.acos(L / radius)
        parts = [(0.0, min(upper, centre - spread)), (centre + spread, upper)]
    return tuple((a + TOL, b - TOL) for a, b in parts if b - a > 2 * TOL + 0.0001)


def candidate_rows(storey, depth, width, top, gap, v, n, fc, tie_credit):
    # One overall hoop with a cross-tie at each intermediate longitudinal row.
    optimum = math.atan((v / max(n, 0.00001)) ** (1 / 3))
    for d in BARS:
        for t in (8, 10, 12, 16):
            bend = max(4, math.ceil(2 * max(0, 2 * t - d / 2) * (1 - math.sqrt(0.5))))
            clear = max(gap, d)
            required = 2 * d + clear + 2 * t + bend
            hook = max(65, 6 * t)
            # Evaluate the required width if even the minimum cage cannot fit.
            w = max(width, required, hook + 2 * t)
            pitch = math.ceil((25 + t) / 5) * 5
            step = d + clear
            for k in range(2, 33):
                H = d + (k - 1) * step + 2 * t + bend
                if H >= depth - 2 * top:
                    break
                count = 2 * k
                leg = max(w, d + step + 2 * t + bend)
                acc = w * H
                ash = (
                    pitch
                    * leg
                    * fc
                    / tie_credit
                    * max(0.05, 0.18 * ((w + 80) * (H + 80) / acc - 1))
                )
                strict = min(min(w, H) / 4, 8 * d, 100)
                gross = min((min(w, H) + 80) / 4, 8 * d, 100)
                physical = w <= width and leg <= 300 and area(t) >= ash
                category = (
                    0
                    if physical and pitch <= strict
                    else 1
                    if physical and pitch <= gross
                    else 2
                    if w <= width
                    else 3
                )
                for lower, upper in angles(depth, top, H, d, storey == 25):
                    ang = min(upper, max(lower, optimum))
                    factor = 1.74 * fy * count * area(d) / 1000
                    # Conservative tolerance envelope uses minima on each axis.
                    sv = factor * math.sin(ang - TOL)
                    sn = factor * math.cos(ang + TOL)
                    ratio = v / sv + n / sn
                    yield (
                        category,
                        ratio,
                        count * area(d),
                        d,
                        count,
                        t,
                        pitch,
                        w,
                        H,
                        leg,
                        ash,
                        strict,
                        gross,
                        hook,
                        ang,
                        sv,
                        sn,
                        w - 2 * d - 2 * t - bend,
                        clear,
                    )


def best(pool):
    return min(pool, key=lambda p: (p[0], p[1], p[2], p[5]))


def describe(value, depth, top, floor, available):
    (
        c,
        score,
        As,
        d,
        n,
        t,
        pitch,
        w,
        H,
        leg,
        ash,
        strict,
        gross,
        hook,
        ang,
        vr,
        nr,
        cx,
        cy,
    ) = value
    theta = ang + TOL
    face = 1000 * math.tan(theta) + 0.5 * H / math.cos(theta)
    ext = 59.4 * d
    checks = (ang - TOL, theta, min(theta, max(ang - TOL, math.atan2(H / 2, ext))))
    end = max(ext * math.cos(a) + 0.5 * H * math.sin(a) for a in checks)
    edge = 1775 if floor < 25 else depth / 2 - 40
    longitudinal = min(300, 8 * d)
    check(
        leg <= 300
        and pitch <= longitudinal
        and face <= depth / 2 - top + 0.0001
        and end <= L + 0.0001
        and face + ext * math.sin(theta) <= edge + 0.0001,
        (floor, end),
    )
    return {
        "geometry": ("Core pitch", "Gross pitch only", "Confinement gap", "Width gap")[
            c
        ],
        "each_n": n,
        "db_mm": d,
        "each_As_mm2": As,
        "angle_deg": math.degrees(ang),
        "columns": 2,
        "rows": n // 2,
        "hoop_mm": t,
        "pitch_mm": pitch,
        "pitch_clear_mm": pitch - t,
        "intermediate_cross_ties": n // 2 - 2,
        "steel_core_pct": 100 * As / (w * H),
        "pitch_core_max_mm": strict,
        "pitch_gross_max_mm": gross,
        "hook_tail_mm": hook,
        "hoop_leg_mm": leg,
        "Ash_required_mm2": ash,
        "Ash_provided_mm2": area(t),
        "width_mm": w,
        "stack_mm": H,
        "width_margin_mm": available - w,
        "gap_across_mm": cx,
        "gap_rows_mm": cy,
        "anchorage_500_mm": 54 * d,
        "anchorage_550_mm": ext,
        "horizontal_projection_mm": end,
        "seat_margin_mm": L - end,
        "shared_pier_remaining_mm": 4000 - 2 * end,
        "face_margin_mm": depth / 2 - top - face,
        "vertical_extent_mm": face + ext * math.sin(theta),
        "vertical_margin_mm": edge - face - ext * math.sin(theta),
        "V_capacity_kN": vr,
        "N_capacity_kN": nr,
        "box_ratio": score,
    }


def actions(a, depth):
    v, n, m = a.T
    return np.maximum(v, m + n * (depth - 1500) / 2000), n


def check_level(story, geometry, depth, inputs):
    dynamic, static, concurrent, labels, _limits = inputs
    v, n = actions(concurrent, depth)
    result = {}
    vr, nr = geometry["V_capacity_kN"], geometry["N_capacity_kN"]
    for key, values in (
        ("elastic", static),
        ("independent", dynamic),
        ("sample", concurrent),
    ):
        a, b = actions(values, depth)
        ratio = a / vr + b / nr
        result[key] = float(ratio.max())
        if key == "sample":
            k = int(ratio.argmax())
            cursor = k
            for job, tag, time in labels:
                if cursor < len(time):
                    break
                cursor -= len(time)
            result.update(
                job=job,
                object=tag,
                record_s=time[cursor],
                sample_V_kN=concurrent[k, 0],
                sample_N_kN=n[k],
                sample_M_face_kNm=v[k],
            )
    check(
        result["sample"] <= result["independent"] * 1.00003
        and max(result["independent"], result["elastic"])
        <= geometry["box_ratio"] * 1.00001,
        story,
    )
    return result


def collect():
    check(
        plates == candidate
        and depths == (1500, 1600, 1700, 1800, 1900, 2000)
        and L == 1920
        and fy == 550,
        "Review 55 design basis",
    )
    face, vertical = ledger()
    summary, options = [], []
    env, el, samples = archive()
    for story, *inputs in cases(env, el, samples):
        dynamic, static, _concurrent, _labels, (vo, to, mo) = inputs
        peak = np.maximum(dynamic.max(axis=0), static.max(axis=0))
        for name, plate in (
            ("Retained", retained[story - 1]),
            ("Candidate", plates[story - 1]),
            ("Revised", plates[story - 1]),
        ):
            revised = name == "Revised"
            outer = 102 if revised else face[story]
            fc = (70 if story <= 5 else 65 if story <= 12 else 45) if revised else 45
            credit = 415 if revised else 550
            space = (600 - plate) / 2 - outer - 50
            offset = (plate / 2 + 300 - outer) / 2
            for D in depths:
                perimeter = trim(
                    story,
                    D,
                    space,
                    20 * area(22) if revised else vertical[story],
                    75 if revised else 125,
                )
                delta = (D - 1500) / 2000
                box_v = max(peak[0], peak[2] + delta * peak[1])
                info = dict(
                    plan=name,
                    storey=story,
                    depth_mm=D,
                    plate_mm=plate,
                    outer_zone_mm=outer,
                    fck_MPa=fc,
                    tie_credit_MPa=credit,
                    strip_available_mm=space,
                    centre_mm=offset,
                    peak_V_kN=peak[0],
                    peak_N_kN=peak[1],
                    peak_M_shifted_kNm=box_v,
                    transverse_V_kN=vo,
                    transverse_T_kNm=to + vo * delta,
                    transverse_M_kNm=mo,
                    IS_gross_elastic=1000 * static[:, 0].max() / (600 * D * 2),
                    **perimeter,
                )
                for gap in (25, 40):
                    pool = list(
                        candidate_rows(
                            story,
                            D,
                            space,
                            perimeter["trim_reserve_mm"],
                            gap,
                            box_v,
                            peak[1],
                            fc,
                            credit,
                        )
                    )
                    check(len(pool) > 0, (story, D))
                    for dia in BARS:
                        items = [c for c in pool if c[3] == dia]
                        if items:
                            entry = describe(
                                best(items),
                                D,
                                perimeter["trim_reserve_mm"],
                                story,
                                space,
                            )
                        else:
                            entry = {"geometry": "No straight projection", "db_mm": dia}
                        options.append(
                            dict(
                                plan=name,
                                storey=story,
                                depth_mm=D,
                                plate_mm=plate,
                                gap_rule_mm=gap,
                                strip_available_mm=space,
                                **entry,
                            )
                        )
                    g1 = describe(
                        best(pool), D, perimeter["trim_reserve_mm"], story, space
                    )
                    if gap == 40:
                        info.update(
                            gap40_geometry=g1["geometry"],
                            gap40_ratio=g1["box_ratio"],
                            gap40_db_mm=g1["db_mm"],
                            gap40_each_n=g1["each_n"],
                        )
                    else:
                        viable = [a for a in pool if a[0] == 0 and a[1] <= 1.0]
                        if viable:
                            trial = min(viable, key=lambda a: (a[2], a[1], a[5]))
                            light = describe(
                                trial, D, perimeter["trim_reserve_mm"], story, space
                            )
                            info.update(
                                {
                                    "light_" + key: light[key]
                                    for key in (
                                        "each_n",
                                        "db_mm",
                                        "angle_deg",
                                        "each_As_mm2",
                                        "hoop_mm",
                                        "pitch_mm",
                                        "box_ratio",
                                    )
                                }
                            )
                        else:
                            info.update(
                                {
                                    "light_" + key: None
                                    for key in (
                                        "each_n",
                                        "db_mm",
                                        "angle_deg",
                                        "each_As_mm2",
                                        "hoop_mm",
                                        "pitch_mm",
                                        "box_ratio",
                                    )
                                }
                            )
                        theta = math.radians(g1["angle_deg"])
                        side = offset * 0.001 * dynamic[:, 0].max() / math.tan(theta)
                        torsion = offset * 0.001 * dynamic[:, 1].max() * math.tan(theta)
                        info.update(
                            **g1,
                            **check_level(story, g1, D, inputs),
                            centred_gap_mm=25 + g1["width_margin_mm"] / 2,
                            diagonal_weak_M_kNm=side,
                            diagonal_T_kNm=torsion,
                            weak_residual_floor_kNm=max(0, side - mo),
                            torsion_residual_floor_kNm=max(
                                0, torsion - to - vo * delta
                            ),
                            status="Lateral and trim review"
                            if g1["geometry"] == "Core pitch" and g1["box_ratio"] <= 1
                            else "Open geometry or demand",
                        )
                summary.append(info)
    check(len(summary) == 450 and len(options) == 7200, "options")
    return summary, options


def optimistic_first(levels):
    """Strip away trim, hoop height, M and anchorage at a governing sampled V and N."""
    row = next(
        x
        for x in levels
        if x["plan"] == "Candidate" and x["storey"] == 1 and x["depth_mm"] == 2000
    )
    v, n = row["sample_V_kN"], row["sample_N_kN"]
    results = []
    for d in BARS:
        if 2 * d + max(d, 25) + 16 + 4 > row["strip_available_mm"]:
            continue
        for count in range(2, 65):
            stack = d + (count - 1) * (d + max(d, 25))
            if stack >= 1920:
                break
            angle = min(
                math.atan((v / n) ** (1 / 3)),
                math.atan2(960, 1000) - math.asin(stack / (2 * math.hypot(960, 1000))),
            )
            C = 1.74 * fy * count * 2 * area(d) / 1000
            results.append(
                (
                    (v / math.sin(angle) + n / math.cos(angle)) / C,
                    2 * count,
                    d,
                    math.degrees(angle),
                )
            )
    print("S1 optimistic V and N only, ratio / bars / diameter / angle", min(results))


if __name__ == "__main__":
    levels, options = collect()
    optimistic_first(levels)
    for label, items in (("DiagonalLevels", levels), ("DiagonalOptions", options)):
        write(label, items)
        print(label, len(items))
