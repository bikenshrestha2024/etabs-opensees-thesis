"""Saved-section transfer into a central plate, with strength by thickness.
[REF docs/source/docs/validation/20261230_REVIEW57/transfer57.py.md]
[REF README.md, ../20261230_REVIEW56/README.md]
"""

import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent / "20261230_REVIEW56"))
import link56 as u
import wall55
import wall56 as w
from link56 import check

q = u.out / "Study57/Review"
X = (150,) * 3 + (140,) * 2 + (130,) * 8 + (115,) + (100,) * 4 + (85,) * 7
Y = (150,) * 5 + (120,) * 2 + (100,) * 6 + (65,) * 11 + (100,)


def save(frame, name):
    raw = frame.to_csv(index=False, lineterminator="\n", float_format="%.11g").encode()
    dest = q / (name + "57.csv")
    if dest.exists():
        check(raw == dest.read_bytes(), dest)
    else:
        dest.write_bytes(raw)


def cuts():
    # This runs in an isolated postprocessor. The prior lookup tables reference
    # the grade as a module constant. Do not reuse entries built for M50.
    check(w.FCK == 45 and w.TAU == 0.62 * math.sqrt(45), "wrong grade")
    summary = []
    for info, time, A in wall55.snapshots():
        j = info["storey"] - 1
        L = info["length_mm"]
        axis = info["pier"][0]
        schedule = X if axis == "X" else Y
        t = schedule[j]
        d = 22 if t > 100 else 25
        fy = 440 if t == 150 else 335
        cfg = w.cage(L, t, d)
        extra, bar = w.weight(L, j, False, schedule)
        v, n, m = A[:, 6:9].T * 1.05
        vr, nr, mr = A[:, 12:15].T * 1.05
        gravity = 1.5 * (extra + bar)
        nr = nr + gravity
        # Upper bound across direct splits from zero to full plate share.
        vt = v + vr
        g = (200000 / 2.6) * t
        h = 5000 * math.sqrt(45) / 2.4 * (600 - t)
        # Sensitivity to equal shear deformation. No use of link resistance.
        Vp = vt
        CC = cfg["rc_end_kN"]
        CT = 0.87 * w.FY * cfg["bars_each_end"] * w.rc.bar_area(d) / 1000
        CP = 0.2 * L * t * w.available(L, t, Vp, fy) / 1000
        e = np.array([1.0, -1.0])[:, None] * 1e3 / (0.8 * L)
        T = 0.2 * (nr + n) + (mr + m) * e
        lo = np.maximum(-0.98 * CT, T - 0.98 * CP)
        hi = np.minimum(0.98 * CC, T + 0.98 * CP)
        original = 0.2 * nr + mr * e
        conflict = np.max(lo - hi)
        z = np.clip(original, lo, hi)
        N = 2.5 * (z[0] + z[1])
        M = 0.4 * L * (z[0] - z[1]) / 1000
        ns = n + nr - N
        ms = m + mr - M
        check(np.max(abs(0.2 * ns + ms * e + z - T)) < 1e-6, "end balance")
        CV = cfg["rc_Vcap_kN"]
        normal = abs(ns) * 1e3 / L + 6 * abs(ms) * 1e6 / L**2
        shear = 1.5 * abs(Vp) * 1e3 / L
        vm = np.hypot(normal, np.sqrt(3) * shear) / t / (0.9 * fy)
        k = int(np.argmax(vm))
        a = abs(vt).max()
        # For compatible total shear under this assumed distribution, bound the
        # acceptable stiffness ratio. The signed data may also have residual forces.
        allowed = CV * g / ((a - CV) * h) if a > CV else None
        cut_V = A[:, 0] * 1.05
        vm_full_cut = (
            np.hypot(normal, np.sqrt(3) * 1.5 * abs(cut_V) * 1e3 / L) / t / (0.9 * fy)
        )
        summary.append(
            dict(
                **info,
                axis=axis,
                t_mm=t,
                fy=fy,
                additional_kN=extra,
                bar_kN=bar,
                max_normal=normal.max() / 1.05,
                max_shear=shear.max() / 1.05,
                conflict_kN=max(0, conflict),
                end_RC=max((z / CC).max(), (-z / CT).max()),
                end_plate=np.max(abs(T - z) / CP),
                rc_NM=w.radial(L, t, d, N, M).max(),
                Vtotal_kN=a,
                full_cut_VM=vm_full_cut.max(),
                full_cut_shear=abs(cut_V).max() * 1000 / (0.9 * 0.6 * fy * t * L),
                G_limit=allowed,
                RC_limit_kN=CV,
                required_share=max(0, 1 - CV / max(a, 1e-6)),
                elastic_share=g / (g + h),
                RC_saved=abs(vr).max() / 1.05 / CV,
                frozen_time=time[abs(vr).argmax()],
                frozen_kN=abs(vr).max() / 1.05,
                shift_min=max(0, abs(vr).max() / 1.05 - CV),
                total_time=time[abs(vt).argmax()],
                RC_full_kN=a * h / (g + h),
                RC_G=a * h / (g + h) / CV,
                RC_half=a * 0.5 * h / (g + 0.5 * h) / CV,
                plate_VM=vm[k],
                record_s=time[k],
                plate_N=ns[k],
                plate_M=ms[k],
                plate_V=Vp[k],
                axial_shift=abs(nr - N).max(),
                moment_shift=abs(mr - M).max(),
            )
        )
    return pd.DataFrame(summary)


