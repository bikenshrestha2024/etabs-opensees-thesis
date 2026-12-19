"""Sensitivity-analysis measures reviewed in NIST TN 2254 (2023): OAT, nominal range, local sensitivity, RDR, importance index, log-domain FOSM.

[REF L100 NIST Technical Note 2254 (July 2023), Sec. 2.1.1-2.1.4 and 2.2.1-2.2.4, Eqs. 2, 4-9]
[REF components/sections/verified_source_values.py (register keys nist2254.*)]
[REF docs/source/components/sections/sensitivity_nist2254.py.md]

Analysis helpers for the thesis' parametric/sensitivity studies; they take any callable model, so they can wrap a surrogate or a cheap elastic run. They do NOT
choose parameter ranges or COVs: published COVs (Haselton, Segura as summarised by NIST) are secondary there and are not stored as register values.

  Eq. 2  SC = (y_max - y_min)/y_max                                  nominal-range sensitivity
  Eq. 4  alpha_ij = (dy_i/y_i)/(dx_j/x_j)                            normalised local sensitivity (finite difference here)
  Eq. 5  RDR = COV_QoI / COV_input
  Eq. 6  II = s_X^2 / s_Y^2                                          importance index (variance of the parameter over variance of the output)
  Eq. 7-9  FOSM on lnY: mu_lnY ~ g(mu_lnX); sigma_lnY^2 ~ sum_i sum_j (dg/dlnx_i)(dg/dlnx_j) rho_ij sigma_i sigma_j; dg/dlnx_i ~ (lnY+ - lnY-)/(2 sigma_lnXi)

Further printed measures (added after the full read): Eq. 1 swing weight, Eq. 3 DLOR, second and third importance factors (Sec. 2.1.1), Eqs. 10-12
mutual information index, Eq. 13 Pearson r (standard form; the printed denominator is typographically garbled), Spearman rho (Sec. 2.2.9), Eq. 14 partial
correlation, Eqs. 16-19 segmented-distribution statistics, Eq. 22 input-output correlation, Algorithm 1 deterministic swings (lines 7 and 8) and the
2N + 1 run count of an OAT Tornado study (Secs. 3.10, 3.21).

Limitations: OAT and nominal range ignore interactions; FOSM is a linear approximation in log space. SC is undefined when y_max = 0.
Eq. 17 does not state the points of the sum; the pooled sample values are used here (MODEL_ASSUMPTION_NOT_IN_SOURCE). Eqs. 18-19 assume no ties, as printed.
Eq. 19 defines U1_i = |X1_i - mean(X1)| but not the set the ranks are taken in; ranks among the pooled U of both samples (Conover's
squared-ranks test) are used here (MODEL_ASSUMPTION_NOT_IN_SOURCE).
"""
from __future__ import annotations

import math
from typing import Callable, Sequence

import numpy as np

from components.sections import verified_source_values as vsv


def oat_cases(base: Sequence[float], mode: str = "pct", stds: Sequence[float] | None = None) -> list:
    """One-at-a-time cases: (index, low_input_vector, high_input_vector) with +-20 percent of the base ("pct") or +-1 STD ("std", needs ``stds``). [REF L100 NIST TN 2254 (Sec. 2, Eqs. 2, 4-9); docs/source/components/sections/sensitivity_nist2254.py.md]"""
    base = [float(b) for b in base]
    out = []
    for i, b in enumerate(base):
        if mode == "pct":
            d = vsv.value("nist2254.oat.pct") * abs(b)
        elif mode == "std":
            if stds is None:
                raise ValueError("stds required for mode 'std'")
            d = vsv.value("nist2254.oat.std_multiple") * float(stds[i])
        else:
            raise ValueError("mode must be 'pct' or 'std'")
        lo, hi = list(base), list(base)
        lo[i], hi[i] = b - d, b + d
        out.append((i, lo, hi))
    return out


