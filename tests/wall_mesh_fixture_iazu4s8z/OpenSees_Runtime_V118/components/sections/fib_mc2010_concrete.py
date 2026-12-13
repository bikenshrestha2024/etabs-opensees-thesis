"""fib Model Code 2010 (final text, L066) concrete properties: Sec. 5.1 (Tables 5.1-3, 5.1-5 to 5.1-8; Eqs. 5.1-3 to 5.1-5, 5.1-9,
5.1-20 to 5.1-24, 5.1-26, 5.1-29 to 5.1-32), Sec. 7.2.3.1 (Table 7.2-1 relations, confined concrete Eqs. 7.2-19 to 7.2-21) and
Sec. 7.4.3.4 (Eqs. 7.4-29, 7.4-31 to 7.4-36, 7.4-38, 7.4-39).

[REF L066 fib Model Code for Concrete Structures 2010, Sections 5.1.4, 5.1.5, 5.1.7, 5.1.8, 7.2.3.1, 7.4.3.4; Tables 5.1-3, 5.1-5 to 5.1-8, 7.2-1]
[REF components/sections/verified_source_values.py (register keys fib2010.*)]
[REF docs/source/components/sections/fib_mc2010_concrete.py.md]

Comparison-only module: it states what the printed Model Code gives. It does not replace the grade the building model uses
(``concrete_grade.grade_properties``). Source coefficients are read from the register; structural constants of the relations (the C50 and C100 class switches, the 1000 per-mille conversions, and the 6.0 and 2 of the confinement terms) are typed in the functions. The Table 7.2-1 relations reuse fib2010.fctm.class_limit (50 MPa) as their C50 switch. Strains are returned positive
(magnitudes; the Model Code prints them negative). Stresses in MPa, moduli in MPa.

Limitations:
- Table 5.1-8 is for normal-weight concrete; lightweight concrete uses Eq. 5.1-22 (eta_E = (rho/2200)^2) on Eci only.
- Eq. 5.1-26 is the short-term compression relation up to eps_c,lim; Sec. 5.1.8.1 gives no equation beyond eps_c,lim (the descending
  branch is described as size-dependent). Eq. 5.1-27 is the lightweight-concrete eps_lc1 relation, not a descending branch (an earlier
  version of this docstring said otherwise). Not implemented.
- Sec. 7.2.3.1 and 7.4.3.4 are DESIGN/ASSESSMENT relations (characteristic or design strengths, fcc of the confined core); they are kept
  separate from the mean-value Sec. 5.1 relations. Table 7.2-1 prints its own eps_c1 row that differs from Table 5.1-8 at six grades
  (register key fib2010.discrepancy.t721_vs_t518_eps_c1_C50); this module uses Table 5.1-8 for eps_c1 everywhere.
- Every function is REFERENCE_ONLY: nothing in the building model calls them.
- Interpolation between grades is linear and is NOT in the Model Code; it is provided only to match ``concrete_grade.mc2010_eps_c1``.
"""
from __future__ import annotations

import math
from functools import lru_cache

from components.sections import verified_source_values as vsv

AGGREGATES = ("basalt_dense_limestone", "quartzite", "limestone", "sandstone")
GRADES = ("C12", "C16", "C20", "C25", "C30", "C35", "C40", "C45", "C50", "C55", "C60", "C70", "C80", "C90", "C100", "C110", "C120")


@lru_cache(maxsize=1)
def table_5_1_8() -> dict:
    """Table 5.1-8 as ``{grade: {fck, Eci, Ec1, eps_c1, eps_c_lim, k}}`` (MPa, MPa, MPa, strain, strain, 1).

    The register stores Eci and Ec1 in GPa as printed; they are returned in MPa.
     [REF L066 fib Model Code 2010 (Sec. 5.1, Table 5.1-8); docs/source/components/sections/fib_mc2010_concrete.py.md]"""
    out = {}
    for g in GRADES:
        p = f"fib2010.t518.{g}."
        out[g] = {
            "fck": vsv.value(p + "fck"),
            "Eci": vsv.value(p + "Eci"),
            "Ec1": vsv.value(p + "Ec1"),
            "eps_c1": vsv.value(p + "eps_c1"),
            "eps_c_lim": vsv.value(p + "eps_c_lim"),
            "k": vsv.value(p + "k"),
        }
    return out


