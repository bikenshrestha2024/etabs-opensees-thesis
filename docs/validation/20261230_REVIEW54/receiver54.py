"""M5 receiver comparisons at fixed inputs. No building solve, assignment or joint release.
[REF docs/source/docs/validation/20261230_REVIEW54/receiver54.py.md]
[REF README_receiver.md, ../20261230_REVIEW53/braces53.py]
"""

import csv
import hashlib
import io
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "20261230_REVIEW53"))
import braces53 as prev

if not __debug__:
    raise RuntimeError("Enable input and arithmetic assertions")

PINS = {
    "BraceOptions53": "72bb94805c27ca1e2072d7863e9712f853378831aac37fde6754ee805a102a81",
    "ReceiverZones53": "b5d2125ccab1bd7e0a9bbc8aeb2d1777656a50c2a2e5f5ed763136d7a1e3c890",
    "BracePairs53": "bb2bb7c062ab85f404b98d34c2551a1aaa266e375cf52263c06b7d9c2101c019",
}
E, FY, RY, PHI, L = 200000.0, 345.0, 1.25, 0.9, 6000.0
SHAPES = [
    (950, 1150, f, t) for f, t in ((50, 40), (60, 40), (75, 40), (75, 45), (80, 50), (90, 60), (100, 60))
]
SHAPES += [(1100, 1150, 85, 45), (1100, 1150, 90, 50), (1100, 1150, 90, 60)]
CANDIDATES = {(950, 1150, 75, 45), (950, 1150, 90, 60)}


def read(name):
    raw = (prev.PUB / "REVIEW_53" / (name + ".csv")).read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(raw).hexdigest() == PINS[name], name
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))


