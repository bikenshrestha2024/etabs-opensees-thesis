"""RC wall under coupled axial tension and shear: formulae of Ji, Cheng and Xu (2018), for comparison and screening only.

Relevant to the damped-outrigger building because outrigger and core overturning can put a wall pier or core-wall edge in tension.
Nothing here is applied to the building model, and a solver or formula result is not engineering acceptance. Units: N, mm, MPa unless stated.
[REF L014 Ji 2018, Engineering Structures 167, 132-142]
"""
from __future__ import annotations

import math

from . import verified_source_values as _v


def _k(name: str) -> float:
    return _v.value("ji2018." + name)


def concrete_properties_from_cube_strength(fcu: float) -> dict:
    """fc = 0.76 fcu and ft = 0.395 fcu^0.55 (GB 50010-2010 as used by the paper), MPa. [REF L014 Sec. 2.1]"""
    return {"fc": _k("concrete.fc_over_fcu") * fcu, "ft": _k("concrete.ft_coeff") * fcu ** _k("concrete.ft_exponent")}


def nc_index(Tn: float, Ac: float, As: float, Es: float, Ec: float, ft: float) -> float:
    """Normalized concrete tensile stress nc = Tn / ((Ac + As Es/Ec) ft) (Eq. 1). [REF L014 Eq. 1]"""
    return Tn / ((Ac + As * Es / Ec) * ft)


def ns_index(Tn: float, As: float, fy: float) -> float:
    """Normalized reinforcement tensile stress ns = Tn / (As fy) (Eq. 2); ns = 1 is the axial tensile capacity. [REF L014 Eq. 2]"""
    return Tn / (As * fy)


def tension_class(nc: float) -> dict:
    """Degree of tension and the failure mode the six tests showed: nc below 1.0 low, up to 2.0 moderate (shear-sliding), above 2.0 high (sliding); none: diagonal tension.
    The test values were nc 0 (SW6), 0.51-1.43 (SW1-SW3) and 2.26-2.79 (SW4, SW5); the bands are the paper's grouping, not design limits. [REF L014 Sec. 2.2, 3.1]"""
    if nc <= 0.0:
        return {"degree": "none", "mode": "diagonal tension"}
    if nc <= _k("tension.nc_low_max"):
        return {"degree": "low", "mode": "shear-sliding"}
    if nc <= _k("tension.nc_moderate_max"):
        return {"degree": "moderate", "mode": "shear-sliding"}
    return {"degree": "high", "mode": "sliding"}


def shrinkage_tensile_strain(rho: float, n: float, eps_sh: float | None = None) -> float:
    """Concrete tensile strain from restrained shrinkage, eps_t,sh = -rho n / (1 + (n-1) rho) eps_sh (Eq. 5). [REF L014 Eq. 5]"""
    e = _k("model.eps_sh") if eps_sh is None else eps_sh
    return -rho * n / (1.0 + (n - 1.0) * rho) * e


def cracking_force(ft: float, Ec: float, Ac: float, Es: float, As: float, eps_t_sh: float) -> float:
    """Tcr = (ft/Ec - eps_t,sh)(Ec Ac + Es As), N (Eq. 4). [REF L014 Eq. 4]"""
    return (ft / Ec - eps_t_sh) * (Ec * Ac + Es * As)


def stramandinoli_alpha(n_rho: float) -> float:
    """alpha = 0.17 + 0.255 (n rho) - 0.106 (n rho)^2 + 0.016 (n rho)^3 (Table 4, Eq. 9). [REF L014 Table 4]"""
    return _k("model.stramandinoli.a0") + _k("model.stramandinoli.a1") * n_rho + _k("model.stramandinoli.a2") * n_rho ** 2 + _k("model.stramandinoli.a3") * n_rho ** 3


def sigma_ct_stramandinoli(eps_sm: float, fcr: float, eps_cr: float, n_rho: float) -> float:
    """Average tensile stress of cracked concrete, sigma_ct = fcr exp(-alpha eps_sm/eps_cr) (Eq. 9, Stramandinoli and Rovere). [REF L014 Table 4]"""
    return fcr * math.exp(-stramandinoli_alpha(n_rho) * eps_sm / eps_cr)


def sigma_ct_collins_mitchell(eps_sm: float, fcr: float) -> float:
    """sigma_ct = alpha1 alpha2 fcr / (1 + 500 eps_sm) for deformed bars, short-term monotonic loading (Eq. 10). [REF L014 Table 4]"""
    return _k("model.collins_mitchell.alpha1_deformed") * _k("model.collins_mitchell.alpha2_monotonic") * fcr / (1.0 + _k("model.collins_mitchell.strain_factor") * eps_sm)


def cracked_shear_stiffness(n: float, rho_h: float, Gc: float, Aw: float, theta_c_deg: float | None = None) -> float:
    """(GA)cr = n rho_h cos^2 sin^2 / (0.4 (cos^4 + rho_h n)) Gc Aw, crack angle 45 degrees by default (Eq. 13, strut-and-tie after Moehle). [REF L014 Eq. 13]"""
    th = math.radians(_k("model.crack_angle_deg") if theta_c_deg is None else theta_c_deg)
    c, s = math.cos(th), math.sin(th)
    return n * rho_h * c * c * s * s / (_k("model.GA_cracked_denominator") * (c ** 4 + rho_h * n)) * Gc * Aw


def lateral_stiffness(H: float, EI: float, GA: float, k: float | None = None) -> float:
    """K0 = 1 / (H^3/(3 EI) + k H / GA), k = 1.2 for a rectangular section (Eq. 12); pass (EI)cr = 0.35 EI and (GA)cr for the effective value. [REF L014 Eq. 12]"""
    kk = _k("model.shear_form_factor") if k is None else k
    return 1.0 / (H ** 3 / (3.0 * EI) + kk * H / GA)


def jgj3_2010_shear(ft: float, bw: float, hw0: float, T: float, fyh: float, Ash_over_s: float, lam: float) -> float:
    """JGJ 3-2010 shear strength under axial tension, V = (0.5 ft bw hw0 - 0.13 T)/(lambda - 0.5) + fyh (Ash/s) hw0, lambda not below 1.5 (Eq. 14, N). Overestimates for 1 < nc < 2 (mean test/calc 0.93). [REF L014 Table 5, Sec. 5.3]"""
    lam = max(lam, _k("design.jgj.lambda_min"))
    return (_k("design.jgj.concrete_coeff") * ft * bw * hw0 - _k("design.jgj.axial_tension_factor") * T) / (lam - 0.5) + fyh * Ash_over_s * hw0


def aci318_14_shear(fc: float, bw: float, hw0: float, hw: float, T: float, fyh: float, Ash_over_s: float, lam: float) -> dict:
    """ACI 318-14 shear strength of a wall under axial tension as printed in Table 5, V = min(V1, V2) (Eqs. 15-17, N).
    The paper's Table 6 ACI values are NOT reproduced from this form (see tests): treat the result as the printed formula, not as the paper's numbers. [REF L014 Table 5]"""
    r = math.sqrt(fc)
    s = fyh * Ash_over_s * hw0
    v1 = _k("design.aci.V1_coeff") * r * bw * hw0 - T * hw0 / (4.0 * hw) + s
    v2 = (_k("design.aci.V2_coeff_c") * r + (_k("design.aci.V2_coeff_t") * r - _k("design.aci.axial_tension_factor") * T / (hw * bw)) / (lam - 0.5)) * bw * hw0 + s
    return {"V1": v1, "V2": v2, "V": min(v1, v2)}
