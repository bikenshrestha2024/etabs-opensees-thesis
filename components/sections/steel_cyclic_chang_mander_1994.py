"""Cyclic reinforcing-steel model of Chang and Mander (1994), Sec. 2.2 to 2.4, for comparison only.

Provides the monotonic curve, the Menegotto-Pinto parameter solver, the envelope branches (Rules 1, 2), the reversal and returning targets (Rules 3 to 6),
the transition start strains (Rules 7 to 10) and the strength-degradation scale factor. These are stateless building blocks; the rule-switching driver
is not provided. Nothing is applied to the building model. [REF L060 Chang and Mander 1994, NCEER-94-0006, Sec. 2.2-2.4]
"""
from __future__ import annotations

import math

from . import concrete_chang_mander_1994 as _c
from . import verified_source_values as _v


def _k(name: str) -> float:
    return _v.value("chang_mander1994.steel." + name)


def hardening_exponent(e_sh_mod: float, eps_sh: float, eps_su: float, fy: float, fsu: float) -> float:
    """p = Esh (eps_su - eps_sh)/(fsu - fy), Esh the tangent modulus at the start of hardening. [REF L060 Eq. 2-6, 2-45d]"""
    return e_sh_mod * (eps_su - eps_sh) / (fsu - fy)


def monotonic_stress(eps: float, es: float, fy: float, eps_sh: float, eps_su: float, fsu: float, e_sh_mod: float) -> float:
    """Elastic branch, yield plateau, strain-hardened branch fs = fsu - (fsu - fy)|(eps_su - eps)/(eps_su - eps_sh)|^p for eps >= 0. [REF L060 Eq. 2-1, 2-3, 2-5]"""
    ey = fy / es
    if eps <= ey:
        return es * eps
    if eps <= eps_sh:
        return fy
    p = hardening_exponent(e_sh_mod, eps_sh, eps_su, fy, fsu)
    return fsu - (fsu - fy) * abs((eps_su - eps) / (eps_su - eps_sh)) ** p


def envelope_stress(eps_ss: float, es: float, fy: float, eps_sh: float, eps_su: float, fsu: float, e_sh_mod: float, tension: bool = True) -> float:
    """Single-expression envelope (Rule 1 tension, Rule 2 compression) with eps_ss measured from the shifted origin (magnitudes for compression). [REF L060 Eq. 2-45a, 2-46a]"""
    n, pw = _k("env.sharp_exponent"), _k("env.sharp_power")
    base = es * eps_ss / (1.0 + abs(es * eps_ss / fy) ** n) ** pw
    p = hardening_exponent(e_sh_mod, eps_sh, eps_su, fy, fsu)
    step = 1.0 if eps_ss >= eps_sh else 0.0
    return base + step * (fsu - fy) * (1.0 - abs((eps_su - eps_ss) / (eps_su - eps_sh)) ** p)


def envelope_tangent(eps_ss: float, es: float, fy: float, eps_sh: float, eps_su: float, fsu: float, e_sh_mod: float) -> float:
    """Tangent modulus of the envelope. [REF L060 Eq. 2-45b]"""
    n, pw = _k("env.sharp_exponent"), _k("env.sharp_power_tangent")
    p = hardening_exponent(e_sh_mod, eps_sh, eps_su, fy, fsu)
    f = envelope_stress(eps_ss, es, fy, eps_sh, eps_su, fsu, e_sh_mod)
    base = es / (1.0 + abs(es * eps_ss / fy) ** n) ** pw
    if eps_ss < eps_sh:
        return base
    return base + (1.0 if eps_su >= eps_ss else 0.0) * e_sh_mod * abs((fsu - f) / (fsu - fy)) ** ((p - 1.0) / p)


def mp_stress(eps: float, eps0: float, f0: float, e0: float, q: float, r: float, fch: float) -> float:
    """Menegotto-Pinto: f = f0 + E0 (e - e0) [Q + (1 - Q)/(1 + |E0 (e - e0)/(fch - f0)|^R)^(1/R)]. [REF L060 Eq. 2-7]"""
    d = eps - eps0
    a = (1.0 + abs(e0 * d / (fch - f0)) ** r) ** (1.0 / r)
    return f0 + e0 * d * (q + (1.0 - q) / a)


def mp_tangent(eps: float, eps0: float, f0: float, e0: float, q: float, r: float, fch: float) -> float:
    """Et/E0 = Q + (1 - Q)/A^(R+1), times E0. [REF L060 Eq. 2-14]"""
    d = eps - eps0
    a = (1.0 + abs(e0 * d / (fch - f0)) ** r) ** (1.0 / r)
    return e0 * (q + (1.0 - q) / a ** (r + 1.0))


