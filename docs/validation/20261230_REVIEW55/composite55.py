"""Review 55. Offline comparison of steel links in a single-plate wall.
[REF docs/source/docs/validation/20261230_REVIEW55/composite55.py.md]
"""

import csv
import io
import runpy
import sys
from pathlib import Path

repo = Path(__file__).resolve().parents[3]
old = runpy.run_path(str(repo / "docs/validation/20261230_REVIEW54/steel54.py"))
np, check, sha, rows, read, rev, out, root, common = (
    old[k]
    for k in ("np", "check", "sha", "rows", "read", "rev", "out", "root", "common")
)
dest = out / "Study55/Review"
FC = 36.0
RY = 1.1
L = 2240.0
SEAT = 1920.0
# Plan offset from centre of wall to centre of either link. Plate retained.
pairs = (
    ("T12a", 1200, 118, 22, 124),
    ("T12b", 1200, 118, 28, 124),
    ("T13", 1300, 118, 24, 124),
    ("T135", 1350, 118, 25, 124),
    ("T14", 1400, 118, 26, 124),
    ("T15", 1500, 118, 28, 124),
    ("N12a", 1200, 105, 22, 130.5),
    ("N12b", 1200, 105, 28, 130.5),
    ("N15a", 1500, 105, 30, 130.5),
    ("N15b", 1500, 105, 32, 130.5),
    ("N17", 1700, 105, 32, 130.5),
)

from math import pi, sqrt

E, FY, G = 200000.0, 345.0, 77200.0


def beam(spec, L):
    d, b, tw, tf = spec
    h = d - 2 * tf
    aw = h * tw
    af = b * tf
    A = aw + 2 * af
    Iy = aw * tw**2 / 12 + af * b**2 / 6
    Ix = aw * h**2 / 12 + af * ((d - tf) ** 2 / 2 + tf**2 / 6)
    S = Ix * 2 / d
    Z = aw * h / 4 + af * (d - tf)
    Zy = aw * tw / 4 + af * b / 2
    J = 0.14 * (aw * tw**2 + 2 * af * tf**2)
    Cw = af * b**2 / 6 * (d - tf) ** 2 / 4
    ry = sqrt(Iy / A)
    Fe = min(pi * pi * E * (ry / L) ** 2, (G * J + pi * pi * E * Cw / L**2) / (Ix + Iy))
    Pc = (
        0.9
        * A
        * FY
        / 1000
        * (0.658 ** (FY / Fe) if FY / Fe <= 2.25 else 0.877 * Fe / FY)
    )
    rts = sqrt(sqrt(Iy * Cw) / S)
    y = J / S / (d - tf)
    Lp = 1.76 * ry * sqrt(E / FY)
    Lr = (
        1.95 * rts * E / (0.7 * FY) * sqrt(y + sqrt(y * y + 6.76 * (0.7 * FY / E) ** 2))
    )
    Mp = FY * Z / 1e6
    Vp = 0.6 * FY * aw / 1000
    Mc = 0.9 * min(Mp, Mp - (Mp - 0.7 * FY * S / 1e6) * (L - Lp) / (Lr - Lp))
    My = 0.9 * FY * min(Zy, 1.6 * Iy * 2 / b) / 1e6
    check(Lp <= L <= Lr and b >= tf and h >= tw and FY / Fe > 0, spec)
    return {
        "area": A,
        "d": d,
        "b": b,
        "tw": tw,
        "tf": tf,
        "web": h / tw,
        "ry": ry,
        "Lp": Lp,
        "Lr": Lr,
        "Vp": Vp,
        "Mp": Mp,
        "Mc": Mc,
        "My": My,
        "Pc": Pc,
        "Py": A * FY / 1e3,
        "eff": L * Vp / (1e3 * Mp),
    }