def grade_for_fck(fck_mpa: float) -> str:
    """Grade name whose fck equals ``fck_mpa`` exactly (the table is only defined at grades). [REF L066 fib Model Code 2010 (Sec. 5.1, Table 5.1-8); docs/source/components/sections/fib_mc2010_concrete.py.md]"""
    for g, row in table_5_1_8().items():
        if abs(row["fck"] - float(fck_mpa)) < 1e-9:
            return g
    raise ValueError(f"fck={fck_mpa} is not a Table 5.1-8 grade")


def plasticity_number(eci: float, ec1: float) -> float:
    """k = Eci / Ec1 (Eq. 5.1-26 definition). [REF L066 fib Model Code 2010 (Sec. 5.1, Table 5.1-8); docs/source/components/sections/fib_mc2010_concrete.py.md]"""
    return float(eci) / float(ec1)


def fcm_from_fck(fck_mpa: float) -> float:
    """fcm = fck + Delta f, Delta f = 8 MPa. [REF L066 fib Model Code 2010 (Sec. 5.1, Table 5.1-8); docs/source/components/sections/fib_mc2010_concrete.py.md]"""
    return float(fck_mpa) + vsv.value("fib2010.delta_f")


def fctm(fck_mpa: float) -> float:
    """Mean tensile strength: Eq. 5.1-3a (fck <= 50): 0.3 fck^(2/3); Eq. 5.1-3b (above): 2.12 ln(1 + 0.1 (fck + df)). [REF L066 fib Model Code 2010 (Sec. 5.1, Table 5.1-8); docs/source/components/sections/fib_mc2010_concrete.py.md]"""
    fck = float(fck_mpa)
    if fck <= vsv.value("fib2010.fctm.class_limit"):
        return vsv.value("fib2010.fctm.coeff_le_C50") * fck ** (2.0 / 3.0)
    return vsv.value("fib2010.fctm.coeff_gt_C50") * math.log(1.0 + vsv.value("fib2010.fctm.log_factor") * fcm_from_fck(fck))


def aggregate_factor(aggregate: str = "quartzite") -> float:
    """aE of Table 5.1-6 (quartzite = 1.0). [REF L066 fib Model Code 2010 (Sec. 5.1, Table 5.1-8); docs/source/components/sections/fib_mc2010_concrete.py.md]"""
    if aggregate not in AGGREGATES:
        raise ValueError(f"aggregate must be one of {AGGREGATES}")
    return vsv.value(f"fib2010.aE.{aggregate}")


def eci_from_fcm(fcm_mpa: float, aggregate: str = "quartzite") -> float:
    """Eq. 5.1-21: Eci = Ec0 aE (fcm/10)^(1/3), MPa. [REF L066 fib Model Code 2010 (Sec. 5.1, Table 5.1-8); docs/source/components/sections/fib_mc2010_concrete.py.md]"""
    return vsv.value("fib2010.Ec0") * aggregate_factor(aggregate) * (float(fcm_mpa) / 10.0) ** (1.0 / 3.0)


def eci_from_fck(fck_mpa: float, aggregate: str = "quartzite") -> float:
    """Eq. 5.1-20: Eci = Ec0 aE ((fck + df)/10)^(1/3), MPa. [REF L066 fib Model Code 2010 (Sec. 5.1, Table 5.1-8); docs/source/components/sections/fib_mc2010_concrete.py.md]"""
    return eci_from_fcm(fcm_from_fck(fck_mpa), aggregate)


def lightweight_modulus(eci_mpa: float, oven_dry_density_kg_m3: float) -> float:
    """Eq. 5.1-22: Elci = eta_E Eci with eta_E = (rho/2200)^2. [REF L066 fib Model Code 2010 (Sec. 5.1, Table 5.1-8); docs/source/components/sections/fib_mc2010_concrete.py.md]"""
    eta = (float(oven_dry_density_kg_m3) / vsv.value("fib2010.lightweight.rho_ref")) ** 2
    return eta * float(eci_mpa)