def mp_parameters(eps0: float, f0: float, e0: float, eps_f: float, f_f: float, e_f: float, r: float) -> tuple[float, float, float]:
    """(Q, fch, R) so the curve starts at (eps0, f0) with slope E0 and reaches (eps_f, f_f) with slope Ef. [REF L060 Eq. 2-15 to 2-24]

    Steps follow Sec. 2.3.1: Rmin = (Ef - Esec)/(Esec - E0), R raised to Rmin + 0.01 when not above Rmin, then a is found from
    Ef - Esec (1 - a^(R+1))/(1 - a) + E0 a (1 - a^R)/(1 - a) = 0 (bisection in place of the printed Newton step), b = (1 - a^R)^(1/R)/a,
    fch = f0 + E0 (eps_f - eps0)/b, Q = (Esec/E0 - a)/(1 - a). R is capped at the register value (about 25) unless Rmin requires more. Returns the adopted R."""
    esec = (f_f - f0) / (eps_f - eps0)
    if abs(esec - e0) < 1e-12 * abs(e0):
        return 1.0, f_f, r
    rmin = (e_f - esec) / (esec - e0)
    if abs(rmin) < 1e-12:
        return 1.0, f_f, r
    if r <= rmin:
        r = rmin + _k("mp.R_margin")
    r = min(r, max(_k("mp.R_cap"), rmin + _k("mp.R_margin")))  # R is limited to about 25, never below the admissible Rmin

    def fa(a: float) -> float:
        return e_f - esec * (1.0 - a ** (r + 1.0)) / (1.0 - a) + e0 * a * (1.0 - a ** r) / (1.0 - a)

    lo, hi = 1e-9, 1.0 - 1e-9
    flo, fhi = fa(lo), fa(hi)
    if flo * fhi > 0:
        raise ValueError("no solution for a in (0, 1) with the given R")
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        fm = fa(mid)
        if flo * fm <= 0:
            hi, fhi = mid, fm
        else:
            lo, flo = mid, fm
    a = 0.5 * (lo + hi)
    b = (1.0 - a ** r) ** (1.0 / r) / a
    fch = f0 + e0 * (eps_f - eps0) / b
    q = (esec / e0 - a) / (1.0 - a)
    return q, fch, r


def limiting_case_stress(x: float, x0: float, y0: float, e0: float, x_f: float, y_f: float, e_f: float) -> float:
    """Limit form for R = Rmin: y = y0 + E0 (x - x0) + A (x - x0)|x - x0|^R, R = (Ef - Esec)/(Esec - E0), A = (Esec - E0)/|xf - x0|^R.
    The report states (p. 2-9) that this is the smooth transition curve of Sec. 3.8.3 (Eqs. 3-120 to 3-123), so it delegates to the single implementation
    concrete_chang_mander_1994.transition_curve_stress. [REF L060 Eq. 2-42 to 2-44, 3-120 to 3-123]"""
    return _c.transition_curve_stress(x, x0, y0, x_f, y_f, e0, e_f)


def initial_modulus_unloading(es: float, d_eps_a: float) -> float:
    """E0- = (1 - 3 de_a) Es. [REF L060 Eq. 2-63]"""
    return (1.0 - _k("rev.E0_unload_coeff") * d_eps_a) * es


def initial_modulus_loading(es: float, d_eps_a: float) -> float:
    """E0+ = (1 - de_a) Es. [REF L060 Eq. 2-64]"""
    return (1.0 - _k("rev.E0_load_coeff") * d_eps_a) * es


def r_unloading(fy: float, es: float, d_eps_a: float) -> float:
    """R- = 16 (fy/Es)^(1/3) (1 - 10 de_a). [REF L060 Eq. 2-65]"""
    return _k("rev.R_unload_coeff") * (fy / es) ** _k("rev.R_exponent") * (1.0 - _k("rev.R_unload_slope") * d_eps_a)


def r_loading(fy: float, es: float, d_eps_a: float) -> float:
    """R+ = 20 (fy/Es)^(1/3) (1 - 20 de_a). [REF L060 Eq. 2-66]"""
    return _k("rev.R_load_coeff") * (fy / es) ** _k("rev.R_exponent") * (1.0 - _k("rev.R_load_slope") * d_eps_a)


