"""Birrell et al. (2021): Giuffre-Menegotto-Pinto (OpenSees Steel02) parameter distribution of reinforcing steel and its statistical tools (L003).

[REF L003 Birrell, Astroza, Carreno, Restrepo and Araya-Letelier, Structural Safety 90 (2021) 102062, doi:10.1016/j.strusafe.2020.102062, Eqs. 2-10, 18-20, Tables 3-9 and 12, Secs. 4-5, Appendix A]
[REF components/sections/verified_source_values.py (register keys birrell2021.*)]
[REF docs/source/components/sections/birrell_2021_gmp_steel.py.md]

REFERENCE / SENSITIVITY BACKGROUND ONLY. The proposed multivariate-normal (MVN) distribution describes the Steel02 parameters of ASTM A615 and A706
Grade 60 #4 bars, calibrated on cyclic tests of 9 mm machined coupons (6 groups, 36 datasets, three US-trained mills). It is NOT a calibration of
the Nepali Fe500 / Fe500D reinforcement of this thesis, the paper has no ground-motion, record-selection or code-spectrum content, and the thesis
NLTHA is deterministic (8 matched records, NBC 105:2025, Soil C). Nothing here is imported by the building model, a material card or a launcher; no
default, Steel02 card or run option changes (a test asserts this). The values sit next to Carreno et al. 2020 Table 12 (``carreno.*``, L091), they
are never merged with it into one component (single-source rule).

What carries over to the thesis (definitions and tools only):
  * Eqs. 2-8: the normalized Giuffre-Menegotto-Pinto stress law, the curvature parameter R(xi) and the isotropic-hardening asymptote shift, written
    as hand-checkable functions (units: stress in MPa, strain dimensionless).
  * Eq. 10 RRMSE (agreement metric), Eq. 9 input-output correlation, Eqs. 18-20 and Janon's estimator for Sobol indices and the N = n (k + 2) cost,
    the Vats minimum effective sample size, and Sigma = sigma C sigma^T for correlated sampling. They are generic and can support a sensitivity
    study of a Steel02 card, if one is ever requested.
  * The published spread of the parameters as a bound on how much a US Grade 60 Steel02 card varies between mills (Tables 6, 9).
What does not carry over: the numerical means for Fe500 / Fe500D bars, unmachined (nominal-area) bars (the paper says E of machined coupons is
anticipated to be slightly high for nominal areas), any buckling or low-cycle-fatigue effect (L/D = 2 prevents buckling), and the probabilistic
sampling itself (no thesis run samples Steel02 parameters).

Units: MPa for stress and modulus, dimensionless for strain, ratios, percent as printed (suffix _pct).
"""
from __future__ import annotations

import math
from typing import Dict, List, Sequence, Tuple

import numpy as np

from components.sections import verified_source_values as vsv

SOURCE = "L003"
_P = "birrell2021."
APPLICABILITY = ("REFERENCE_ONLY: US ASTM A615 / A706 Grade 60 machined-coupon posterior; not Fe500 / Fe500D, not applied to the building model, "
                 "no ground-motion content, not NLTHA or engineering acceptance")
PARAMETERS: Tuple[str, ...] = ("Fy", "E", "b", "cR1", "cR2", "a1", "a3")
GRADES: Tuple[str, ...] = ("A615", "A706")


# ----------------------------------------------------------------------------- Eqs. 2-8 constitutive law
def normalized_strain(eps: float, eps_r: float, eps_0: float) -> float:
    """Eq. (3): eps* = (eps - eps_r) / (eps_0 - eps_r). [REF docs/source/components/sections/birrell_2021_gmp_steel.py.md]"""
    if eps_0 == eps_r:
        raise ValueError("eps_0 and eps_r must differ")
    return (float(eps) - float(eps_r)) / (float(eps_0) - float(eps_r))


def normalized_stress(sigma: float, sigma_r: float, sigma_0: float) -> float:
    """Eq. (4): sigma* = (sigma - sigma_r) / (sigma_0 - sigma_r). [REF docs/source/components/sections/birrell_2021_gmp_steel.py.md]"""
    if sigma_0 == sigma_r:
        raise ValueError("sigma_0 and sigma_r must differ")
    return (float(sigma) - float(sigma_r)) / (float(sigma_0) - float(sigma_r))


