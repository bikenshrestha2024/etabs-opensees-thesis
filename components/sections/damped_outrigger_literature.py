"""Closed-form damped-outrigger, damper and BRB relations from seven read papers; every constant is read from verified_source_values.

[REF L033 Chen, McFarland, Wang, Spencer and Bergman 2010 doi:10.1061/(ASCE)ST.1943-541X.0000247 Eqs. 11, 50, 51]
[REF L017 Malik and Kolay 2023 doi:10.1002/tal.2003 Eqs. 1, 3, 4, 5, 7]
[REF L056 Lin, Takeuchi and Matsui 2018 doi:10.1002/eqe.3072 Eqs. 3, 14-19, 21]
[REF L010 Korkmaz and Kircil 2026 doi:10.3390/buildings16040711 Eqs. 5, 6 and Table 5]
[REF L012 Guerrero Bobadilla et al. 2025 doi:10.1016/j.soildyn.2025.109700 Eqs. 5, 6-12]
[REF L001 Smith and Willford 2007 doi:10.1002/tal.413 (F = C v^alpha, alpha 0.4-2.0, reduction factor 0.5-0.7)]
[REF L058 Saxena, Singh and Akbar 2022 doi:10.1007/s42107-022-00507-y (Eq. 1, case values, location rule 1/(n+1))]
[REF docs/source/components/sections/damped_outrigger_literature.py.md]

Units: m, kN, s, MPa; stiffness kN/m; damping coefficient in kN/(m/s)^alpha unless a function says otherwise. Nothing here changes a model:
these are formulas and printed numbers for checking and for the ledger. Each paper stays its own source; do not mix their parameters in one component.
"""
from __future__ import annotations

import math
from typing import Iterable, Sequence

from . import verified_source_values as _v

value = _v.value


# ------------------------------------------------------------------ L033 Chen et al. 2010
def chen2010_xi_max(alpha: float) -> float:
    """Maximum first-mode damping ratio vs damper position alpha = z/H in (0, 1), Eq. 50 (Fig. 11 peak about 0.92 near alpha 0.5; Chen's ideal beam model, not a building result). [REF L033 Eq. 50]"""
    a = float(alpha)
    return value("chen2010.xi_max.c0") + value("chen2010.xi_max.c1") * a / (
        1.0 + value("chen2010.xi_max.c2") * a * a + value("chen2010.xi_max.c3") * a ** 3)


def chen2010_c_opt(alpha: float) -> float:
    """Optimum non-dimensional damping coefficient c vs damper position alpha = z/H, Eq. 51 (Fig. 12). [REF L033 Eq. 51]"""
    a = float(alpha)
    return value("chen2010.c_opt.k1") / a + value("chen2010.c_opt.k2") * a + value("chen2010.c_opt.k3")


def chen2010_damper_coefficient(c: float, ell: float, mass_per_length: float, EI: float, r: float) -> float:
    """Dimensional damper coefficient Cd = c ell sqrt(m EI) / r^2 (Eq. 11 conversion). ell is the length the paper uses for the
    core height H; r is the outrigger span. Same length unit everywhere, EI in kN m2, m in t/m so that sqrt(m EI) is in kN s/m... check units at the call. [REF L033 Eq. 11]"""
    return float(c) * float(ell) * math.sqrt(float(mass_per_length) * float(EI)) / float(r) ** 2


# ------------------------------------------------------------------ L017 Malik and Kolay 2023
def malik2023_p(Ec: float, I_core: float, Ac_col: float, r: float) -> float:
    """p = Ec I / (2 Ec Ac r^2) (Eq. 1): axial stiffness of the outrigger columns relative to the core flexural stiffness. [REF L017 Eq. 1]"""
    return float(Ec) * float(I_core) / (2.0 * float(Ec) * float(Ac_col) * float(r) ** 2)


def malik2023_chi1(C1: float, r: float, H: float, rho_c: float, Ec: float, I_core: float) -> float:
    """chi1 = C1 r^2 / (H sqrt(rho_c Ec I)) (Eq. 4), linear damper coefficient made non-dimensional. [REF L017 Eq. 4]"""
    return float(C1) * float(r) ** 2 / (float(H) * math.sqrt(float(rho_c) * float(Ec) * float(I_core)))