def oat_responses(model: Callable[[Sequence[float]], float], base: Sequence[float], mode: str = "pct", stds: Sequence[float] | None = None) -> list:
    """(index, y_low, y_high) for each OAT case. [REF L100 NIST TN 2254 (Sec. 2, Eqs. 2, 4-9); docs/source/components/sections/sensitivity_nist2254.py.md]"""
    return [(i, float(model(lo)), float(model(hi))) for i, lo, hi in oat_cases(base, mode, stds)]


def nominal_range_sensitivity(y_min: float, y_max: float) -> float:
    """Eq. 2: SC = (y_max - y_min)/y_max. [REF L100 NIST TN 2254 (Sec. 2, Eqs. 2, 4-9); docs/source/components/sections/sensitivity_nist2254.py.md]"""
    if y_max == 0:
        raise ZeroDivisionError("y_max is zero")
    return (float(y_max) - float(y_min)) / float(y_max)


def normalized_local_sensitivity(y_plus: float, y_minus: float, y0: float, x_plus: float, x_minus: float, x0: float) -> float:
    """Eq. 4 by central difference: ((y+ - y-)/y0) / ((x+ - x-)/x0). [REF L100 NIST TN 2254 (Sec. 2, Eqs. 2, 4-9); docs/source/components/sections/sensitivity_nist2254.py.md]"""
    if y0 == 0 or x_plus == x_minus:
        raise ZeroDivisionError("y0 is zero or the input does not change")
    return ((y_plus - y_minus) / y0) / ((x_plus - x_minus) / x0)


def relative_deviation_ratio(cov_qoi: float, cov_input: float) -> float:
    """Eq. 5: RDR = COV_QoI / COV_input. [REF L100 NIST TN 2254 (Sec. 2, Eqs. 2, 4-9); docs/source/components/sections/sensitivity_nist2254.py.md]"""
    if cov_input == 0:
        raise ZeroDivisionError("input COV is zero")
    return float(cov_qoi) / float(cov_input)


def importance_index(x_samples: Sequence[float], y_samples: Sequence[float], log_transform: bool = False) -> float:
    """Eq. 6: II = s_X^2 / s_Y^2 (sample variances; ``log_transform`` for simple multiplicative models, as NIST states). [REF L100 NIST TN 2254 (Sec. 2, Eqs. 2, 4-9); docs/source/components/sections/sensitivity_nist2254.py.md]"""
    x = np.asarray(x_samples, dtype=float)
    y = np.asarray(y_samples, dtype=float)
    if log_transform:
        x, y = np.log(x), np.log(y)
    sy = float(np.var(y, ddof=1))
    if sy == 0:
        raise ZeroDivisionError("output variance is zero")
    return float(np.var(x, ddof=1)) / sy


def uniform_bounds(mean: float, sigma: float) -> tuple:
    """Bounds mean +- sqrt(3) sigma of a uniform distribution with that standard deviation. [REF L100 NIST TN 2254 (Sec. 2, Eqs. 2, 4-9); docs/source/components/sections/sensitivity_nist2254.py.md]"""
    h = vsv.value("nist2254.uniform.halfwidth_in_sigma") * float(sigma)
    return float(mean) - h, float(mean) + h


def importance_factor_points(base: float, sigma: float) -> tuple:
    """Five-point OAT of the importance factors: mean, +-2 STD and +-4 STD. [REF L100 NIST TN 2254 (Sec. 2, Eqs. 2, 4-9); docs/source/components/sections/sensitivity_nist2254.py.md]"""
    s2, s4 = vsv.value("nist2254.importance.five_point_std_inner"), vsv.value("nist2254.importance.five_point_std_outer")
    return tuple(base + m * sigma for m in (-s4, -s2, 0.0, s2, s4))


def first_importance_factor(y_plus2: float, y_minus2: float, x_plus2: float, x_minus2: float, sigma_x: float) -> float:
    """First importance factor: parameter uncertainty (2 STD) times sensitivity (change in output / change in input) from the +-2 STD runs. [REF L100 NIST TN 2254 (Sec. 2, Eqs. 2, 4-9); docs/source/components/sections/sensitivity_nist2254.py.md]"""
    sens = (y_plus2 - y_minus2) / (x_plus2 - x_minus2)
    return vsv.value("nist2254.importance.uncertainty_std") * float(sigma_x) * sens