def composite_strength(b, ry_bar):
    # Two I sections in one 600 by 1200 encasement, perimeter bars terminate.
    tw, tf = 16.0, 80.0
    h = 900 - 2 * tf
    web = 2 * tw * h
    vp = 0.6 * FY * web / 1000
    ties = 2 * pi * 12**2 / 4
    dc = 1200 - 40 - 12 - 16 / 2
    vc = 0.166 * sqrt(FC) * 600 * dc / 1000
    vs = ties * 550 * dc / 125 / 1000
    # H5-5 (US units), convert coefficient multiplying sqrt(MPa) using ksi.
    vce = (
        1.1 * RY * vp
        + 0.08 * sqrt(6.894757293 * 1.3 * FC) * 600 * dc / 1000
        + 1.33 * ry_bar * vs
    )

    def forces(c):
        # Plastic stress block from the top. Remove steel from concrete in compression.
        n = 0.85 * 1.3 * FC * 600 * c
        m = n * (600 - c / 2)
        for a, z, t in ((150, 230, b), (230, 970, tw), (970, 1050, b)):
            y = min(z, max(c, a))
            for start, end, stress in (
                (a, y, RY * FY - 0.85 * 1.3 * FC),
                (y, z, -RY * FY),
            ):
                f = stress * (end - start) * 2 * t
                n += f
                m += f * (600 - (end + start) / 2)
        for depth, count in [(60, 4), (1140, 4)] + [
            (60 + j * 180, 2) for j in range(1, 6)
        ]:
            if depth < c:
                f = 0.85 * 1.3 * FC * count * pi * 16**2 / 4
                n -= f
                m -= f * (600 - depth)
        return n, m / 1e6

    low, high = 0.0, 600.0
    for _ in range(64):
        c = (low + high) / 2
        n, mpbe = forces(c)
        if n > 0:
            high = c
        else:
            low = c
    check(abs(n) < 1, c)
    return 0.9 * (vp + vc + vs), vce, mpbe, min(vce, 2200 * mpbe / 2080), c


def bearing_table(peak):
    # Equal pair with zero eccentric penalty is an optimistic embedment comparison.
    # H5-1M is homogeneous of degree 1 in widths. Each half-wall is allocated once.
    lower = 1.1 * RY * peak / 0.9
    for plate in (0, 36, 55, 80):
        bw = (600 - plate) / 2
        free = bw - 92 - 12 - 50
        for name, b, vbe, ryb in (
            ("All net width", bw, lower, None),
            ("Clear width", free, lower, None),
            ("Encased pair", 118 if plate <= 55 else 105, None, 1.0),
            ("Encased pair", 118 if plate <= 55 else 105, None, 1.25),
        ):
            phi, vce, mpbe, c = (None,) * 4
            if ryb:
                phi, vce, mpbe, vbe, c = composite_strength(b, ryb)
            beta, req, cap = old["bearing"](b, bw, FC, vbe / 2)
            _, req2, cap2 = old["bearing"](2 * b, 2 * bw, FC, vbe)
            check(abs(req - req2) < 1e-6 and abs(cap2 - 2 * cap) < 1e-6, name)
            # Independently evaluate the US customary form of the same bearing strength.
            ck = (
                1.54
                * sqrt(FC / 6.894757293)
                * (bw / b) ** 0.66
                * beta
                * (b / 25.4)
                * (SEAT / 25.4)
            )
            ck *= (0.58 - 0.22 * beta) / (0.88 + 2080 / (2 * SEAT)) * 4.448221615
            check(abs(ck / cap - 1) < 0.002, name)

            def shorter(length, cap2=cap2):
                return (
                    cap2
                    * (length / SEAT)
                    * (0.88 + 2080 / (2 * SEAT))
                    / (0.88 + 2080 / (2 * length))
                )

            yield {
                "plate_mm": plate,
                "option": name,
                "each_bw_mm": bw,
                "each_bf_mm": b,
                "peak_V_kN": peak,
                "minimum_steel_expected_kN": lower,
                "bar_Ry": ryb,
                "encased_phiV_kN": phi,
                "encased_Vce_kN": vce,
                "encased_Mpbe_kNm": mpbe,
                "PNA_mm": c,
                "expected_kN": vbe,
                "seat_mm": SEAT,
                "seat_kN": 2 * cap,
                "US_check_kN": 2 * ck,
                "seat_1500_kN": shorter(1500),
                "seat_1700_kN": shorter(1700),
                "equivalent_design_kN": 2 * cap * 0.9 / (1.1 * RY) if not ryb else None,
                "Le_mm": req,
                "transfer_ratio": vbe / (2 * cap),
                "status": "Insufficient" if req > SEAT else "Review",
            }


