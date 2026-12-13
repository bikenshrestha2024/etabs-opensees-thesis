"""Tian, Lv and Dong (2026): definitions of the BiLSTM-PSO-SVR circular-brace surrogate paper that are meaningful outside the paper (L049).

[REF L049 Tian, Lv and Dong, Buildings 16(18), 3751 (2026), doi:10.3390/buildings16183751, Eqs. 1-6, Tables 2-5, Secs. 2.2, 2.6, 2.8]
[REF components/sections/verified_source_values.py (register keys tian2026.*)]
[REF docs/source/components/sections/tian_lv_dong_2026_circular_brace.py.md]

REFERENCE / BACKGROUND ONLY. The paper trains recurrent networks and an RBF support-vector regression on 1800 OpenSees curves of pin-ended
circular steel tube braces (one qualitative comparison with one test). A data-driven surrogate is not an NLTHA production input: nothing here
is imported by the building model, the brace builders or any launcher, and no brace card, default or run option changes. The values and the
epsilon-0 formula are for circular tubes; the thesis brace section type is not asserted here. They are one more published parameter set,
different from L053 and L090 (see ``steel_brace_models.py``), and must never be mixed into one brace with another source.

What carries over to the thesis (definitions only):
  * Eqs. 2-4 (R2, MSE, RMSE) and Eqs. 5-6 (Ek, Rk2, the squared Pearson correlation) as hand-checkable agreement metrics for any ETABS/OpenSees
    or simulation/surrogate comparison, units kN and kN^2 for force.
  * Preprocessing discipline: split at the level of whole response curves (never at the point level), fit the scaler on training data only,
    sliding-window count arithmetic. These matter only if a surrogate is ever built; none is planned in the thesis workflow.
  * The circular-tube slenderness and D/t arithmetic that reproduces the printed Table 3, and Eq. 1 with its printed circular-tube coefficients.
What does not carry over: the trained models (never published), the 1800-curve database (not available), the metric values of Table 4/5 (they
describe predictions of the authors' simulated data, not brace or building behaviour), and any claim about the fused hybrid curve (the paper
reports no scalar metric for it).

Units: mm for section dimensions in Table 3 style inputs, MPa for E and Fy, kN for force, dimensionless for ratios.
"""
from __future__ import annotations

import math
from typing import Iterable, List, Sequence

from components.sections import verified_source_values as vsv

_P = "tian2026."
SOURCE = "L049"
APPLICABILITY = ("REFERENCE_ONLY: data-driven surrogate trained on authors' OpenSees simulations of pin-ended circular steel tubes; "
                 "not an NLTHA production input, not project calibration, not engineering acceptance")


# ----------------------------------------------------------------------------- section arithmetic (Table 3)
def diameter_to_thickness(d_mm: float, t_mm: float) -> float:
    """D/t of a circular tube. [REF docs/source/components/sections/tian_lv_dong_2026_circular_brace.py.md]"""
    d, t = float(d_mm), float(t_mm)
    if not (math.isfinite(d) and math.isfinite(t) and d > 0 and t > 0 and 2 * t < d):
        raise ValueError("D and t must be positive and finite with 2 t < D")
    return d / t


def radius_of_gyration_mm(d_mm: float, t_mm: float) -> float:
    """r = sqrt(D^2 + (D - 2t)^2) / 4 of a circular tube, mm. Not printed in the paper; it reproduces the printed Table 3 slenderness. [REF docs/source/components/sections/tian_lv_dong_2026_circular_brace.py.md]"""
    diameter_to_thickness(d_mm, t_mm)
    d_in = float(d_mm) - 2.0 * float(t_mm)
    return math.sqrt(float(d_mm) ** 2 + d_in ** 2) / 4.0


def tube_slenderness(d_mm: float, t_mm: float, length_mm: float, k: float = 1.0) -> float:
    """kL/r of a circular tube; Table 3 lambda is reproduced with k = 1 (pin ends). [REF docs/source/components/sections/tian_lv_dong_2026_circular_brace.py.md]"""
    if not (math.isfinite(length_mm) and length_mm > 0 and math.isfinite(k) and k > 0):
        raise ValueError("length and k must be positive and finite")
    return float(k) * float(length_mm) / radius_of_gyration_mm(d_mm, t_mm)


