"""Transfer of a central yielding steel link into one continuous steel wall plate.
[REF docs/source/docs/validation/20261230_REVIEW56/link56.py.md]
"""

import itertools
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent / "20261230_REVIEW55"))
import coupling55 as c
from coupling55 import L, cap, check, out, rev

q = out / "Study56/Review"
thickness = [160, 125, 90, 70, 65] + [55] * 10 + [36] * 10
bands = [(1200, 26)] * 10 + [(1050, 24)] * 7 + [(960, 21)] * 5 + [(800, 18)] * 3
arm = 1800.0
portal = [160] * 3 + [140] * 2 + [125] * 5 + [115] * 4 + [100] * 4 + [85] * 7
fy = 345.0
ry = 1.10
phi = 0.9
bf = 400.0
tf = 80.0
gap = 500.0


def inputs():
    # Independent component envelopes on all 100 coupling beams.
    z = pd.read_csv(rev / "REVIEW_55/HeaderForces55.csv")
    el = pd.read_csv(rev / "REVIEW_55/HeaderULS55.csv")
    check(len(z) == 5900 and z.job.nunique() == 59 and len(el) == 1438, "archive")
    z["mid"] = z.M_face_kNm - z.V_kN
    data = (
        z.groupby("storey")[["V_kN", "N_kN", "mid", "Vo_kN", "T_kNm", "Mo_face_kNm"]]
        .max()
        .to_numpy()
    )
    check(
        (c.group_actions(z)[:, [0, 2]] >= c.group_actions(el)[:, [0, 2]]).all(),
        "elastic V and M",
    )
    data[:, 1] = np.maximum(data[:, 1], c.group_actions(el)[:, 1])
    return data


def basis(split, shift=0.0):
    size = 4
    r = np.linspace(0, 1, 4)
    mat = np.array([math.comb(3, k) * r**k * (1 - r) ** (3 - k) for k in range(4)]).T
    inv = np.linalg.inv(mat)
    x = (np.arange(size)[:, None] + r) / size
    matrices = []
    for v, n, m in np.diag([1000.0, 1000.0, 1e6]):
        val = c.pressure(v, n, m, arm, x[:, :, None, None], x[None, None, :, :], split)
        if shift:
            u = x[:, :, None, None]
            val[..., 1] += shift * (m * (12 * u - 6) / L**2 + v * (6 * u - 4) / L)
        matrices.append(np.einsum("ij,ajbkd,lk->aibld", inv, val, inv).reshape(-1, 3))
    signs = np.array([[1, n, m] for n, m in itertools.product([1, -1], repeat=2)])
    return (np.stack(matrices, axis=-1)[:, None] * signs[:, None, :]).reshape(-1, 3, 3)


def vm_bound(state, t, bg_n=0, bg_t=0, extra_n=0, extra_t=0):
    # Bounding box on background forces and out-of-plane effects, both sign choices.
    sx, sy, tau = state.T
    return (
        max(
            np.sqrt(
                (sx + i * extra_n) ** 2
                + (sy + j * bg_n) ** 2
                - (sx + i * extra_n) * (sy + j * bg_n)
                + 3 * (abs(tau) + bg_t + extra_t) ** 2
            ).max()
            for i, j in itertools.product([1, -1], repeat=2)
        )
        / t
        / cap
    )


def merge_fields(a):
    # Neighbouring archived cuts on the 2 m and 4 m piers of each opening.
    levels = (
        a.groupby(["storey", "z_m"])[["max_normal", "max_shear"]].max().reset_index()
    )
    # Outer and inner jamb forces bounded independently above and below.
    vals = levels[["max_normal", "max_shear"]].to_numpy().reshape(25, 2, 2)
    return np.stack([vals[:, 1], np.vstack((vals[1:, 0], np.zeros(2)))], axis=1)


def check_plane(v, n, mid, vo, T, mo, web, tw, stiff, level, B, adverse):
    mech = 1.25 * ry * 0.6 * fy * web * tw / 1e3
    vc = mech if adverse else v
    mc = 1.04 * vc + mid
    field = stiff @ np.array([vc, n, mc])
    fg = vm_bound(field, 1.0)
    s, t = B

    def check_at(g):
        return vm_bound(
            field,
            g,
            s,
            t,
            6 * (mo + 0.04 * vo) * 1e6 / (arm * g),
            1.5 * vo * 1000 / arm + 3 * T * 1e6 / (arm * g),
        )

    lo, hi = 10.0, 600.0
    for _ in range(25):
        m = (lo + hi) * 0.5
        if check_at(m) > 1:
            lo = m
        else:
            hi = m
    return [vc, fg, hi, check_at(portal[level]), check_at(thickness[level])]


