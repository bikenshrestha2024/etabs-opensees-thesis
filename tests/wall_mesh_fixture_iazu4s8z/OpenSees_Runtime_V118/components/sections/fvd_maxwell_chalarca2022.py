"""Maxwell-material fluid viscous damper relations and SDoF parametric data of Chalarca, Filiatrault and Perrone (2022).

[REF L004 Chalarca, Filiatrault, Perrone, Structures 43 (2022) 388-406, doi:10.1016/j.istruc.2022.06.051, Eqs. 1-5, Tables 1-3]
[REF components/sections/verified_source_values.py (register keys chalarca2022.*)]
[REF docs/source/components/sections/fvd_maxwell_chalarca2022.py.md]

Comparison-only module; the paper's SDoF systems (Kmod = 200 kN/mm, FEMA P-695 far-field set) are not the thesis building.
Units follow the paper: force kN, length mm, time s; C in kN s^alpha / mm^alpha (register unit 'kN/(mm/s)^a'); mass in kN s2/mm.
Eqs. 1-7, 10, 14, 15 and Tables 1-5 are reproduced. The trained Gaussian-process models of Sec. 4 are not (hyper-parameters and the 2880 training points are in the authors' GitHub appendix only).
Eqs. 8, 9, 11-13 are the general GP definitions (mean, covariance, joint prior) and are embodied by rq_kernel / gpr_posterior; they have no separate numeric content.
"""
from __future__ import annotations

import math

import numpy as np

from components.sections import verified_source_values as vsv

_P = "chalarca2022."
SDOF = ("M1", "M2", "M3", "M4", "M5")
XI_LEVELS = (10, 20, 35)
ALPHAS = (1.0, 0.9, 0.7, 0.5, 0.3, 0.1)
KD_RATIOS = (0.25, 0.5, 1.0, 1.5, 2.0, 3.0, 4.0, 5.0)


def damper_force(velocity: float, c: float, alpha: float) -> float:
    """Eq. 1: F = C sgn(v) |v|^alpha. [REF L004 Eq. 1]"""
    return math.copysign(c * abs(velocity) ** alpha, velocity) if velocity != 0.0 else 0.0


def maxwell_force_rate(force: float, velocity: float, c: float, alpha: float, kd: float) -> float:
    """Eq. 2: dF/dt = (v - sgn(F) (|F|/C)^(1/alpha)) Kd. [REF L004 Eq. 2]"""
    sgn = math.copysign(1.0, force) if force != 0.0 else 0.0
    return (velocity - sgn * (abs(force) / c) ** (1.0 / alpha)) * kd


def maxwell_integrate(velocity_history, dt: float, c: float, alpha: float, kd: float, f0: float = 0.0, substeps: int = 20) -> list:
    """Damper force history from an elongation-velocity history by backward Euler on Eq. 2 (the paper notes no closed form exists for transient input).

    Eq. 2 is stiff when Kd is large (explicit RK4 overflowed for Kd = 1e6 kN/mm), so each sub-step solves the monotone scalar equation
    F1 = F0 + h Kd (v - sgn(F1) (|F1|/C)^(1/alpha)) by bisection between F0 and the quasi-static force C sgn(v)|v|^alpha, which always brackets it. [REF L004 Eq. 2]
    """
    f, out = float(f0), []
    h = dt / substeps
    # Loop invariants hoisted out of the 80-iteration bisection. Each is the same
    # expression the residual used to rebuild on every call, so results are
    # bit-identical (``h * kd * (...)`` already associated as ``(h * kd) * (...)``).
    # Verified against the original closure form in
    # tests/test_fvd_maxwell_chalarca2022_20261203.py::test_integrator_matches_reference_bitwise.
    hk = h * kd
    inv_alpha = 1.0 / alpha
    copysign = math.copysign
    for k in range(len(velocity_history) - 1):
        v0, v1 = velocity_history[k], velocity_history[k + 1]
        dv = v1 - v0
        for s in range(substeps):
            v = v0 + dv * (s + 1) / substeps
            fq = damper_force(v, c, alpha)
            lo, hi = (f, fq) if f <= fq else (fq, f)
            f_start = f
            # Fixed 80 halvings, deliberately without an early exit: stopping when the
            # bracket collapses can differ from the full loop in the last ulp.
            for _ in range(80):
                mid = 0.5 * (lo + hi)
                quasi = copysign((abs(mid) / c) ** inv_alpha, mid) if mid != 0.0 else 0.0
                if mid - f_start - hk * (v - quasi) > 0.0:
                    hi = mid
                else:
                    lo = mid
            f = 0.5 * (lo + hi)
        out.append(f)
    return out