def links():
    for name, d, b, t, offset in pairs:
        q = beam((d, b, t, 100), L)
        v = q["Vp"]
        strength = min(v, 2000 * q["Mp"] / L)
        limit = 1.49 * sqrt(E / FY) * sqrt(0.9 * q["Py"] / q["Pc"])
        check(q["web"] <= limit and q["web"] < 1.1 * sqrt(5.34 * E / FY), name)
        eta = q["eff"]
        stiff = 30 * t - d / 5
        rot = max(0.02, min(0.08, 0.08 - 0.06 * (eta - 1.6)))
        yield dict(
            option=name,
            **q,
            centre_mm=offset,
            web_E7_limit=limit,
            phiV_each_kN=0.9 * strength,
            expected_each_kN=1.1 * RY * strength,
            stiff_mm=stiff if eta < 2.6 else None,
            stiff_end_mm=1.5 * b if eta > 1.6 else None,
            F3_angle_rad=rot,
            pair_kg_m=0.0157 * q["area"],
            clear_4m_mm=4000 - d,
            clear_3p8m_mm=3800 - d,
            clear_change_mm=1500 - d,
        )


def compare(link, a, share, arm):
    # V, N, Vout, T, M, Mout in kN and kN m. Enveloping both torsion senses.
    v, n, vo, t, m, mo = np.abs(a).T
    dz = abs(link["clear_change_mm"]) / 2000
    tv = (t + vo * dz) / (0.002 * link["centre_mm"])
    side_v = share * v + tv
    p = share * n / link["Pc"]
    mx = share * (m + dz * n + arm * v) + (L / 2000) * tv
    my = share * (mo + arm * vo)
    b = mx / link["Mc"] + my / link["My"]
    h1 = np.where(p < 0.2, p / 2 + b, np.maximum(0.1 + b, p + 8 * b / 9))
    shear = side_v / link["phiV_each_kN"]
    weak = share * vo / (0.9 * 0.6 * FY * 2 * link["b"] * link["tf"] / 1000)
    py = share * n / link["Py"]
    check(py.max() <= 0.15, link["option"])
    return np.maximum.reduce([h1, shear, weak]), py.max(), h1.max(), shear.max()