def compression_stress(eps: float, fcm_mpa: float, eps_c1: float, k: float, eps_c_lim: float) -> float:
    """Eq. 5.1-26, magnitudes: sigma_c/fcm = (k eta - eta^2) / (1 + (k - 2) eta), eta = eps/eps_c1, valid for eps < eps_c,lim.

    Returns the compressive stress magnitude (MPa). Raises beyond ``eps_c_lim`` because Eq. 5.1-26 is not defined there.
     [REF L066 fib Model Code 2010 (Sec. 5.1, Table 5.1-8); docs/source/components/sections/fib_mc2010_concrete.py.md]"""
    e = abs(float(eps))
    if e > abs(float(eps_c_lim)) + 1e-15:
        raise ValueError("Eq. 5.1-26 applies up to eps_c,lim only")
    eta = e / abs(float(eps_c1))
    return float(fcm_mpa) * (k * eta - eta * eta) / (1.0 + (k - 2.0) * eta)


def grade_stress_strain(grade: str, eps: float) -> float:
    """Eq. 5.1-26 for a tabulated grade, with fcm = fck + 8 and Table 5.1-8 eps_c1, k and eps_c,lim. [REF L066 fib Model Code 2010 (Sec. 5.1, Table 5.1-8); docs/source/components/sections/fib_mc2010_concrete.py.md]"""
    row = table_5_1_8()[grade]
    return compression_stress(eps, fcm_from_fck(row["fck"]), row["eps_c1"], row["k"], row["eps_c_lim"])


def interpolate(fck_mpa: float, field: str) -> float:
    """Linear interpolation of a Table 5.1-8 column between grades (not a Model Code rule). ``field`` is a key of ``table_5_1_8`` rows. [REF L066 fib Model Code 2010 (Sec. 5.1, Table 5.1-8); docs/source/components/sections/fib_mc2010_concrete.py.md]"""
    rows = sorted(table_5_1_8().values(), key=lambda r: r["fck"])
    fck = float(fck_mpa)
    if not rows[0]["fck"] <= fck <= rows[-1]["fck"]:
        raise ValueError("defined for the tabulated range C12 to C120 only")
    for lo, hi in zip(rows, rows[1:]):
        if lo["fck"] <= fck <= hi["fck"]:
            t = (fck - lo["fck"]) / (hi["fck"] - lo["fck"])
            return lo[field] * (1.0 - t) + hi[field] * t
    return rows[-1][field]


_DOC = "docs/source/components/sections/fib_mc2010_concrete.py.md"
T721_GRADES = GRADES[:-2]  # Table 7.2-1 stops at C100


# ---------------------------------------------------------------- Sec. 5.1 additions (2026-12-05)
@lru_cache(maxsize=1)
def table_5_1_3() -> dict:
    """Table 5.1-3 as ``{grade: {fck, fck_cube}}`` in MPa. [REF L066 fib Model Code 2010 Table 5.1-3 (p. 77); docs/source/components/sections/fib_mc2010_concrete.py.md]"""
    return {g: {"fck": vsv.value(f"fib2010.t518.{g}.fck"), "fck_cube": vsv.value(f"fib2010.t513.{g}.fck_cube")} for g in GRADES}


def implied_cylinder_ratios() -> dict:
    """fck / fck,cube per Table 5.1-3 grade (C20 to C50: 0.778 to 0.833). Comparison only; ``concrete_grade.CYLINDER_FACTOR`` is unchanged.
     [REF L066 fib Model Code 2010 Table 5.1-3 (p. 77); docs/source/components/sections/fib_mc2010_concrete.py.md]"""
    return {g: r["fck"] / r["fck_cube"] for g, r in table_5_1_3().items()}


def grade_for_cube(fck_cube_mpa: float) -> str:
    """Grade whose Table 5.1-3 cube strength equals ``fck_cube_mpa`` (e.g. IS M30 -> C25, M45 -> C35). [REF L066 fib Model Code 2010 Table 5.1-3 (p. 77); docs/source/components/sections/fib_mc2010_concrete.py.md]"""
    for g, r in table_5_1_3().items():
        if abs(r["fck_cube"] - float(fck_cube_mpa)) < 1e-9:
            return g
    raise ValueError(f"fck,cube={fck_cube_mpa} is not a Table 5.1-3 cube strength")


@lru_cache(maxsize=1)
def table_5_1_5() -> dict:
    """Table 5.1-5 as printed: ``{grade: {fctm, fctk_min, fctk_max}}`` in MPa. [REF L066 fib Model Code 2010 Table 5.1-5 (p. 77); docs/source/components/sections/fib_mc2010_concrete.py.md]"""
    return {g: {f: vsv.value(f"fib2010.t515.{g}.{f}") for f in ("fctm", "fctk_min", "fctk_max")} for g in GRADES}