def gmp_normalized_stress(eps_star: float, b: float, r: float) -> float:
    """Eq. (2): sigma* = (b + (1 - b) / (1 + |eps*|^R)^(1/R)) eps*. [REF docs/source/components/sections/birrell_2021_gmp_steel.py.md]

    The printed text layer drops the exponent placement; the typeset equation (page image, p. 3) has the exponent 1/R on the bracket.
    """
    if not (0.0 <= b < 1.0) or r <= 0.0:
        raise ValueError("need 0 <= b < 1 and R > 0")
    e = float(eps_star)
    return (b + (1.0 - b) / (1.0 + abs(e) ** r) ** (1.0 / r)) * e


def plastic_range_xi(eps_p: float, eps_0: float, eps_y: float) -> float:
    """Eq. (6): xi = |(eps_p - eps_0) / eps_y|. [REF docs/source/components/sections/birrell_2021_gmp_steel.py.md]"""
    if eps_y <= 0.0:
        raise ValueError("eps_y = Fy / E must be positive")
    return abs((float(eps_p) - float(eps_0)) / float(eps_y))


def bauschinger_curvature(xi: float, r0: float, cr1: float, cr2: float) -> float:
    """Eq. (5): R(xi) = R0 (1 - cR1 xi / (cR2 + xi)); the paper requires R(xi) > 0. [REF docs/source/components/sections/birrell_2021_gmp_steel.py.md]"""
    if xi < 0.0 or cr2 + xi <= 0.0:
        raise ValueError("xi must be non-negative and cR2 + xi positive")
    r = float(r0) * (1.0 - float(cr1) * float(xi) / (float(cr2) + float(xi)))
    if r <= 0.0:
        raise ValueError("R(xi) must be positive (Eq. 5 requires > 0)")
    return r


def asymptote_shift_tension(fy: float, a3: float, a4: float, d_eps_p: float, eps_y: float) -> float:
    """Eq. (7): F_sh^t = Fy (a3 / a4^0.8) (d_eps_p / (2 eps_y))^0.8, same unit as Fy. [REF docs/source/components/sections/birrell_2021_gmp_steel.py.md]"""
    return _shift(fy, a3, a4, d_eps_p, eps_y)


def asymptote_shift_compression(fy: float, a1: float, a2: float, d_eps_p: float, eps_y: float) -> float:
    """Eq. (8): F_sh^c = Fy (a1 / a2^0.8) (d_eps_p / (2 eps_y))^0.8, same unit as Fy. [REF docs/source/components/sections/birrell_2021_gmp_steel.py.md]"""
    return _shift(fy, a1, a2, d_eps_p, eps_y)


def _shift(fy: float, a_num: float, a_den: float, d_eps_p: float, eps_y: float) -> float:
    if fy <= 0.0 or a_den <= 0.0 or eps_y <= 0.0 or d_eps_p < 0.0:
        raise ValueError("need Fy > 0, a_den > 0, eps_y > 0 and d_eps_p >= 0")
    exponent = vsv.value(_P + "model.shift_exponent")
    return float(fy) * float(a_num) / float(a_den) ** exponent * (float(d_eps_p) / (2.0 * float(eps_y))) ** exponent


# ----------------------------------------------------------------------------- Eq. 10 and Eq. 9 statistics
def rrmse_percent(observed: Sequence[float], modelled: Sequence[float]) -> float:
    """Eq. (10): RRMSE(%) = 100 sqrt(mean((y_obs - y_mod)^2)) / sqrt(mean(y_obs^2)). [REF docs/source/components/sections/birrell_2021_gmp_steel.py.md]"""
    obs, mod = np.asarray(observed, dtype=float), np.asarray(modelled, dtype=float)
    if obs.ndim != 1 or obs.shape != mod.shape or obs.size == 0:
        raise ValueError("observed and modelled must be equal-length non-empty 1-D sequences")
    denom = math.sqrt(float(np.mean(obs ** 2)))
    if denom == 0.0:
        raise ValueError("observed response is identically zero")
    return 100.0 * math.sqrt(float(np.mean((obs - mod) ** 2))) / denom


def io_correlation(x: Sequence[float], y: Sequence[float]) -> float:
    """Eq. (9): rho = E[(x - mu_x)(y - mu_y)] / (sigma_x sigma_y) over Monte Carlo samples (population moments). [REF docs/source/components/sections/birrell_2021_gmp_steel.py.md]"""
    xa, ya = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    if xa.ndim != 1 or xa.shape != ya.shape or xa.size < 2:
        raise ValueError("x and y must be equal-length 1-D sequences of at least two samples")
    sx, sy = float(np.std(xa)), float(np.std(ya))
    if sx == 0.0 or sy == 0.0:
        raise ValueError("zero variance: correlation undefined")
    return float(np.mean((xa - xa.mean()) * (ya - ya.mean())) / (sx * sy))


