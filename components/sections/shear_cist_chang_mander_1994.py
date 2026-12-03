"""Shear deformation relations of Chang and Mander (1994), Sec. 4.4, for comparison only.

Covers the uncracked shear stiffness (Eqs. 4-115, 4-116), the yield-penetration length (4-112), the zone sum of the elastic shear deflection (4-124), the plastic
shear deflection (4-125) and the Cyclic Inelastic Strut-Tie equilibrium and strain transformation (4-126 to 4-133). The Park-Paulay cracked stiffness
(4-118, 4-120), the zone lengths of 4-122 and the step-by-step column procedure are not transcribed. Nothing is applied to the building model.
[REF L060 Chang and Mander 1994, NCEER-94-0006, Sec. 4.4]
"""
from __future__ import annotations

import math

from . import verified_source_values as _v


def _k(name: str) -> float:
    return _v.value("chang_mander1994.shear." + name)


def uncracked_shear_stiffness(ec: float, area_shear: float, rectangular: bool = True) -> float:
    """Kve = 0.4 Ec Av / f, f = 1.2 rectangular and 1.0 for T, I, hollow. [REF L060 Eq. 4-116]"""
    f = _k("form_factor_rectangular") if rectangular else _k("form_factor_T_I_hollow")
    return _k("G_over_Ec") * ec * area_shear / f


def uncracked_shear_deflection(shear: float, kve: float) -> float:
    """delta = V / Kve. [REF L060 Eq. 4-115]"""
    return shear / kve


def yield_penetration_length_mm(db_mm: float) -> float:
    """Lpy = 32 sqrt(db) with db in mm. [REF L060 Eq. 4-112]"""
    return _k("yield_penetration_coeff_mm") * math.sqrt(db_mm)


def yield_penetration_length_in(db_in: float) -> float:
    """Lpy = 6.35 sqrt(db) with db in inches. [REF L060 Eq. 4-112]"""
    return _k("yield_penetration_coeff_in") * math.sqrt(db_in)


def elastic_shear_deflection(shear: float, le: float, kve: float, lcrc: float, kvc: float, lcrh: float, kvh: float) -> float:
    """Dse = V (Le/Kve + Lcrc/Kvc + Lcrh/Kvh). [REF L060 Eq. 4-124]"""
    return shear * (le / kve + lcrc / kvc + lcrh / kvh)


def plastic_shear_deflection(gamma: float, lpc: float) -> float:
    """Dsp = gamma Lpc. [REF L060 Eq. 4-125]"""
    return gamma * lpc


def cist_shear_force(av_over_s: float, f_sv: float, jd: float, bw: float, f_t: float, theta: float) -> float:
    """V = (Av/s) fsv jd cot(theta) + ft jd bw cot(theta) (2 sin^2 theta); equals the MCFT form at theta = 45 deg. [REF L060 Eq. 4-130]"""
    return av_over_s * f_sv * jd / math.tan(theta) + f_t * jd * bw / math.tan(theta) * 2.0 * math.sin(theta) ** 2


def cist_mcft_tension_ratio(theta: float) -> float:
    """CIST over MCFT concrete-tension term = 2 sin^2 theta, so the printed error is 1 - 2 sin^2 theta. [REF L060 Eq. 4-130, 4-131]"""
    return 2.0 * math.sin(theta) ** 2


def strut_strains(eps_oe: float, eps_v: float, gamma: float, theta: float) -> tuple[float, float]:
    """Tension-tie and compression-strut strains: eps1 = eoe cos2 + ev sin2 + g sin cos, eps2 = eoe cos2 + ev sin2 - g sin cos. [REF L060 Eq. 4-132, 4-133]"""
    base = eps_oe * math.cos(theta) ** 2 + eps_v * math.sin(theta) ** 2
    cross = gamma * math.sin(theta) * math.cos(theta)
    return base + cross, base - cross
