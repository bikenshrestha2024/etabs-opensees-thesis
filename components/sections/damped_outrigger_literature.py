"""Closed-form damped-outrigger, damper and BRB relations from eight read papers; every constant is read from verified_source_values.

[REF L033 Chen, McFarland, Wang, Spencer and Bergman 2010 doi:10.1061/(ASCE)ST.1943-541X.0000247 Eqs. 11, 50, 51]
[REF L017 Malik and Kolay 2023 doi:10.1002/tal.2003 Eqs. 1, 3, 4, 5, 7]
[REF L056 Lin, Takeuchi and Matsui 2018 doi:10.1002/eqe.3072 Eqs. 3, 14-19, 21]
[REF L010 Korkmaz and Kircil 2026 doi:10.3390/buildings16040711 Eqs. 5, 6 and Table 5]
[REF L012 Guerrero Bobadilla et al. 2025 doi:10.1016/j.soildyn.2025.109700 Eqs. 5, 6-12]
[REF L001 Smith and Willford 2007 doi:10.1002/tal.413 (F = C v^alpha, alpha 0.4-2.0, reduction factor 0.5-0.7)]
[REF L034 Xing, Gardoni, Zhou and Aguaguina 2021 doi:10.1016/j.engstruct.2021.112868 Eqs. 7-12, 14, 38-43, Tables 1-11 (all 17 pages read 2026-12-04)]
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


def malik2023_optimal_ranges(conventional: bool = False) -> dict:
    """Published optimum ranges (lower, upper) of Malik and Kolay 2023 for wind plus seismic loading: eta = z/H, chi1 (damped only) and p.

    Damped outrigger: eta 0.6-0.9, chi1 0.2-0.5, p 0.1-0.4; conventional outrigger: eta 0.65-1.0, p 0.1-0.4 (no chi1). Section 6 and conclusion 3;
    all numbers read from malik2023.* in the register. The study building is a 60-storey core-outrigger prototype (210 m) with a single outrigger and p fixed at 0.11, so these are
    parametric guidance for that family, not a limit for any other building. [REF L017 Section 6 and conclusion 3]
    """
    out = {"eta": (value("malik2023.eta_opt_conventional.min"), value("malik2023.eta_opt_conventional.max")) if conventional
           else (value("malik2023.eta_opt.min"), value("malik2023.eta_opt.max")),
           "p": (value("malik2023.p_opt.min"), value("malik2023.p_opt.max"))}
    if not conventional:
        out["chi1"] = (value("malik2023.chi1_opt.min"), value("malik2023.chi1_opt.max"))
    return out


def malik2023_check_parameters(p: float, eta: float, chi1: float | None = None, conventional: bool = False) -> dict:
    """Compare a candidate (p, eta, chi1) with the published optimum ranges; returns per-parameter booleans and ``all_within``.

    p comes from ``malik2023_p`` and chi1 from ``malik2023_chi1``. A comparison only: lying outside a range is not a failure of the design and
    lying inside is not an optimum for this building. chi1 is ignored for the conventional outrigger. [REF L017 Section 6 and conclusion 3]
    """
    ranges = malik2023_optimal_ranges(conventional)
    flags = {"p": ranges["p"][0] <= float(p) <= ranges["p"][1], "eta": ranges["eta"][0] <= float(eta) <= ranges["eta"][1]}
    if not conventional:
        if chi1 is None:
            raise ValueError("chi1 is required for a damped outrigger")
        flags["chi1"] = ranges["chi1"][0] <= float(chi1) <= ranges["chi1"][1]
    flags["all_within"] = all(flags.values())
    return flags


def malik2023_series_delta(kd_over_kc: float | None = None) -> float:
    """delta = Kd/(Kd + Kc) of the damper spring in series with the outrigger columns (Section 2.2), default Kd = 10 Kc from the register.

    Exactly 10/11 = 0.90909; the paper prints 0.91 (register key malik2023.delta_for_Kd_10Kc, a rounding). [REF L017 Section 2.2]
    """
    r = value("malik2023.Kd_over_Kc") if kd_over_kc is None else float(kd_over_kc)
    return r / (1.0 + r)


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



# ------------------------------------------------------------------ L034 Xing, Gardoni, Zhou and Aguaguina 2021
# Single-outrigger simplified model (cantilever core, uniform mass m, outrigger at a = x/H). Any consistent unit set works (N, m, s as in Table 1,
# or kN, m, s); the dimensionless results are unit-free. Nothing here is applied to the building model: the fits come from one 300 m
# uniform-core baseline with a rigid-ish single outrigger, linear members except the BRB, no shear deformation, no soil-structure interaction.
_X21_SYSTEMS = ("OR1", "OVD1", "OBRB1")


def xing2021_kc(EA_c: float, a: float, H: float) -> float:
    """Axial stiffness of the perimeter column kc = EAc/(aH) (text under Eq. 8). [REF L034 Eq. 8 text]"""
    return float(EA_c) / (float(a) * float(H))


def xing2021_kt(EI_out: float, r: float) -> float:
    """Flexural stiffness of the outrigger kt = 3 EIout / r^3 (text under Eq. 8). [REF L034 Eq. 8 text]"""
    return 3.0 * float(EI_out) / float(r) ** 3


def xing2021_keq_or1(r: float, kc: float, kt: float, m: float, H: float) -> float:
    """OR1 equivalent rotational stiffness keq = 2 r^2 kc kt / (m H (kc + kt)) (Eq. 7); per unit core mass (m in kg/m), so units m^2/s^2 with r, H in m (checked against Eq. 5-6 dimensions). [REF L034 Eq. 7]"""
    return 2.0 * r ** 2 * kc * kt / (m * H * (kc + kt))


def xing2021_ceq_or1(omega_prime: float, zeta0: float | None = None) -> float:
    """OR1 equivalent damping Ceq = 2 zeta0 w' with zeta0 = 0.02 and w' the OR1 natural frequency (Eq. 8). Units 1/s as printed, whereas Eq. 10 and post-yield Eq. 12 give m^2/s (documented discrepancy xing2021.discrepancy.ceq_length_exponent_mismatch); do not add this to xing2021_ovd1 output without a length-squared factor. [REF L034 Eq. 8]"""
    z = value("xing2021.zeta0") if zeta0 is None else float(zeta0)
    return 2.0 * z * float(omega_prime)


def xing2021_beta(Omega: float, Cd: float, kc: float) -> float:
    """beta = |Omega^2 Cd^2 + i Omega kc Cd| / (kc^2 + Omega^2 Cd^2) (Eq. 9). Cd -> 0 gives 0, Cd -> infinity gives 1. Omega in rad/s here. [REF L034 Eq. 9]"""
    num = abs(complex(Omega ** 2 * Cd ** 2, Omega * kc * Cd))
    return num / (kc ** 2 + Omega ** 2 * Cd ** 2)


def xing2021_ovd1(r: float, kc: float, kt: float, Cd: float, Omega: float, m: float, H: float) -> dict:
    """OVD1 keq = 2 r^2 beta kc kt/(m H (beta kc + kt)) (Eq. 9) and Ceq = 2 r^2 (1 - beta) Cd kt/(m H (beta kc + kt)) (Eq. 10). Returns beta, keq, Ceq. [REF L034 Eqs. 9-10]"""
    b = xing2021_beta(Omega, Cd, kc)
    den = m * H * (b * kc + kt)
    return {"beta": b, "keq": 2.0 * r ** 2 * b * kc * kt / den, "Ceq": 2.0 * r ** 2 * (1.0 - b) * Cd * kt / den}


def xing2021_kb(kc: float, kt: float) -> float:
    """kb = kc kt/(kc + kt) (Eq. 11b, second equality): column and outrigger in series. [REF L034 Eq. 11b]"""
    return kc * kt / (kc + kt)


def xing2021_kBe(kB: float, eta: float, xy: float, xu: float) -> float:
    """BRB effective stiffness after yield kBe = eta kB + (1 - eta) kB (xy/xu)(1 + ln(xu/xy)), xu >= xy (Eq. 11b). Equals kB at xu = xy. [REF L034 Eq. 11b]"""
    if xu < xy:
        raise ValueError("Eq. 11b is the post-yield branch: xu >= xy")
    return eta * kB + (1.0 - eta) * kB * (xy / xu) * (1.0 + math.log(xu / xy))


def xing2021_obrb1(r: float, kc: float, kt: float, kB: float, eta: float, xy: float, xu: float, m: float, H: float, omega: float, zeta0: float | None = None) -> dict:
    """OBRB1 keq (Eq. 11a) and Ceq (Eq. 12). xu <= xy is the elastic branch (keq = 2 r^2 kB kb/((kB + kb) m H), Ceq = 2 zeta0 w); xu > xy is post-yield
    (kBe replaces kB, Ceq = 8 r^2 (1-eta) kB xy/(pi w xu m H) (xy/xu + ln(xu/xy) - 1)). The printed post-yield bracket is not the usual bilinear hysteretic
    form (1 - xy/xu) and Ceq jumps from 2 zeta0 w to 0 at xu = xy: both are printed as such and are not altered here. [REF L034 Eqs. 11-12]"""
    kb = xing2021_kb(kc, kt)
    if xu <= xy:
        z = value("xing2021.zeta0") if zeta0 is None else float(zeta0)
        return {"branch": "elastic", "kb": kb, "keq": 2.0 * r ** 2 * kB * kb / ((kB + kb) * m * H), "Ceq": 2.0 * z * omega}
    kBe = xing2021_kBe(kB, eta, xy, xu)
    ceq = 8.0 * r ** 2 * (1.0 - eta) * kB * xy / (math.pi * omega * xu * m * H) * (xy / xu + math.log(xu / xy) - 1.0)
    return {"branch": "post-yield", "kb": kb, "kBe": kBe, "keq": 2.0 * r ** 2 * kBe * kb / ((kBe + kb) * m * H), "Ceq": ceq}


def xing2021_S1(EA_c: float, r: float, EI_core: float) -> float:
    """S1 = 1/(2 r^2 EAc) + 1/EIcore (Eqs. 38, 40, 41). [REF L034 Eq. 38]"""
    return 1.0 / (2.0 * r ** 2 * EA_c) + 1.0 / EI_core


def xing2021_omega0(EA_c: float, r: float, EI_core: float, EI_out: float, H: float) -> float:
    """OR1 parameter w0 = S2/(S1 H), S2 = r/(6 EIout) (Eq. 38); Table 1 SI values give 33.85, so Eq. 39 (fitted for 0 <= w0 <= 2) needs an outrigger about 17 times stiffer. [REF L034 Eq. 38]"""
    return (r / (6.0 * EI_out)) / (xing2021_S1(EA_c, r, EI_core) * H)


def xing2021_omega_d(EA_c: float, r: float, EI_core: float, EI_out: float, H: float, beta0: float) -> float:
    """OVD1 parameter wd = S3/(S1 H), S3 = beta0 r/(6 EIout) (Eq. 40); beta0 is Eq. 9 at Omega = 0.2 Hz, EAc base, a = 0.7. [REF L034 Eq. 40]"""
    return (beta0 * r / (6.0 * EI_out)) / (xing2021_S1(EA_c, r, EI_core) * H)


def xing2021_omega_B(EA_c: float, r: float, EI_core: float, EI_out: float, H: float, kB: float) -> float:
    """OBRB1 parameter wB = S4/(S1 H), S4 = r/(6 EIout) + 1/(H^2 kB) (Eq. 41). [REF L034 Eq. 41]"""
    return (r / (6.0 * EI_out) + 1.0 / (H ** 2 * kB)) / (xing2021_S1(EA_c, r, EI_core) * H)


def _x21_tag(system: str, excitation: str) -> str:
    if system not in _X21_SYSTEMS:
        raise ValueError("system must be OR1, OVD1 or OBRB1")
    if excitation not in ("eq", "wind"):
        raise ValueError("excitation must be 'eq' or 'wind'")
    return f"{system}.{excitation}"


def xing2021_ool(system: str, excitation: str, response: str, omega: float, segment: str | None = None) -> float:
    """Optimal outrigger location a = x/H = theta1 w^theta2 + theta3 (Eq. 39), posterior means of Tables 2-7. response top|drift|base; omega is w0, wd or wB for
    OR1, OVD1, OBRB1. Wind top displacement is piecewise (breakpoint 0.278, 0.198, 0.291): segment None picks lower below and upper above the breakpoint.
    Valid range of the fit is 0 <= omega <= 2 only; results are not clipped to a <= 1. [REF L034 Eq. 39, Tables 2-7]"""
    tag = _x21_tag(system, excitation)
    if omega < 0.0:
        raise ValueError("omega >= 0")
    if excitation == "wind" and response == "top":
        seg = segment or ("lower" if omega < value(f"xing2021.ool.{system}.wind_top.breakpoint") else "upper")
        if seg not in ("lower", "upper"):
            raise ValueError("segment must be lower or upper")
        resp = f"top_{seg}"
    else:
        if response not in ("top", "drift", "base"):
            raise ValueError("response must be top, drift or base")
        resp = response
    t1, t2, t3 = (value(f"xing2021.ool.{tag}.{resp}.theta{i}.mean") for i in (1, 2, 3))
    return t1 * float(omega) ** t2 + t3


def xing2021_odp_omega0(system: str, excitation: str, response: str, x: float, a: float) -> float:
    """w0 on the fitted ODP surface: OVD1 (Eq. 42) with x = log10(gamma_cd): th1 + th2 x + th3 a + th4 x^2 + th5 x a + th6 a^2; OBRB1 (Eq. 43) the same with
    x = gamma_Fy (not a logarithm). The printed text says gamma is modelled as a function of (a, w0), but the printed equations give w0: this follows the equations. [REF L034 Eqs. 42-43, Tables 8-11]"""
    if system not in ("OVD1", "OBRB1"):
        raise ValueError("ODP models exist for OVD1 and OBRB1 only")
    tag = _x21_tag(system, excitation)
    th = [value(f"xing2021.odp.{tag}.{response}.theta{i}.mean") for i in range(1, 7)]
    return th[0] + th[1] * x + th[2] * a + th[3] * x * x + th[4] * x * a + th[5] * a * a


def xing2021_odp_roots(system: str, excitation: str, response: str, omega0: float, a: float, n_grid: int = 4001) -> list:
    """All x (log10 gamma_cd for OVD1, gamma_Fy for OBRB1) in the figure-axis range (-2..2 or 0..5) where the fitted surface equals omega0 at location a. The surface
    is quadratic in x, so there are at most two; an empty list means the pair (omega0, a) is outside the fitted surface. [REF L034 Eqs. 42-43]"""
    lo = value("xing2021.odp.OVD1.log10_gamma_range.min") if system == "OVD1" else value("xing2021.odp.OBRB1.gamma_Fy_range.min")
    hi = value("xing2021.odp.OVD1.log10_gamma_range.max") if system == "OVD1" else value("xing2021.odp.OBRB1.gamma_Fy_range.max")
    f = lambda x: xing2021_odp_omega0(system, excitation, response, x, a) - omega0
    xs = [lo + (hi - lo) * i / (n_grid - 1) for i in range(n_grid)]
    out = []
    for x0, x1 in zip(xs, xs[1:]):
        f0, f1 = f(x0), f(x1)
        if f0 == 0.0:
            out.append(x0)
        elif f0 * f1 < 0.0:
            for _ in range(80):
                xm = 0.5 * (x0 + x1)
                if f(xm) * f0 > 0.0:
                    x0 = xm
                else:
                    x1 = xm
            out.append(0.5 * (x0 + x1))
    return out


def xing2021_gamma_cd(Cd: float, Omega: float, E: float, h0: float) -> float:
    """gamma_cd = Cd Omega/(nu1 E h0), nu1 = 4.0e-3 (Sec. 4.1); Cd N s/m, Omega rad/s, E Pa, h0 m make it dimensionless (the paper does not say rad/s or Hz). [REF L034 Sec. 4.1]"""
    return Cd * Omega / (value("xing2021.nu1") * E * h0)


def xing2021_Cd_from_gamma(gamma_cd: float, Omega: float, E: float, h0: float) -> float:
    """Inverse of xing2021_gamma_cd: Cd = gamma_cd nu1 E h0/Omega. [REF L034 Sec. 4.1]"""
    return gamma_cd * value("xing2021.nu1") * E * h0 / Omega


def xing2021_gamma_Fy(Fy: float, kB: float, h0: float) -> float:
    """gamma_Fy = Fy/(nu2 kB h0), nu2 = 9.0e-4 (Sec. 4.2); Fy N, kB N/m, h0 m. [REF L034 Sec. 4.2]"""
    return Fy / (value("xing2021.nu2") * kB * h0)


def xing2021_Fy_from_gamma(gamma_Fy: float, kB: float, h0: float) -> float:
    """Inverse of xing2021_gamma_Fy: Fy = gamma_Fy nu2 kB h0. [REF L034 Sec. 4.2]"""
    return gamma_Fy * value("xing2021.nu2") * kB * h0


def xing2021_clough_penzien_psd(omega: float, S0: float = 1.0, omega_g: float | None = None, xi_g: float | None = None, omega_f: float | None = None, xi_f: float | None = None) -> float:
    """Clough-Penzien ground-acceleration PSD (Eq. 14): S = (1 + 4 xi_g^2 w^2/wg^2)/((1 - w^2/wg^2)^2 + 4 xi_g^2 w^2/wg^2) x (w^4/wf^4) S0/((1 - w^2/wf^2)^2 + 4 xi_f^2 w^2/wf^2).
    Defaults are the printed soil parameters; wg and wf are printed in Hz and are used here as given (rad/s versus Hz not stated), so pass them explicitly in rad/s if that is intended. [REF L034 Eq. 14]"""
    wg = value("xing2021.excitation.omega_g") if omega_g is None else omega_g
    zg = value("xing2021.excitation.xi_g") if xi_g is None else xi_g
    wf = value("xing2021.excitation.omega_f") if omega_f is None else omega_f
    zf = value("xing2021.excitation.xi_f") if xi_f is None else xi_f
    w = float(omega)
    soil = (1.0 + 4.0 * zg ** 2 * w ** 2 / wg ** 2) / ((1.0 - w ** 2 / wg ** 2) ** 2 + 4.0 * zg ** 2 * w ** 2 / wg ** 2)
    filt = (w ** 4 / wf ** 4) * S0 / ((1.0 - w ** 2 / wf ** 2) ** 2 + 4.0 * zf ** 2 * w ** 2 / wf ** 2)
    return soil * filt