# ----------------------------------------------------------------------------- Appendix A Sobol indices
def sobol_evaluation_count(n_samples: int, n_parameters: int) -> int:
    """N = n (k + 2) model evaluations for first and total order Sobol indices (Sec. 4.3). [REF docs/source/components/sections/birrell_2021_gmp_steel.py.md]"""
    if n_samples < 1 or n_parameters < 1:
        raise ValueError("n_samples and n_parameters must be positive")
    return int(n_samples) * (int(n_parameters) + 2)


def janon_estimator(y: Sequence[float], y_p: Sequence[float]) -> float:
    """Eq. (19): Janon's estimator T_N^p of S_p = Cov[Y, Y^p] / Var[Y] (Eq. 18). [REF docs/source/components/sections/birrell_2021_gmp_steel.py.md]

    ``y_p`` is the response with the parameters in the set p kept and the others redrawn independently.
    """
    a, b = np.asarray(y, dtype=float), np.asarray(y_p, dtype=float)
    if a.ndim != 1 or a.shape != b.shape or a.size < 2:
        raise ValueError("y and y_p must be equal-length 1-D sequences of at least two samples")
    mid = float(np.mean((a + b) / 2.0))
    num = float(np.mean(a * b)) - mid ** 2
    den = float(np.mean((a ** 2 + b ** 2) / 2.0)) - mid ** 2
    if den == 0.0:
        raise ValueError("response variance is zero")
    return num / den


def sobol_total_index(index_of_complement: float) -> float:
    """Eq. (20): S_i^T = 1 - S_~i, with S_~i from ``janon_estimator`` for the set of all other parameters. [REF docs/source/components/sections/birrell_2021_gmp_steel.py.md]"""
    return 1.0 - float(index_of_complement)


# ----------------------------------------------------------------------------- Bayesian run-length rule (Sec. 5.2, Vats et al.)
def vats_min_ess(n_parameters: int, chi2_quantile: float, relative_precision: float) -> float:
    """Minimum multivariate ESS = 2^(2/p) pi / (p Gamma(p/2))^(2/p) chi2_{1-alpha,p} / eps^2 (formula of Vats et al., used but not printed in the paper). [REF docs/source/components/sections/birrell_2021_gmp_steel.py.md]

    For p = 7, chi2 quantile 18.4753 (confidence 0.99) and eps = 0.1 this is 2879.2, which the paper rounds to 2880. The chi-square quantile is an argument so that no statistics library is imported here.
    """
    p = int(n_parameters)
    if p < 1 or chi2_quantile <= 0.0 or relative_precision <= 0.0:
        raise ValueError("need p >= 1, chi2_quantile > 0 and relative_precision > 0")
    return 2.0 ** (2.0 / p) * math.pi / (p * math.gamma(p / 2.0)) ** (2.0 / p) * float(chi2_quantile) / float(relative_precision) ** 2


def chain_sample_count(n_chains: int, samples_per_chain: int, burn_in: int) -> int:
    """Combined posterior samples n_chains (samples_per_chain - burn_in), printed 3 x (17000 - 2000) = 45000. [REF docs/source/components/sections/birrell_2021_gmp_steel.py.md]"""
    if n_chains < 1 or burn_in < 0 or samples_per_chain <= burn_in:
        raise ValueError("need n_chains >= 1 and samples_per_chain > burn_in >= 0")
    return int(n_chains) * (int(samples_per_chain) - int(burn_in))


# ----------------------------------------------------------------------------- Tables 3, 4, 9: stored distributions
def _grade(grade: str) -> str:
    if grade not in GRADES:
        raise ValueError(f"grade must be one of {GRADES}")
    return grade


def table9_mean(parameter: str, grade: str) -> float:
    """Table 9 proposed MVN mean (Fy and E in MPa, others dimensionless); E is 206 GPa as printed under an MPa header. [REF docs/source/components/sections/birrell_2021_gmp_steel.py.md]"""
    if parameter not in PARAMETERS:
        raise ValueError(f"parameter must be one of {PARAMETERS}")
    return vsv.value(f"{_P}table9.{_grade(grade)}.{parameter}.mean")


def table9_cov(parameter: str, grade: str) -> float:
    """Table 9 proposed MVN coefficient of variation as a fraction (printed in percent). [REF docs/source/components/sections/birrell_2021_gmp_steel.py.md]"""
    if parameter not in PARAMETERS:
        raise ValueError(f"parameter must be one of {PARAMETERS}")
    return vsv.value(f"{_P}table9.{_grade(grade)}.{parameter}.cov_pct") / 100.0