def fctk_min(fck_mpa: float) -> float:
    """Eq. 5.1-4: fctk,min = 0.7 fctm. [REF L066 fib Model Code 2010 Eq. 5.1-4 (p. 77); docs/source/components/sections/fib_mc2010_concrete.py.md]"""
    return vsv.value("fib2010.fctk_min.coeff") * fctm(fck_mpa)


def fctk_max(fck_mpa: float) -> float:
    """Eq. 5.1-5: fctk,max = 1.3 fctm. [REF L066 fib Model Code 2010 Eq. 5.1-5 (p. 77); docs/source/components/sections/fib_mc2010_concrete.py.md]"""
    return vsv.value("fib2010.fctk_max.coeff") * fctm(fck_mpa)


def fracture_energy(fcm_mpa: float) -> float:
    """Eq. 5.1-9: GF = 73 fcm^0.18 in N/m (fcm in MPa, ordinary normal weight concrete). [REF L066 fib Model Code 2010 Eq. 5.1-9 (p. 78); docs/source/components/sections/fib_mc2010_concrete.py.md]"""
    return vsv.value("fib2010.GF.coeff") * float(fcm_mpa) ** vsv.value("fib2010.GF.exponent")


def grade_fracture_energy(grade: str) -> float:
    """Eq. 5.1-9 for a tabulated grade with fcm = fck + 8, N/m. [REF L066 fib Model Code 2010 Eq. 5.1-9 (p. 78); docs/source/components/sections/fib_mc2010_concrete.py.md]"""
    return fracture_energy(fcm_from_fck(table_5_1_8()[grade]["fck"]))


@lru_cache(maxsize=1)
def table_5_1_7() -> dict:
    """Table 5.1-7 as printed: ``{grade: {Eci, Ec, alpha_i}}``, moduli in MPa (Eci from Table 5.1-8, identical in print).
     [REF L066 fib Model Code 2010 Table 5.1-7 (p. 82); docs/source/components/sections/fib_mc2010_concrete.py.md]"""
    return {g: {"Eci": vsv.value(f"fib2010.t518.{g}.Eci"), "Ec": vsv.value(f"fib2010.t517.{g}.Ec"),
                "alpha_i": vsv.value(f"fib2010.t517.{g}.alpha_i")} for g in GRADES}


def alpha_i(fcm_mpa: float) -> float:
    """Eq. 5.1-24: alpha_i = 0.8 + 0.2 fcm/88 <= 1.0. [REF L066 fib Model Code 2010 Eq. 5.1-24 (p. 81); docs/source/components/sections/fib_mc2010_concrete.py.md]"""
    a = vsv.value("fib2010.alpha_i.base") + vsv.value("fib2010.alpha_i.slope") * float(fcm_mpa) / vsv.value("fib2010.alpha_i.fcm_ref")
    return min(a, vsv.value("fib2010.alpha_i.cap"))


def reduced_modulus(fck_mpa: float, aggregate: str = "quartzite") -> float:
    """Eq. 5.1-23: Ec = alpha_i Eci (MPa), the secant modulus for purely elastic analysis. [REF L066 fib Model Code 2010 Eqs. 5.1-20, 5.1-23, 5.1-24 (p. 81); docs/source/components/sections/fib_mc2010_concrete.py.md]"""
    return alpha_i(fcm_from_fck(fck_mpa)) * eci_from_fck(fck_mpa, aggregate)


def tension_stress(eps_ct: float, fctm_mpa: float, eci_mpa: float) -> float:
    """Eqs. 5.1-29/30, uncracked tension: Eci eps up to 0.9 fctm, then the second branch to fctm at 0.15 per mille.

    Raises beyond 0.00015 (cracked: use ``crack_stress``). [REF L066 fib Model Code 2010 Eqs. 5.1-29, 5.1-30 (p. 83); docs/source/components/sections/fib_mc2010_concrete.py.md]"""
    e, f, E = float(eps_ct), float(fctm_mpa), float(eci_mpa)
    lim, ep = vsv.value("fib2010.tension.linear_limit"), vsv.value("fib2010.tension.eps_peak")
    if e < 0.0 or e > ep + 1e-15:
        raise ValueError("Eqs. 5.1-29/30 apply for 0 <= eps_ct <= 0.00015")
    if E * e <= lim * f:
        return E * e
    return f * (1.0 - vsv.value("fib2010.tension.prepeak_drop") * (ep - e) / (ep - lim * f / E))