def windows(options):
    verified = {
        w["job"]: w
        for w in rows(rev / "REVIEW_54/SteelWindows.csv")
        if w["option"] == "I1200"
    }
    checked = {w["job"]: w for w in rows(rev / "REVIEW_53/CouplingWindows.csv")}
    check(len(verified) == 59, "closed archive")
    for w in rows(rev / "REVIEW_52/Windows.csv"):
        if w["variant"] == "Critical":
            continue
        d = root(w) / "NONLINEAR_RC" / w["axis"]
        file = d / "Coupling_Beam_Peak_Force.out"
        check(sha(file) == verified[w["job"]]["envelope_sha256"], file)
        values = np.loadtxt(file).reshape(3, 100, 12)[2][:, [2, 0, 1, 3, 4, 5]]
        order = read(d / "Wall_Coupling_Targets.json")["hinges"]
        numbers = {x["beam"]: x for x in rows(d / "Coupling_Beam_Checks.csv")}
        check(
            len(order) == len(numbers) == 100
            and all(
                abs(values[j, 0] - float(numbers[tag]["shear_kN"])) < 0.01
                for j, tag in enumerate(order)
            ),
            file,
        )
        history = d / "Member_History.f32"
        check(sha(history) == checked[w["job"]]["member_sha256"], history)
        ix = read(d / "Member_History_Index.json")
        (group,) = [x for x in ix["groups"] if x["category"] == "COUPLING BEAM"]
        check(
            group["members"] == order
            and group["channels"]
            == ["V_kN", "N_kN", "V_OUT_kN", "T_kNm", "M_kNm", "M_OUT_kNm", "slip_m"],
            history,
        )
        data = np.memmap(history, mode="r", dtype="<f4").reshape(-1, ix["columns"])
        start = 1 + group["first"]
        sample = (
            data[:, start : start + 700].astype(float).reshape(-1, 100, 7)[:, :, :6]
        )
        check(
            len(sample) == int(checked[w["job"]]["sampled"])
            and np.all(np.abs(sample).max(axis=0) <= values * 1.00002 + 0.00002),
            history,
        )
        flat = sample.reshape(-1, 6)
        for q in options:
            for share in (0.50, 0.55):
                ratio, py, h1, v = compare(q, values, share, L / 2000)
                sampled = compare(q, flat, share, L / 2000)[0]
                check(
                    np.all(
                        sampled.reshape(-1, 100).max(axis=0) <= ratio * 1.0001 + 0.00002
                    ),
                    history,
                )
                k = int(sampled.argmax())
                j = int(ratio.argmax())
                yield dict(
                    option=q["option"],
                    share=share,
                    **{
                        k: w[k]
                        for k in ("variant", "layout", "event", "axis", "part", "job")
                    },
                    bound=ratio[j],
                    object=order[j],
                    storey=numbers[order[j]]["storey"][5:],
                    over=int((ratio > 1).sum()),
                    max_H1=h1,
                    max_shear=v,
                    max_P_Py=py,
                    **dict(zip(old["names"], values[j])),
                    scope="Independent component peaks",
                    sample_max=sampled[k],
                    sample_object=order[k % 100],
                    record_s=float(data[k // 100, 0]) + float(w["start_s"]),
                    **{
                        "sample_" + key: value
                        for key, value in zip(old["names"], flat[k])
                    },
                )


def elastic(options):
    values = []
    for i in range(7):
        layout = f"M{i}"
        verified = read(common / f"Bars/{layout}/Verified.json")
        linear = read(common / f"Linear/T1_{layout}_AISC.json")
        check(
            linear["model_sha256"] == verified["model_sha256"]
            and all(
                x["seat_lengths_mm"] == [2000, 2000] and x["wall_bar_face_mm"] <= 92
                for x in linear["coupling_beams"]
            ),
            layout,
        )
        files = sorted(
            (old["base"] / "T1/Cases" / layout).glob(
                "0*/RUNS/LINEAR_FOUNDATION_ULS/*/*/02_RESULTS/Native_Wall_Section_Actions.csv"
            )
        )
        check(len(files) == 33, layout)
        for file in files:
            meta = read(file.with_name("Linear_Combination_Source.json"))
            check(
                meta["model_sha256"] == verified["model_sha256"]
                and meta["coupling_beam_basis"] == "TBI",
                file,
            )
            values.extend(
                [
                    [
                        float(row[key])
                        for key in (
                            "V_in_kN",
                            "P_kN",
                            "V_out_kN",
                            "T_kNm",
                            "M_in_kNm",
                            "M_out_kNm",
                        )
                    ]
                    for row in rows(file)
                    if row["kind"] == "COUPLING_BEAM"
                ]
            )
    check(len(values) == 46200, "ULS faces")
    data = np.array(values)
    for q in options:
        for p in (0.50, 0.55):
            # The input actions are at the original face. Extend only by the recess.
            ratio, _, _, _ = compare(q, data, p, 0.12)
            q[f"ULS_{round(100 * p)}"] = ratio.max()


def jambs(links, peak_n, h, tw):
    # One steel post on each side of the continuous plate. All forces per post.
    tf = 100
    for q in links:
        b = q["b"]
        post_web = (h - 2 * tf) * tw
        area = post_web + 2 * b * tf
        pcap = 0.9 * area * FY / 1000
        mcap = 0.9 * FY * (b * tf * (h - tf) + post_web * (h - 2 * tf) / 4) / 1e6
        vcap = 0.9 * 0.6 * FY * post_web / 1000
        v = q["expected_each_kN"]
        m = v * (L + h) / 2000
        panel = v * L / 2000 / ((q["d"] - q["tf"]) / 1000) + 0.55 * peak_n / 2
        for plate in (36, 55, 80):
            outer = 300 - q["centre_mm"] - b / 2 - 92
            inner = q["centre_mm"] - b / 2 - plate / 2 - 12
            yield {
                "option": q["option"],
                "plate_mm": plate,
                "outer_clear_mm": outer,
                "inner_clear_mm": inner,
                "fits_25mm": min(outer, inner) >= 25,
                "post_d_mm": h,
                "post_b_mm": b,
                "post_web_mm": tw,
                "post_flange_mm": tf,
                "post_pair_kg_m": area * 0.0157,
                "occupied_mm": h + 120,
                "seat_margin_mm": SEAT - h - 120,
                "post_area_pct_gross": 100 * 2 * area / (600 * 2000),
                "panel_kN": panel,
                "phiV_panel_kN": vcap,
                "panel_reference": panel / vcap,
                "post_V_kN": v,
                "post_M_kNm": m,
                "phiP_yield_kN": pcap,
                "phiM_yield_kNm": mcap,
                "roof_gross_reference": (
                    v / (2 * pcap) + m / mcap
                    if v / pcap < 0.2
                    else v / pcap + 8 * m / (9 * mcap)
                ),
                "stack_25_kN": 25 * v,
                "stack_to_yield": 25 * v / pcap,
                "H5_pier_term_kN": 25 * v * 2 * 1.1,
                "web_to_edge_mm": (b - tw) / 2,
                "cage": "Interrupted horizontal bars and return ties",
                "status": "Unverified transfer",
            }


def collect():
    options = list(links())
    elastic(options)
    dyn = list(windows(options))
    for q in options:
        for p in (0.5, 0.55):
            scope = [r for r in dyn if r["option"] == q["option"] and r["share"] == p]
            check(len(scope) == 59, "window count")
            worst = max(scope, key=lambda r: r["bound"])
            q[f"bound_{round(100 * p)}"] = worst["bound"]
            q[f"sample_{round(100 * p)}"] = max(r["sample_max"] for r in scope)
            q[f"over_{round(100 * p)}"] = sum(r["over"] for r in scope)
            q[f"govern_{round(100 * p)}"] = worst["job"] + " / " + str(worst["object"])
        ca = max(r["max_P_Py"] for r in dyn if r["option"] == q["option"]) / RY
        q["HD_web"] = (
            2.45 * (1 - 1.04 * ca) if ca <= 0.113 else max(1.56, 2.26 * (1 - 0.38 * ca))
        ) * sqrt(E / (RY * FY))
        check(
            q["web"] <= q["HD_web"]
            and q["b"] / (2 * q["tf"]) < 0.3 * sqrt(E / (RY * FY)),
            q,
        )
    old_rows = rows(rev / "REVIEW_54/SteelWindows.csv")
    peak = max(float(x["peak_V_kN"]) for x in old_rows)
    n = max(float(x["peak_N_kN"]) for x in old_rows)
    return {
        "CompositeLinks": options,
        "CompositeWindows": dyn,
        "CompositeBearing": list(bearing_table(peak)),
        "CompositeJambs": [
            r
            for h, t in ((1400, 60), (1760, 60), (1760, 95))
            for r in jambs(options, n, h, t)
        ],
    }


if __name__ == "__main__":
    for key, group in collect().items():
        text = io.StringIO(newline="")
        writer = csv.DictWriter(text, fieldnames=list(group[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(group)
        data = text.getvalue().encode("utf-8-sig")
        path = dest / (key + ".csv")
        if "--write" in sys.argv and not path.exists():
            with path.open("xb") as f:
                f.write(data)
        if path.exists():
            check(path.read_bytes() == data, path)
        print(key, len(group))