def fosm_log(model_ln: Callable[[np.ndarray], float], mu_ln_x: Sequence[float], sigma_ln_x: Sequence[float], corr: np.ndarray | None = None) -> tuple:
    """Eqs. 7-9: returns (mu_lnY, sigma_lnY, gradient) with the gradient taken by +-1 sigma central differences in ln x.

    ``model_ln`` maps the vector of ln x to ln Y. ``corr`` is the correlation matrix of ln X (identity if None).
     [REF L100 NIST TN 2254 (Sec. 2, Eqs. 2, 4-9); docs/source/components/sections/sensitivity_nist2254.py.md]"""
    mu = np.asarray(mu_ln_x, dtype=float)
    sg = np.asarray(sigma_ln_x, dtype=float)
    n = len(mu)
    grad = np.zeros(n)
    for i in range(n):
        up, dn = mu.copy(), mu.copy()
        up[i] += sg[i]
        dn[i] -= sg[i]
        grad[i] = (model_ln(up) - model_ln(dn)) / (2.0 * sg[i])
    rho = np.eye(n) if corr is None else np.asarray(corr, dtype=float)
    var = float((grad * sg) @ rho @ (grad * sg))
    return float(model_ln(mu)), math.sqrt(max(var, 0.0)), grad


def swing_weight(model: Callable[[Sequence[float]], float], base: Sequence[float], i: int, delta: float) -> float:
    """Eq. 1: Delta_i y = g(x_i + Delta x_i, x0_~i) - g(x0), one input changed by ``delta`` (signed).  [REF L100 NIST TN 2254 (Eqs. 1, 3, 10-19, 22; Algorithm 1); docs/source/components/sections/sensitivity_nist2254.py.md]"""
    x = [float(b) for b in base]
    y0 = float(model(x))
    x[i] += float(delta)
    return float(model(x)) - y0


def dlor(p_event_changed: float, p_event_base: float) -> float:
    """Eq. 3: log[P(E|Dx)/P(not E|Dx)] - log[P(E|x)/P(not E|x)] (natural log).  [REF L100 NIST TN 2254 (Eqs. 1, 3, 10-19, 22; Algorithm 1); docs/source/components/sections/sensitivity_nist2254.py.md]"""
    for q in (p_event_changed, p_event_base):
        if not 0.0 < q < 1.0:
            raise ValueError("probabilities must lie strictly between 0 and 1")
    return math.log(p_event_changed / (1.0 - p_event_changed)) - math.log(p_event_base / (1.0 - p_event_base))


def second_importance_factor(outputs: Sequence[float]) -> float:
    """Second importance factor (Sec. 2.1.1): positive difference of the maximum and minimum output of the five-point OAT.  [REF L100 NIST TN 2254 (Eqs. 1, 3, 10-19, 22; Algorithm 1); docs/source/components/sections/sensitivity_nist2254.py.md]"""
    y = np.asarray(outputs, dtype=float)
    return float(y.max() - y.min())


def third_importance_factor(outputs: Sequence[float]) -> float:
    """Third importance factor (Sec. 2.1.1): output sample variance of the five-point OAT (ddof = 1).  [REF L100 NIST TN 2254 (Eqs. 1, 3, 10-19, 22; Algorithm 1); docs/source/components/sections/sensitivity_nist2254.py.md]"""
    return float(np.var(np.asarray(outputs, dtype=float), ddof=1))


def oat_run_count(n_variables: int) -> int:
    """Number of model runs of an OAT Tornado study with a lower and an upper bound per variable plus the reference: 2N + 1 (Secs. 3.10, 3.21).  [REF L100 NIST TN 2254 (Eqs. 1, 3, 10-19, 22; Algorithm 1); docs/source/components/sections/sensitivity_nist2254.py.md]"""
    return int(vsv.value("nist2254.oat.runs_per_variable")) * int(n_variables) + int(vsv.value("nist2254.oat.reference_runs"))


