"""CHS457 product, cyclic and connection sensitivities. No building solve.

[REF docs/validation/CHS457_BRACE.md]
"""

from __future__ import annotations

from hashlib import sha256
from math import hypot, isclose, isfinite, pi, sqrt
from pathlib import Path

from components.nbc105 import chs457_connections as ends
from components.nbc105.p28_leg import buckling
from components.nbc105.p28_linear import NAMES, rd, require, rows, save, sha256_file

D, T, FY, E = 457.2, 19.05, ends.FY, ends.E
L = 1000 * ends.L
METHODS = (
    "gravity",
    "ULS_gravity",
    "ESM_ULS",
    "MRSM_ULS",
    "ESM_SLS",
    "MRSM_SLS",
    "IS_INITIAL",
)
# AISC 360-22 B4.2, AISC 341-22 Table A3.2. No supplied material certificate.
PRODUCTS = {"A1085_A": (1.0, 1.25), "A500_C": (0.93, 1.30)}


def section(product):
    """End-to-end K = 1. Compare the saved IS curve and separate LRFD checks.
    [REF docs/validation/CHS457_BRACE.md]
    """
    ratio, ry = PRODUCTS[product]
    t = T * ratio
    area = pi * t * (D - t)
    radius = sqrt((D**2 + (D - 2 * t) ** 2) / 16)
    klr = L / radius
    fye = ry * FY
    hd = 0.053 * E / fye
    width_use = D / t / hd
    tension, compression = rd.brace_strengths(area, klr, FY, 0.34)
    # E3 here requires a nonslender section. Do not extend this to a slender tube.
    require(D / t <= 0.11 * E / FY, "E7 effective area required")
    expected = area * fye / 1000
    fne = buckling(fye, klr)
    c_exp = min(expected, fne * area / 877)
    # AISC 342-22 C3-1, C3-2 and Table C3.4 row 4. No C7 rotation credit.
    dc, dt = L * fne / E, L * fye / E
    term = width_use ** (-1.7) * (klr * sqrt(FY / E)) ** 0.45
    return {
        "product": product,
        "design_t_mm": t,
        "Ry": ry,
        "Fy_MPa": FY,
        "Ag_mm2": area,
        "D_t": D / t,
        "full_mm": L,
        "KL_r": klr,
        "NBC_V_max": 6 * sqrt(E / FY),
        "hd_limit": hd,
        "hd_index": width_use,
        "md_limit": 0.062 * E / fye,
        "nominal_t_required_hd_mm": D / (hd * ratio),
        "IS_yield_kN": tension,
        "IS_curve_b_kN": compression,
        "LRFD_gross_yield_kN": 0.9 * FY * area / 1000,
        "LRFD_E3_kN": 0.9 * buckling(FY, klr) * area / 1000,
        "F2_T_kN": expected,
        "F2_C_kN": c_exp,
        "F2_post_max_kN": 0.3 * c_exp,
        "F2_flexure_kNm": 1.1 * fye * (D**3 - (D - 2 * t) ** 3) / 6e6,
        "delta_C_mm": dc,
        "delta_T_mm": dt,
        "plastic_LS_C_before_C7_mm": 0.7 * 4.7 * term * dc,
        "plastic_LS_T_before_C7_mm": 0.7 * 2.8 * term * dt,
        # Elchalakani et al. (2003) Eqs. 1–4 use measured dimensions and yield.
        # Nominal proxy only, independent of the B4.2 design deduction.
        "paper_lambda_s_nominal": D / T * FY / 250,
        "paper_lambda_c_nominal": L
        / sqrt((D**2 + (D - 2 * T) ** 2) / 16)
        * sqrt(FY / E)
        / pi,
        "paper_yield_nominal_mm": L * FY / E,
        "release": "OPEN",
    }


