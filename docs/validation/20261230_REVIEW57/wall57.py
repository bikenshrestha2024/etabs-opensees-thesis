"""Review 57. Read saved wall components and test signed stiffness sensitivities.
[REF docs/source/docs/validation/20261230_REVIEW57/wall57.py.md]
[REF README_wall.md, ../20261230_REVIEW55/wall55.py, ../20261230_OUTRIGGER_BEAMS/check_trials.py]
"""

import argparse
import csv
import hashlib
import io
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [
    str(HERE.parent / n) for n in ("20261230_REVIEW56", "20261230_OUTRIGGER_BEAMS")
]
from check_trials import MODEL, held_walls
from wall56 import PLATE, PORTAL, check, np, plate_index, rc, sha, snapshots

from components.nbc105 import reinforcement_design as rd
from components.nonlinear_time_history import wall_steel_plates as wsp

MESH = "de2161854a32a4e15ecae0a62a33da68d6d22568c90780d00b73ac137ba8f157"
T3 = HERE.parents[3] / "outputs/OutriggerBeams/T3"
OLD = (55,) * 5 + (36,) * 20
NEW = {
    "X": (150,) * 3 + (140,) * 2 + (130,) * 8 + (115,) + (100,) * 4 + (85,) * 7,
    "Y": (150,) * 5 + (120,) * 2 + (100,) * 6 + (65,) * 11 + (100,),
}


def read(path):
    return json.loads(path.read_bytes())


def schedule():
    table = HERE.parent / "20261230_FINAL_SIZES/Tables/WallAndHeader.json"
    if not table.exists():
        table = T3 / "Tables/WallAndHeader.json"
    raw = table.read_bytes().replace(b"\r\n", b"\n")
    check(MESH in (sha(table), hashlib.sha256(raw).hexdigest()), "wrong revision of T3")
    data = read(table)
    check(data["steel_fy_MPa"] == 550 and data["confine_all_ends"], "grade")
    walls = {r["pier"]: r for r in data["walls"]}
    levels = sorted({r["z_m"] for r in walls.values()})
    check(len(walls) == len(data["walls"]) == 225 and len(levels) == 25, "piers")
    for w in walls.values():
        f = levels.index(w["z_m"]) + 1
        w["floor"] = f
        L = w["length_mm"]
        count, dia = w["end_bars"]
        web, sv = w["web_bars"]
        hor, sh = w["horizontal_bars"]
        hoops = w["end_hoops"]
        check(
            L in (2000, 4000, 6000) and w["thickness_mm"] == 600 and w["fck_MPa"] == 45,
            "pier",
        )
        check(
            count == 3 * L / 1000
            and (dia, web, sv, hor, sh)
            == ((36, 25, 150, 20, 100) if f <= 5 else (25, 20, 150, 20, 125)),
            "T3 mesh",
        )
        check(
            hoops["hoop_mm"] == 12
            and hoops["spacing_mm"] == 100
            and w["end_zone_mm"] == L / 5,
            "end",
        )
        for calc, key in (
            (count * rc.bar_area(dia) / (L / 5), "end_ratio"),
            (2 * rc.bar_area(web) / sv, "web_ratio"),
            (2 * rc.bar_area(hor) / sh, "horizontal_ratio"),
        ):
            check(math.isclose(calc, 600 * w[key]), key)
    return walls


def mesh(w, t):
    L = w["length_mm"]
    net = 600 - t
    # Nominal T3 steel areas on the gross width, carried unchanged to the net leaf pair.
    rho = 600 * (0.4 * w["end_ratio"] + 0.6 * w["web_ratio"]) / net
    h = w["horizontal_ratio"] * 600 * 1000
    cap = 0.8 * net * L * 0.62 * math.sqrt(45) / 1000
    req = {}
    for fy in (415, 500, 550):
        d = rd.rc_wall_shear_design(
            thickness_mm=net,
            wall_length_mm=L,
            fck_mpa=45,
            fy_mpa=fy,
            vertical_ratio=rho,
            horizontal_spacing_mm=1000,
            factored_shear_kn=0.999 * cap,
            rectangular=True,
        )
        req["ceiling_use_" + str(fy)] = d["required_horizontal_mm2"] / h
    tc = d["concrete_shear_strength_mpa"]
    bar = 0.8 * L / 1000 * (tc * net + 0.87 * 415 * h / 1000)
    return {
        "vertical_net_pct": 100 * rho,
        "horizontal_mm2_m": h,
        "tc_MPa": tc,
        "bar_cap_415_kN": bar,
        "cap_M45_kN": cap,
        **req,
    }