def series_stiffness(k_connection: float, k_brace: float, k_damper: float) -> float:
    """Eq. 3 as printed: 1/Kd = 2/Kconnection + 1/Kbrace + 1/Kdamper (a connection at each end of the damper, one brace; Fig. 2).

    Corrected 2026-12-04: an earlier version used 1/Kconnection + 2/Kbrace, contradicting the printed equation and Fig. 2; the old test (equal stiffnesses) could not tell the two apart.
    [REF L004 Eq. 3, Fig. 2]"""
    return 1.0 / (2.0 / k_connection + 1.0 / k_brace + 1.0 / k_damper)


def linear_damping_coefficient(xi: float, omega: float, mass: float) -> float:
    """Eq. 4: CL = 2 xi omega m. Consistent units; with m in kN s2/mm the result is kN s/mm. [REF L004 Eq. 4]"""
    return 2.0 * xi * omega * mass


def nonlinear_damping_coefficient(c_l: float, omega: float, x0_mm: float, alpha: float) -> float:
    """Eq. 5: CNL = CL (sqrt(pi)/2) (omega x0)^(1-alpha) Gamma(3/2 + alpha/2) / Gamma(1 + alpha/2); x0 in mm, omega in rad/s. [REF L004 Eq. 5]"""
    if not 0.0 < alpha <= 1.0:
        raise ValueError("alpha must be in (0, 1]")
    return c_l * (math.sqrt(math.pi) / 2.0) * (omega * x0_mm) ** (1.0 - alpha) * math.gamma(1.5 + alpha / 2.0) / math.gamma(1.0 + alpha / 2.0)


def braced_period_ratio(kd_over_kmod: float) -> float:
    """Braced period over elastic period, 1/sqrt(1 + Kd/Kmod) (spring Kd in parallel with Kmod); reproduces Table 3 to its two printed decimals. [REF L004 Table 3, Sec. 5]"""
    return 1.0 / math.sqrt(1.0 + kd_over_kmod)


def sdof(name: str) -> dict:
    """Table 1 row (M1-M5) or Table 4 row (M6, M7): period s, omega rad/s, mass kN s2/mm, weight kN, Kmod kN/m. [REF L004 Tables 1 and 4]"""
    return {"T_s": vsv.value(f"{_P}sdof.{name}.T"), "omega": vsv.value(f"{_P}sdof.{name}.omega"), "mass_kNs2_per_mm": vsv.value(f"{_P}sdof.{name}.mass"),
            "weight_kN": vsv.value(f"{_P}sdof.{name}.weight"), "Kmod_kN_per_m": vsv.value(_P + "sdof.Kmod")}


def table2_C(xi_percent: int, system: str, alpha: float) -> float:
    """Table 2 damping coefficient C_L or C_NL in kN s^alpha / mm^alpha. [REF L004 Table 2]"""
    return vsv.value(f"{_P}table2.xi{xi_percent}.{system}.C.a{alpha:.1f}")


def table2_x0_mm(xi_percent: int, system: str) -> float:
    """Table 2 damper elongation (median + 1 sigma, LVD, MCE) in mm. [REF L004 Table 2]"""
    return vsv.value(f"{_P}table2.xi{xi_percent}.{system}.x0", "mm")