def malik2023_maxwell_equivalent(Kd: float, C1: float, omega: float) -> tuple:
    """Kelvin-Voigt equivalents of a linear Maxwell damper: Kd_eq = (w tau)^2 Kd/(1+(w tau)^2), Cd_eq = C1/(1+(w tau)^2), tau = C1/Kd (Eq. 3a,b). Returns (Kd_eq, Cd_eq, tau). [REF L017 Eq. 3]"""
    tau = float(C1) / float(Kd)
    x = (float(omega) * tau) ** 2
    return x * float(Kd) / (1.0 + x), float(C1) / (1.0 + x), tau


def malik2023_beta_alpha(alpha: float) -> float:
    """beta_alpha = 2^(2+alpha) Gamma^2(1+alpha/2) / (pi Gamma(2+alpha)) (Eq. 5b); equals 1 for alpha = 1. [REF L017 Eq. 5b]"""
    a = float(alpha)
    return 2.0 ** (2.0 + a) * math.gamma(1.0 + a / 2.0) ** 2 / (math.pi * math.gamma(2.0 + a))


def malik2023_energy_equivalent_C(C1: float, alpha: float, omega: float, u0: float) -> float:
    """C_alpha = C1 (omega u0)^(1-alpha) / beta_alpha (Eq. 5a): equal energy per cycle as the linear damper C1 at amplitude u0, frequency omega. [REF L017 Eq. 5a]"""
    return float(C1) * (float(omega) * float(u0)) ** (1.0 - float(alpha)) / malik2023_beta_alpha(alpha)


# ------------------------------------------------------------------ L056 Lin, Takeuchi and Matsui 2018
def lin2018_kb(alpha: float, kt: float, kc: float) -> float:
    """kb = 1/(1/kt + alpha/kc): outrigger stiffness with the BRB rigid (Eq. 3). [REF L056 Eq. 3]"""
    return 1.0 / (1.0 / float(kt) + float(alpha) / float(kc))


def lin2018_kg(alpha: float, kt: float, kc: float, kd: float, lt: float) -> float:
    """kg = 2 lt^2 / (alpha/kc + 1/kd + 1/kt): rotational spring stiffness of the BRB outrigger, kN m/rad (Eq. 3). [REF L056 Eq. 3]"""
    return 2.0 * float(lt) ** 2 / (float(alpha) / float(kc) + 1.0 / float(kd) + 1.0 / float(kt))


def lin2018_Sbc(alpha: float, kt: float, kc: float, lt: float, EI: float, h: float) -> float:
    """Sbc = kb lt^2 / (EI/h) (Eq. 14). [REF L056 Eq. 14]"""
    return lin2018_kb(alpha, kt, kc) * float(lt) ** 2 / (float(EI) / float(h))


def lin2018_R(alpha: float, kd: float, kt: float, kc: float) -> dict:
    """Rdt = kd/kt, Rdc = kd/kc, Rdb = kd/kb = Rdt + alpha Rdc (Eq. 15). [REF L056 Eq. 15]"""
    rdt, rdc = float(kd) / float(kt), float(kd) / float(kc)
    return {"Rdt": rdt, "Rdc": rdc, "Rdb": rdt + float(alpha) * rdc}


def lin2018_yield_rotation(alpha: float, kd: float, kt: float, kc: float, lt: float, ud_y: float) -> float:
    """theta_y = (1/lt)(alpha Rdc + Rdt + 1) ud_y (Eq. 16): core rotation at the outrigger when the BRB yields. [REF L056 Eq. 16]"""
    R = lin2018_R(alpha, kd, kt, kc)
    return (alpha * R["Rdc"] + R["Rdt"] + 1.0) * float(ud_y) / float(lt)


def lin2018_ud_y_from_theta(alpha: float, kd: float, kt: float, kc: float, lt: float, theta_y: float) -> float:
    """BRB yield deformation for a given core rotation theta_y (Eq. 16 inverted). [REF L056 Eq. 16]"""
    R = lin2018_R(alpha, kd, kt, kc)
    return float(theta_y) * float(lt) / (alpha * R["Rdc"] + R["Rdt"] + 1.0)