def elastic(walls):
    check(rd.FY == 500, "check_trials default changed")
    cases = []
    rows = []
    for i in range(7):
        name = f"M{i}"
        case = T3 / "Cases" / name
        receipt = read(T3 / ("Built.json" if i == 5 else f"Built_{name}.json"))
        cfg = case / "OpenSees_Complete_Model_Config_V118.json"
        mh, ch = sha(case / MODEL), sha(cfg)
        check(
            receipt["trial"] == "T3"
            and receipt["layout"] == name
            and (mh, ch) == (receipt["model_sha256"], receipt["config_sha256"]),
            name,
        )
        check(tuple(read(cfg)["core_trial"]["plate_schedule_mm"]) == OLD, "plate map")
        folders = rd.design_folders(case, mh)
        check(
            len(folders) == 49 and sum("ULS" in k for k in folders) == 33,
            "elastic coverage",
        )
        for k, v in sorted(folders.items()):
            f = v / "Linear_Combination_Source.json"
            s = read(f)
            check(
                (s["model_sha256"], s["config_sha256"]) == (mh, ch)
                and s["wall_concrete"] == "BESIDE_PLATE"
                and s["coupling_beam_basis"] == "TBI"
                and len(set(s["physical_supports"])) == 32
                and s["limit_state"] in k,
                k,
            )
            cases.append(
                {
                    "layout": name,
                    "combination": k,
                    "model": mh,
                    "config": ch,
                    "source": sha(f),
                    "actions": sha(v / "Native_Wall_Section_Actions.csv"),
                    "folder": v.relative_to(T3).as_posix(),
                }
            )
        # Actions reads only saved forces. Do not call members(), gather() or any solver.
        a = rd.Actions(folders)
        a.plates = wsp.of_piers(read(case / MODEL), mh)
        ew = held_walls(a, walls)
        check(len(ew) == 225 and {v["pier"] for v in ew} == set(walls), "coverage")
        for r in ew:
            w = walls[r["pier"]]
            t = OLD[w["floor"] - 1]
            q = mesh(w, t)
            check(
                t == r["plate_mm"]
                and w["length_mm"] == r["length_mm"]
                and math.isclose(r["horizontal_use"], q["ceiling_use_500"]),
                "steel basis",
            )
            fields = (
                "pier",
                "length_mm",
                "net_mm",
                "plate_mm",
                "use",
                "case",
                "bending_use",
                "out_of_plane_use",
                "shear_case",
                "shear_face",
                "V_kN",
                "shear_use",
                "plate_shear_use",
                "plate_use",
                "reason",
            )
            rows.append(
                {
                    "layout": name,
                    "storey": w["floor"],
                    **{k: r[k] for k in fields},
                    "end_use": r["end_zone_push_kN"] / r["end_zone_strength_kN"],
                    "peak_V_vs_bar_415": r["V_kN"] / q["bar_cap_415_kN"],
                    "plate_to_RC_GA": r["plate_share"]["V"],
                    **q,
                }
            )
    return {"WallSources57": cases, "WallElastic57": rows}


