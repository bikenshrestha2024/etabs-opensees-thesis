"""Kathmandu site-period, Nepal hazard-spread and soil-structure-interaction relations from four read papers; every constant is read from verified_source_values.

[REF L118 Bhandary, Paudyal and Okamura 2021 doi:10.1007/s12665-021-09754-9 Eq. 1, Table 1, resonance bands]
[REF L119 Lamichhane, Bhattarai, KC, Sharma and Pokhrel 2025 doi:10.1186/s40677-025-00320-0 Tables 4, 5]
[REF L120 Chaulagain, Rodrigues, Silva, Spacone and Varum 2015 doi:10.1007/s11069-015-1734-6 Tables 2, 5, 7]
[REF L121 Amini and Rezaee 2026 doi:10.1007/s41062-026-02940-3 Tables 2-4, SSI spring and effective period relations]
[REF docs/source/components/sections/nepal_site_and_ssi_literature.py.md]

Reference only. None of these functions changes a model, an NBC 105:2025 period, spectrum or load. Each paper stays its own source; the Lamichhane NBC values
are NBC 105 (2020) as quoted and are not NBC 105:2025 values. Units: m, s, kN not used here; periods s, PGA g, stiffness N/m and N*m as printed.
"""
from __future__ import annotations

import math
from typing import Dict, Tuple

from . import verified_source_values as _v

value = _v.value

G_STANDARD = 9.81  # m/s2, the value used by the paper for the printed weight-to-mass step

LAMICHHANE_CITIES = ("biratnagar", "dhangadhi", "bharatpur", "tulsipur", "kathmandu", "pokhara", "chautara", "gamgadhi")


# ------------------------------------------------------------------ L118 Bhandary et al. 2021
def bhandary2021_table1() -> list:
    """The 33 surveyed Kathmandu buildings of Table 1 as dictionaries (N, damage_code, TBX, TBY, TGAvg, dT). [REF L118]"""
    out = []
    for n in range(1, int(value("bhandary2021.survey.buildings")) + 1):
        k = f"bhandary2021.table1.b{n:02d}."
        out.append({"no": n, **{f: value(k + f) for f in ("N", "damage_code", "TBX", "TBY", "TGAvg", "dT")}})
    return out


def bhandary2021_kramer_period_s(storeys: float) -> float:
    """T = 0.1 N, the rule the paper attributes to Kramer; the measured periods are far below it. [REF L118]"""
    return value("bhandary2021.kramer.coeff") * float(storeys)


def bhandary2021_resonance_class(delta_t_s: float) -> str:
    """almost_equal <= 0.16 s < close <= 0.32 s < far, applied to the printed building-ground period difference. [REF L118]"""
    d = abs(float(delta_t_s))
    eps = 1e-9
    if d <= value("bhandary2021.band.almost_equal_max") + eps:
        return "almost_equal"
    if d <= value("bhandary2021.band.close_max") + eps:
        return "close"
    return "far"


def bhandary2021_class_counts() -> Dict[str, int]:
    """Counts of the 33 buildings in each resonance class from the printed delta T. [REF L118]"""
    counts = {"almost_equal": 0, "close": 0, "far": 0}
    for r in bhandary2021_table1():
        counts[bhandary2021_resonance_class(r["dT"])] += 1
    return counts


def bhandary2021_label_counts() -> Dict[str, int]:
    """Counts of green, yellow and red labels in Table 1. [REF L118]"""
    names = {0: "green", 1: "yellow", 2: "red"}
    counts = {"green": 0, "yellow": 0, "red": 0}
    for r in bhandary2021_table1():
        counts[names[int(r["damage_code"])]] += 1
    return counts


def bhandary2021_header_definition_fit_count(tolerance_s: float = 0.01) -> int:
    """Rows whose printed delta T equals |TGAvg - TBY| within a rounding tolerance (the paper's header definition); 21 of 33 at 0.01 s. [REF L118]"""
    return sum(abs(abs(r["TGAvg"] - r["TBY"]) - r["dT"]) < tolerance_s + 1e-9 for r in bhandary2021_table1())


# ------------------------------------------------------------------ L119 Lamichhane et al. 2025
def lamichhane2025_pga(city: str, return_period_years: int) -> Dict[str, float]:
    """Mean, standard deviation, minimum and maximum PGA (g) of the reviewed studies for one city: a spread of estimates, not a design value. [REF L119]"""
    if return_period_years not in (475, 2475):
        raise ValueError("return period must be 475 or 2475 years (Tables 4 and 5)")
    city = city.lower()
    if city not in LAMICHHANE_CITIES:
        raise KeyError(city)
    tab = "table4" if return_period_years == 475 else "table5"
    return {s: value(f"lamichhane2025.{tab}.{city}.{s}") for s in ("mean", "std", "min", "max")}


# ------------------------------------------------------------------ L120 Chaulagain et al. 2015
def chaulagain2015_fragility(typology: str) -> Dict[str, Tuple[float, float]]:
    """(mean, sigma) of spectral acceleration at the yield period for moderate, extensive and collapse damage; low-rise RC typologies only. [REF L120]"""
    return {st: (value(f"chaulagain2015.table5.{typology}.{st}.mu"), value(f"chaulagain2015.table5.{typology}.{st}.sigma"))
            for st in ("moderate", "extensive", "collapse")}


def chaulagain2015_mean_damage_ratio(p_moderate: float, p_extensive: float, p_collapse: float) -> float:
    """Weights the three state probabilities with the Table 7 consequence ratios (0.3, 0.6, 1.0). [REF L120]"""
    return (value("chaulagain2015.consequence.moderate") * p_moderate + value("chaulagain2015.consequence.extensive") * p_extensive
            + value("chaulagain2015.consequence.collapse") * p_collapse)