def configuration_count(n_systems: int = 5, n_alpha: int = 6, n_xi: int = 3, n_kd: int = 8) -> int:
    """Maxwell cases plus the dashpot (alpha = 1 only) cases: 5*6*3*8 + 5*3 = 735 as printed. [REF L004 Sec. 2.2.1]"""
    return n_systems * n_alpha * n_xi * n_kd + n_systems * n_xi


def table3_braced_period(kd_over_kmod: float) -> float:
    """Table 3 printed normalized braced period (two decimals). [REF L004 Table 3]"""
    return vsv.value(f"{_P}braced_period.Kd{kd_over_kmod:g}")


def intensity_sa1s_g(level: str, damping_percent: int = 5) -> float:
    """1.0 s spectral acceleration in g for 0.6DE, DE, MCE or 1.33MCE, at 5 percent (design spectrum) or 2 percent (equivalent) damping. [REF L004 Sec. 2.3]"""
    if damping_percent not in (5, 2):
        raise ValueError("printed for 5 and 2 percent damping only")
    return vsv.value(f"{_P}intensity.Sa1s_{damping_percent}pct.{level}")


def reported_gpr_errors_percent() -> dict:
    """Average errors of the four prediction models on the FEMA-355F example (Sec. 4.3), percent. [REF L004 Sec. 4.3]"""
    return {k: vsv.value(f"{_P}gpr.mean_error.{k}") for k in ("MPFAA", "MPRV", "MPFASA", "MPRD")}


def reported_braced_period_difference_percent() -> dict:
    """Mean and maximum difference between the peak spectral-acceleration period and the braced period (Sec. 5), percent. [REF L004 Sec. 5]"""
    return {"mean": vsv.value(_P + "braced_period.mean_diff_pct"), "max": vsv.value(_P + "braced_period.max_diff_pct")}


def minimum_efficient_stiffness_ratio() -> float:
    """Kd/Kmod below which the paper finds the damper implementation inefficient (Sec. 5): twice the SDoF stiffness. [REF L004 Sec. 5]"""
    return vsv.value(_P + "efficiency.kd_min_ratio")


def parametric_ranges() -> dict:
    """Kd/Kmod range, inherent damping and configuration count of the study. [REF L004 Secs. 2.1-2.2.1]"""
    return {"kd_over_kmod_min": vsv.value(_P + "kd_over_kmod.min"), "kd_over_kmod_max": vsv.value(_P + "kd_over_kmod.max"),
            "inherent_damping": vsv.value(_P + "sdof.inherent_damping"), "n_configurations": int(vsv.value(_P + "n_configurations"))}


def table5_C(system: str, alpha: float) -> float:
    """Table 5 damping coefficient C_L or C_NL of example system M6 (15 percent) or M7 (30 percent), kN s^alpha / mm^alpha. [REF L004 Table 5]"""
    return vsv.value(f"{_P}table5.{system}.C.a{alpha:.1f}")


def table5_x0_mm(system: str) -> float:
    """Table 5 damper elongation (median + 1 sigma, LVD, MCE) of M6 or M7 in mm. [REF L004 Table 5]"""
    return vsv.value(f"{_P}table5.{system}.x0", "mm")


def fig21_control(system: str) -> dict:
    """Control-system maxima printed in the Fig. 21 panel titles for M6 or M7. [REF L004 Fig. 21]"""
    k = f"{_P}fig21.{system}."
    return {"MPFAA_g": vsv.value(k + "MPFAA"), "MPFASA_g": vsv.value(k + "MPFASA"), "MPRV_mm_s": vsv.value(k + "MPRV", "mm/s"), "MPRD_mm": vsv.value(k + "MPRD", "mm")}