def crack_opening_w1(gf_n_per_m: float, fctm_mpa: float) -> float:
    """w1 = GF/fctm in mm, with GF converted from the N/m of Eq. 5.1-9 to N/mm (see discrepancy key GF_unit_in_w1). [REF L066 fib Model Code 2010 Eqs. 5.1-31, 5.1-32 (p. 84); docs/source/components/sections/fib_mc2010_concrete.py.md]"""
    return float(gf_n_per_m) / 1000.0 / float(fctm_mpa)


def crack_opening_wc(gf_n_per_m: float, fctm_mpa: float) -> float:
    """wc = 5 GF/fctm in mm (sigma_ct = 0). [REF L066 fib Model Code 2010 Eq. 5.1-32 (p. 84); docs/source/components/sections/fib_mc2010_concrete.py.md]"""
    return vsv.value("fib2010.tension.wc_factor") * crack_opening_w1(gf_n_per_m, fctm_mpa)


def crack_stress(w_mm: float, fctm_mpa: float, gf_n_per_m: float) -> float:
    """Eqs. 5.1-31/32 bilinear stress-crack opening law (MPa), w in mm, GF in N/m. [REF L066 fib Model Code 2010 Eqs. 5.1-31, 5.1-32 (p. 84); docs/source/components/sections/fib_mc2010_concrete.py.md]"""
    w, f = float(w_mm), float(fctm_mpa)
    w1, wc = crack_opening_w1(gf_n_per_m, f), crack_opening_wc(gf_n_per_m, f)
    if w < 0.0 or w > wc * (1.0 + 1e-12):
        raise ValueError("Eqs. 5.1-31/32 apply for 0 <= w <= wc")
    if w <= w1:
        return f * (1.0 - vsv.value("fib2010.tension.w1_slope") * w / w1)
    return max(f * (vsv.value("fib2010.tension.tail_base") - vsv.value("fib2010.tension.tail_slope") * w / w1), 0.0)


# ---------------------------------------------------------------- Sec. 7.2.3.1 design relations (2026-12-05)
def _check_t721(fck: float) -> float:
    fck = float(fck)
    if not 12.0 <= fck <= 100.0:
        raise ValueError("Table 7.2-1 covers C12 to C100 only")
    return fck


def design_eps_c2(fck_mpa: float) -> float:
    """Table 7.2-1: eps_c2 = 2.0 per mille up to C50, 2.0 + 0.085 (fck - 50)^0.53 above (returned as strain). [REF L066 fib Model Code 2010 Table 7.2-1 (p. 200); docs/source/components/sections/fib_mc2010_concrete.py.md]"""
    fck = _check_t721(fck_mpa)
    if fck <= vsv.value("fib2010.fctm.class_limit"):
        return vsv.value("fib2010.t721.eps_c2_le_C50")
    return vsv.value("fib2010.t721.eps_c2.base") + vsv.value("fib2010.t721.eps_c2.coeff") * (fck - 50.0) ** vsv.value("fib2010.t721.eps_c2.exponent") / 1000.0


def _hsc_term(fck: float) -> float:
    return ((vsv.value("fib2010.t721.fck_ref") - fck) / 100.0) ** 4


def design_eps_cu2(fck_mpa: float) -> float:
    """Table 7.2-1: eps_cu2 (= eps_cu3) = 3.5 per mille up to C50, 2.6 + 35 ((90 - fck)/100)^4 above (strain). [REF L066 fib Model Code 2010 Table 7.2-1 (p. 200); docs/source/components/sections/fib_mc2010_concrete.py.md]"""
    fck = _check_t721(fck_mpa)
    if fck <= vsv.value("fib2010.fctm.class_limit"):
        return vsv.value("fib2010.t721.eps_cu2_le_C50")
    return vsv.value("fib2010.t721.eps_cu2.base") + vsv.value("fib2010.t721.eps_cu2.coeff") * _hsc_term(fck) / 1000.0


