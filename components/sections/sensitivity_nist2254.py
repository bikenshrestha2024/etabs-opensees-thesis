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

Limitations: OAT and nominal range ignore interactions; FOSM is a linear approximation in log space. SC is undefined when y_max = 0.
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