def pearson_r(x: Sequence[float], y: Sequence[float]) -> float:
    """Eq. 13 (and Eq. 22, which is the same coefficient): sum((x - xbar)(y - ybar)) / [sum((x - xbar)^2) sum((y - ybar)^2)]^(1/2).  [REF L100 NIST TN 2254 (Eqs. 1, 3, 10-19, 22; Algorithm 1); docs/source/components/sections/sensitivity_nist2254.py.md]"""
    x = np.asarray(x, dtype=float) - np.mean(x)
    y = np.asarray(y, dtype=float) - np.mean(y)
    den = math.sqrt(float(np.sum(x * x) * np.sum(y * y)))
    if den == 0.0:
        raise ZeroDivisionError("zero variance")
    return float(np.sum(x * y)) / den


def io_correlation(x: Sequence[float], y: Sequence[float]) -> float:
    """Eq. 22: rho_I-O = E[(X_i - mu_i)(Y - mu_Y)]/(sigma_i sigma_Y); identical to Eq. 13, delegated.  [REF L100 NIST TN 2254 (Eqs. 1, 3, 10-19, 22; Algorithm 1); docs/source/components/sections/sensitivity_nist2254.py.md]"""
    return pearson_r(x, y)


def _ranks(v: np.ndarray) -> np.ndarray:
    order = np.argsort(v, kind="mergesort")
    r = np.empty(len(v))
    r[order] = np.arange(1, len(v) + 1)
    return r


def spearman_rho(x: Sequence[float], y: Sequence[float]) -> float:
    """Sec. 2.2.9: Eq. 13 applied to the ranks (no ties assumed).  [REF L100 NIST TN 2254 (Eqs. 1, 3, 10-19, 22; Algorithm 1); docs/source/components/sections/sensitivity_nist2254.py.md]"""
    return pearson_r(_ranks(np.asarray(x, dtype=float)), _ranks(np.asarray(y, dtype=float)))


def partial_correlation(r_x1y: float, r_x1x2: float, r_x2y: float) -> float:
    """Eq. 14: r_(x1,y)|x2 = (r_x1y - r_x1x2 r_x2y) / [(1 - r_x1x2^2)(1 - r_x2y^2)]^(1/2).  [REF L100 NIST TN 2254 (Eqs. 1, 3, 10-19, 22; Algorithm 1); docs/source/components/sections/sensitivity_nist2254.py.md]"""
    return (r_x1y - r_x1x2 * r_x2y) / math.sqrt((1.0 - r_x1x2 ** 2) * (1.0 - r_x2y ** 2))


def _ecdf(sample: np.ndarray, pts: np.ndarray) -> np.ndarray:
    s = np.sort(sample)
    return np.searchsorted(s, pts, side="right") / len(s)


def smirnov_statistic(s1: Sequence[float], s2: Sequence[float]) -> float:
    """Eq. 16: T = max |eCDF2(x) - eCDF1(x)| over the pooled sample values.  [REF L100 NIST TN 2254 (Eqs. 1, 3, 10-19, 22; Algorithm 1); docs/source/components/sections/sensitivity_nist2254.py.md]"""
    a, b = np.asarray(s1, dtype=float), np.asarray(s2, dtype=float)
    pts = np.concatenate([a, b])
    return float(np.max(np.abs(_ecdf(b, pts) - _ecdf(a, pts))))


