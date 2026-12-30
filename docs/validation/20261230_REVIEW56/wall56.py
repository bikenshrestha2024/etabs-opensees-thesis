"""Review 56. Nine signed, closed intervals only. No OpenSees calls.
[REF docs/source/docs/validation/20261230_REVIEW56/wall56.py.md]
[REF README_wall.md, ../20261230_REVIEW55/wall55.py]
"""

import argparse
import csv
import math
import sys
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "20261230_REVIEW55"))
from wall55 import check, np, plate_index, rc, sha, snapshots, table

PLATE = (160, 125, 90, 70, 65) + (55,) * 10 + (36,) * 10
PORTAL = (160,) * 3 + (140,) * 2 + (125,) * 5 + (115,) * 4 + (100,) * 4 + (85,) * 7
FCK, FY, FYV, COVER = 50, 550, 415, 40
HORIZ, SPACING, TIE, PITCH, WIDTH = 25, 75, 16, 45, 145
TAU = 0.62 * math.sqrt(FCK)


@lru_cache(None)
def bars(L, dia):
    zone = L // 5
    count = zone // 200
    starts = np.linspace(COVER, zone - COVER - WIDTH, count)
    offset = TIE + dia / 2
    end = [j for x in starts for j in (x + offset, x + WIDTH - offset)]
    steps = math.ceil(0.6 * L / (55 if dia == 22 else 75))
    pitch = 0.6 * L / steps
    web = zone + (np.arange(steps) + 0.5) * pitch
    y = np.array(end + list(web) + [L - v for v in reversed(end)])
    A = np.array([4] * len(end) + [2] * steps + [4] * len(end)) * rc.bar_area(dia)
    check(
        min(np.diff(starts)) - WIDTH >= 25
        and min(np.diff(y)) - dia >= 25
        and max(np.diff(y)) <= min(0.2 * L, 450),
        "position",
    )
    return y, A, pitch


@lru_cache(None)
def cage(L, t, d):
    b = 600 - t
    leaf = b / 2
    zone = L // 5
    h = leaf - 2 * COVER - HORIZ
    count = zone // 200
    As = 8 * count * rc.bar_area(d)
    y, A, pitch = bars(L, d)
    core = (zone - 2 * COVER) * h
    ash = PITCH * max(WIDTH, h) * FCK / FYV * max(0.18 * (zone * leaf / core - 1), 0.05)
    hoop = rc.bar_area(TIE)
    smax = min(100, 8 * d, leaf / 4, zone / 4)
    pct = As / (zone * b)
    gaps = [
        PITCH - TIE,
        SPACING - HORIZ,
        h - 2 * TIE - 2 * d,
        WIDTH - 2 * TIE - 2 * d,
        min(np.diff(y)) - d,
        (zone - 80 - WIDTH * count) / (count - 1),
    ]
    check(
        0.008 <= As / (zone * 600) <= pct <= 0.06 and d <= min(40, b / 10),
        "diameter or area",
    )
    check(ash <= hoop and PITCH <= smax and max(WIDTH, h) <= 300, ("hoop", L, t, ash))
    check(
        min(gaps) >= 25 and 6 * TIE / math.sqrt(2) < min(WIDTH, h) - 2 * TIE, "spacing"
    )
    Ah = 2 * rc.bar_area(HORIZ) / SPACING
    Av = 2 * rc.bar_area(d) / pitch
    check(min(Ah, Av) / 600 >= 0.0025 and 0.87 * FYV * Ah / b > TAU, "mesh")
    # Full nominal curtain and hoop steel as an additional gravity sensitivity, no deductions.
    extra = A.sum() + Ah * L + 4 * count * (2 * (WIDTH + h) + 12 * TIE) * hoop / PITCH
    return {
        "length_mm": L,
        "gross_mm": 600,
        "plate_mm": t,
        "net_mm": b,
        "leaf_mm": leaf,
        "fck": FCK,
        "fy": FY,
        "fyv": FYV,
        "vertical_mm": d,
        "vertical_pitch": pitch,
        "horizontal_mm": HORIZ,
        "horizontal_pitch": SPACING,
        "Av2_mm2_m": Av * 1000,
        "Ah2_mm2_m": Ah * 1000,
        "total_vertical_mm2": A.sum(),
        "zone_mm": zone,
        "bars_each_end": 8 * count,
        "end_gross_pct": 100 * As / (zone * 600),
        "end_net_pct": 100 * pct,
        "groups_per_leaf_end": count,
        "tie_mm": TIE,
        "tie_pitch": PITCH,
        "pitch_limit": smax,
        "hoop_width": WIDTH,
        "hoop_depth": h,
        "cover_mm": COVER,
        "outer_tie_mm": COVER + HORIZ,
        "face_row_mm": COVER + HORIZ + TIE + d / 2,
        "inner_row_mm": leaf - COVER - TIE - d / 2,
        "plate_gap_mm": COVER,
        "web_corridor_mm": leaf - COVER - HORIZ - d - 50,
        "min_clear_mm": min(gaps),
        "ash_mm2": ash,
        "ash_use": ash / hoop,
        "hook_mm": 6 * TIE,
        "bar_shear_MPa": 0.87 * FYV * Ah / b,
        "stress_cap_MPa": TAU,
        "rc_Vcap_kN": 0.8 * L * b * TAU / 1000,
        "rc_end_kN": (0.4 * FCK * (zone * b - As) + 0.67 * FY * As) / 1000,
        "steel_allowance_mm2": extra,
        "L_t": L / 600,
        "L_t_flag": int(L < 2400),
    }