def background():
    # Bound the stresses of the vertical wall-plate action alongside each portal.
    import wall55

    out = []
    for info, time, forces in wall55.snapshots():
        if not info["pier"].startswith("X"):
            continue
        length = info["length_mm"]
        level = info["storey"]
        t = portal[level - 1]
        v, n, m = forces[:, 6:9].T
        vr = forces[:, 12]
        excess = np.sign(vr) * np.maximum(
            0, np.abs(vr) - 0.62 * math.sqrt(50) * 0.8 * (600 - t) * length / 1e3
        )
        sig = abs(n) * 1e3 / length + 6 * abs(m) * 1e6 / length**2
        tau = 1.5 * abs(v + excess) * 1e3 / length
        use = np.hypot(sig, math.sqrt(3) * tau) / cap
        i = int(np.argmax(use))
        out.append(
            dict(
                **info,
                record_s=time[i],
                N_kN=n[i],
                M_kNm=m[i],
                V_kN=v[i],
                shift_kN=excess[i],
                max_normal=sig.max(),
                max_shear=tau.max(),
                bg_mm=use[i],
                t_mm=t,
                bg_use=use[i] / t,
            )
        )
    return pd.DataFrame(out)


def edges(k, vc, n, m, ends):
    M = 1.04 * vc + m
    nr = 3 * M * 1e6 / L**2 + 2 * vc * 1e3 / L
    tr = 0.75 * n * 1e3 / L
    scale = 1.10 if k == 0 else 1.0
    if k == 24:
        nr = 2 * nr + 3 * arm * n * 1e3 / L**2
        tr *= 2
    return [
        math.hypot(bb[0] + nr * s, math.sqrt(3) * (bb[1] + tr)) / cap
        for bb, s in zip(ends, [scale, 2 - scale if k < 24 else 0])
    ]


def projected(info, forces):
    import wall56 as w

    L = info["length_mm"]
    j = info["storey"] - 1
    t = portal[j]
    cfg = w.cage(L, t, 22 if t > 100 else 25)
    pV, p, q = forces[:, 6:9].T * 1.05
    V, R, S = forces[:, 12:15].T * 1.05
    R = R + 1.5 * sum(w.weight(L, j, False, tuple(portal)))
    CV = cfg["rc_Vcap_kN"]
    shift = V - np.clip(V, -0.98 * CV, 0.98 * CV)
    Vp = pV + shift
    CP = 0.2 * L * t * w.available(L, t, Vp, 335) / 1000
    CC = cfg["rc_end_kN"]
    CT = 0.87 * w.FY * cfg["bars_each_end"] * w.rc.bar_area(cfg["vertical_mm"]) / 1000
    e = np.array([1.0, -1.0])[:, None] * 1e3 / (0.8 * L)
    Tot = 0.2 * (R + p) + (S + q) * e
    lo = np.maximum(-0.98 * CT, Tot - 0.98 * CP)
    hi = np.minimum(0.98 * CC, Tot + 0.98 * CP)
    check(np.all(lo <= hi), "ends")
    u = np.clip(0.2 * R + S * e, lo, hi)
    n = p + R - 2.5 * (u[0] + u[1])
    m = q + S - 0.4 * L * (u[0] - u[1]) / 1000
    nr = 2.5 * (u[0] + u[1])
    mr = 0.4 * L * (u[0] - u[1]) / 1000
    check(
        max(
            abs(R + p - nr - n).max(),
            abs(S + q - mr - m).max(),
            abs(V + pV - Vp - (V - shift)).max(),
        )
        < 1e-6,
        "balance",
    )
    return (Vp / 1.05, n / 1.05, m / 1.05, shift / 1.05)