def lin2018_equivalent(Kn: float, p_n: float, mu: float, Tn: float, h0: float | None = None) -> dict:
    """Equivalent stiffness, period and damping of the bilinear nth mode, mu >= 1 (Eq. 18):
    K'n = pn Kn; Keq = K'n + (Kn - K'n)/mu; Teq = Tn sqrt(Kn/Keq); heq = h0 + 2/(pi pn mu) ln((1 - pn + pn mu)/mu^pn). [REF L056 Eq. 18]"""
    if mu < 1.0:
        raise ValueError("Eq. 18 holds for ductility mu >= 1")
    h0 = value("lin2018.h0") if h0 is None else float(h0)
    Kp = float(p_n) * float(Kn)
    Keq = Kp + (float(Kn) - Kp) / float(mu)
    Teq = float(Tn) * math.sqrt(float(Kn) / Keq)
    heq = h0 + 2.0 / (math.pi * p_n * mu) * math.log((1.0 - p_n + p_n * mu) / mu ** p_n)
    return {"Keq": Keq, "Teq": Teq, "heq": heq}


def lin2018_Dh(heq: float, h0: float | None = None, gamma: float | None = None) -> float:
    """Damping reduction factor Dh = sqrt((1 + gamma h0)/(1 + gamma heq)), gamma = 75 for artificial waves (Eq. 19). [REF L056 Eq. 19]"""
    h0 = value("lin2018.h0") if h0 is None else float(h0)
    g = value("lin2018.gamma_artificial_waves") if gamma is None else float(gamma)
    return math.sqrt((1.0 + g * h0) / (1.0 + g * float(heq)))


def lin2018_Rdb_target(Sbc: float) -> float:
    """Recommended Rdb or Rdc from conclusion 6: 1 for Sbc 2-5, 3 for 1-2, 4 below 1. Outside 0.0 < Sbc <= 5 the paper gives nothing. [REF L056 conclusion 6]"""
    s = float(Sbc)
    if 2.0 <= s <= 5.0:
        return value("lin2018.Rdb_opt.Sbc_2_to_5")
    if 1.0 <= s < 2.0:
        return value("lin2018.Rdb_opt.Sbc_1_to_2")
    if 0.0 < s < 1.0:
        return value("lin2018.Rdb_opt.Sbc_lt_1")
    raise ValueError("Sbc outside the paper's stated cases (0 < Sbc <= 5)")


def lin2018_column_design_force(gravity_axial: float, Ny: float) -> float:
    """Perimeter-column axial demand = gravity + 1.1 x 1.3 x Ny (Section 2.5 text; 1.1 overstrength, 1.3 strain hardening). [REF L056 Section 2.5]"""
    return float(gravity_axial) + value("lin2018.overstrength") * value("lin2018.strain_hardening") * float(Ny)


# ------------------------------------------------------------------ L010 Korkmaz and Kircil 2026
def korkmaz2026_fvd_force(C: float, alpha: float, velocity: float) -> float:
    """F = C |u'|^alpha sgn(u') (Eq. 5). [REF L010 Eq. 5]"""
    return float(C) * abs(float(velocity)) ** float(alpha) * math.copysign(1.0, velocity)


def korkmaz2026_lambda(alpha: float) -> float:
    """lambda = 2^(2+a) Gamma^2(1+a/2) / Gamma(2+a) (text under Table 5); equals pi for a = 1. [REF L010 Table 5]"""
    a = float(alpha)
    return 2.0 ** (2.0 + a) * math.gamma(1.0 + a / 2.0) ** 2 / math.gamma(2.0 + a)


def korkmaz2026_xi_eq(E_D: float, E_S: float) -> float:
    """xi_eq = E_D / (4 pi E_S) (Eq. 6, Chopra, response at omega = omega_n). [REF L010 Eq. 6]"""
    return float(E_D) / (4.0 * math.pi * float(E_S))


def korkmaz2026_supplemental(xi_total: float, inherent: float | None = None) -> float:
    """Supplemental damping ratio = total equivalent ratio minus the assumed 5 % inherent ratio (Section 3.2). [REF L010 Section 3.2]"""
    return float(xi_total) - (value("korkmaz2026.inherent_damping") if inherent is None else float(inherent))