def k_rev(eps_extreme: float, eps_y: float) -> float:
    """k_rev = exp(-|e|/(5000 ey^2)) locating the shifted origin between e_a and e_b. [REF L060 Eq. 2-57, 2-61]"""
    return math.exp(-abs(eps_extreme) / (_k("rev.krev_divisor") * eps_y ** 2))


def shifted_origin_compression(eps_om_tension: float, eps_sh: float, eps_max: float, fy: float, f_max: float, es: float, eps_y: float) -> float:
    """Origin of the compression envelope after reversal from the tension strain-hardened branch: e_om- = e_a k + e_b (1 - k). [REF L060 Eq. 2-54 to 2-57]"""
    e_a = eps_om_tension + eps_sh - fy / es
    e_b = eps_om_tension + eps_max - f_max / es
    k = k_rev(eps_max, eps_y)
    return e_a * k + e_b * (1.0 - k)


def shifted_origin_tension(eps_om_compression: float, eps_sh: float, eps_min: float, fy: float, f_min: float, es: float, eps_y: float) -> float:
    """Origin of the tension envelope after reversal from the compression strain-hardened branch: e_om+ = e_a (1 - k) + e_b k. [REF L060 Eq. 2-58 to 2-61]"""
    e_a = eps_om_compression + eps_sh - fy / es
    e_b = eps_om_compression + eps_min - f_min / es
    k = k_rev(eps_min, eps_y)
    return e_a * (1.0 - k) + e_b * k


def plateau_reversal_min_strain(eps_y: float, eps_sh: float, eps_max: float) -> tuple[float, float]:
    """Reversal from the yield plateau: p_r = (emax - ey)/(esh - ey), emin = ey + p_r (esh - ey); returns (p_r, emin). [REF L060 Eq. 2-49, 2-51]"""
    pr = (eps_max - eps_y) / (eps_sh - eps_y)
    return pr, eps_y + pr * (eps_sh - eps_y)


def plateau_reversal_target_slope(es: float, e_sh_mod: float, p_r: float) -> float:
    """E_ta = 1/(1/Es + p_r (1/Esh - 1/Es)). [REF L060 Eq. 2-52]"""
    return 1.0 / (1.0 / es + p_r * (1.0 / e_sh_mod - 1.0 / es))


def returning_strain_increment(eps_a_reversal: float, eps_a_return: float, fy: float, es: float) -> float:
    """de_re = e_a3 - e_a5 - fy/(1.2 Es), limited to 0 <= de_re <= fy/(3 Es) (magnitudes). [REF L060 Eq. 2-72, 2-75]"""
    d = eps_a_reversal - eps_a_return - fy / (_k("rev.return_yield_divisor") * es)
    return min(max(d, 0.0), fy / (_k("rev.return_yield_upper") * es))


def modified_start_strain(eps_rev: float, eps_start_return: float, eps_target_return: float, eps_prev_start: float) -> float:
    """Redefined start strain of Rule 3 (or 4) after an incomplete Rule 5 (or 6): linear proportion between the previous start strain and the return target,
    e* = e_b5 (e_a7 - e_a5)/(e_b5 - e_a5) + e_a3 (e_b5 - e_a7)/(e_b5 - e_a5); e_a7 = eps_rev, e_a5 = eps_start_return, e_b5 = eps_target_return, e_a3 = eps_prev_start.
    Equals e_a3 when the reversal is at the start of the return and e_b5 when it is at its end. [REF L060 Eq. 2-76, 2-78]"""
    d = eps_target_return - eps_start_return
    return eps_target_return * (eps_rev - eps_start_return) / d + eps_prev_start * (eps_target_return - eps_rev) / d


def degradation_m(scale: float) -> float:
    """m_i = 1 + exp[-20 (1 - s_i)]. [REF L060 Eq. 2-85]"""
    return 1.0 + math.exp(-_k("deg.m_coeff") * (1.0 - scale))


def degradation_k(scale: float, fy: float, es: float, eps_a: float, f_a: float) -> float:
    """k_i = 1 - m_i (fy/Es)^(1/3) |19.5 ep|^2.5, ep = ea - fa/Es. [REF L060 Eq. 2-81, 2-82]"""
    ep = eps_a - f_a / es
    return 1.0 - degradation_m(scale) * (fy / es) ** _k("deg.fy_exponent") * abs(_k("deg.eps_p_factor") * ep) ** _k("deg.eps_p_exponent")


def update_scale(scale_prev: float, k_i: float) -> float:
    """s_i = s_(i-1) k_i; the stress is then f = s_i f_so. [REF L060 Eq. 2-83, 2-84]"""
    return scale_prev * k_i