@lru_cache(None)
def weight(L, j, all25, schedule=PLATE):
    mass = rebar = 0.0
    for k in range(j, 25):
        h = 3.8 if k in (12, 24) else 4.0
        mass += (schedule[k] - (55 if k < 5 else 36)) * h * L * 52e-6
        rebar += (
            cage(L, schedule[k], 22 if schedule[k] > 100 and not all25 else 25)[
                "steel_allowance_mm2"
            ]
            * h
            * 52e-6
        )
    return mass, rebar


@lru_cache(None)
def envelope(L, t, d, steel, div):
    y, A, _ = bars(L, d)
    z = (np.arange(div) + 0.5) * L / div
    axis = L * np.geomspace(0.001, 1e3, div + 1)[:, None]
    slope = np.where(
        axis <= L, 0.0035 / axis, 0.002 / np.maximum(axis - 3 * L / 7, 1e-8)
    )

    def strain(x):
        return np.vstack(
            [np.full(len(x), -0.01), slope * (axis - x), np.full(len(x), 0.002)]
        )

    def concrete(e):
        return rc.CONCRETE_FACTOR * FCK * (1 - (1 - np.clip(e / 0.002, 0, 1)) ** 2)

    e, es = strain(z), strain(y)
    bar = (rc.steel_stress(es, FY) - concrete(es)) * A
    mat = (concrete(e) * (600 - t) + np.clip(200000 * e, -steel, steel) * t) * (L / div)
    n = mat.sum(1) + bar.sum(1)
    m = (mat * (0.5 - z / L)).sum(1) + (bar * (0.5 - y / L)).sum(1)
    m[[0, -1]] = 0
    cross = int(np.flatnonzero(n > 0)[0])
    m = np.insert(
        m, cross, np.interp(0, n[cross - 1 : cross + 1], m[cross - 1 : cross + 1])
    )
    n = np.insert(n, cross, 0.0)
    q = (abs(n) + m) / 1e3
    x = n / 1e3 / q
    check(np.all(m >= -1e-6) and np.all(np.diff(x) >= 0), "radial envelope")
    return x, 1 / q


def available(L, t, v, fy):
    a = (0.9 * fy) ** 2 - 3 * (1000 * v / (L * t)) ** 2
    check(np.all(a > 0), "shear exhaustion")
    return np.sqrt(a)


def radial(L, t, d, n, m, v=None, fy=345, div=240):
    demand = abs(n) + 1000 * abs(m) / L
    x = n / np.maximum(demand, 1e-15)
    if v is None:
        return demand * np.interp(x, *envelope(L, t, d, 0, div))
    bins = (5 * np.floor(available(L, t, v, fy) / 5)).astype(int)
    result = np.zeros_like(demand)
    for lim in np.unique(bins):
        keep = bins == lim
        result[keep] = demand[keep] * np.interp(
            x[keep], *envelope(L, t, d, int(lim), div)
        )
    return result


def edge(L, n, m):
    return np.maximum(0, 0.2 * n + abs(m) * 1e3 / (0.8 * L))