def compare(frame):
    fields = u.merge_fields(frame[frame.axis == "X"])
    end = []
    for k, ((v, n, m, vo, T, mo), (w0, tw), bb) in enumerate(
        zip(u.inputs(), u.bands, fields)
    ):
        i = k + 1
        # Retain 345 MPa link steel. Only the jamb is upgraded.
        t = X[k]
        f = 440 if t == 150 else 335
        above = 440 if k < 24 and X[k + 1] == 150 else 335
        for protected in [False, True]:
            vc = 1.25 * u.ry * 0.6 * u.fy * w0 * tw / 1e3 if protected else v
            mc = 1.04 * vc + m
            stress = u.basis(k < 24, 0.05 if k == 0 else 0.0) @ np.array([vc, n, mc])
            pn, pt = bb.max(axis=0)
            h = u.arm
            panel = (
                u.vm_bound(
                    stress,
                    t,
                    pn,
                    pt,
                    6 * (mo + 0.04 * vo) * 1e6 / (h * t),
                    1.5 * vo * 1e3 / h + 3 * T * 1e6 / (h * t),
                )
                * 335
                / f
            )
            low, high = u.edges(k, vc, n, m, bb)
            bottom = low * 335 / f / t
            top = high * 335 / above / X[k + 1] if k < 24 else 0.0
            # Keep the 335 MPa adverse resistance in the 750 mm end arms.
            sn = 1000 * n / h + 6 * mc * 1e6 / h**2 + 6 * (mo + 0.04 * vo) * 1e6 / h / t
            st = 1.5 * (vo + vc) * 1e3 / h + 3 * T * 1e6 / h / t
            arm = math.hypot(sn, math.sqrt(3) * st) / u.cap / t
            end.append(
                {
                    "storey": i,
                    "basis": "Protected" if protected else "Saved",
                    "t_mm": t,
                    "fy": f,
                    "V_kN": vc,
                    "M_kNm": mc,
                    "N_kN": n,
                    "linear_N": pn,
                    "linear_V": pt,
                    "panel": panel,
                    "bottom": bottom,
                    "top": top if k < 24 else None,
                    "arm": arm,
                    "control": max(bottom, top, panel, arm),
                }
            )
    return pd.DataFrame(end)


def run():
    original = w.FCK, w.TAU
    try:
        compute()
    finally:
        w.FCK, w.TAU = original
        for fn in [w.cage, w.weight, w.envelope]:
            fn.cache_clear()


def compute():
    w.FCK = 45
    w.TAU = 0.62 * math.sqrt(w.FCK)
    for fn in [w.cage, w.weight, w.envelope]:
        fn.cache_clear()
    rows = cuts()
    p = compare(rows)
    print(
        rows.groupby("axis")[
            [
                "conflict_kN",
                "RC_G",
                "RC_half",
                "plate_VM",
                "rc_NM",
                "end_plate",
                "end_RC",
            ]
        ]
        .max()
        .round(5)
        .to_string()
    )
    print(
        p.groupby("basis")[["panel", "bottom", "top", "arm", "control"]]
        .max()
        .round(5)
        .to_string()
    )
    print(
        p.nlargest(3, "control")[
            ["storey", "t_mm", "fy", "panel", "bottom", "top", "control"]
        ]
        .round(5)
        .to_string(index=False)
    )
    for key in ["RC_G", "plate_VM", "rc_NM", "conflict_kN"]:
        print(key, rows.loc[rows[key].idxmax(), "pier"])
    check(len(rows) == 3375 and rows.job.nunique() == 9 and len(p) == 50, "Coverage")
    check(rows.conflict_kN.max() == 0, "infeasible action pair")
    check(
        rows.rc_NM.max() < 1 and rows.plate_VM.max() < 1 and p.control.max() < 1,
        "Resistance",
    )
    cols = [
        "conflict_kN",
        "RC_saved",
        "RC_G",
        "RC_half",
        "rc_NM",
        "plate_VM",
        "full_cut_VM",
        "full_cut_shear",
        "end_RC",
        "end_plate",
        "axial_shift",
        "moment_shift",
    ]
    worst = rows.loc[
        rows.groupby(["axis", "storey"]).RC_G.idxmax(),
        [
            "axis",
            "storey",
            "pier",
            "job",
            "total_time",
            "t_mm",
            "fy",
            "G_limit",
            "required_share",
            "elastic_share",
            "Vtotal_kN",
            "RC_limit_kN",
        ],
    ].copy()
    agg = rows.groupby(["axis", "storey"])[cols].max().reset_index()
    table = worst.merge(agg, on=["axis", "storey"], validate="one_to_one")
    check(len(table) == 50, "level count")
    for name, frame in [("Jamb", p), ("JambCuts", rows), ("JambLevels", table)]:
        save(frame, name)
    print(rows[["full_cut_VM", "full_cut_shear", "RC_saved"]].max(), rows.G_limit.min())


if __name__ == "__main__":
    run()