def korkmaz2026_xi_nonlinear_braced(T: float, alpha: float, dampers: Iterable[tuple], masses: Sequence[float], u_K: Sequence[float], A: float = 1.0) -> float:
    """Table 5 row 3, nonlinear braced FVDs: xi = T^(2-a) sum_j N_j C_j lambda cos^(1+a)(th_j) ud_j^(1+a) / ((2 pi)^(3-a) A^(1-a) sum_i m_i uK_i^2).
    dampers: (N, C, theta_rad, ud_braced) per damper type, SI length. [REF L010 Table 5]"""
    num = sum(n * c * math.cos(th) ** (1.0 + alpha) * ud ** (1.0 + alpha) for n, c, th, ud in dampers)
    den = (2.0 * math.pi) ** (3.0 - alpha) * float(A) ** (1.0 - alpha) * sum(m * u * u for m, u in zip(masses, u_K))
    return float(T) ** (2.0 - alpha) * korkmaz2026_lambda(alpha) * num / den


def korkmaz2026_xi_linear_braced(T: float, dampers: Iterable[tuple], masses: Sequence[float], u_K: Sequence[float]) -> float:
    """Table 5 row 2, linear braced FVDs: xi = T sum_j N_j C_j cos^2(th_j) ud_j^2 / (4 pi sum_i m_i uK_i^2). [REF L010 Table 5]"""
    num = sum(n * c * math.cos(th) ** 2 * ud ** 2 for n, c, th, ud in dampers)
    return float(T) * num / (4.0 * math.pi * sum(m * u * u for m, u in zip(masses, u_K)))


# ------------------------------------------------------------------ L012 Guerrero Bobadilla et al. 2025
def guerrero2025_cumulative_ductility(force: Sequence[float], disp: Sequence[float], Py: float, uy: float) -> float:
    """mu_cum = (1/(Py uy)) integral P du (Eq. 5, Newell); trapezoid over the recorded path, absolute work so reversals add. [REF L012 Eq. 5]"""
    w = 0.0
    for i in range(1, len(disp)):
        w += abs(0.5 * (force[i] + force[i - 1]) * (disp[i] - disp[i - 1]))
    return w / (float(Py) * float(uy))


def guerrero2025_adjustment_factor_bounds(strain: float) -> dict:
    """Saxey and Daniels bounds on omega (Eq. 8) and beta (Eq. 9) at core strain eps (unit strain). Pcu = beta Ptu, Ptu = omega fye Ac (Eqs. 6, 7). [REF L012 Eqs. 6-9]"""
    e = float(strain)
    return {
        "omega": (value("guerrero2025.omega.slope") * e + value("guerrero2025.omega.intercept_min"),
                  value("guerrero2025.omega.slope") * e + value("guerrero2025.omega.intercept_max")),
        "beta": (value("guerrero2025.beta.slope_min") * e + value("guerrero2025.beta.intercept_min"),
                 value("guerrero2025.beta.slope_max") * e + value("guerrero2025.beta.intercept_max")),
    }


def guerrero2025_Ptu_Pcu(omega: float, fye_mpa: float, Ac_m2: float, beta: float) -> tuple:
    """Ptu = omega fye Ac and Pcu = beta Ptu in kN (fye MPa, Ac m2: MPa x m2 x 1000 = kN). [REF L012 Eqs. 6-7]"""
    ptu = float(omega) * float(fye_mpa) * float(Ac_m2) * 1000.0
    return ptu, float(beta) * ptu


def guerrero2025_fatigue_capacity(d_eps_t: float, model: str = "M2") -> float:
    """Cycles to failure Nf for a total strain range (unit strain). M2 (Eq. 14) and M4 (Eq. 16) are direct; M1 (Eq. 13) and M3 (Eq. 15) are solved by bisection.
    M2 is the paper's choice for building demands; M3 and M4 are 95 % lower prediction bounds. [REF L012 Eqs. 13-16]"""
    d = float(d_eps_t)
    if d <= 0.0:
        raise ValueError("strain range must be positive")
    if model in ("M2", "M4"):
        return value(f"guerrero2025.fatigue.{model}.coeff") * d ** value(f"guerrero2025.fatigue.{model}.exp")
    if model not in ("M1", "M3"):
        raise ValueError("model must be M1, M2, M3 or M4")
    a, b = value(f"guerrero2025.fatigue.{model}.elastic_coeff"), value(f"guerrero2025.fatigue.{model}.elastic_exp")
    c, e = value(f"guerrero2025.fatigue.{model}.plastic_coeff"), value(f"guerrero2025.fatigue.{model}.plastic_exp")
    f = lambda n: a * n ** b + c * n ** e - d  # decreasing in n
    lo, hi = 1e-6, 1e12
    if f(lo) < 0.0 or f(hi) > 0.0:
        raise ValueError("strain range outside the solvable interval of the model")
    for _ in range(300):
        mid = math.sqrt(lo * hi)
        lo, hi = (mid, hi) if f(mid) > 0.0 else (lo, mid)
    return math.sqrt(lo * hi)