def evaluate(info, time, a, all25=False, schedule=PLATE):
    L = info["length_mm"]
    j = info["storey"] - 1
    old = 55 if j < 5 else 36
    t = schedule[j]
    d = 22 if t > 100 and not all25 else 25
    base = cage(L, old, d)
    cfg = cage(L, t, d)
    v, n, m = a[:, :3].T
    vp, p, q = a[:, 6:9].T
    vr, r, s = a[:, 12:15].T
    vl, nl, ml = a[:, 18:21].T
    extra, rebar = weight(L, j, all25, schedule)
    incr = 1.5 * (extra + rebar)

    k = abs(vr).argmax()
    width = abs(vr[k]) * 1000 / (0.8 * L * TAU)
    old_ref = plate_index(L, old, vp, p, q)
    old_u = abs(vr) / base["rc_Vcap_kN"]
    old_nm = radial(L, old, d, n, m, v)
    old_end = edge(L, n, m) / (
        base["rc_end_kN"] + 0.2 * L * old * available(L, old, v, 345) / 1000
    )
    rc_use = abs(vr) / cfg["rc_Vcap_kN"]
    res = dict(
        **info,
        plate_mm=t,
        vertical_mm=d,
        added_plate_kN=extra,
        bar_allowance_kN=rebar,
        old_plate=old_ref.max(),
        old_RC=old_u.max(),
        old_NM=old_nm.max(),
        old_edge=old_end.max(),
        old_RC_NM=radial(L, old, d, r, s).max(),
        old_RC_end=(edge(L, r, s) / base["rc_end_kN"]).max(),
        frozen_RC=rc_use.max(),
        required_net_mm=width,
        required_L_old=width * L / (600 - old),
        required_L=width * L / (600 - t),
        rc_s=time[k],
        rc_V=vr[k],
        plate_V=vp[k],
        link_V=vl[k],
        cut_V=v[k],
        rc_cap=cfg["rc_Vcap_kN"],
        frozen_RC_flags=int((rc_use > 1).sum()),
        transverse_kN=abs(a[:, 3]).max(),
        transverse_kNm=abs(a[:, 4]).max(),
        torsion_kNm=abs(a[:, 5]).max(),
    )
    for tag, factor, fy, gravity in (
        ("base", 1, 345, 0),
        ("stress", 1.05, 335, 0),
        ("load", 1.05, 335, incr),
    ):
        V, N, M = v * factor, n * factor + gravity, m * factor
        CV = cfg["rc_Vcap_kN"]
        # Preserve all link actions. The sensitivity adds the full extra gravity to RC.
        R, S = r * factor + gravity, s * factor
        Z = vr * factor
        C = np.clip(Z, -0.98 * CV, 0.98 * CV)
        Vp = vp * factor + Z - C
        B = edge(L, R, S) / cfg["rc_end_kN"]
        U = radial(L, t, d, R, S)
        # The two trial end resultants are independent coordinates for N,M.
        # Choose the admissible point nearest to each recorded RC resultant.
        CP = 0.2 * L * t * available(L, t, Vp, fy) / 1000
        CC = cfg["rc_end_kN"]
        CT = 0.87 * FY * cfg["bars_each_end"] * rc.bar_area(d) / 1000
        e = np.array([1.0, -1.0])[:, None] * 1e3 / (0.8 * L)
        Tot = 0.2 * (R + factor * p) + (S + factor * q) * e
        Stat = 0.2 * R + S * e
        lo = np.maximum(-0.98 * CT, Tot - 0.98 * CP)
        hi = np.minimum(0.98 * CC, Tot + 0.98 * CP)
        check(np.all(lo <= hi), "no intersection")
        u = np.clip(Stat, lo, hi)
        nr = 2.5 * (u[0] + u[1])
        mr = 0.4 * L * (u[0] - u[1]) / 1000
        moved_RC = radial(L, t, d, nr, mr)
        moved_end = np.maximum(u / CC, -u / CT)
        moved_steel = abs(Tot - u) / CP
        Epair = np.maximum(moved_end, moved_steel)
        check(np.all(Epair <= 0.98000001), "end transfer")
        pn, pm = p * factor + R - nr, q * factor + S - mr
        closure = max(
            abs(C + Vp + vl * factor - V).max(),
            abs(nr + pn + nl * factor - N).max(),
            abs(mr + pm + ml * factor - M).max(),
        )
        check(closure < 1e-6, "reassignment")
        Uplate = plate_index(L, t, Vp, pn, pm, fy)
        Upp = plate_index(L, t, vp * factor, p * factor, q * factor, fy)
        Nm = radial(L, t, d, N, M, V, fy)
        E = edge(L, N, M) / (
            cfg["rc_end_kN"] + 0.2 * L * t * available(L, t, V, fy) / 1000
        )
        Joint = (
            0.92
            / FY
            * np.maximum(0, abs(C) * 1e3 / 0.8 - nr * 1e3)
            / cfg["total_vertical_mm2"]
        )
        i = Uplate.argmax()
        bk = int(abs(Z - C).argmax())
        ig = E.argmax()
        side, it = np.unravel_index(Epair.argmax(), Epair.shape)
        need = np.maximum(0, abs(Z) - CV)
        limit = available(L, t, Vp, fy)
        check(np.allclose(0.2 * pn + pm * e, Tot - u, rtol=0, atol=1e-6), "plate end")
        g = Nm.argmax()
        ref = radial(L, t, d, N[g : g + 1], M[g : g + 1], V[g : g + 1], fy, 480)[0]
        check(abs(Nm[g] - ref) < 0.002, "refinement")
        for field, value in {
            "plate": Upp.max(),
            "rc_end": B.max(),
            "rc_NM": U.max(),
            "plate_shear": (abs(V) * 1e3 / (L * t * 0.54 * fy)).max(),
            "NM": Nm.max(),
            "NM_s": time[g],
            "end": E.max(),
            "end_s": time[ig],
            "end_N": N[ig],
            "end_M": M[ig],
            "end_V": V[ig],
            "panel_end": np.maximum(Tot / (CC + CP), -Tot / (CT + CP)).max(),
            "required_transfer": need.max(),
            "V_shift": abs(Z - C).max(),
            "V_shift_s": time[bk],
            "V_RC_after": C[bk],
            "V_steel_after": Vp[bk],
            "rc_after": (abs(C) / CV).max(),
            "rc_after_NM": moved_RC.max(),
            "rc_after_end": moved_end.max(),
            "plate_after_end": moved_steel.max(),
            "side": int(side),
            "end_pair_s": time[it],
            "rc_end_force": u[side, it],
            "plate_end_force": Tot[side, it] - u[side, it],
            "rc_end_avg_MPa": u[side, it] * 1e3 / (0.2 * L * (600 - t)),
            "plate_end_MPa": (Tot[side, it] - u[side, it]) * 1e3 / (0.2 * L * t),
            "plate_avail_MPa": limit[it],
            "tau_RC": abs(C[it]) * 1e3 / (0.8 * L * (600 - t)),
            "tau_plate": abs(Vp[it]) * 1e3 / (L * t),
            "N_shift": abs(R - nr).max(),
            "M_shift": abs(S - mr).max(),
            "joint": Joint.max(),
            "transfer": Uplate.max(),
            "transfer_s": time[i],
            "transfer_N": pn[i],
            "transfer_M": pm[i],
            "transfer_V": Vp[i],
            "refine": abs(Nm[g] - ref),
            "closure": closure,
        }.items():
            res[tag + "_" + field] = value
    return res