def chaulagain2015_zone_mmax() -> Dict[int, float]:
    """Maximum magnitude Mw of each of the 23 source zones (Table 2). [REF L120]"""
    return {i: value(f"chaulagain2015.table2.z{i:02d}.Mmax") for i in range(1, 24)}


# ------------------------------------------------------------------ L121 Amini and Rezaee 2026
def amini2026_foundation_radii(a_m: float, b_m: float) -> Dict[str, float]:
    """ra = sqrt(A/pi); rm = (4 Io / pi)^(1/4) with Io = a b^3 / 12 (square plan: the paper's 22.57 m and 22.83 m). [REF L121]"""
    area = a_m * b_m
    inertia = a_m * b_m ** 3 / 12.0
    return {"ra": math.sqrt(area / math.pi), "rm": (4.0 * inertia / math.pi) ** 0.25}


def amini2026_shear_modulus_pa() -> float:
    """G = 0.78 rho Vs^2 with the printed 1600 kg/m3 and 750 m/s. [REF L121]"""
    return value("amini2026.ssi.g0_reduction") * value("amini2026.ssi.soil_density") * value("amini2026.ssi.vs") ** 2


def amini2026_spring_stiffness() -> Dict[str, float]:
    """Per-spring stiffness for the 128 springs: translational 8 G ra / (2 - nu) and rotational 8 G rm^3 / (3 (1 - nu)), each divided by 128.
    The 3 (1 - nu) form is the one that reproduces the printed 2.48e11; the paper types 3 (2 - gamma). [REF L121]"""
    side = value("amini2026.model.plan_side")
    r = amini2026_foundation_radii(side, side)
    g = amini2026_shear_modulus_pa()
    nu = value("amini2026.ssi.poisson")
    n = value("amini2026.ssi.springs")
    return {"k_long": 8.0 * g * r["ra"] / (2.0 - nu) / n, "k_rot": 8.0 * g * r["rm"] ** 3 / (3.0 * (1.0 - nu)) / n,
            "Ky_total": 8.0 * g * r["ra"] / (2.0 - nu), "Ktheta_total": 8.0 * g * r["rm"] ** 3 / (3.0 * (1.0 - nu))}


def amini2026_effective_period(t_fixed_s: float, k_bar: float, k_y: float, k_theta: float, h_bar_m: float) -> float:
    """ASCE 7 form Te = T sqrt(1 + kbar/Ky (1 + Ky h^2 / Ktheta)); stiffnesses in matching units (kbar, Ky in N/m, Ktheta in N*m). [REF L121]"""
    return t_fixed_s * math.sqrt(1.0 + k_bar / k_y * (1.0 + k_y * h_bar_m ** 2 / k_theta))


def amini2026_effective_period_from_printed_inputs(storeys: int) -> float:
    """Te from the paper's printed inputs, reading kbar as printed (weight used as mass). It does not reproduce Table 2 (about 5.04 s against 4.71 s at 50 storeys),
    so it is a documented discrepancy, not a value: the paper's own Te is stored as amini2026.table2.Te_*. [REF L121]"""
    w = value(f"amini2026.ssi.weight_{storeys}") * 1.0e3  # stored in kN, the paper's printed N
    t = value(f"amini2026.table2.T_fixed_{storeys}")
    h_bar = value("amini2026.ssi.effective_height_ratio") * value(f"amini2026.model.height_{storeys}")
    k_bar = 4.0 * math.pi ** 2 * value("amini2026.ssi.effective_height_ratio") * w / t ** 2
    s = amini2026_spring_stiffness()
    return amini2026_effective_period(t, k_bar, s["Ky_total"], s["Ktheta_total"], h_bar)


def amini2026_effective_damping(storeys: int) -> float:
    """beta_e = beta_0 + 0.05 / (Te/T)^3 with the paper's printed Te and fixed-base T and beta_0 = 0; reproduces 0.0312 and 0.032 but 0.0305, not the printed 0.036, at 60 storeys. [REF L121]"""
    te = value(f"amini2026.table2.Te_{storeys}")
    t = value(f"amini2026.table2.T_fixed_{storeys}")
    return value("amini2026.ssi.foundation_damping") + value("amini2026.ssi.base_damping") / (te / t) ** 3


def amini2026_period_increase_over_fixed_pct(storeys: int) -> float:
    """100 (T_fe_ssi - T_fixed) / T_fixed; the paper's Table 4 divides by the SSI period instead and so prints smaller percentages. [REF L121]"""
    t_fixed = value(f"amini2026.table2.T_fixed_{storeys}")
    return 100.0 * (value(f"amini2026.table2.T_fe_ssi_{storeys}") - t_fixed) / t_fixed


def amini2026_validation_difference_pct() -> float:
    """Percent difference of the present 70-storey first-mode frequency from the reference (Table 3). [REF L121]"""
    ref = value("amini2026.table3.validation_reference")
    return 100.0 * (ref - value("amini2026.table3.validation_present")) / ref


def amini2026_I_theta_printed_over_recomputed() -> float:
    """80118.27 (printed) over m (a^2 + b^2) / 12 with m = 4000 and a = b = 3.5 m: the ratio is about g, so the printed value used the weight. [REF L121]"""
    m, a = 4000.0, value("amini2026.ssi.spring_area_side")
    return 80118.27 / (m * (a * a + a * a) / 12.0)