def at_cut(info, time, a, w):
    j = info["storey"] - 1
    axis = info["pier"][0]
    L = info["length_mm"]
    check(j + 1 == w["floor"] and L == w["length_mm"], "location")
    to = OLD[j]
    bo = 600 - to
    v, p, r, l = (a[:, x] for x in (0, 6, 12, 18))
    vt = p + r
    k = int(abs(r).argmax())
    q = mesh(w, to)
    vo = q["cap_M45_kN"]
    co = abs(r) / vo
    tr = (PORTAL if axis == "X" else PLATE)[j]
    t = NEW[axis][j]
    b = 600 - t
    cap = vo * b / bo
    fy = 440 if t == 150 else 335
    cap_p = 0.54 * t * L * fy / 1000
    frozen = abs(r[k]) / cap
    # Keep each historical force on the component where it was recovered.
    n, m = a[:, 13], a[:, 14]
    curve = rc.wall_curve(
        L, bo, w["web_ratio"] * 600 / bo, w["end_ratio"] * 600 / bo, L / 5, 45, 550
    )
    flexure = rc.use(abs(m), rc.moment_capacity(curve, n))
    finite = np.isfinite(flexure)
    end_As = w["end_ratio"] * 600 * L / 5
    end_cap = (0.4 * 45 * (bo * L / 5 - end_As) + 0.67 * 550 * end_As) / 1000
    end = np.maximum(0, 0.2 * n + 1000 * abs(m) / (0.8 * L)) / end_cap
    index = plate_index(L, to, p, a[:, 7], a[:, 8])
    check(abs(v[k]) > 1e-8 and np.isfinite(index).all(), "share or interaction")
    observed = {
        **info,
        "old_t": to,
        "old_RC_limit": vo,
        "record_s": time[k],
        "V": v[k],
        "Vp": p[k],
        "Vr": r[k],
        "Vl": l[k],
        "RC_pct": 100 * r[k] / v[k],
        "plate_pct": 100 * p[k] / v[k],
        "link_pct": 100 * l[k] / v[k],
        "Nrc": a[k, 13],
        "Mrc": a[k, 14],
        "Np": a[k, 7],
        "Mp": a[k, 8],
        "tau_RC": abs(r[k]) * 1000 / (0.8 * bo * L),
        "M45_RC": co[k],
        "M50_RC": co[k] * math.sqrt(45 / 50),
        "M45_bar415_T3": abs(r[k]) / q["bar_cap_415_kN"],
        "M45_bar415_all100": abs(r[k])
        / (
            q["bar_cap_415_kN"]
            + 0.8
            * L
            / 1000
            * 0.87
            * 415
            * q["horizontal_mm2_m"]
            / 1000
            * (w["horizontal_bars"][1] / 100 - 1)
        ),
        "T3_RC_NM_max_finite": flexure[finite].max() if finite.any() else "",
        "T3_RC_NM_outside": int((~finite).sum()),
        "T3_RC_NM_over_finite": int(((flexure > 1) & finite).sum()),
        "T3_RC_end": end.max(),
        "T3_RC_end_s": time[end.argmax()],
        "old_plate_NMV": index.max(),
        "old_plate_NMV_s": time[index.argmax()],
        "M45_exceeds": int((co > 1).sum()),
        "M50_exceeds": int((co > math.sqrt(50 / 45)).sum()),
        "M45_excess_kN": max(0, abs(r[k]) - vo),
        "M45_net_req": co[k] * bo,
        "M45_L_req": co[k] * L,
        "opposed_exceeds": int(((p * r < 0) & (co > 1)).sum()),
        "R56_t": tr,
        "R56_frozen_M50": co[k] * bo / (600 - tr) * math.sqrt(45 / 50),
        "R57_t": t,
        "R57_frozen_M45": frozen,
        "R57_min_delta_at_Vr_peak": max(0, abs(r[k]) - cap),
        "R57_uniform_RC_limit": cap,
        "R57_reduction_pct_at_Vr_peak": 100 * max(0, 1 - 1 / frozen),
        "R57_min_plate_abs_at_Vr_peak": max(0, abs(vt[k]) - cap),
    }
    # The signed starting history is retained. The mismatch goes through a
    # common strain increment. No post-hoc clipping at either capacity.
    s0 = r * (b / bo)
    p0 = p * (t / to)
    mismatch = vt - s0 - p0
    check(
        abs(mismatch - (t - to) * (r / bo - p / to)).max() < 1e-7,
        "linearised correction",
    )
    # Min over ALL passive positive incremental stiffness ratios in [0,1].
    floor = (
        np.maximum(
            0, np.maximum(np.minimum(s0, s0 + mismatch), -np.maximum(s0, s0 + mismatch))
        )
        / cap
    )
    h = int(floor.argmax())
    result = {
        **info,
        "new_t": t,
        "plate_fy": fy,
        "cap_RC": cap,
        "cap_plate": cap_p,
        "min_possible_M45": floor[h],
        "min_possible_M50": floor[h] * math.sqrt(45 / 50),
        "min_exceeds": int((floor > 1).sum()),
        "at_s": time[h],
        "at_RC": r[h],
        "at_plate": p[h],
        "at_total_no_link": vt[h],
        "at_scaled_RC": s0[h],
        "at_scaled_plate": p0[h],
        "at_mismatch": mismatch[h],
        "min_shift_kN": max(0, (floor[h] - 1) * cap),
        "min_shift_pct": 100 * max(0, 1 - 1 / floor[h]) if floor[h] else 0,
    }
    gs = 200000 / 2.6
    gc = 5000 * math.sqrt(45) / 2.4
    for name, beta in (("G", 1.0), ("half", 0.5)):
        xo = beta * gc * bo / (beta * gc * bo + gs * to)
        xn = beta * gc * b / (beta * gc * b + gs * t)
        # Replaying the original dimensions must reproduce each saved component.
        check(np.max(abs(r + xo * (vt - r - p) - r)) < 1e-7, "recovery")
        vr = s0 + xn * mismatch
        vp = p0 + (1 - xn) * mismatch
        check(np.max(abs(v - vr - vp - l)) < 1e-6, "balance")
        rr = abs(vr) / cap
        u = int(rr.argmax())
        result.update(
            {
                name + "_" + key: value
                for key, value in {
                    "RC_frac": xn,
                    "old_zero": abs(xo * vt).max() / vo,
                    "old_zero_error_kN": abs(xo * vt - r).max(),
                    "old_zero_at_RC_peak": xo * vt[k],
                    "zero": abs(xn * vt).max() / cap,
                    "zero_105": 1.05 * abs(xn * vt).max() / cap,
                    "signed": rr[u],
                    "signed_105": rr[u] * 1.05,
                    "exceeds": int((rr > 1).sum()),
                    "signed_plate": abs(vp).max() / cap_p,
                    "at_s": time[u],
                    "vr": vr[u],
                    "vp": vp[u],
                    "signed_at_RC_peak": vr[k],
                }.items()
            }
        )
    return observed, result