def table9_correlation_matrix() -> np.ndarray:
    """The 7 x 7 symmetric correlation matrix of Table 9 in the order Fy, E, b, cR1, cR2, a1, a3. [REF docs/source/components/sections/birrell_2021_gmp_steel.py.md]"""
    n = len(PARAMETERS)
    c = np.eye(n)
    for i in range(n):
        for j in range(i + 1, n):
            c[i, j] = c[j, i] = vsv.value(f"{_P}table9.corr.{PARAMETERS[i]}_{PARAMETERS[j]}")
    return c


def covariance_from_correlation(sigma: Sequence[float], correlation: Sequence[Sequence[float]]) -> np.ndarray:
    """Sec. 5.3: Sigma = sigma C sigma^T with sigma the vector of standard deviations, i.e. Sigma_ij = sigma_i C_ij sigma_j. [REF docs/source/components/sections/birrell_2021_gmp_steel.py.md]"""
    s = np.asarray(sigma, dtype=float)
    c = np.asarray(correlation, dtype=float)
    if s.ndim != 1 or c.shape != (s.size, s.size) or not np.allclose(c, c.T) or np.any(s < 0.0):
        raise ValueError("sigma must be non-negative 1-D and correlation a symmetric matching square matrix")
    return np.outer(s, s) * c


def proposed_mvn(grade: str) -> Dict[str, object]:
    """Mean vector, standard deviations and covariance of the proposed Table 9 MVN for one grade (order ``PARAMETERS``; Fy, E in MPa). [REF docs/source/components/sections/birrell_2021_gmp_steel.py.md]"""
    mean = np.array([table9_mean(p, grade) for p in PARAMETERS])
    sd = mean * np.array([table9_cov(p, grade) for p in PARAMETERS])
    return {"parameters": PARAMETERS, "mean": mean, "std": sd, "covariance": covariance_from_correlation(sd, table9_correlation_matrix())}


def probability_negative(mean: float, cov: float) -> float:
    """P(X < 0) of a normal variable with the given mean and coefficient of variation: Phi(-1 / cov). The Table 9 MVN is normal, so a3 with c.o.v. 51 percent has a 2.5 percent chance of a negative draw; the paper does not say how this is handled. [REF docs/source/components/sections/birrell_2021_gmp_steel.py.md]"""
    if mean <= 0.0 or cov <= 0.0:
        raise ValueError("mean and cov must be positive")
    return 0.5 * math.erfc(1.0 / (cov * math.sqrt(2.0)))


def sample_proposed_mvn(grade: str, n: int, seed: int = 0, correlated: bool = True) -> np.ndarray:
    """Draw ``n`` parameter sets (columns ``PARAMETERS``) from the Table 9 MVN, optionally ignoring the correlations; no truncation (the paper prints none). [REF docs/source/components/sections/birrell_2021_gmp_steel.py.md]"""
    if n < 1:
        raise ValueError("n must be positive")
    d = proposed_mvn(grade)
    cov = d["covariance"] if correlated else np.diag(np.diag(d["covariance"]))
    return np.random.default_rng(seed).multivariate_normal(d["mean"], cov, size=int(n))


def reference_us_grade60_mean_set(grade: str) -> Dict[str, float]:
    """Steel02 parameters at the Table 9 means (Fy, E in MPa) with R0 = 20, a2 = a4 = 1 as fixed in the paper. REFERENCE ONLY, US Grade 60 machined coupons, not a project card. [REF docs/source/components/sections/birrell_2021_gmp_steel.py.md]"""
    card = {p: table9_mean(p, grade) for p in PARAMETERS}
    card["R0"] = vsv.value(_P + "model.R0_fixed")
    card["a2"] = vsv.value(_P + "model.a2_fixed")
    card["a4"] = vsv.value(_P + "model.a4_fixed")
    return card


def table12_rrmse(coupon: str, correlated: bool = True) -> float:
    """Table 12 RRMSE (percent) of the proposed MVN for one coupon label such as 'C67' or 'A74'. [REF docs/source/components/sections/birrell_2021_gmp_steel.py.md]"""
    return vsv.value(f"{_P}table12.{coupon}." + ("proposed" if correlated else "uncorrelated"))


def table6_group_means(parameter: str) -> List[float]:
    """Table 6 group means of one parameter in the order A6, B6, C6, A7, B7, C7. [REF docs/source/components/sections/birrell_2021_gmp_steel.py.md]"""
    return [vsv.value(f"{_P}table6.{g}.{parameter}.mean") for g in ("A6", "B6", "C6", "A7", "B7", "C7")]
