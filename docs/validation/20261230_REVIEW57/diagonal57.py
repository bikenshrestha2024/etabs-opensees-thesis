"""Audit the revised Trial 3 diagonals using closed actions and tables only.
[REF docs/source/docs/validation/20261230_REVIEW57/diagonal57.py.md]
[REF README_diagonal.md]
"""

import math
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path

for name in (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
):
    os.environ[name] = "1"
os.environ["MKL_THREADING_LAYER"] = "SEQUENTIAL"
import psutil

if os.name == "nt":
    psutil.Process().nice(psutil.IDLE_PRIORITY_CLASS)
else:
    os.nice(15)

here = Path(__file__).resolve().parent
sys.path[:0] = [str(here.parent / f"20261230_REVIEW{i}") for i in (55, 56)]
from coupling55 import archive, check, common, np, out, pd, read, rows, schedule, sha
from diagonal55 import area, check_level
from diagonal56 import grid

q = out / "Study57/Review"
base = out / "OutriggerBeams/T3"
tables = base / "Tables"
pin = "de2161854a32a4e15ecae0a62a33da68d6d22568c90780d00b73ac137ba8f157"
seat = 1920
tol = math.radians(0.1)


def write(label, data):
    path = q / f"Diagonal{label}57.csv"
    body = (
        pd.DataFrame(data)
        .to_csv(index=False, lineterminator="\n", float_format="%.12g")
        .encode()
    )
    if path.exists():
        check(path.read_bytes() == body, path)
    else:
        with path.open("xb") as f:
            f.write(body)
    print(path.name, len(data))


def bars():
    digest = read(tables / "Digest.json")
    check(
        digest["WallAndHeader.json"] == pin
        and all(sha(tables / f) == h for f, h in digest.items()),
        "T3 table revision",
    )
    plan = read(tables / "WallAndHeader.json")
    index = common / "Bars/M2/HeaderMap.csv"
    check(
        sha(index)
        == "53925da94c4ba177dd6929ff145eb8eb687fcb0fb1962a8cd9a964eb3b497c3e",
        "tags",
    )
    tags = {x["opening"]: x["object"] for x in rows(index)}
    headers = {x["beam"]: x for x in plan["coupling_beams"]}
    check(
        len(headers) == len(plan["coupling_beams"]) == len(tags) == 100
        and headers.keys() == tags.keys()
        and len(plan["walls"]) == 225
        and plan["steel_fy_MPa"] == 550,
        "T3 identity",
    )
    check(
        all(x["fck_MPa"] == 45 and x["thickness_mm"] == 600 for x in plan["walls"]),
        "walls",
    )
    wall = {}
    for s in range(1, 26):
        adjacent = [
            x
            for x in plan["walls"]
            if x["stack"].startswith("X") and round(x["z_m"] / 4) + 1 == s
        ]
        check(sorted(x["length_mm"] for x in adjacent) == [2000] * 4 + [4000] * 2, s)
        check({x["end_hoops"]["hoop_mm"] for x in adjacent} == {12}, s)
        wall[s] = max(
            (
                x["horizontal_bars"][0],
                x["horizontal_bars"][1],
                x["end_bars"][1],
                x["web_bars"][0],
                x["web_bars"][1],
            )
            for x in adjacent
        )
    return headers, tags, wall