def _check_leg(row, primary, alternate):
    """Verify original signed extrema and recompute the ratios for both products."""
    for key, value in (
        ("full_m", ends.L),
        ("full_KL_r", primary["KL_r"]),
        ("fy_MPa", FY),
        ("alpha", 0.34),
        ("yield_kN", primary["IS_yield_kN"]),
        ("full_kN", primary["IS_curve_b_kN"]),
    ):
        require(isclose(float(row[key]), value), "unexpected CHS457 section " + key)
    leg = {key: row[key] for key in ("layout", "brace", "tag")}
    peak = 0.0
    for method in METHODS:
        c, t = (float(row[f"{method}_{s}_kN"]) for s in ("C", "T"))
        require(all(isfinite(x) and x >= 0 for x in (c, t)), "invalid C/T envelope")
        peak = max(peak, c, t)
        leg[method + "_C_kN"] = c
        leg[method + "_T_kN"] = t
        for prop in (primary, alternate):
            use = max(c / prop["IS_curve_b_kN"], t / prop["IS_yield_kN"])
            lrfd = max(c / prop["LRFD_E3_kN"], t / prop["LRFD_gross_yield_kN"])
            leg[prop["product"] + "_" + method] = use
            leg["LRFD_" + prop["product"] + "_" + method] = lrfd
        require(
            isclose(leg["A1085_A_" + method], float(row[method + "_full"])),
            "saved full-length resistance mismatch",
        )
    leg.update(peak_kN=peak, release="OPEN")
    return leg


def transition(guard):
    """Screen the receiving section of a machined annular yoke, away from its taper.

    The full-penetration butt joint is governed by the thinner base metal. A
    thick shoulder cannot increase the thin tube's section strength.
    [REF docs/validation/CHS457_BRACE.md]
    """
    require(isfinite(guard) and guard > 0, "connection action")
    bare = ends.brace("CHS457")
    for share in (0.5, 0.6, 1.0):
        pin = ends.fork("CHS457", guard, share)
        # Two 202 mm stacks, 20 mm gap. Eccentric load centroid at the shoulder.
        e = (2 * share - 1) * 111
        for part, t in (("tube_at_butt", T), ("yoke_shoulder", 50.0)):
            area = pi * t * (D - t)
            modulus = pi * (D**4 - (D - 2 * t) ** 4) / (32 * D)
            peak = guard * 1000 * (1 / area + e / modulus)
            yield_load = 0.90 * FY * area / 1000
            rupture = 0.75 * ends.FU * area / 1000
            yield {
                "part": part,
                "wall_mm": t,
                "guard_kN": guard,
                "share": share,
                "offset_mm": e,
                "moment_kNm": guard * e / 1000,
                "Ag_mm2": area,
                "S_mm3": modulus,
                "gross_yield_kN": yield_load,
                "uncut_rupture_kN": rupture,
                "elastic_edge_MPa": peak,
                "edge_index": peak / (0.9 * FY),
                "old_fillet_index": guard / bare["one_12mm_fillet_kN"],
                "lug_index": pin["lug_use"],
                "pin_index": pin["pin_index"],
                "release": "OPEN",
            }


def collector(guard, *, enlarged=False):
    """External closed saddle, local vertical pressure and steel only.

    Two side webs receive the horizontal action. Never add friction credit.
    Opposite faces must be detailed for load reversal. The same-sign case is
    an adverse sensitivity, not an observed load pair.
    [REF docs/validation/CHS457_BRACE.md]
    """
    require(isfinite(guard) and guard > 0, "collector action")
    width, length, flange, web, depth = 480, 3000, 100, 80, 950
    if enlarged:
        # An adverse-pair sensitivity only. Increasing seat length also raises
        # web moment. Include both changes and the added steel in the comparison.
        length, flange, web = 3750, 120, 140
    # Two full-width cap plates and the two clear webs, without attachments.
    mass_t = 2 * (flange * (width + 2 * web) + web * depth) * length * 7.85e-9
    span = width + web
    for case, other in (
        ("balanced", -1),
        ("post_30", -0.3),
        ("single", 0),
        ("same_sign", 1),
    ):
        h = guard * (1 - other) * ends.RUN / ends.L
        v = guard * (1 + other) * ends.RISE / ends.L
        for share in (0.5, 0.6):
            e = (2 * share - 1) * 111
            p = 1000 * v / (length * width) * (1 + 6 * e / width)
            # Uniform longitudinal contact, concentrated midlength work point.
            # Bound the transverse strip by the highest contact pressure.
            strip = p * span**2 / 8
            m = share * v * length / 8000
            normal = share * h * 1000 / (web * depth) + 6 * m * 1e6 / (web * depth**2)
            shear = 1.5 * share * v * 1000 / (2 * web * depth)
            bearing = 0.65 * 0.85 * 0.75
            yield {
                "pattern": case,
                "share": share,
                "each_guard_kN": guard,
                "H_kN": h,
                "V_kN": v,
                "contact_mm": length,
                "unmodelled_steel_t": mass_t,
                "width_mm": width,
                "offset_mm": e,
                "pressure_MPa": p,
                "bearing_25_index": p / (bearing * 25),
                "bearing_35_index": p / (bearing * 35),
                "flange_mm": flange,
                "strip_index": 6 * strip / (flange**2 * 0.9 * FY),
                "web_mm": web,
                "web_depth_mm": depth,
                "web_M_kNm": m,
                "web_index": hypot(normal, sqrt(3) * shear) / (0.9 * FY),
                "horizontal_path_required_kN": h,
                "release": "OPEN",
            }