def table3_sections() -> List[dict]:
    """The 60 printed sections (l = 3000 mm, Fy = 345 MPa) with printed D/t and lambda. [REF docs/source/components/sections/tian_lv_dong_2026_circular_brace.py.md]"""
    out = []
    for i in range(60):
        p = f"{_P}table3.{i:02d}."
        out.append(dict(D_mm=vsv.value(p + "D", "mm"), t_mm=vsv.value(p + "t", "mm"),
                        D_over_t=vsv.value(p + "D_over_t"), slenderness=vsv.value(p + "lambda"),
                        length_mm=vsv.value(_P + "database.length.0", "mm"), fy_mpa=vsv.value(_P + "database.fy.0")))
    return out


# ----------------------------------------------------------------------------- Eq. 1
def fatigue_reference_strain_circular(kl_over_r: float, d_over_t: float, e_mpa: float, fy_mpa: float) -> float:
    """Eq. 1: eps0 = 0.748 (kL/r)^-0.399 (D/t)^-0.628 (E/Fy)^0.201 for the Fatigue wrapper of circular-tube braces (dimensionless).

    Printed coefficients only. The paper cites no source and prints no validity range for Eq. 1, so no domain check is made
    and no brace in the thesis model calls this. [REF docs/source/components/sections/tian_lv_dong_2026_circular_brace.py.md]
    """
    vals = (float(kl_over_r), float(d_over_t), float(e_mpa), float(fy_mpa))
    if not all(math.isfinite(v) and v > 0 for v in vals):
        raise ValueError("kL/r, D/t, E and Fy must be positive and finite")
    g = vsv.value
    return (g(_P + "eq1.coeff") * vals[0] ** g(_P + "eq1.exp_klr") * vals[1] ** g(_P + "eq1.exp_dt")
            * (vals[2] / vals[3]) ** g(_P + "eq1.exp_efy"))


def steel02_fatigue_card() -> dict:
    """Published circular-tube Steel02 shape parameters and Fatigue m, as printed (Fy and E are inputs, not set here). [REF docs/source/components/sections/tian_lv_dong_2026_circular_brace.py.md]"""
    g = vsv.value
    d = {k: g(_P + "steel02." + k) for k in ("b", "R0", "cR1", "cR2", "a1", "a2", "a3", "a4")}
    d.update(fatigue_m=g(_P + "fatigue.m"), source=SOURCE, applicability=APPLICABILITY)
    return d


# ----------------------------------------------------------------------------- metrics (Eqs. 2-6)
def _pair(y, yhat) -> tuple:
    a = [float(v) for v in y]
    b = [float(v) for v in yhat]
    if len(a) != len(b) or not a:
        raise ValueError("y and yhat must be non-empty and of equal length")
    if not all(math.isfinite(v) for v in a + b):
        raise ValueError("y and yhat must be finite")
    return a, b


def mean_absolute_error(y: Iterable[float], yhat: Iterable[float]) -> float:
    """MAE = (1/n) sum |y_i - yhat_i| (named in Sec. 2.9, formula not printed), same unit as y. [REF docs/source/components/sections/tian_lv_dong_2026_circular_brace.py.md]"""
    a, b = _pair(y, yhat)
    return sum(abs(p - q) for p, q in zip(a, b)) / len(a)


def mean_squared_error(y: Iterable[float], yhat: Iterable[float]) -> float:
    """Eq. 3: MSE = (1/n) sum (y_i - yhat_i)^2, unit of y squared (kN^2 for force). [REF docs/source/components/sections/tian_lv_dong_2026_circular_brace.py.md]"""
    a, b = _pair(y, yhat)
    return sum((p - q) ** 2 for p, q in zip(a, b)) / len(a)


def root_mean_squared_error(y: Iterable[float], yhat: Iterable[float]) -> float:
    """Eq. 4: RMSE = sqrt(MSE), unit of y. [REF docs/source/components/sections/tian_lv_dong_2026_circular_brace.py.md]"""
    return math.sqrt(mean_squared_error(y, yhat))