def design_n(fck_mpa: float) -> float:
    """Table 7.2-1: parabola exponent n = 2.0 up to C50, 1.4 + 23.4 ((90 - fck)/100)^4 above. [REF L066 fib Model Code 2010 Table 7.2-1 (p. 200); docs/source/components/sections/fib_mc2010_concrete.py.md]"""
    fck = _check_t721(fck_mpa)
    if fck <= vsv.value("fib2010.fctm.class_limit"):
        return vsv.value("fib2010.t721.n_le_C50")
    return vsv.value("fib2010.t721.n.base") + vsv.value("fib2010.t721.n.coeff") * _hsc_term(fck)


def design_eps_c3(fck_mpa: float) -> float:
    """Table 7.2-1: eps_c3 = 1.75 per mille up to C50, 1.75 + 0.55 (fck - 50)/40 above (strain). [REF L066 fib Model Code 2010 Table 7.2-1 (p. 200); docs/source/components/sections/fib_mc2010_concrete.py.md]"""
    fck = _check_t721(fck_mpa)
    base = vsv.value("fib2010.t721.eps_c3_le_C50")
    if fck <= vsv.value("fib2010.fctm.class_limit"):
        return base
    return base + vsv.value("fib2010.t721.eps_c3.slope") * (fck - 50.0) / vsv.value("fib2010.t721.eps_c3.divisor")  # slope stored as strain


def confined_design_concrete(fck_mpa: float, sigma2_mpa: float) -> dict:
    """Eqs. 7.2-19 to 7.2-21: fck,c = fck (1 + 3.5 (sigma2/fck)^(3/4)); eps_c2,c = eps_c2 (1 + 5 (fck,c/fck - 1));
    eps_cu2,c = eps_cu2 + 0.2 sigma2/fck. sigma2 is the effective lateral pressure at the ULS (positive, MPa).
     [REF L066 fib Model Code 2010 Eqs. 7.2-19 to 7.2-21 (p. 203); docs/source/components/sections/fib_mc2010_concrete.py.md]"""
    fck, s2 = float(fck_mpa), float(sigma2_mpa)
    if s2 < 0.0:
        raise ValueError("sigma2 is the confining pressure, positive")
    ratio = 1.0 + vsv.value("fib2010.confined.strength_coeff") * (s2 / fck) ** vsv.value("fib2010.confined.strength_exponent")
    return {"fck_c": fck * ratio,
            "eps_c2_c": design_eps_c2(fck) * (1.0 + vsv.value("fib2010.confined.eps_c2_factor") * (ratio - 1.0)),
            "eps_cu2_c": design_eps_cu2(fck) + vsv.value("fib2010.confined.eps_cu2_coeff") * s2 / fck}


def design_confining_pressure_rect(omega_c: float, fcd: float, sc: float, ac: float, bc: float, sum_bi2: float) -> float:
    """Sec. 7.2.3.1.6 rectangular sections: sigma2 = omega_c fcd (1 - sc/ac)(1 - sc/bc)(1 - (sum bi^2/6)/(ac bc)).
    omega_c is min(omega_y, omega_z) as printed; lengths in one consistent unit. [REF L066 fib Model Code 2010 Sec. 7.2.3.1.6 (p. 203); docs/source/components/sections/fib_mc2010_concrete.py.md]"""
    return float(omega_c) * float(fcd) * (1 - sc / ac) * (1 - sc / bc) * (1 - (sum_bi2 / 6.0) / (ac * bc))


def design_confining_pressure_circular(omega_c: float, fcd: float, sc: float, dc: float, *, spiral: bool) -> float:
    """Sec. 7.2.3.1.6 circular sections: sigma2 = omega_c fcd (1 - sc/dc) for a spiral, (1 - sc/dc)^2 for circular hoops. [REF L066 fib Model Code 2010 Sec. 7.2.3.1.6 (p. 203); docs/source/components/sections/fib_mc2010_concrete.py.md]"""
    f = 1 - sc / dc
    return float(omega_c) * float(fcd) * (f if spiral else f * f)