def build(study: Path, out: Path):
    """Read the seven published cases and write five tables without rerunning them.
    [REF docs/validation/CHS457_BRACE.md]
    """
    study, out = Path(study), Path(out)
    source = study / "Forces/Braces.csv"
    digest = sha256_file(source)
    # The published CSV uses LF. The connection receipt covers csv.writer's
    # CRLF bytes. Only a uniform LF export may be converted for this check.
    valid = {digest}
    data = source.read_bytes()
    if b"\r" not in data:
        valid.add(sha256(data.replace(b"\n", b"\r\n")).hexdigest())
    evidence = [
        r for r in rows(study / "Connections/Summary.csv") if r["detail"] == "CHS457"
    ]
    expected = {(n, method) for n in ends.COUNTS for method in ends.CHS_METHODS}
    require(
        len(evidence) == len(expected)
        and {(r["layout"], r["method"]) for r in evidence} == expected
        and len({r["CHS457_sha256"] for r in evidence}) == 1
        and evidence[0]["CHS457_sha256"] in valid,
        "CHS action receipt",
    )
    inventory = rows(study / "Forces/Layouts.csv")
    require(
        [r["layout"] for r in inventory] == list(NAMES)
        and all(int(r["steel"]) == ends.COUNTS.get(r["layout"], 0) for r in inventory),
        "CHS layout inventory",
    )
    props = [section(product) for product in PRODUCTS]
    legs = [_check_leg(r, *props) for r in rows(source)]
    require(
        sha256_file(source) == digest
        and len(legs) == sum(ends.COUNTS.values())
        and len({(r["layout"], r["brace"]) for r in legs}) == len(legs)
        and len({(r["layout"], r["tag"]) for r in legs}) == len(legs),
        "changed or duplicate legs",
    )
    guard = max(ends.brace("CHS457")["connection_kN"], max(r["peak_kN"] for r in legs))
    summary = []
    for name in NAMES:
        group = [r for r in legs if r["layout"] == name]
        require(len(group) == ends.COUNTS.get(name, 0), "CHS layout count")
        for row in evidence:
            if row["layout"] == name:
                key = row["method"]
                peak = max(max(r[key + "_C_kN"], r[key + "_T_kN"]) for r in group)
                require(
                    int(row["count"]) == len(group)
                    and isclose(float(row["peak_kN"]), peak),
                    "connection peak mismatch",
                )
        item = {"layout": name, "steel": len(group)}
        for method in METHODS:
            for label, prefix in (("", "A1085_A_"), ("A500_C_", "A500_C_")):
                values = [r[prefix + method] for r in group]
                item[label + method] = max(values, default="")
                item[label + method + "_over"] = sum(x > 1.0 for x in values)
        item.update(
            connection_kN=guard if group else "",
            source_sha256=digest,
            release="OPEN" if group else "NO ACTIVE STEEL",
        )
        summary.append(item)
    for label, data in (
        ("Sections", props),
        ("Legs", legs),
        ("Transition", transition(guard)),
        ("Collector", [*collector(guard), *collector(guard, enlarged=True)]),
        ("Summary", summary),
    ):
        save(out / (label + ".csv"), data)
    return summary


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    build(args.study, args.out)