def coefficient_of_determination(y: Iterable[float], yhat: Iterable[float]) -> float:
    """Eq. 2: R2 = 1 - sum (y_i - yhat_i)^2 / sum (ybar - y_i)^2 with ybar the constant mean of y. Undefined (ValueError) if y is constant. [REF docs/source/components/sections/tian_lv_dong_2026_circular_brace.py.md]"""
    a, b = _pair(y, yhat)
    ybar = sum(a) / len(a)
    sst = sum((ybar - p) ** 2 for p in a)
    if sst == 0.0:
        raise ValueError("R2 is undefined when y is constant")
    return 1.0 - sum((p - q) ** 2 for p, q in zip(a, b)) / sst


def peak_mean_squared_error_ek(y: Iterable[float], yhat: Iterable[float]) -> float:
    """Eq. 5: Ek = (1/m) sum (y_ik - yhat_ik)^2 over m samples of peak output k; same form as Eq. 3. [REF docs/source/components/sections/tian_lv_dong_2026_circular_brace.py.md]"""
    return mean_squared_error(y, yhat)


def peak_squared_correlation_rk2(y: Iterable[float], yhat: Iterable[float]) -> float:
    """Eq. 6: Rk^2 = (m sum y yhat - sum y sum yhat)^2 / [(m sum y^2 - (sum y)^2)(m sum yhat^2 - (sum yhat)^2)], the squared Pearson correlation. [REF docs/source/components/sections/tian_lv_dong_2026_circular_brace.py.md]"""
    a, b = _pair(y, yhat)
    m = len(a)
    sy, sb = sum(a), sum(b)
    num = (m * sum(p * q for p, q in zip(a, b)) - sy * sb) ** 2
    den = (m * sum(p * p for p in a) - sy ** 2) * (m * sum(q * q for q in b) - sb ** 2)
    if den == 0.0:
        raise ValueError("Rk^2 is undefined when y or yhat is constant")
    return num / den


# ----------------------------------------------------------------------------- preprocessing (Sec. 2.6)
def sliding_windows(rows: Sequence[Sequence[float]], window: int | None = None, stride: int | None = None,
                    pad_rows: int | None = None) -> List[List[List[float]]]:
    """Sec. 2.6 windows over one response history: ``pad_rows`` zero rows are prepended, then windows of ``window`` consecutive
    rows are taken with ``stride``; the window ending at step t holds rows t-window+1..t and its target is the force at t.
    Defaults are the printed 40, 1, 39, which give exactly one window per original point. Zero padding applies to the physical
    inputs; the paper says the sequence-position feature follows record order in the padding, which this helper does not model.
    [REF docs/source/components/sections/tian_lv_dong_2026_circular_brace.py.md]
    """
    w = int(vsv.value(_P + "ml.window_length")) if window is None else int(window)
    s = int(vsv.value(_P + "ml.window_stride")) if stride is None else int(stride)
    pad = int(vsv.value(_P + "ml.padding_rows")) if pad_rows is None else int(pad_rows)
    if w < 1 or s < 1 or pad < 0 or not rows:
        raise ValueError("window and stride must be >= 1, padding >= 0 and rows non-empty")
    width = len(rows[0])
    if any(len(r) != width for r in rows):
        raise ValueError("all rows must have the same number of features")
    padded = [[0.0] * width for _ in range(pad)] + [[float(v) for v in r] for r in rows]
    return [padded[i:i + w] for i in range(0, len(padded) - w + 1, s)]


def n_windows(n_points: int, window: int = 40, stride: int = 1, pad_rows: int = 39) -> int:
    """Number of windows of one history of ``n_points`` rows: floor((n + pad - window) / stride) + 1. [REF docs/source/components/sections/tian_lv_dong_2026_circular_brace.py.md]"""
    if n_points < 1 or window < 1 or stride < 1 or pad_rows < 0:
        raise ValueError("invalid window arithmetic inputs")
    total = n_points + pad_rows
    return 0 if total < window else (total - window) // stride + 1