# ---------------------------------------------------------------- Sec. 7.4.3.4 cyclic relations (2026-12-05)
def eps_su_cyclic(eps_uk: float) -> float:
    """Eq. 7.4-29: eps_su,cyc = (3/8) eps_u,k for ribbed tension bars under cyclic loading. [REF L066 fib Model Code 2010 Eq. 7.4-29 (p. 261); docs/source/components/sections/fib_mc2010_concrete.py.md]"""
    return vsv.value("fib2010.seismic.eps_su_cyc_factor") * float(eps_uk)


def eps_cu2c_cyclic(alpha: float, rho_w: float, fyw_mpa: float, fcc_mpa: float, *, xo_mm: float | None = None, ho_mm: float | None = None) -> float:
    """Eqs. 7.4-31 to 7.4-33: eps_cu2,c = 0.0035 [+ (1/xo)^1.5 or + (10/ho)^2] + 0.4 alpha rho_w fyw/fcc (xo, ho in mm).
    Give at most one of ``xo_mm`` (Eq. 7.4-32) or ``ho_mm`` (Eq. 7.4-33); neither gives Eq. 7.4-31.
     [REF L066 fib Model Code 2010 Eqs. 7.4-31 to 7.4-33 (p. 261); docs/source/components/sections/fib_mc2010_concrete.py.md]"""
    if xo_mm is not None and ho_mm is not None:
        raise ValueError("Eqs. 7.4-32 and 7.4-33 are alternatives; give xo_mm or ho_mm, not both")
    size = 0.0
    if xo_mm is not None:
        size = (1.0 / float(xo_mm)) ** vsv.value("fib2010.seismic.eps_cu2c.xo_exponent")
    elif ho_mm is not None:
        size = (vsv.value("fib2010.seismic.eps_cu2c.ho_numerator") / float(ho_mm)) ** vsv.value("fib2010.seismic.eps_cu2c.ho_exponent")
    conf = vsv.value("fib2010.seismic.eps_cu2c.conf_coeff") * alpha * rho_w * fyw_mpa / fcc_mpa
    return vsv.value("fib2010.seismic.eps_cu2c.base") + size + conf


def confinement_effectiveness_rect(sh: float, bo: float, ho: float, sum_bi2: float) -> float:
    """Eq. 7.4-34: alpha = (1 - sh/2bo)(1 - sh/2ho)(1 - (sum bi^2/6)/(bo ho)), centreline spacings and core dimensions.
    Differs from Mander's ke (clear spacing, (1 - rho_cc) denominator) and from the Sec. 7.2.3.1.6 form (no factor 2).
     [REF L066 fib Model Code 2010 Eq. 7.4-34 (p. 261); docs/source/components/sections/fib_mc2010_concrete.py.md]"""
    return (1 - sh / (2 * bo)) * (1 - sh / (2 * ho)) * (1 - (sum_bi2 / 6.0) / (bo * ho))


def confinement_effectiveness_circular(sh: float, do: float, *, spiral: bool) -> float:
    """Eq. 7.4-35 (hoops): (1 - sh/2Do)^2; Eq. 7.4-36 (spiral): 1 - sh/2Do. [REF L066 fib Model Code 2010 Eqs. 7.4-35, 7.4-36 (p. 261); docs/source/components/sections/fib_mc2010_concrete.py.md]"""
    f = 1 - sh / (2 * do)
    return f if spiral else f * f


def plastic_hinge_length(h_or_d: float, ls: float, *, circular: bool = False) -> float:
    """Eq. 7.4-38: Lpl = 0.2 h (1 + (1/3) min(9, Ls/h)) (beams, rectangular columns, walls, T/H/U/hollow sections);
    Eq. 7.4-39: Lpl = 0.6 D (1 + (1/6) min(9, Ls/D)) (circular). Same length unit as the inputs.
     [REF L066 fib Model Code 2010 Eqs. 7.4-38, 7.4-39 (p. 262); docs/source/components/sections/fib_mc2010_concrete.py.md]"""
    cap = vsv.value("fib2010.seismic.Lpl.shear_span_cap")
    if circular:
        c, f = vsv.value("fib2010.seismic.Lpl.circ_coeff"), vsv.value("fib2010.seismic.Lpl.circ_shear_span")
    else:
        c, f = vsv.value("fib2010.seismic.Lpl.rect_coeff"), vsv.value("fib2010.seismic.Lpl.rect_shear_span")
    return c * h_or_d * (1.0 + f * min(cap, ls / h_or_d))