def diameter(L, t, d):
    # Alternative identical diameters in both directions, fixed group count.
    zone = L // 5
    leaf = (600 - t) / 2
    depth = leaf - 2 * COVER - d
    end = 8 * (zone // 200) * rc.bar_area(d)
    gross = end / (600 * zone)
    net = end / ((600 - t) * zone)
    gap = min(depth - 2 * TIE - 2 * d, WIDTH - 2 * TIE - 2 * d)
    ash = (
        PITCH
        * max(WIDTH, depth)
        * FCK
        / FYV
        * max(0.18 * (zone * leaf / ((zone - 80) * depth) - 1), 0.05)
    )
    flags = [
        label
        for flag, label in (
            (L < 2400, "pier L/t"),
            (d > leaf / 10, "leaf d"),
            (d > (600 - t) / 10, "net d"),
            (net > 0.04, "net >4%"),
            (gross > 0.04, "gross >4%"),
            (net > 0.06, "net >6%"),
            (gross > 0.06, "gross >6%"),
            (gap < max(25, d), "end clear"),
            (75 - d < max(25, d), "web clear"),
            (ash > rc.bar_area(TIE), "hoop area"),
            (6 * TIE / math.sqrt(2) > min(depth, WIDTH) - 2 * TIE, "hook projection"),
        )
        if flag
    ]
    return {
        "length_mm": L,
        "plate_mm": t,
        "dia_mm": d,
        "web_pitch": 75,
        "web_clear": 75 - d,
        "required_clear": max(25, d),
        "max_gross_mm": 60,
        "max_net_mm": (600 - t) / 10,
        "max_leaf_mm": leaf / 10,
        "end_area_mm2": end,
        "net_pct": 100 * net,
        "gross_pct": 100 * gross,
        "end_clear": gap,
        "tie_depth_mm": depth,
        "ash_use": ash / rc.bar_area(TIE),
        "constraints": " | ".join(flags) or "Dimensions within",
    }


def summary(group):
    fields = [
        "old_plate",
        "old_RC",
        "old_NM",
        "old_edge",
        "old_RC_NM",
        "old_RC_end",
        "frozen_RC",
        "required_net_mm",
    ]
    for tag in ("base", "stress", "load"):
        fields.extend(
            tag + "_" + name
            for name in (
                "plate",
                "rc_end",
                "rc_NM",
                "plate_shear",
                "NM",
                "end",
                "panel_end",
                "required_transfer",
                "V_shift",
                "N_shift",
                "M_shift",
                "joint",
                "transfer",
                "rc_after",
                "rc_after_NM",
                "rc_after_end",
                "plate_after_end",
                "refine",
                "closure",
            )
        )
    out = {k: max(x[k] for x in group) for k in fields}
    out.update(
        cuts=len(group),
        observations=sum(x["states"] for x in group),
        frozen_shear_flags=sum(x["frozen_RC"] > 1 for x in group),
        frozen_end_flags=sum(x["base_rc_end"] > 1 for x in group),
        frozen_nm_flags=sum(x["base_rc_NM"] > 1 for x in group),
    )
    for name, key, clock in (
        ("shear", "frozen_RC", "rc_s"),
        ("end", "load_end", "load_end_s"),
        ("nm", "load_NM", "load_NM_s"),
    ):
        row = max(group, key=lambda r: r[key])
        for k in ("job", "pier", "z_m"):
            out[name + "_" + k] = row[k]
        out[name + "_s"] = row[clock]
    return out


def run():
    rows = []
    extra = []
    for info, time, a in snapshots():
        row = evaluate(info, time, a)
        rows.append(row)
        if info["storey"] <= 2:
            extra.append(evaluate(info, time, a, True))
    check(
        len(rows) == len({(x["job"], x["cut"]) for x in rows}) == 3375
        and len(extra) == 270,
        "unique cuts",
    )
    windows = []
    levels = []
    cages = []
    diam = []
    variants = []
    for job in dict.fromkeys(x["job"] for x in rows):
        group = [x for x in rows if x["job"] == job]
        check(len(group) == 375, "cuts")
        windows.append(dict(job=job, states=group[0]["states"], **summary(group)))
    check(
        len(windows) == 9 and sum(x["states"] for x in windows) == 23972, "observations"
    )
    for r in table("REVIEW_52/WallLevels52"):
        i = int(r["storey"])
        t = PLATE[i - 1]
        d = 22 if i <= 2 else 25
        group = [x for x in rows if x["storey"] == i]
        sums = summary(group)
        check(
            len(group) == 135
            and math.isclose(sums["old_plate"], float(r["ref"]), abs_tol=1e-6),
            "52 reference",
        )
        levels.append(
            dict(
                storey=i, prior_plate_mm=r["installed_mm"], plate_mm=t, dia_mm=d, **sums
            )
        )
        for L in (2000, 4000, 6000):
            cfg = cage(L, t, d)
            check(
                d <= cfg["leaf_mm"] / 10 and cfg["end_net_pct"] <= 4, "preferred detail"
            )
            cages.append(dict(storey=i, **cfg))
            for option in (25, 28, 32, 36, 40):
                diam.append(dict(storey=i, **diameter(L, t, option)))
        if i <= 2:
            for opt in (22, 25):
                g = [x for x in (rows if opt == 22 else extra) if x["storey"] == i]
                c = cage(2000, t, opt)
                variants.append(
                    dict(
                        storey=i,
                        vertical_mm=opt,
                        horizontal_mm=25,
                        vertical_pitch_max=55 if opt == 22 else 75,
                        net_pct=c["end_net_pct"],
                        gross_pct=c["end_gross_pct"],
                        leaf_max_mm=c["leaf_mm"] / 10,
                        comment="Per-leaf limit"
                        if opt == 22
                        else "Gross or net only. Above 4% net.",
                        **summary(g),
                    )
                )
    check(
        len(cages) == 75
        and len(levels) == 25
        and len(diam) == 375
        and len(variants) == 4,
        "coverage",
    )
    return {
        "Windows": windows,
        "Levels": levels,
        "Cages": cages,
        "Diameters": diam,
        "Variants": variants,
        "Checks": rows,
    }


def portal():
    """Apply the steel-jamb plate schedule to X piers only, holding the cut geometry."""
    raw = []
    for info, time, a in snapshots():
        x = info["pier"].startswith("X")
        check(
            x == (info["length_mm"] in (2000, 4000))
            and (x or info["pier"].startswith("Y")),
            "portal axes",
        )
        raw.append(evaluate(info, time, a, schedule=PORTAL if x else PLATE))
    check(
        len(raw) == len({(x["job"], x["cut"]) for x in raw}) == 3375, "portal coverage"
    )
    geometry = []
    for i in range(25):
        h = 3.8 if i in (12, 24) else 4
        for L, count in ((2000, 4), (4000, 2), (6000, 3)):
            x = L < 6000
            t = PORTAL[i] if x else PLATE[i]
            d = 22 if t > 100 else 25
            cfg = cage(L, t, d)
            check(d <= cfg["leaf_mm"] / 10 and cfg["end_net_pct"] <= 4, "portal cage")
            ref = 55 if i < 5 else 36
            scale = L * h * 52e-6 * count
            geometry.append(
                dict(
                    storey=i + 1,
                    axis="X" if x else "Y",
                    piers=count,
                    prev_plate=PLATE[i],
                    extra_vs_saved_kN=(t - ref) * scale,
                    extra_vs_candidate_kN=(t - PLATE[i]) * scale,
                    bar_allowance_kN=cfg["steel_allowance_mm2"] * h * 52e-6 * count,
                    **cfg,
                )
            )

    def stats(name, key, rows, geom):
        return dict(
            scope=name,
            selection=key,
            extra_vs_saved_kN=sum(x["extra_vs_saved_kN"] for x in geom),
            extra_vs_candidate_kN=sum(x["extra_vs_candidate_kN"] for x in geom),
            bar_allowance_kN=sum(x["bar_allowance_kN"] for x in geom),
            ash_use=max(x["ash_use"] for x in geom),
            min_clear_mm=min(x["min_clear_mm"] for x in geom),
            **summary(rows),
        )

    results = [stats("System", "All", raw, geometry)]
    for axis in ("X", "Y"):
        results.append(
            stats(
                "Axis",
                axis,
                [x for x in raw if x["pier"].startswith(axis)],
                [x for x in geometry if x["axis"] == axis],
            )
        )
    for job in dict.fromkeys(x["job"] for x in raw):
        group = [x for x in raw if x["job"] == job]
        check(len(group) == 375, "portal job")
        results.append(stats("Window", job, group, geometry))
    for r in table("REVIEW_52/WallLevels52"):
        i = int(r["storey"])
        record = stats(
            "Storey",
            i,
            [x for x in raw if x["storey"] == i],
            [x for x in geometry if x["storey"] == i],
        )
        check(
            record["cuts"] == 135
            and math.isclose(record["old_plate"], float(r["ref"]), abs_tol=1e-6),
            "portal reference",
        )
        results.append(record)
    check(len(results) == 37 and results[0]["observations"] == 8989500, "portal scope")
    return {"Portal": results, "PortalCages": geometry}


def save(folder, tables):
    names = {name: folder / f"Wall{name}56.csv" for name in tables}
    check(not any(p.exists() for p in names.values()), "fresh outputs required")
    folder.mkdir(parents=True, exist_ok=True)
    for name, rows in tables.items():
        with names[name].open("x", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            for r in rows:
                check(
                    all(math.isfinite(v) for v in r.values() if isinstance(v, float)),
                    name,
                )
                writer.writerow(r)
        print(name, len(rows), sha(names[name]))


def verify(folder, tables):
    for key, rows in tables.items():
        path = folder / f"Wall{key}56.csv"
        with path.open(encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            check(reader.fieldnames == list(rows[0]), path)
            for line, (actual, expected) in enumerate(
                zip(reader, rows, strict=True), 2
            ):
                check(actual == {k: str(v) for k, v in expected.items()}, (path, line))
        print(key, len(rows), "matched")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument(
        "--portal", action="store_true", help="Separate steel-jamb wall sensitivity."
    )
    parser.add_argument(
        "--verify", action="store_true", help="Compare every cell without writing."
    )
    args = parser.parse_args()
    (verify if args.verify else save)(args.folder, portal() if args.portal else run())