def curve_split_counts(n_curves: int, test_fraction: float | None = None, validation_fraction_of_train: float | None = None) -> dict:
    """Curve-level split of Sec. 2.6 (8:2 train:test, then 10 percent of the training curves for validation), counts only.

    The paper prints no rounding rule or shuffle method (only the seed 42); counts are rounded half away from zero here and are
    exact for the printed 1800 curves. A point-level split is the leakage the paper avoids. [REF docs/source/components/sections/tian_lv_dong_2026_circular_brace.py.md]
    """
    tf = vsv.value(_P + "ml.test_fraction") if test_fraction is None else float(test_fraction)
    vf = vsv.value(_P + "ml.validation_fraction_of_train") if validation_fraction_of_train is None else float(validation_fraction_of_train)
    if int(n_curves) != n_curves or n_curves < 1 or not (0.0 < tf < 1.0) or not (0.0 <= vf < 1.0):
        raise ValueError("n_curves must be a positive integer and the fractions inside (0, 1)")
    n_test = int(math.floor(n_curves * tf + 0.5))
    n_train = int(n_curves) - n_test
    n_val = int(math.floor(n_train * vf + 0.5))
    return dict(test=n_test, train_total=n_train, validation=n_val, fit=n_train - n_val)


def fit_minmax(train_rows: Sequence[Sequence[float]]) -> List[tuple]:
    """Per-feature (min, max) of the TRAINING data only (MinMaxScaler fit, Sec. 2.6). [REF docs/source/components/sections/tian_lv_dong_2026_circular_brace.py.md]"""
    if not train_rows:
        raise ValueError("training data must be non-empty")
    cols = list(zip(*train_rows))
    return [(min(c), max(c)) for c in cols]


def apply_minmax(rows: Sequence[Sequence[float]], bounds: Sequence[tuple]) -> List[List[float]]:
    """Scale with the training bounds to [0, 1]; validation and test values outside the training range fall outside [0, 1] (no clipping is printed). A constant training column maps to 0. [REF docs/source/components/sections/tian_lv_dong_2026_circular_brace.py.md]"""
    out = []
    for r in rows:
        if len(r) != len(bounds):
            raise ValueError("row width differs from the fitted bounds")
        out.append([0.0 if hi == lo else (float(v) - lo) / (hi - lo) for v, (lo, hi) in zip(r, bounds)])
    return out


# ----------------------------------------------------------------------------- database arithmetic and Table 4 accessors
def database_counts() -> dict:
    """Curve counts of Sec. 2.5 rebuilt from the printed factors (60 sections, 3 lengths, 3 yield strengths, 3 protocols, 180 random). [REF docs/source/components/sections/tian_lv_dong_2026_circular_brace.py.md]"""
    g = vsv.value
    n_sec = int(g(_P + "database.sections_per_length_fy"))
    n_len = len(vsv.keys(_P + "database.length."))
    n_fy = len(vsv.keys(_P + "database.fy."))
    per_protocol = n_sec * n_len * n_fy
    cyclic = per_protocol * int(g(_P + "database.cyclic_protocols"))
    random_curves = n_sec * n_fy
    return dict(per_protocol=per_protocol, cyclic=cyclic, random=random_curves, total=cyclic + random_curves)


def table4_names() -> List[str]:
    """The 36 configuration names of Table 4 in printed order. [REF docs/source/components/sections/tian_lv_dong_2026_circular_brace.py.md]"""
    seen: List[str] = []
    for k in vsv.keys(_P + "table4."):
        n = k[len(_P + "table4."):].rsplit(".", 1)[0]
        if n not in seen:
            seen.append(n)
    return seen


def table4_metrics(name: str) -> dict:
    """MAE (kN), MSE (kN^2), RMSE (kN), R2 of one Table 4 configuration as printed; ``tBiLSTM-128n`` is the Table 5 row. [REF docs/source/components/sections/tian_lv_dong_2026_circular_brace.py.md]"""
    base = _P + ("table5." if name == "tBiLSTM-128n" else "table4.") + name + "."
    try:
        return {m: vsv.value(base + m) for m in ("mae", "mse", "rmse", "r2")}
    except KeyError:
        raise KeyError(f"unknown configuration {name!r}") from None


def rmse_from_mse_deviation(name: str) -> float:
    """Relative deviation (printed RMSE - sqrt(printed MSE)) / sqrt(printed MSE); about 1e-4 or less for every row except LSTM-2h4n (recorded discrepancy). [REF docs/source/components/sections/tian_lv_dong_2026_circular_brace.py.md]"""
    m = table4_metrics(name)
    root = math.sqrt(m["mse"])
    return (m["rmse"] - root) / root