def reported_gpr_fit() -> dict:
    """Training size, coefficient of determination and maximum absolute residuals of the four prediction models. [REF L004 Sec. 4.2]"""
    return {"n_training": int(vsv.value(_P + "gpr.n_training")), "R2": vsv.value(_P + "gpr.R2"),
            "max_residual": {k: vsv.value(f"{_P}gpr.max_residual.{k}") for k in ("MPFAA", "MPFASA", "MPRV", "MPRD")}}


def rq_kernel(x1, x2, sigma2: float, alpha_k: float, length: float):
    """Rational quadratic kernel k = sigma^2 (1 + |x - x'|^2 / (2 alpha_k l^2))^-alpha_k for row-vector inputs, Eq. 10. [REF L004 Eq. 10]"""
    a, b = np.atleast_2d(np.asarray(x1, float)), np.atleast_2d(np.asarray(x2, float))
    d2 = ((a[:, None, :] - b[None, :, :]) ** 2).sum(axis=2)
    return sigma2 * (1.0 + d2 / (2.0 * alpha_k * length ** 2)) ** (-alpha_k)


def gpr_posterior(x_train, f_train, x_new, sigma2: float, alpha_k: float, length: float, jitter: float = 1e-10):
    """Posterior mean K(X*,X) K(X,X)^-1 f and covariance K(X*,X*) - K(X*,X) K(X,X)^-1 K(X,X*), Eqs. 14 and 15, rational quadratic kernel. The paper's trained
    models used MATLAB Regression Learner hyper-parameters that are not printed (nor the 2880 training points), so these are the printed equations, not the paper's models. [REF L004 Eq. 10, 14, 15]"""
    k = rq_kernel(x_train, x_train, sigma2, alpha_k, length) + jitter * np.eye(len(np.atleast_2d(x_train)))
    ks = rq_kernel(x_new, x_train, sigma2, alpha_k, length)
    sol = np.linalg.solve(k, np.column_stack([np.asarray(f_train, float), ks.T]))
    mu = ks @ sol[:, 0]
    cov = rq_kernel(x_new, x_new, sigma2, alpha_k, length) - ks @ sol[:, 1:]
    return mu, cov


def dynamic_amplification_factor(r, xi: float):
    """Eq. 7 evaluated for the classical damped SDoF (control system): A/xst = 1/sqrt((1 - r^2)^2 + (2 xi r)^2), r = input / natural frequency.

    Eq. 7 itself only defines A/xst with xst = Po/Kmod; the closed form is the textbook steady-state result of the paper's ref. [45]. At r = 1 and xi = 0.02 it gives the 25 printed in the Fig. 18 caption. [REF L004 Eqs. 6-7, Fig. 18]"""
    r = np.asarray(r, float)
    out = 1.0 / np.sqrt((1.0 - r ** 2) ** 2 + (2.0 * xi * r) ** 2)
    return float(out) if out.ndim == 0 else out


def maxwell_linear_dynamic_amplification(r: float, kmod: float, mass: float, xi_inherent: float, c_l: float, kd: float, omega_n: float) -> float:
    """Steady-state A/xst of the SDoF with a linear (alpha = 1) Maxwell damper in parallel, base-acceleration input of Eq. 6, xst = Po/Kmod (Eq. 7).

    Derived from Eq. 2 with alpha = 1: F' = Kd (v - F/C) gives F = i w C Kd / (Kd + i w C) x in the frequency domain; the main system has Kmod and Cmod = 2 xi_inherent m omega_n.
    Units kN, mm, s (m in kN s2/mm, C in kN s/mm, K in kN/mm). Not a nonlinear-damper result (alpha < 1 has no closed form). [REF L004 Eqs. 2, 6, 7]"""
    w = r * omega_n
    k_maxwell = 1j * w * c_l * kd / (kd + 1j * w * c_l)
    denom = kmod - mass * w ** 2 + 1j * w * 2.0 * xi_inherent * mass * omega_n + k_maxwell
    return float(kmod / abs(denom))