def reassigned():
    # Bound the stresses of the vertical wall-plate action alongside each portal.
    import wall55

    out = []
    trace = []
    for info, time, forces in wall55.snapshots():
        if not info["pier"].startswith("X"):
            continue
        length = info["length_mm"]
        level = info["storey"]
        t = portal[level - 1]
        vv, n, m, excess = projected(info, forces)
        v = vv - excess
        if (
            info["job"] == "OutriggerBeamsT1_M2_Loma-Prieta_XY_ULS_1"
            and info["pier"] == "X12_Z4-6.5_X10-14"
            and float(info["z_m"]) == 4.0
        ):
            tot, steel, concrete, other = forces[:, [0, 6, 12, 18]].T
            lim = 0.62 * math.sqrt(50) * 0.8 * (600 - t) * length / 1e3
            base_move = concrete - np.clip(concrete, -0.98 * lim, 0.98 * lim)
            check(
                len(trace) == 0 and abs(tot - steel - concrete - other).max() < 1e-5,
                "unique trace",
            )
            trace = pd.DataFrame(
                {
                    "record_s": time,
                    "Vcut": tot,
                    "Vrc": concrete,
                    "Vplate": steel,
                    "Vother": other,
                    "cap_kN": lim,
                    "min_move": np.maximum(0, abs(concrete) - lim),
                    "Vrc98": concrete - base_move,
                    "Vplate98": steel + base_move,
                    "Vplate_adverse": 1.05 * vv,
                    "Nplate_adverse": 1.05 * n,
                    "Mplate_adverse": 1.05 * m,
                }
            )
        linear = abs(n) * 1e3 / length + 6 * abs(m) * 1e6 / length**2
        half = 2 * abs(m) * 1e6 / length**2
        sig = half + np.hypot(half, n * 1e3 / length)
        tau = 1.5 * abs(v + excess) * 1e3 / length
        use = np.hypot(sig, math.sqrt(3) * tau) / cap
        i = int(np.argmax(use))
        out.append(
            dict(
                **info,
                record_s=time[i],
                N_kN=n[i],
                M_kNm=m[i],
                V_kN=v[i],
                shift_kN=excess[i],
                linear=linear.max(),
                max_normal=sig.max(),
                max_shear=tau.max(),
                bg_mm=use[i],
                t_mm=t,
                bg_use=use[i] / t,
            )
        )
    check(len(trace) > 0, "governing cut")
    return pd.DataFrame(out), trace