def export(path, rows):
    with path.open("x", encoding="utf-8", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        for r in rows:
            assert r.keys() == rows[0].keys()
            assert all(math.isfinite(v) for v in r.values() if isinstance(v, float))
            writer.writerow(r)
    print(path.name, len(rows), hashlib.sha256(path.read_bytes()).hexdigest())


def actions(row):
    # Two expected-force conventions stay separate. Cases 1 and 2 from Roeder et al. p. 12.
    T, C = (float(row["expected_" + k + "_kN"]) for k in "TC")
    Fe = math.pi**2 * E / float(row["KLr"]) ** 2
    Cpaper = T * 0.658 ** (RY * FY / Fe)
    assert math.isclose(T, C) and math.isclose(T, RY * FY * float(row["area_mm2"]) / 1000)
    for case, t, c in [
        ("Zero", T, 0),
        ("Post30", T, 0.30 * C),
        ("Full", T, C),
        ("Research1", T, Cpaper),
        ("Research2", Cpaper, 0.30 * Cpaper),
    ]:
        P = (t - c) * 3.8 / prev.L
        H = (t + c) * 3 / prev.L
        if case in ("Zero", "Post30"):
            n = "0" if case == "Zero" else "30"
            assert math.isclose(P, float(row[f"apex{n}_kN"])) and math.isclose(
                H, float(row[f"horizontal{n}_kN"])
            )
        yield {"case": case, "leg_T_kN": t, "leg_C_kN": c, "vertical_kN": P, "horizontal_kN": H}


def geometry(span, zones, col):
    for beam, g in span.items():
        a0, b0 = (float(g[k]) for k in ("left_m", "right_m"))
        a, b = (x - (col - 1300) / 2000 if x == 2.35 else x for x in (a0, b0))
        clear = a + b
        group = [zones[beam, k] for k in ("START", "MIDDLE", "END")]

        def high(*names, group=group):
            return max(abs(x[k]) for x in group for k in names)

        assert high("N_compression_kN", "N_tension_kN") == 0 and min(a, b) >= 2.30 - 1e-9
        # Infer the factored UDL from Review 53's gravity moment and original clear span.
        yield {
            "beam": beam,
            "storey": int(g["storey"]),
            "column_mm": col,
            "clear_m": clear,
            "share": max(a, b) / clear,
            "w_kN_m": 8 * float(g["gravity_kNm"]) / (a0 + b0) ** 2,
            "saved_M_kNm": high("M_hogging_kNm", "M_sagging_kNm"),
            "saved_V_kN": high("V_analysis_kN"),
            "saved_T_kNm": high("T_kNm"),
        }


def rc_rows(tube, action, geoms, old):
    # Deliberately optimistic. No additional gravity, no bar radius and no second layer.
    for r in geoms:
        z = [
            x
            for x in old
            if x["cage"] == "R32"
            and x["residual_pct"] == "0"
            and x["beam"] == r["beam"]
            and float(x["diameter_mm"]) == tube["diameter_mm"]
            and int(x["column_mm"]) == r["column_mm"]
            and int(x["wall_mm"]) == tube["wall_mm"]
        ]
        assert len(z) == 3
        h = round(250 * r["clear_m"], 6)
        w = min(r["column_mm"], h)
        V = action["vertical_kN"] * r["share"] + 3 * r["w_kN_m"]
        T = r["saved_T_kNm"]

        def lower(width, depth, V=V, T=T):
            return (1.02 * V + 1.6 * T * 1000 / width) * 1000 / (width * (depth - 41) * 4)

        yield {
            **tube,
            **r,
            "R32_width_mm": int(z[0]["width_mm"]),
            "R32_peak": max(float(x["peak"]) for x in z),
            "V_floor_kN": V,
            "uniform1150_lower": lower(1150, 1150),
            "max_width_mm": w,
            "max_depth_mm": h,
            "varying_lower": lower(w, h),
            "basis": "M45 shear stress floor at 0%, 41 mm edge, old gravity only",
        }


def section(w, h, f, t):
    # Doubly symmetric box. Clear widths of plates between their supports.
    b, d = w - 2 * t, h - 2 * f
    A = w * h - b * d
    Am = (w - t) * (h - f)
    Ix, Iy = (w * h**3 - b * d**3) / 12, (h * w**3 - d * b**3) / 12
    Zx, Zy = (w * h**2 - b * d**2) / 4, (h * w**2 - d * b**2) / 4
    J = 4 * Am**2 / (2 * (w - t) / f + 2 * (h - f) / t)
    ry = math.sqrt(Iy / A)
    Fe_flex = math.pi**2 * E / (L / ry) ** 2
    # Lower estimate for torsional critical stress with the warping term omitted.
    Fe_twist = (E / 2.6) * J / (Ix + Iy)
    Fe = min(Fe_flex, Fe_twist)
    Fcr = 0.658 ** (FY / Fe) * FY
    lp = 0.13 * E * ry * math.sqrt(J * A) / (FY * Zx)
    # AISC 360-16 B4, E3, F7 and G4. Require both plates compact even for weak-axis bending.
    assert Iy <= Ix and lp > L and FY / Fe < 2.25
    assert max(b / f, d / t) <= 1.12 * math.sqrt(E / FY)
    assert max(b / f, d / t) <= 1.10 * math.sqrt(5 * E / FY)
    assert A == 2 * w * f + 2 * d * t
    return {
        "width_mm": w,
        "depth_mm": h,
        "flange_mm": f,
        "web_mm": t,
        "area_mm2": A,
        "kg_m": 0.00785 * A,
        "net_weight_kN_m": 77 * A / 1e6 - 25 * 0.95 * 1.15,
        "Ix_mm4": Ix,
        "Iy_mm4": Iy,
        "Zx_mm3": Zx,
        "Zy_mm3": Zy,
        "Am_mm2": Am,
        "J_mm4": J,
        "Lp_m": lp / 1000,
        "KL_r": L / ry,
        "Fe_flex_MPa": Fe_flex,
        "Fe_twist_MPa": Fe_twist,
        "Fe_MPa": Fe,
        "Fcr_MPa": Fcr,
        "flange_bt": b / f,
        "web_ht": d / t,
        "HD_flange_limit": 0.55 * math.sqrt(E / (RY * FY)),
        "tension_kN": PHI * FY * A / 1000,
        "compression_kN": PHI * Fcr * A / 1000,
        "Mx_kNm": PHI * FY * Zx / 1e6,
        "My_kNm": PHI * FY * Zy / 1e6,
        "Vx_kN": PHI * 0.6 * FY * 2 * d * t / 1000,
        "Vy_kN": PHI * 0.6 * FY * 2 * b * f / 1000,
        "torsion_kNm": PHI * 0.6 * FY * 2 * Am * min(t, f) / 1e6,
    }


def check(s, r, action, share, mode):
    w, h, f, t = (s[k + "_mm"] for k in ("width", "depth", "flange", "web"))
    assert w <= h <= 250 * r["clear_m"] + 1e-8 and w <= r["column_mm"]
    P = action["vertical_kN"]
    N = share * action["horizontal_kN"]
    e_h, e_v = (h / 2000, 0.025) if mode == "Offset" else (0.0, 0.0)
    stack = mode != "Centred"
    line = r["w_kN_m"] + 1.5 * max(0, s["net_weight_kN_m"])
    V = prev.rd.MESH_SHEAR * (P * r["share"] + 3 * line + N * e_h / r["clear_m"] + stack * r["saved_V_kN"])
    Vy = N * e_v / r["clear_m"]
    T = P * e_v + r["saved_T_kNm"]
    A = s["area_mm2"]
    magnify = 1 / (1 - 1000 * N / (A * s["Fe_MPa"]))
    Mx = magnify * (P * 1.5 + line * 4.5 + stack * r["saved_M_kNm"] + N * e_h)
    My = magnify * N * e_v
    p = N / s["compression_kN"]
    m = Mx / s["Mx_kNm"] + My / s["My_kNm"]
    combined = p + 8 * m / 9 if p >= 0.2 else p / 2 + m
    normal = N * 1000 / A + Mx * 1e6 * h / (2 * s["Ix_mm4"]) + My * 1e6 * w / (2 * s["Iy_mm4"])
    shear = V * 1000 * s["Zx_mm3"] / (4 * s["Ix_mm4"] * t) + Vy * 1000 * s["Zy_mm3"] / (4 * s["Iy_mm4"] * f)
    twist = T * 1e6 / (2 * s["Am_mm2"] * min(t, f))
    vm = math.hypot(normal, math.sqrt(3) * (shear + twist)) / (PHI * FY)
    ca = N * 1000 / (RY * FY * A)
    limit = 2.45 * (1 - 1.04 * ca) if ca <= 0.113 else max(1.56, 2.26 * (1 - 0.38 * ca))
    refs = {
        "axial_T": N / s["tension_kN"],
        "axial_C": p,
        "bending": m,
        "H1": combined,
        "shear": V / s["Vx_kN"] + Vy / s["Vy_kN"],
        "torsion": T / s["torsion_kNm"],
        "normal_yield": normal / (PHI * FY),
        "buckling_stress": normal / (PHI * s["Fcr_MPa"]),
        "shear_yield": (shear + twist) / (PHI * 0.6 * FY),
        "elastic_interaction": vm,
        "HD_flange": s["flange_bt"] / s["HD_flange_limit"],
        "HD_web": s["web_ht"] / (limit * math.sqrt(E / (RY * FY))),
    }
    key = max(refs, key=refs.get)
    return {
        **r,
        "N_kN": N,
        "V_kN": V,
        "Vy_kN": Vy,
        "Mx_kNm": Mx,
        "My_kNm": My,
        "T_kNm": T,
        "amplification": magnify,
        "sigma_MPa": normal,
        "tauV_MPa": shear,
        "tauT_MPa": twist,
        **refs,
        "governs": key,
        "peak": refs[key],
    }


def run(out, dest):
    assert prev.rd.MESH_SHEAR == 1.02 and prev.rc.table_20(45) == 4.0
    span, zones, _, _ = prev.inventory(out)
    by_beam = {r["beam"]: r for r in read("BracePairs53") if r["model"] == "B21"}
    assert by_beam.keys() == span.keys()
    geoms = [g for c in (1300, 1400) for g in geometry(span, zones, c)]
    braces = read("BraceOptions53")
    old = read("ReceiverZones53")
    overview, cases, rc, loads = [], [], [], []
    for D, t in ((457, 22), (482.6, 21)):
        tube = {"diameter_mm": D, "wall_mm": t}
        (row,) = [x for x in braces if float(x["diameter_mm"]) == D and float(x["wall_mm"]) == t]
        assert row["reference_and_geometry_within"] == "True"
        pairs = list(actions(row))
        loads.extend({**tube, "KL_r": float(row["KLr"]), **pair} for pair in pairs)
        rc.extend(rc_rows(tube, pairs[0], geoms, old))
        for shape in SHAPES:
            sec = section(*shape)
            for pair in pairs:
                for share, mode in (
                    (0, "Centred"),
                    (0.5, "Centred"),
                    (1, "Centred"),
                    (1, "Stacked"),
                    (1, "Offset"),
                ):
                    detail = [check(sec, g, pair, share, mode) for g in geoms]
                    worst = max(detail, key=lambda x: x["peak"])
                    info = {
                        **tube,
                        "case": pair["case"],
                        "H_share": share,
                        "mode": mode,
                        **{k: sec[k] for k in list(sec)[:4]},
                    }
                    exceeded = {q["beam"] for q in detail if q["peak"] > 1}
                    overview.append(
                        {
                            **info,
                            "peak": worst["peak"],
                            "governs": worst["governs"],
                            "over_beams": len(exceeded),
                            "beam": worst["beam"],
                            "storey": worst["storey"],
                            "column_mm": worst["column_mm"],
                            **{
                                k: max(d[k] for d in detail)
                                for k in list(worst)[list(worst).index("axial_T") : -2]
                            },
                            **{
                                (
                                    k.replace("_kN", "_capacity_kN")
                                    if k in ("Mx_kNm", "My_kNm", "Vx_kN", "Vy_kN", "torsion_kNm")
                                    else k
                                ): v
                                for k, v in sec.items()
                            },
                        }
                    )
                    if shape in CANDIDATES and pair["case"] == "Zero" and share == 1:
                        for result in detail:
                            rec = by_beam[result["beam"]]
                            cases.append(
                                {
                                    **info,
                                    **result,
                                    "B21_down_kN": rec["down_kN"],
                                    "B21_H_at_down_kN": rec["residual_horizontal_abs_kN"],
                                    "B21_record_s": rec["time_s"],
                                }
                            )
    assert (len(overview), len(cases), len(rc), len(loads)) == (500, 1344, 224, 10)
    # Verify the tabulated conclusions across both tube sizes and both column assumptions.
    for D in (457, 482.6):
        robust = [
            x
            for x in overview
            if x["diameter_mm"] == D
            and (x["width_mm"], x["depth_mm"], x["flange_mm"], x["web_mm"]) == (950, 1150, 90, 60)
        ]
        assert len(robust) == 25 and all(x["peak"] <= 1 and x["over_beams"] == 0 for x in robust)
        thin = [x for x in cases if x["diameter_mm"] == D and x["web_mm"] == 45 and x["mode"] == "Offset"]
        assert len(thin) == 112 and max(x["peak"] for x in thin) > 1
        assert all(x["uniform1150_lower"] > 1 for x in rc if x["diameter_mm"] == D)
    dest.mkdir(parents=True, exist_ok=True)
    files = {"Box": overview, "Cases": cases, "RC": rc, "Loads": loads}
    paths = {k: dest / f"Receiver{k}54.csv" for k in files}
    if any(p.exists() for p in paths.values()):
        raise FileExistsError("Use a fresh destination")
    for k, rows in files.items():
        export(paths[k], rows)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