def elastic(tags):
    inputs = []
    result = defaultdict(list)
    for layout in [f"M{i}" for i in range(7)]:
        receipt = read(
            base / ("Built.json" if layout == "M5" else f"Built_{layout}.json")
        )
        case = base / "Cases" / layout
        model = case / "OpenSees_Complete_Model_Data_V118.json"
        config = case / "OpenSees_Complete_Model_Config_V118.json"
        check(
            receipt["layout"] == layout
            and receipt["model_sha256"] == sha(model)
            and receipt["config_sha256"] == sha(config),
            layout,
        )
        raw = read(model)
        plate = Counter(
            (
                x["properties"]["steel_plate_m"],
                sum(raw["nodes"][str(i)][2] for i in x["nodes"]) / 4 < 20,
            )
            for x in raw["shells"]
            if x["properties"].get("steel_plate_m")
        )
        check(plate == {(0.036, False): 2560, (0.055, True): 640}, layout)
        paths = sorted(
            case.glob(
                "0*/RUNS/LINEAR_FOUNDATION_ULS/*/*/02_RESULTS/Native_Wall_Section_Actions.csv"
            )
        )
        check(len(paths) == 33, layout)
        matrix = {}
        for p in paths:
            name = p.parents[2].name
            source = p.with_name("Linear_Combination_Source.json")
            src = read(source)
            check(
                name not in matrix
                and src["model_sha256"] == receipt["model_sha256"]
                and src["config_sha256"] == receipt["config_sha256"]
                and src["coupling_beam_basis"] == "TBI",
                name,
            )
            group = {}
            for x in rows(p):
                if x["kind"] != "COUPLING_BEAM":
                    continue
                tag = tags[x["member"]]
                key = tag, x["cut"]
                check(
                    key not in group
                    and x["combination"] == name
                    and float(x["length_m"]) == 2
                    and float(x["thickness_m"]) == 0.6
                    and x["material"] == "M45"
                    and math.isclose(float(x["z_high_m"]) - float(x["z_low_m"]), 1.5),
                    key,
                )
                group[key] = np.array(
                    [float(x[c]) for c in ("V_in_kN", "P_kN", "M_in_kNm")]
                )
            check(len(group) == 200, name)
            inputs.append(
                {
                    "layout": layout,
                    "case": name,
                    "model_sha256": src["model_sha256"],
                    "config_sha256": src["config_sha256"],
                    "source_sha256": sha(source),
                    "actions_sha256": sha(p),
                    "bars_sha256": pin,
                }
            )
            matrix[name] = group
        for name, group in matrix.items():
            modal = name.startswith("MRSM")
            if modal and "_NEG_" in name:
                continue
            for (tag, face), z in group.items():
                if modal:
                    check("_POS_" in name, name)
                    paired = matrix[name.replace("_POS_", "_NEG_")][tag, face]
                    z = np.maximum(abs(z), abs(paired))
                result[tag].append(
                    (layout, name.replace("_POS_", "_PM_") if modal else name, face, *z)
                )
    check(len(result) == 100 and len(inputs) == 231, "elastic")
    return inputs, result