def cramer_von_mises_statistic(s1: Sequence[float], s2: Sequence[float]) -> float:
    """Eq. 17: T = n1 n2/(n1 + n2)^2 sum [eCDF2(x) - eCDF1(x)]^2, sum over the pooled sample values (not stated in the source).  [REF L100 NIST TN 2254 (Eqs. 1, 3, 10-19, 22; Algorithm 1); docs/source/components/sections/sensitivity_nist2254.py.md]"""
    a, b = np.asarray(s1, dtype=float), np.asarray(s2, dtype=float)
    pts = np.concatenate([a, b])
    n1, n2 = len(a), len(b)
    return n1 * n2 / (n1 + n2) ** 2 * float(np.sum((_ecdf(b, pts) - _ecdf(a, pts)) ** 2))


def mann_whitney_rank_sum(x1: Sequence[float], x2: Sequence[float]) -> float:
    """Eq. 18: T = sum of the ranks of the X1 values in the pooled ordering (no ties).  [REF L100 NIST TN 2254 (Eqs. 1, 3, 10-19, 22; Algorithm 1); docs/source/components/sections/sensitivity_nist2254.py.md]"""
    a = np.asarray(x1, dtype=float)
    r = _ranks(np.concatenate([a, np.asarray(x2, dtype=float)]))
    return float(np.sum(r[: len(a)]))


def squared_ranks_statistic(x1: Sequence[float], x2: Sequence[float]) -> float:
    """Eq. 19: T = sum [Rank(U1_i)]^2 with U1_i = |X1_i - mean(X1)|, ranks among the pooled U of both samples (no ties; the pooling is MODEL_ASSUMPTION_NOT_IN_SOURCE, the print does not state it).  [REF L100 NIST TN 2254 (Eqs. 1, 3, 10-19, 22; Algorithm 1); docs/source/components/sections/sensitivity_nist2254.py.md]"""
    a, b = np.asarray(x1, dtype=float), np.asarray(x2, dtype=float)
    u = np.concatenate([np.abs(a - a.mean()), np.abs(b - b.mean())])
    r = _ranks(u)
    return float(np.sum(r[: len(a)] ** 2))


def mutual_information_index(p_x: Sequence[float], p_y_given_x: np.ndarray, base: float = 2.0) -> float:
    """Eqs. 10-12: alpha_xy = I_xy / I_yy with I_xy = sum_x sum_y P_x P_y|x log(P_y|x / P_y), I_yy = sum_y P_y log(1/P_y), log base ``base``
    (n = 2 for a binary QoI, as printed). ``p_y_given_x`` has one row per x value.  [REF L100 NIST TN 2254 (Eqs. 1, 3, 10-19, 22; Algorithm 1); docs/source/components/sections/sensitivity_nist2254.py.md]"""
    px = np.asarray(p_x, dtype=float)
    pyx = np.asarray(p_y_given_x, dtype=float)
    py = px @ pyx
    lg = lambda v: np.log(v) / math.log(base)
    with np.errstate(divide="ignore", invalid="ignore"):
        ixy = float(np.nansum(px[:, None] * pyx * np.where(pyx > 0, lg(pyx / py[None, :]), 0.0)))
    iyy = float(np.sum(np.where(py > 0, py * lg(1.0 / np.where(py > 0, py, 1.0)), 0.0)))
    if iyy == 0.0:
        raise ZeroDivisionError("output has no uncertainty")
    return ixy / iyy


def tornado_swings(theta_ref: float, theta_min: float, theta_max: float) -> tuple:
    """Algorithm 1, deterministic procedure: line 7 |T_max/T_ref| + |T_min/T_ref| (printed comment: normalised responses, centred at one) and
    line 8 |(T_max - T_ref)/T_ref| + |(T_min - T_ref)/T_ref| (error-based, centred at zero), as printed.  [REF L100 NIST TN 2254 (Eqs. 1, 3, 10-19, 22; Algorithm 1); docs/source/components/sections/sensitivity_nist2254.py.md]"""
    if theta_ref == 0:
        raise ZeroDivisionError("reference response is zero")
    line7 = abs(theta_max / theta_ref) + abs(theta_min / theta_ref)
    line8 = abs((theta_max - theta_ref) / theta_ref) + abs((theta_min - theta_ref) / theta_ref)
    return line7, line8