def run():
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--output", type=Path, default=q)
    cfg = ap.parse_args()
    cfg.output.mkdir(parents=True, exist_ok=True)

    def save(df, stem):
        raw = df.to_csv(index=False, lineterminator="\n", float_format="%.11g").encode()
        path = cfg.output / (stem + "56.csv")
        if path.exists():
            check(path.read_bytes() == raw, str(path))
        else:
            path.write_bytes(raw)

    data = inputs()
    a = background()
    check(len(a) == 2700 and a.job.nunique() == 9, "portal history")
    save(a, "PortalCuts")
    bg = merge_fields(a)
    results = []
    endpoints = []
    for k, ((v, n, m, vo, T, mo), (w, tw), bb) in enumerate(zip(data, bands, bg)):
        # Web and flange. Short yielding I segment. Strength screens and diagnostics only.
        area = 2 * bf * tf + w * tw
        d = w + 2 * tf
        Vp = 0.6 * fy * w * tw / 1000
        Mp = fy * (bf * tf * (w + tf) + tw * w**2 / 4) / 1e6
        ca = 1.05 * n * 1e3 / (0.9 * fy * area)
        hd = math.sqrt(200000 / (ry * fy))
        limit = hd * (
            2.45 * (1 - 1.04 * ca) if ca <= 0.113 else max(1.56, 2.26 * (1 - 0.38 * ca))
        )
        Ix = (bf * d**3 - (bf - tw) * w**3) / 12
        Iy = (2 * tf * bf**3 + w * tw**3) / 12
        s = (
            n * 1e3 / area
            + (1.25 * ry * Vp * gap / 2000 + m) * 1e6 * d / (2 * Ix)
            + mo * 1e6 * bf / (2 * Iy)
        )
        near_tau = 1.5 * vo * 1e3 / (2 * bf * tf) + 3 * T * 1e6 / (2 * bf * tf**2)
        shear = v * 1e3 / (cap * 0.6 * w * tw)
        slender = w / tw / limit
        flange = bf / (2 * tf * 0.30 * hd)
        short = gap / 1000 * Vp / (1.6 * Mp)
        pitch = 30 * tw - d / 5
        fl = math.hypot(s, math.sqrt(3) * near_tau) / cap
        # Elastic web at its neutral axis. Yield indication only.
        q0 = bf * tf * (w + tf) / 2 + tw * w * w / 8
        tau = v * 1e3 * q0 / (Ix * tw)
        el_vm = math.hypot(n * 1e3 / area, math.sqrt(3) * tau) / cap
        i = k + 1
        headroom = (3800 if i in (13, 25) else 4000) - arm
        results.append(
            {
                "storey": i,
                "web_mm": w,
                "tw_mm": tw,
                "bf_mm": bf,
                "tf_mm": tf,
                "link_mm": gap,
                "arm_mm": arm,
                "clear_mm": headroom,
                "jamb_mm": portal[k],
                "V_kN": v,
                "N_kN": n,
                "Mmid_kNm": m,
                "Vo_kN": vo,
                "T_kNm": T,
                "Mo_kNm": mo,
                "Vp_kN": Vp,
                "Mp_kNm": Mp,
                "Vh5_ref_kN": 1.1 * ry * Vp,
                "Vprotect_kN": 1.25 * ry * Vp,
                "shear": shear,
                "axial": ca,
                "web_ratio": slender,
                "flange_ratio": flange,
                "short_ratio": short,
                "stiff_max_mm": pitch,
                "stiff_use": 250 / pitch,
                "flange_normal_ref": fl,
                "web_elastic_ref": el_vm,
                "link_ref": max(
                    shear, slender, flange, short, ca / 0.15, 250 / pitch, fl
                ),
            }
        )
        stiffness = basis(k < 24, 0.05 if k == 0 else 0.0)
        for adverse in (False, True):
            vc, fg, req, use, old = check_plane(
                v, n, m, vo, T, mo, w, tw, stiffness, k, bb.max(axis=0), adverse
            )
            mc = 1.04 * vc + m
            low, high = edges(k, vc, n, m, bb)
            t = portal[k]
            # Constant rectangular end arm, actual thickness of jamb.
            ns = (
                1000 * n / arm
                + 6 * mc * 1e6 / arm**2
                + 6 * (mo + 0.04 * vo) * 1e6 / arm / t
            )
            ts = 1.5 * (vo + vc) * 1000 / arm + 3 * T * 1e6 / arm / t
            use_arm = math.hypot(ns, math.sqrt(3) * ts) / cap / t
            end = low / t
            up = high / portal[k + 1] if k < 24 else 0.0
            endpoints.append(
                {
                    "storey": i,
                    "basis": "Protected" if adverse else "Saved",
                    "V_kN": vc,
                    "N_kN": n,
                    "M_kNm": mc,
                    "zone_mm": L,
                    "panel_mm": arm,
                    "bottom_fraction": 0.55 if k == 0 else 0.5 if k < 24 else 1.0,
                    "t_mm": t,
                    "above_mm": portal[k + 1] if k < 24 else None,
                    "header_only_mm": fg,
                    "bg_normal_N_mm": bb[:, 0].max(),
                    "bg_shear_N_mm": bb[:, 1].max(),
                    "combined_mm": req,
                    "wall_only_t_ref": old,
                    "combined": use,
                    "arm": use_arm,
                    "lower_mm": low,
                    "upper_mm": high if k < 24 else None,
                    "lower": end,
                    "upper": up if k < 24 else None,
                    "control": max(use, use_arm, end, up),
                }
            )
    save(pd.DataFrame(results), "Link")
    save(pd.DataFrame(endpoints), "Transfer")
    z, trace = reassigned()
    save(z, "ProjectedCuts")
    save(trace, "M2Shear")
    comparisons = []
    for law, source in [("Elastic", z.assign(max_normal=z.linear)), ("Plastic", z)]:
        for k, ((v, n, m, vo, T, mo), (w, tw), bb) in enumerate(
            zip(data, bands, merge_fields(source))
        ):
            i = k + 1
            stiffness = basis(k < 24, 0.05 if k == 0 else 0.0)
            for adverse in (False, True):
                vc, fg, req, use, _ = check_plane(
                    v, n, m, vo, T, mo, w, tw, stiffness, k, bb.max(axis=0), adverse
                )
                low, high = edges(k, vc, n, m, bb)
                t = portal[k]
                upper = high / portal[k + 1] if k < 24 else 0.0
                arm_use = endpoints[2 * k + int(adverse)]["arm"]
                control = max(use, low / t, upper, arm_use)
                comparisons.append(
                    {
                        "law": law,
                        "basis": "Protected" if adverse else "Saved",
                        "storey": i,
                        "t_mm": t,
                        "lower_mm": low,
                        "upper_mm": high if k < 24 else None,
                        "panel_mm": req,
                        "lower": low / t,
                        "upper": upper if k < 24 else None,
                        "panel": use,
                        "arm": arm_use,
                        "control": control,
                        "equivalent_strength_MPa": 335 * control,
                    }
                )
    save(pd.DataFrame(comparisons), "ProjectedTransfer")
    print(
        pd.DataFrame(comparisons).groupby(["law", "basis"]).control.max(),
        trace.min_move.max(),
    )
    print(
        "Link reference",
        max(v["link_ref"] for v in results),
        "elastic onset",
        max(v["web_elastic_ref"] for v in results),
    )
    for label in ("Saved", "Protected"):
        print(
            max(
                (v["control"], v["storey"], label)
                for v in endpoints
                if v["basis"] == label
            )
        )


if __name__ == "__main__":
    run()