def schedule_check(s, row, wall):
    count, d = row["diagonal_bars"]
    hoop, pitch, sets = row["diagonal_hoops_mm"]
    a = math.radians(row["diagonal_angle_deg"])
    ts = 55 if s <= 5 else 36
    As = count * area(d)
    vr = 1.74 * 550 * As * math.sin(a) / 1000
    nr = vr / math.tan(a)
    check(
        row["fck_MPa"] == 45
        and math.isclose(As, row["diagonal_provided_mm2"])
        and math.isclose(vr, row["design_strength_kN"])
        and sets == 2,
        row["beam"],
    )
    # Two columns. T3 states count and number of links, not their placement.
    w, H = 3 * d + 2 * hoop, (count - 1) * d + 2 * hoop
    leg = max(w, (count // 4) * 2 * d + 2 * hoop + d)
    ratio = max(0.18 * ((w + 80) * (H + 80) / (w * H) - 1), 0.05)
    ash = pitch * leg * 45 * ratio
    bend = max(4, math.ceil(2 * max(0, 2 * hoop - d / 2) * (1 - math.sqrt(0.5))))
    ext = 59.4 * d

    def face(angle, h):
        return 1000 * math.tan(angle) + h / (2 * math.cos(angle))

    def seat_need(angle, h):
        return ext * math.cos(angle) + h * math.sin(angle) / 2

    def vertical(angle, h):
        return face(angle, h) + ext * math.sin(angle)

    zmax = 710 if s == 25 else 1900
    # Include both floor cages where the diagonal enters the next storey.
    hs, sp, db, web, vpitch = wall[s]
    thick = max(40 + wall[t][0] + wall[t][2] for t in (s, min(25, s + 1)))
    leaf = (600 - ts) / 2
    lane = leaf - thick - 12 - 50
    height = 3800 if s in (13, 25) else 4000
    nedge = math.ceil((height - 1500) / sp)
    per = max(1, math.floor((lane + 25) / (hs + 25)))
    trim = 40 + 10 + math.ceil(nedge / (2 * per)) * (hs + 25)
    return {
        "storey": s,
        "plate_mm": ts,
        "each_n": count,
        "db_mm": d,
        "angle_deg": row["diagonal_angle_deg"],
        "link_mm": hoop,
        "pitch_mm": pitch,
        "each_area_mm2": As,
        "V_capacity_kN": vr,
        "N_capacity_kN": nr,
        "nominal_V_kN": vr / 0.87,
        "straight_550_mm": ext,
        "centreline_mm": ext * math.cos(a),
        "projected_mm": seat_need(a, H),
        "seat_margin_mm": seat - seat_need(a, H),
        "face_margin_mm": 710 - face(a, H),
        "tip_margin_mm": zmax - vertical(a, H),
        "corner_increment_mm": bend,
        "seat_adjusted_mm": seat - seat_need(a - tol, H + bend),
        "face_adjusted_mm": 710 - face(a + tol, H + bend),
        "tip_adjusted_mm": zmax - vertical(a + tol, H + bend),
        "wall_end_db_mm": db,
        "wall_horizontal_mm": hs,
        "wall_face_mm": thick,
        "cage_w_mm": w,
        "cage_H_mm": H,
        "leaf_mm": leaf,
        "nominal_lane_margin_mm": leaf - thick - d - w,
        "both_gaps_margin_mm": leaf - thick - 50 - w,
        "wall_link_lane_mm": lane,
        "detail_margin_mm": lane - w - bend,
        "span_margin_mm": 426 - 2 * (w + bend) - 25,
        "split_leg_mm": leg,
        "pitch_clear_mm": pitch - hoop,
        "core_max_pitch_mm": min(w, H) / 4,
        "gross_max_pitch_mm": min(w + 80, H + 80) / 4,
        "Ash_mm2": area(hoop),
        "Ash_ratio_550": ash / 550 / area(hoop),
        "Ash_ratio_415": ash / 415 / area(hoop),
        "edge_d20_count": nedge,
        "edge_vertical_mm2": math.ceil(2000 / vpitch) * area(web),
        "trim_reserve_mm": trim,
        "trim_margin_mm": 750 - trim - face(a + tol, H + bend),
        "opening_mm": height - 1500,
        "offset_mm": (ts / 2 + 300 - thick - 12) / 2,
    }


def adjusted(g, static, dynamic, active, labels):
    """One assembly sensitivity. No slot, bond or lateral resistance is assigned."""
    old = g["each_n"]
    n, angle = {14: (14, 24.25), 10: (10, 27.25), 6: (8, 28.5), 12: (12, 9.75)}[old]
    H = (n - 1) * 32 + 32 + 10
    w = 138
    cell = max(w, (n // 4) * 64 + 64 + 10)
    util = (
        41
        * cell
        * 45
        / 415
        * max(0.05, 0.18 * ((w + 80) * (H + 80) / (w * H) - 1))
        / area(16)
    )
    lo, hi = math.radians(angle) - tol, math.radians(angle) + tol
    face = 1000 * math.tan(hi) + H / (2 * math.cos(hi))
    tip = face + 1900.8 * math.sin(hi)
    end = 1900.8 * math.cos(lo) + H / 2 * math.sin(lo)
    vertical = (710 if g["storey"] == 25 else 1900) - tip
    check(face < 710 and vertical > 0 and end < seat and util <= 1, (n, face, tip))
    cap = 1.74 * 0.55 * area(32) * n
    vr, nr = cap * math.sin(lo), cap * math.cos(hi)
    peak = np.maximum(dynamic.max(axis=0), static.max(axis=0))
    box = max(peak[0], peak[2]) / vr + peak[1] / nr
    inp = (dynamic, static, active, labels, None)
    use = check_level(
        g["storey"],
        {"box_ratio": box, "V_capacity_kN": vr, "N_capacity_kN": nr},
        1500,
        inp,
    )
    return {
        "storey": g["storey"],
        "old_count": old,
        "each_n": n,
        "db_mm": 32,
        "angle_deg": angle,
        "link_mm": 16,
        "pitch_mm": 41,
        "pitch_clear_mm": 25,
        "confinement_415": util,
        "core_pitch_limit_mm": w / 4,
        "gross_pitch_limit_mm": (w + 80) / 4,
        "seat_margin_mm": seat - end,
        "tip_margin_mm": vertical,
        "face_margin_mm": 710 - face,
        "lane_margin_mm": g["wall_link_lane_mm"] - w,
        "trim_margin_mm": 750 - g["trim_reserve_mm"] - face,
        "V_capacity_kN": vr,
        "N_capacity_kN": nr,
        **use,
        "status": "Core pitch, transfer and lateral equilibrium open",
    }


def trials(headers, tags, wall, ela):
    env, _, samples = archive()
    # Per opening matrices retain the original axes, member and signed elastic face.
    point = defaultdict(list)
    for job, names, clock, values in samples:
        for i, tag in enumerate(names):
            v, n, m = values[:, i, :].T
            point[tag].append((job, clock, np.column_stack((v, n, m + v))))
    tested, groups, altered = [], [], []
    for name, tag in sorted(tags.items(), key=lambda x: (schedule[x[1]], x[0])):
        s = schedule[tag]
        g = schedule_check(s, headers[name], wall)
        vr, nr = g["V_capacity_kN"], g["N_capacity_kN"]
        static = np.abs(np.array([x[3:] for x in ela[tag]]))
        d = env[env.member == tag]
        dynamic = d[["V_kN", "N_kN", "M_face_kNm"]].to_numpy()
        active = np.vstack([x[2] for x in point[tag]])
        labels = [(job, tag, t) for job, t, _ in point[tag]]
        check(len(labels) == len(d) == 59 and len(active) == 17909, tag)

        def ratio(matrix, vr=vr, nr=nr):
            v, n, m = matrix.T
            return np.maximum(v, m) / vr + n / nr

        index = int(np.argmax(ratio(static)))
        j = int(np.argmax(ratio(dynamic)))
        limit = np.maximum(static.max(axis=0), dynamic.max(axis=0))
        box = max(limit[0], limit[2]) / vr + limit[1] / nr
        use = check_level(
            s, dict(g, box_ratio=box), 1500, (dynamic, static, active, labels, None)
        )
        e = g["offset_mm"] / 1000
        tested.append(
            {
                "object": tag,
                "opening": name,
                **g,
                **use,
                "elastic_layout": ela[tag][index][0],
                "case": ela[tag][index][1],
                "face": ela[tag][index][2],
                "elastic_V_kN": ela[tag][index][3],
                "elastic_N_kN": ela[tag][index][4],
                "elastic_M_kNm": ela[tag][index][5],
                "independent_job": d.iloc[j].job,
                "box": box,
                "history_V_kN": dynamic[:, 0].max(),
                "history_shear_ratio": dynamic[:, 0].max() / vr,
                "history_over_nominal": dynamic[:, 0].max() * 0.87 / vr,
                "offset_weak_kNm": e * limit[0] * nr / vr,
                "offset_T_kNm": e * limit[1] * vr / nr,
                "status": "Open transfer",
            }
        )
        groups.append((s, tag, dynamic, static, active, labels))
        altered.append(
            {"opening": name, **adjusted(g, static, dynamic, active, labels)}
        )
    check(len(tested) == 100, "all headers")
    return tested, groups, altered


def remedies(tested, groups):
    ret = []
    for s in range(1, 26):
        g = next(x for x in tested if x["storey"] == s)
        inputs = [x for x in groups if x[0] == s]
        dyn, sta, obs = (np.vstack([x[i] for x in inputs]) for i in (2, 3, 4))
        labels = [t for r in inputs for t in r[5]]
        peak = np.maximum(dyn.max(axis=0), sta.max(axis=0))
        top = g["trim_reserve_mm"]
        for D in (1500, 1800, 2000, 2100, 2200, 2400):
            n = peak[1]
            v = max(peak[0], peak[2] + n * (D - 1500) / 2000)
            for copies, cols in ((1, 2), (2, 1), (2, 2)):
                for allowance in (0, 80):
                    options = []
                    for w, k, d, t, H, lo, hi, pitch, req, h in grid(
                        D, top, s == 25, cols, allowance
                    ):
                        lane = copies * w + (copies - 1) * 25
                        a = min(hi, max(lo, math.atan((v / max(n, 0.0001)) ** (1 / 3))))
                        F = 1.74 * 0.55 * area(d) * k * copies
                        vr, nr = F * math.sin(a - tol), F * math.cos(a + tol)
                        options.append(
                            (lane, v / vr + n / nr, k, d, t, pitch, H, a, vr, nr)
                        )
                    possible = [
                        x
                        for x in options
                        if x[0] <= g["wall_link_lane_mm"] and 2 * x[0] + 25 <= 426
                    ]
                    lane, r, k, d, t, p, H, a, vr, nr = min(
                        possible or options, key=lambda x: (x[1], x[0])
                    )
                    clears = [x for x in options if x[1] <= 1]
                    use = check_level(
                        s,
                        {"box_ratio": r, "V_capacity_kN": vr, "N_capacity_kN": nr},
                        D,
                        (dyn, sta, obs, labels, None),
                    )
                    ret.append(
                        {
                            "storey": s,
                            "depth_mm": D,
                            "opening_mm": g["opening_mm"] + 1500 - D,
                            "arrangement": "Offset" if copies == 1 else "Mirrored",
                            "columns": cols,
                            "pitch_basis": "Gross sensitivity" if allowance else "Core",
                            "width_fit": int(bool(possible)),
                            "available_mm": g["wall_link_lane_mm"],
                            "lane_mm": lane,
                            "margin_mm": g["wall_link_lane_mm"] - lane,
                            "min_lane_for_box_mm": min(clears)[0] if clears else None,
                            "each_n": copies * k,
                            "db_mm": d,
                            "hoop_mm": t,
                            "pitch_mm": p,
                            "angle_deg": math.degrees(a),
                            "projected_mm": 59.4 * d * math.cos(a - tol)
                            + H / 2 * math.sin(a - tol),
                            "V_capacity_kN": vr,
                            "N_capacity_kN": nr,
                            "box": r,
                            **use,
                            "status": "Open lateral balance"
                            if possible and r <= 1
                            else "Demand or geometry",
                        }
                    )
    return ret


def main():
    headers, tags, wall = bars()
    sources, ela = elastic(tags)
    result, data, altered = trials(headers, tags, wall, ela)
    remedies_table = remedies(result, data)
    df = pd.DataFrame(result)
    print(
        df[["elastic", "sample", "independent", "history_shear_ratio"]].max().to_dict()
    )
    print(pd.DataFrame(altered)[["elastic", "sample", "independent"]].max().to_dict())
    check(
        math.isclose(max(x["elastic"] for x in result), 0.9429545627486179),
        "T3 elastic",
    )
    check(
        len(remedies_table) == 900 and sha(tables / "WallAndHeader.json") == pin,
        "T3 unchanged",
    )
    return sources, result, remedies_table, altered


if __name__ == "__main__":
    for label, records in zip(("Sources", "Checks", "Remedy", "Repair"), main()):
        write(label, records)