def coplanar(group):
    # An ideal transfer to adjacent piers has to equilibrate *simultaneous*
    # forces at the same physical elevation. No shear across openings assumed.
    group.sort(
        key=lambda g: (
            g[0]["length_mm"],
            int(g[0]["pier"].rsplit("_X", 1)[1].split("-")[0]),
        )
    )
    first, time, *_ = group[0]
    check(
        [g[0]["length_mm"] for g in group] == [2000, 2000, 4000]
        and all(np.array_equal(g[1], time) for g in group),
        "line",
    )
    r = np.array([g[2] for g in group])
    p = np.array([g[3] for g in group])
    cap = np.array([g[4] for g in group])[:, None]
    total = r.sum(0)
    use = abs(total) / cap.sum()
    over = (np.maximum(abs(r) - cap, 0)).sum(0)
    # A lower bound on the force that must leave the line's concrete channels,
    # even if transfer within that same line had no geometric constraint.
    deficit = np.maximum(abs(total) - cap.sum(), 0)
    k = int(use.argmax())
    h = int(over.argmax())
    return {
        "job": first["job"],
        "storey": first["storey"],
        "line": first["pier"].split("_")[0],
        "z_m": first["z_m"],
        "states": len(time),
        "sum_cap": cap.sum(),
        "signed_ratio": use[k],
        "sum_abs_ratio": abs(r).sum(0).max() / cap.sum(),
        "above": int((use > 1).sum()),
        "outside_kN": deficit[k],
        "at_s": time[k],
        "Vrc_sum": total[k],
        "Vp_sum": p[:, k].sum(),
        "sum_individual_excess": over[h],
        "excess_s": time[h],
        "left_Vr": r[0, h],
        "right_Vr": r[1, h],
        "middle_Vr": r[2, h],
    }


def histories(walls):
    records = []
    tangents = []
    groups = {}
    lines = []
    for info, time, a in snapshots():
        w = walls[info["pier"]]
        o, x = at_cut(info, time, a, w)
        records.append(o)
        tangents.append(x)
        line = info["pier"].split("_")[0]
        if line.startswith("X"):
            key = info["job"], info["storey"], line, info["z_m"]
            g = groups.setdefault(key, [])
            g.append((info, time, a[:, 12].copy(), a[:, 6].copy(), o["old_RC_limit"]))
            if len(g) == 3:
                lines.append(coplanar(groups.pop(key)))
    check(
        len(records) == 3375
        and sum(r["states"] for r in records) == 8989500
        and len(lines) == 900
        and not groups,
        "coverage",
    )
    check(len({(r["job"], r["cut"]) for r in records}) == 3375, "unique records")
    check(
        math.isclose(
            max(r["R56_frozen_M50"] for r in records), 1.93517262, abs_tol=1e-6
        ),
        "R56",
    )
    return {
        "WallComponents57": records,
        "WallTangent57": tangents,
        "WallLines57": lines,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--verify", action="store_true")
    opts = parser.parse_args()
    walls = schedule()
    saved = histories(walls)
    saved.update(elastic(walls))
    for name, rows in saved.items():
        path = opts.output / (name + ".csv")
        buf = io.StringIO()
        writer = csv.DictWriter(buf, list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
        if opts.verify:
            check(path.read_text(encoding="utf-8") == buf.getvalue(), name)
        else:
            with path.open("x", encoding="utf-8", newline="") as f:
                f.write(buf.getvalue())
        print(name, len(rows), sha(path))


if __name__ == "__main__":
    main()