def guerrero2025_miner_damage(full_cycles: Iterable[float], half_cycles: Iterable[float], model: str = "M2") -> float:
    """D = sum 1/Nf(full) + 1/2 sum 1/Nf(half) (Eq. 12) from rainflow strain ranges (unit strain). Failure is predicted at D = 1. [REF L012 Eq. 12]"""
    return (sum(1.0 / guerrero2025_fatigue_capacity(x, model) for x in full_cycles)
            + 0.5 * sum(1.0 / guerrero2025_fatigue_capacity(x, model) for x in half_cycles))


# ------------------------------------------------------------------ L058 Saxena et al. 2022
def saxena2022_outrigger_heights(n_outriggers: int, H: float) -> list:
    """Placement rule i/(n+1) H, i = 1..n, printed in the conclusions of L058 (and credited there to Lame 2008). [REF L058 conclusions]"""
    n = int(n_outriggers)
    if n < 1:
        raise ValueError("n >= 1")
    return [i / (n + 1.0) * float(H) for i in range(1, n + 1)]


def saxena2022_factors(max_disp: float, base_max_disp: float, cost: float, base_cost: float, area_factor: float) -> dict:
    """Displacement factor and cost factor are ratios to the base model; CERF = cost factor x displacement factor (Eq. 3); OEF = CERF / area factor (Eq. 4). [REF L058 Eqs. 3-4]"""
    d, c = float(max_disp) / float(base_max_disp), float(cost) / float(base_cost)
    return {"displacement_factor": d, "cost_factor": c, "CERF": c * d, "OEF": c * d / float(area_factor)}


# ------------------------------------------------------------------ L001 Smith and Willford 2007
def smith2007_force(C: float, alpha: float, velocity: float) -> float:
    """F = C |v|^alpha sgn(v). L001 prints alpha 0.4-2.0 in Section 2 and 0.1-2 in Section 5.9; the wider range is accepted, the narrower is in the register. [REF L001 Sections 2, 5.9]"""
    a = float(alpha)
    if not (value("smith2007.alpha_min_sec5_9") <= a <= value("smith2007.alpha_max_sec5_9")):
        raise ValueError("alpha outside the 0.1-2.0 range printed by L001")
    return float(C) * abs(float(velocity)) ** a * math.copysign(1.0, velocity)


def smith2007_failure_check(M_damped: float, M_undamped: float, r: float | None = None) -> bool:
    """Damper-failure safeguard: strength design moment must satisfy M_damped > r M_undamped, r about 0.5-0.7 (L001 Section 5). Pass r explicitly or the lower value 0.5 is used. [REF L001 Section 5]"""
    r = value("smith2007.damper_failure_reduction.min") if r is None else float(r)
    return float(M_damped) > r * float(M_undamped)


def saxena2022_cost(tonnes_box: float, tonnes_angle: float, n_fvd: int = 0, n_pfd: int = 0, n_brb: int = 0, n_viscoelastic: int = 0) -> float:
    """Material + device cost in 2022 USD using the rates L058 prints; foundation, labour and transport are excluded as in the paper. [REF L058 Methodology, cost paragraph]"""
    v = value
    return (tonnes_box * v("saxena2022.cost.steel_box_usd_per_tonne") + tonnes_angle * v("saxena2022.cost.steel_angle_usd_per_tonne")
            + (n_fvd + n_viscoelastic) * v("saxena2022.cost.fvd_usd_each") + n_pfd * v("saxena2022.cost.pfd_usd_each") + n_brb * v("saxena2022.cost.brb_usd_each"))
