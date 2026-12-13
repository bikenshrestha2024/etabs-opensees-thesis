"""Concrete stress-strain basis of Chang and Mander (1994), the source of the OpenSees Concrete07 and ConcreteCM family, for comparison only.

Covers the monotonic Tsai-form curve for unconfined concrete (Eqs. 3-17, 3-42 to 3-45, 3-128), tensile strength (Eqs. 3-83 to 3-85), the Vecchio-Collins Model B
softening factor (Eq. 3-89) and the confinement strength relations (Eqs. 3-47, 3-73 to 3-81). The scanned report was read through OCR: values are those
the OCR returned clearly and that reproduce independently (psi and MPa forms agree); the dynamic factor (Eq. 3-90) and the cyclic compression and tension unloading regression (Eqs. 3-150 to 3-169) are added below; the rule-by-rule state machine of Sec. 3.9 and the remaining chapters are not.
Nothing here is applied to the building model. [REF L060 Chang and Mander 1994, NCEER-94-0006]
"""
from __future__ import annotations

import math

from . import verified_source_values as _v

_PSI_PER_MPA = 145.0377


def _k(name: str) -> float:
    return _v.value("chang_mander1994." + name)


def initial_modulus(fc_mpa: float) -> float:
    """Ec = 8200 f'c^0.375 (MPa). [REF L060 Eq. 3-43]"""
    return _k("unconfined.Ec_coeff_mpa") * fc_mpa ** _k("unconfined.Ec_exponent")


def secant_modulus_045(fc_mpa: float) -> float:
    """E045 = 7200 f'c^0.375 (MPa), secant to 0.45 f'c. [REF L060 Eq. 3-42]"""
    return _k("unconfined.E045_coeff_mpa") * fc_mpa ** _k("unconfined.Ec_exponent")


def strain_at_peak(fc_mpa: float) -> float:
    """eps_c = (f'c in psi)^(1/4) / 4000, evaluated from the MPa strength. [REF L060 Eq. 3-44]"""
    return (fc_mpa * _PSI_PER_MPA) ** 0.25 / _k("unconfined.eps_c.psi_divisor")


def tsai_n(fc_mpa: float) -> float:
    """n = Ec eps_c / f'c of Tsai's equation. [REF L060 Eq. 3-128]"""
    return initial_modulus(fc_mpa) * strain_at_peak(fc_mpa) / fc_mpa


def tsai_r(fc_mpa: float) -> float:
    """r = f'c/5.2 - 1.9 (MPa) for unconfined concrete; the psi form f'c/750 - 1.9 gives the same value. [REF L060 Eq. 3-45]"""
    return fc_mpa / _k("unconfined.r.mpa_divisor") - _k("unconfined.r.offset")


def tsai_denominator(x: float, n: float, r: float) -> float:
    """Normalized envelope denominator, including the r=1 limit. [REF L060 Eq. 3-126, printed p. 3-52]"""
    if x == 0 and r > 0:
        return 1.0
    dr = r - 1.0
    if dr == 0:
        return 1.0 + x * (n - 1.0 + math.log(x))
    if x > 0:
        # (x**r-x)/(r-1) in a form that avoids cancellation near r=1.
        return 1.0 + x * (n - 1.0 + math.expm1(dr * math.log(x)) / dr)
    return 1.0 + (n - r / dr) * x + x ** r / dr


def tsai_stress(strain: float, fc_mpa: float, eps_c: float | None = None, n: float | None = None, r: float | None = None) -> float:
    """f = f'c n x / (1 + (n - r/(r-1)) x + x^r/(r-1)), x = strain/eps_c (Tsai's equation, passes through the peak with zero slope). [REF L060 Eq. 3-17, 3-124 to 3-126]"""
    e0 = strain_at_peak(fc_mpa) if eps_c is None else eps_c
    nn = tsai_n(fc_mpa) if n is None else n
    rr = tsai_r(fc_mpa) if r is None else r
    x = strain / e0
    return fc_mpa * nn * x / tsai_denominator(x, nn, rr)


def tensile_strength(fc_mpa: float, basis: str = "collins_mitchell") -> float:
    """ft = 0.33 sqrt(f'c) (Collins and Mitchell, softened-truss) or 0.5 sqrt(f'c) (Carreira and Chu), MPa. [REF L060 Eqs. 3-84, 3-85]"""
    key = {"collins_mitchell": "tension.ft_collins_mitchell_mpa", "carreira_chu": "tension.ft_carreira_chu_mpa"}[basis]
    return _k(key) * math.sqrt(fc_mpa)


def softening_factor_model_b(eps1_over_eps0: float) -> float:
    """beta = 1 / (1 + Kc), Kc = 0.27 (eps1/eps0 - 0.37), Vecchio and Collins 1993 Model B, applied to strength only; adopted by the report. [REF L060 Eq. 3-89]"""
    kc = _k("softening.model_B.k_coeff") * (eps1_over_eps0 - _k("softening.model_B.k_offset"))
    return 1.0 / (1.0 + max(kc, 0.0))


def mander_K_symmetric(x: float) -> float:
    """Symmetric triaxial confinement coefficient K = f'cc/f'c = -1.254 + 2.254 sqrt(1 + 7.94 x) - 2 x, x = fl/f'c. [REF L060 Eq. 3-73]"""
    return _k("confinement.mander_K_const") + _k("confinement.mander_K_a") * math.sqrt(1.0 + _k("confinement.mander_K_b") * x) - _k("confinement.mander_K_c") * x


def balmer_K(x: float) -> float:
    """Balmer: f'cc/f'c = (1 + 9.175 x)^0.73. [REF L060 Eq. 3-47]"""
    return (1.0 + _k("confinement.balmer_coeff") * x) ** _k("confinement.balmer_exponent")


def richart_K(x: float) -> float:
    """Richart et al.: f'cc/f'c = 1 + 4.1 x. [REF L060 Eq. 3-75]"""
    return 1.0 + _k("confinement.richart_k1") * x


def confined_peak_strain(eps_co: float, k1: float, x: float, k2_over_k1: float | None = None) -> float:
    """eps_cc = eps_co (1 + k2 x), k2 = 5 k1 (Richart et al.); Zahn et al. found 1.7 to 5 k1 for high-strength hoops and 3 was used. [REF L060 Eq. 3-81]"""
    ratio = _k("confinement.k2_over_k1") if k2_over_k1 is None else k2_over_k1
    return eps_co * (1.0 + ratio * k1 * x)


# ---- dynamic strength factor and cyclic unloading regression (Sec. 3.7, 3.9)
def dynamic_strength_factor(fc_mpa: float, strain_rate: float) -> float:
    """Df = f'cd/f'c = (1+|rate/(0.035 f'c^2)|^(1/6)) / (1+|1e-5/(0.035 f'c^2)|^(1/6)), f'c in MPa, rate in 1/s. [REF L060 Eq. 3-90]"""
    scale = _k("concrete.dynamic.rate_scale_coeff") * fc_mpa ** 2
    e = _k("concrete.dynamic.exponent")
    return (1.0 + abs(strain_rate / scale) ** e) / (1.0 + abs(_k("concrete.dynamic.rate_quasistatic") / scale) ** e)


def compression_unloading(e_un: float, f_un: float, e_cc: float, e_c: float) -> dict:
    """Unloading from the compression envelope at (e_un, f_un), magnitudes. Returns Esec, Epl, df, de, e_pl, f_new, E_new, e_re. [REF L060 Eq. 3-150 to 3-157]"""
    xu = abs(e_un / e_cc)
    e_sec = e_c * (abs(f_un / (e_c * e_cc)) + _k("concrete.cyclic.comp.sec_offset")) / (xu + _k("concrete.cyclic.comp.sec_offset"))
    e_pl = _k("concrete.cyclic.comp.Epl_coeff") * e_c * math.exp(_k("concrete.cyclic.comp.Epl_exp") * xu)
    df = _k("concrete.cyclic.comp.df_coeff") * f_un * math.sqrt(xu)
    de = e_un / (_k("concrete.cyclic.comp.de_den_const") + _k("concrete.cyclic.comp.de_den_slope") * xu)
    eps_pl = e_un - f_un / e_sec
    f_new = f_un - df
    return {"E_sec": e_sec, "E_pl": e_pl, "df": df, "de": de, "e_pl": eps_pl, "f_new": f_new, "E_new": f_new / (e_un - eps_pl), "e_re": e_un + de}


def tension_unloading(e_un: float, f_un: float, e_o: float, e_t: float, e_c: float) -> dict:
    """Unloading from the tension envelope at (e_un, f_un); e_o = shifted origin, e_t = strain at peak tension stress. [REF L060 Eq. 3-160 to 3-167]"""
    xu = abs((e_un - e_o) / e_t)
    e_sec = e_c * (abs(f_un / (e_c * e_t)) + _k("concrete.cyclic.tens.sec_offset")) / (xu + _k("concrete.cyclic.tens.sec_offset"))
    e_pl = e_c / (xu ** _k("concrete.cyclic.tens.Epl_exponent") + 1.0)
    df = _k("concrete.cyclic.tens.df_coeff") * f_un
    de = _k("concrete.cyclic.tens.de_coeff") * e_un
    eps_pl = e_un - f_un / e_sec
    f_new = f_un - df
    return {"E_sec": e_sec, "E_pl": e_pl, "df": df, "de": de, "e_pl": eps_pl, "f_new": f_new, "E_new": f_new / (e_un - eps_pl), "e_re": e_un + de}


def transition_curve_stress(e: float, e_i: float, f_i: float, e_f: float, f_f: float, slope_i: float, slope_f: float) -> float:
    """f = fI + (e-eI)[E_I + A|e-eI|^R], R = (E_F-E_SEC)/(E_SEC-E_I), A = (E_SEC-E_I)/|eF-eI|^R. The general curve is derived in Sec. 3.8.3 (Eqs. 3-120 to 3-123,
    p. 3-51) and restated in concrete notation for the connecting curves (Eqs. 3-145 to 3-149, pp. 3-55, 3-56); both locators name the same equation.
    [REF L060 Eq. 3-120 to 3-123, 3-145 to 3-149]"""
    if e == e_i:
        return f_i
    e_sec = (f_f - f_i) / (e_f - e_i)
    r = (slope_f - e_sec) / (e_sec - slope_i)
    a = (e_sec - slope_i) / abs(e_f - e_i) ** r
    return f_i + (e - e_i) * (slope_i + a * abs(e - e_i) ** r)



# ---- L060 partial re-read additions (2026-12-04). Review forms (Sec. 3.2), confinement mechanics (Sec. 3.4), partial loops (Sec. 3.8.2), energy (Sec. 3.11).
# Constants come from the registry; comparison only, nothing is applied to the building model. Notation of the report: x = eps/eps_o, y = f/f_o,
# n = Ec eps_o/f_o (initial-slope ratio), r = n/(n-1) the exponent of Popovics Eq. 3-12.
from . import mander_confinement as _mc  # noqa: E402  (existing L031 implementation, reused rather than repeated)



def bach_stress(x: float, k: float, m: float) -> float:
    """Bach power law y = k x^m, 0 < m < 1 (Smith and Young: 0.45 to 0.70); infinite initial slope and no peak, so only a historical form. [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-1]"""
    return k * x ** m


def young_cubic(x: float, n: float) -> float:
    """Young (1960) cubic y = x[(n-2) x^2 - (2n-3) x + n]: y(1) = 1, y'(1) = 0, y'(0) = n; local minimum for n above about 2.4. [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-2]"""
    return x * ((n - 2.0) * x * x - (2.0 * n - 3.0) * x + n)


def young_exp(x: float) -> float:
    """Young (1960) y = x exp(1 - x), fixed n = e. [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-3]"""
    return x * math.exp(1.0 - x)


def young_sin(x: float) -> float:
    """Young (1960) y = sin(pi x/2), fixed n = pi/2 (ascending branch only; the sine falls after x = 1 only as a curve, not a stress law). [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-4]"""
    return math.sin(math.pi * x / 2.0)


def desayi_krishnan_stress(x: float) -> float:
    """Desayi and Krishnan y = 2x/(1 + x^2), the Saenz form with n = 2. [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-5]"""
    return 2.0 * x / (1.0 + x * x)


def saenz_parabola(x: float) -> float:
    """Saenz parabola y = x(2 - x), ascending branch (the cubic Eq. 3-2 with n = 2). [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-7]"""
    return x * (2.0 - x)


def saenz_stress(x: float, n: float) -> float:
    """Saenz y = n x/(1 + (n-2) x + x^2), n = Ec eps'c/f'c: the Tsai form with r = 2. [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-8]"""
    return n * x / (1.0 + (n - 2.0) * x + x * x)


def saenz_R_parameter(n: float, r_f: float, r_eps: float) -> float:
    """R = n (Rf - 1)/(Re - 1)^2 - 1/Re with Rf = f'cc/ff and Re = eps_f/eps_o for a point (eps_f, ff) on the descending branch. [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-9]"""
    return n * (r_f - 1.0) / (r_eps - 1.0) ** 2 - 1.0 / r_eps


def saenz_R_stress(x: float, n: float, r: float) -> float:
    """Saenz two-parameter form y = n x/(1 + (R + n - 2) x - (2R - 1) x^2 + R x^3); R = 0 gives Eq. 3-8 and also n = 2 gives Desayi-Krishnan. [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-9]"""
    return n * x / (1.0 + (r + n - 2.0) * x - (2.0 * r - 1.0) * x * x + r * x ** 3)


def tulin_gerstle_general(x: float, a: float, r: float) -> float:
    """Tulin and Gerstle y = (a+1) x/(a + x^r); a peak at x = 1 needs r = a + 1, which gives Eq. 3-12. [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-11]"""
    return (a + 1.0) * x / (a + x ** r)


def popovics_stress(x: float, r: float) -> float:
    """Popovics y = r x/(r - 1 + x^r), r = n/(n-1) (Eq. 3-12), evaluated by the existing L031 function `mander_confinement.popovics_confined_stress` with f = eps = 1 and Ec = r/(r-1). [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-12]"""
    return _mc.popovics_confined_stress(x, 1.0, 1.0, r / (r - 1.0))


def tulin_gerstle_stress(x: float) -> float:
    """Tulin and Gerstle y = 3x/(2 + x^3) (Eq. 3-10): Popovics Eq. 3-12 with r = 3 (Tsai n = 1.5), NOT Saenz Eq. 3-8 with n = 1.5 as the report text says (documented discrepancy tulin_gerstle_printed_tsai_n). [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-10]"""
    return tulin_gerstle_general(x, _k("review.forms.tulin_gerstle_a"), _k("review.forms.tulin_gerstle_a") + 1.0)


def kabaila_stress(x: float) -> float:
    """Kabaila y = 2x - 1.189 x^2 + 0.1763 x^3 + 0.0027 x^4; peaks at x = 1.1333, not at 1. [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-6]"""
    return (_k("review.forms.kabaila_a1") * x - _k("review.forms.kabaila_a2") * x ** 2
            + _k("review.forms.kabaila_a3") * x ** 3 + _k("review.forms.kabaila_a4") * x ** 4)


def mirza_hsu_stress(x: float) -> float:
    """Mirza and Hsu: sin(pi x/2) + 0.2 x (x-1)(e^(1-x) - 1) for 0 <= x <= 1 (Eq. 3-13a), quartic for 1 < x <= 3.4 (Eq. 3-13b); ValueError beyond 3.4, where the report prints no curve. The printed quartic gives 1.005 at x = 1 (rounding of the printed coefficients). [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-13]"""
    if x < 0.0 or x > _k("review.forms.mirza_hsu_x_end"):
        raise ValueError("Eq. 3-13 is printed for 0 <= x <= 3.4 only")
    if x <= 1.0:
        return math.sin(math.pi * x / 2.0) + _k("review.forms.mirza_hsu_a") * x * (x - 1.0) * (math.exp(1.0 - x) - 1.0)
    return (_k("review.forms.mirza_hsu_b0") + _k("review.forms.mirza_hsu_b1") * x - _k("review.forms.mirza_hsu_b2") * x ** 2
            + _k("review.forms.mirza_hsu_b3") * x ** 3 - _k("review.forms.mirza_hsu_b4") * x ** 4)


def sargin_stress(x: float, n: float, d: float) -> float:
    """Sargin y = (n x + (D-1) x^2)/(1 + (n-2) x + D x^2); D = 1 gives Saenz Eq. 3-8; can return negative stress. [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-14]"""
    return (n * x + (d - 1.0) * x * x) / (1.0 + (n - 2.0) * x + d * x * x)


def fafitis_shah_stress(x: float, n: float, a: float) -> float:
    """Fafitis and Shah: y = 1 - (1-x)^n for 0 <= x <= 1 (Eq. 3-15a, slope n at the origin) and y = exp(-a (x-1)^1.15) for x > 1 (Eq. 3-15b); a depends on the transverse steel. [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-15]"""
    if x <= 1.0:
        return 1.0 - (1.0 - x) ** n
    return math.exp(-a * (x - 1.0) ** _k("review.forms.fafitis_shah_exp"))


def thorenfeldt_stress(x: float, r: float, k: float) -> float:
    """Thorenfeldt, Tomaszewicz and Jensen y = r x/(r - 1 + x^(r k)), k = 1 for x <= 1 and above 1 beyond the peak (slope discontinuity at the peak). [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-16]"""
    return r * x / (r - 1.0 + x ** (r * k))


def collins_mitchell_stress(x: float, fc_mpa: float) -> float:
    """Collins and Mitchell y = r x/(r - 1 + x^(k r)), r = 0.8 + f'c/17 (MPa), k = 1 for x <= 1 and 0.67 + f'c/62 beyond the peak. [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-40]"""
    r = _k("review.descending.collins_mitchell_r_const") + fc_mpa / _k("review.descending.collins_mitchell_r_den")
    kk = 1.0 if x <= 1.0 else _k("review.descending.collins_mitchell_k_const") + fc_mpa / _k("review.descending.collins_mitchell_k_den")
    return r * x / (r - 1.0 + x ** (kk * r))


def kent_park_descending_point(fc_mpa: float) -> tuple[float, float]:
    """Kent and Park (eps_f, f_f): eps_f = (0.02 + 0.002 f'c)/(f'c - 6.9) (MPa), f_f = 0.5 f'c. [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-36]"""
    e = (_k("review.descending.kent_park_const") + _k("review.descending.kent_park_slope") * fc_mpa) / (fc_mpa - _k("review.descending.kent_park_den"))
    return e, _k("review.descending.kent_park_stress_ratio") * fc_mpa


def sulayfani_descending_point(fc_mpa: float, eps_c: float) -> tuple[float, float]:
    """Sulayfani and Lamirault (eps_f, f_f): eps_f = (1.68 - f'c/125) eps'c (MPa), f_f = 0.85 f'c. [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-37]"""
    return ((_k("review.descending.sulayfani_eps_const") - fc_mpa / _k("review.descending.sulayfani_den")) * eps_c,
            _k("review.descending.sulayfani_stress_ratio") * fc_mpa)


def muguruma_descending_point() -> tuple[float, float]:
    """Muguruma et al. end of the linear descent: (0.004, 0). [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-38]"""
    return _k("review.descending.muguruma_eps"), _k("review.descending.muguruma_stress")


def sakai_descending_point(fc_mpa: float) -> tuple[float, float]:
    """Sakai et al. (eps_f, f_f): eps_f = 0.005, f_f = 1.4 f'c^0.83 (MPa). [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-39]"""
    return _k("review.descending.sakai_eps"), _k("review.descending.sakai_coeff") * fc_mpa ** _k("review.descending.sakai_exp")


def tsai_tension_stress(strain: float, ft: float, eps_t: float, ec: float, r: float) -> float:
    """Monotonic tension curve f = ft n x/(1 + (n - r/(r-1)) x + x^r/(r-1)), x = eps/eps_t, n = Ec eps_t/ft (the Tsai form with the tension peak). [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-88]"""
    return tsai_stress(strain, ft, eps_c=eps_t, n=ec * eps_t / ft, r=r)


_EC_PSI = {"pauw": ("review.Ec.pauw_w_coeff", "review.Ec.pauw_w_exp", None, 0.5), "pauw2": ("review.Ec.pauw2_coeff", "review.Ec.pauw2_w_exp", "review.Ec.pauw2_f_exp", None),
           "pauw3": ("review.Ec.pauw3_coeff", "review.Ec.pauw3_w_exp", "review.Ec.pauw3_f_exp", None), "klink": ("review.Ec.klink_coeff", "review.Ec.klink_w_exp", None, 0.5)}


def ec_review_mpa(name: str, fc_mpa: float, w_pcf: float | None = None) -> float:
    """Initial-modulus review formulas of Sec. 3.2.2 (Eqs. 3-18 to 3-28) in MPa. psi forms (pauw, pauw2, pauw3, klink) are evaluated with f'c in psi and w in pcf (default 145) and converted; the others are the printed MPa forms. [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eqs. 3-18 to 3-28]"""
    if name in _EC_PSI:
        w = _k("review.Ec.reference_unit_weight_pcf") if w_pcf is None else w_pcf
        c, we, fe, fixed = _EC_PSI[name]
        fpsi = fc_mpa * _PSI_PER_MPA
        return _k(c) * w ** _k(we) * (fpsi ** _k(fe) if fe else fpsi ** fixed) / _PSI_PER_MPA
    if name == "aci1956":
        return _k("review.Ec.aci1956_slope") * fc_mpa
    if name == "aci_asce323":
        return _k("review.Ec.aci_asce323_const") + _k("review.Ec.aci_asce323_slope") * fc_mpa
    if name == "jensen":
        return _k("review.Ec.jensen_num") / (1.0 + _k("review.Ec.jensen_fc_ref") / fc_mpa)
    if name == "lyse":
        return _k("review.Ec.lyse_const") + _k("review.Ec.lyse_slope") * fc_mpa
    if name == "aci_sqrt":
        return _k("review.Ec.aci_sqrt") * math.sqrt(fc_mpa)
    if name == "saenz":
        s = math.sqrt(fc_mpa)
        return _k("review.Ec.saenz_num") * s / (1.0 + _k("review.Ec.saenz_den") * s)
    if name == "carrasquillo":
        return _k("review.Ec.carrasquillo_sqrt") * math.sqrt(fc_mpa) + _k("review.Ec.carrasquillo_const")
    raise KeyError(name)


def klink_unit_weight_pcf(fc_mpa: float) -> float:
    """w = 98.55 f'c^0.0489 (pcf, f'c psi) used with Eq. 3-25 to obtain Eq. 3-42. [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-41]"""
    return _k("review.Ec.klink_w_coeff") * (fc_mpa * _PSI_PER_MPA) ** _k("review.Ec.klink_w_f_exp")


def eps_peak_review(name: str, fc_mpa: float) -> float:
    """Strain-at-peak review formulas of Sec. 3.2.3 (Eqs. 3-29 to 3-35), f'c in MPa. Saenz uses the psi form (the printed MPa form is inconsistent). [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eqs. 3-29 to 3-35]"""
    if name == "park_paulay":
        return _k("review.eps.park_paulay_constant")
    if name == "saenz":
        q = (fc_mpa * _PSI_PER_MPA) ** 0.25
        return (_k("review.eps.saenz_a_psi") - q) * q * _k("review.eps.saenz_scale")
    if name == "ros":
        return _k("review.eps.ros_const") + _k("review.eps.ros_slope_mpa") * fc_mpa
    if name == "brandtzaeg":
        return fc_mpa / (_k("review.eps.brandtzaeg_const") + _k("review.eps.brandtzaeg_slope") * fc_mpa)
    if name == "jager":
        return _k("review.eps.jager_mpa") * math.sqrt(fc_mpa)
    if name == "hungarian":
        return fc_mpa / (_k("review.eps.hungarian_const") + _k("review.eps.hungarian_slope") * fc_mpa)
    if name == "carreira_chu":
        return _k("review.eps.carreira_chu_const") + _k("review.eps.carreira_chu_slope") * fc_mpa
    if name == "sulayfani":
        return _k("review.eps.sulayfani_coeff") * fc_mpa ** _k("review.eps.sulayfani_exp")
    raise KeyError(name)


def confined_circular_effectiveness(s_clear: float, ds: float, rho_cc: float, spiral: bool = False) -> float:
    """ke = (1 - 0.5 s'/ds)^k/(1 - rho_cc), k = 1 for spirals and 2 for hoops: delegates to the existing `mander_confinement.confinement_effectiveness_circular` (same Mander relation, Eqs. 3-59 to 3-62 here). [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eqs. 3-59 to 3-62]"""
    return _mc.confinement_effectiveness_circular(ds, s_clear, rho_cc, spiral=spiral)


def confined_rect_effectiveness(bc: float, dc: float, clear_widths: list[float], s_clear: float, rho_cc: float) -> float:
    """ke = Ae/Acc with Ae = (bc dc - sum w'^2/6)(1 - 0.5 s'/bc)(1 - 0.5 s'/dc): delegates to the existing `mander_confinement.confinement_effectiveness_rectangular` (Eqs. 3-65 to 3-69 here). [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eqs. 3-65 to 3-69]"""
    return _mc.confinement_effectiveness_rectangular(bc, dc, s_clear, clear_widths, rho_cc)


def surface_A(r: float) -> float:
    """A(r) = 6.8886 - (0.6069 + 17.275 r) exp(-4.989 r), r = fl1/fl2 with fl2 the larger lateral pressure (0 <= r <= 1). [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-70d]"""
    return _k("confinement.surface.A0") - (_k("confinement.surface.A1") + _k("confinement.surface.A2") * r) * math.exp(-_k("confinement.surface.A3") * r)


def surface_B(r: float) -> float:
    """B(r) = 4.5/((5/A)(0.9849 - 0.6306 exp(-3.8939 r)) - 0.1) - 5. [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-70e]"""
    a = surface_A(r)
    b1 = _k("confinement.surface.B1")
    return _k("confinement.surface.B0") / ((b1 / a) * (_k("confinement.surface.B2") - _k("confinement.surface.B3") * math.exp(-_k("confinement.surface.B4") * r)) - _k("confinement.surface.B5")) - b1


def confined_strength_ratio_approx(x_bar: float, r: float = 1.0) -> float:
    """K = f'cc/f'c = 1 + A x_bar (0.1 + 0.9/(1 + B x_bar)), x_bar = (fl1 + fl2)/(2 f'c) the AVERAGE lateral pressure over f'c (Eq. 3-70b) and r = fl1/fl2 (Eq. 3-70c); the report's approximation of the five-parameter failure surface (equals Mander Eq. 3-73 within 0.4 percent at r = 1). [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-70]"""
    a, b = surface_A(r), surface_B(r)
    return 1.0 + a * x_bar * (_k("confinement.surface.K0") + _k("confinement.surface.K1") / (1.0 + b * x_bar))


def k1_from_ratio(k_ratio: float, x_bar: float) -> float:
    """k1 = (K - 1)/x_bar so that K = 1 + k1 x_bar (Richart-type form, Eqs. 3-74 and 3-76). [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eqs. 3-74, 3-76]"""
    return (k_ratio - 1.0) / x_bar


def confined_descending_drop(k_ratio: float, d_fc: float) -> float:
    """Dfcc = K Dfc (0.8/K^5 + 0.2); equals Dfc at K = 1. [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-82]"""
    return k_ratio * d_fc * (_k("confinement.descending.drop_coeff") / k_ratio ** _k("confinement.descending.drop_power") + _k("confinement.descending.drop_const"))


def softening_model_1982(eps1_over_eps2: float) -> float:
    """beta = 1/(0.87 - 0.27 eps1/eps2) (Vecchio and Collins 1982). [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-89a]"""
    return 1.0 / (_k("softening.model_1982.a") - _k("softening.model_1982.b") * eps1_over_eps2)


def softening_model_1986(eps1_over_eps0: float) -> float:
    """beta = 1/(0.80 + 0.34 eps1/eps0) (Vecchio and Collins 1986). [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-89b]"""
    return 1.0 / (_k("softening.model_1986.a") + _k("softening.model_1986.b") * eps1_over_eps0)


def softening_mikame(eps1_over_eps0: float) -> float:
    """beta = 1/(0.27 + 0.96 (eps1/eps0)^0.167) (Mikame et al.). [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-89e]"""
    return 1.0 / (_k("softening.mikame.a") + _k("softening.mikame.b") * eps1_over_eps0 ** _k("softening.mikame.p"))


def softening_ueda(eps1: float) -> float:
    """beta = 1/(0.8 + 0.6 (1000 eps1 + 0.2)^0.39) (Ueda et al.), eps1 the principal tensile strain. [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-89f]"""
    return 1.0 / (_k("softening.ueda.a") + _k("softening.ueda.b") * (_k("softening.ueda.scale") * eps1 + _k("softening.ueda.offset")) ** _k("softening.ueda.p"))


def tension_vecchio_collins(eps_t: float, ft: float, eps_cr: float) -> float:
    """Tensile stress beyond cracking, f = ft/(1 + sqrt(500 eps_t)), eps_t the CURRENT tensile strain (the printed definition 'strain at peak tension stress' would make it constant, documented discrepancy label.eq_3_86_eps_t); ValueError for eps_t <= eps_cr, where the ascending branch f = Ec eps_t applies and is not part of this function. [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-86]"""
    if eps_t <= eps_cr:
        raise ValueError("eps_t must exceed the cracking strain; use Ec eps_t below it")
    return ft / (1.0 + math.sqrt(_k("tension.vecchio_collins.sqrt_coeff") * eps_t))


def partial_unloading_shift(x_un: float, x_ro: float, x_ta: float, dx0: float) -> float:
    """dx1 = (xun - xro)/(xun - xta) dx0, the modified returning shift after an incomplete unloading from the envelope (xre1 = xun + dx1). [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eqs. 3-91 to 3-98]"""
    return (x_un - x_ro) / (x_un - x_ta) * dx0


def partial_reloading_unloading_point(x_un: float, x_ro: float, x_rb: float, x_re1: float, dx1: float) -> float:
    """dx2 = (xrb - xro)/(xre1 - xro) dx1 and xun2 = xun + dx2, the new unloading abscissa after an incomplete reloading ending at xrb. [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eqs. 3-99 to 3-103]"""
    return x_un + (x_rb - x_ro) / (x_re1 - x_ro) * dx1


def partial_unloading_shift_general(x_un: float, x_ro: float, x_ta2: float, x_rb: float, dx0: float) -> float:
    """General form dx1 = (xrb + xun - 2 xro)/(xrb + xun - 2 xta) dx0 for an incomplete unloading after a partial reloading ending at xrb (xun = the replaced unloading abscissa); with xrb = xun it reduces to Eq. 3-98. [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eqs. 3-104 to 3-108]"""
    return (x_rb + x_un - 2.0 * x_ro) / (x_rb + x_un - 2.0 * x_ta2) * dx0


def unconfined_energy_capacity(fc_mpa: float) -> float:
    """Uco/Acc = 0.017 sqrt(f'c) MJ/m3 (Eq. 3-203, MPa form; the psi form 0.205 sqrt(f'c) gives the same value). [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-203]"""
    return _k("energy.Uco_coeff") * math.sqrt(fc_mpa)


def hoop_fracture_energy_density(rho_sh: float) -> float:
    """Usf/Acc = rho_sh x 110 MJ/m3 (Eqs. 3-204, 3-205; 16 ksi = 110 MPa, +-10 percent). [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-205]"""
    return rho_sh * _k("energy.Usf_hoop")


def first_hoop_fracture_strain(rho_sh: float, rho_cc: float, fc_mpa: float, fcc_mpa: float, eps_cc: float, ec_mpa: float, fyl_mpa: float = 0.0, es_mpa: float = 200000.0) -> float | None:
    """eps_cu from Eqs. 3-206 to 3-208 by the existing L031 solver `mander_confinement.ultimate_strain_numerical_energy_balance` called with the L060 constants (Usf 110 MJ/m3, Uco 0.017 sqrt(f'c)); the confined concrete is the Popovics curve and the longitudinal steel elastic-perfectly-plastic. Returns None when no root exists below its strain limit. [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-206 to 3-208]"""
    return _mc.ultimate_strain_numerical_energy_balance(
        rho_sh, fc_mpa, fcc_mpa, eps_cc, ec_mpa, rho_cc, fyl_mpa, es_mpa,
        hoop_fracture_energy=_k("energy.Usf_hoop"), unconfined_energy_coefficient=_k("energy.Uco_coeff"))


# ---- confinement review of other authors (Sec. 3.4.1) and Model A / Belarbi-Hsu softening (Sec. 3.6); MPa, m or mm in one consistent length unit ----
def blume_pressure(a_sh: float, f_sh: float, a: float, s: float) -> float:
    """fl = 0.5 (2 Ash fsh/(a s)): Blume, Newmark and Corning rectangular hoops, a the longer side of the enclosed rectangle. [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-48]"""
    return _k("confinement.review.blume_factor") * 2.0 * a_sh * f_sh / (a * s)


def soliman_yu_strength_ratio(a_core: float, a_gross: float, a_sh: float, s: float, s_clear: float, b_dim: float) -> float:
    """f'cc/f'c = 1 + 0.05 q'', q'' = (1.4 Acore/Agross - 0.45) Ash (s - s')/(Ash s + 0.0028 B s). [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-49]"""
    q = (_k("confinement.review.soliman_yu_b") * a_core / a_gross - _k("confinement.review.soliman_yu_c")) * a_sh * (s - s_clear) / (a_sh * s + _k("confinement.review.soliman_yu_d") * b_dim * s)
    return 1.0 + _k("confinement.review.soliman_yu_a") * q


def iyengar_spiral_pressure(a_sh: float, f_yh: float, d: float, s: float, s_prime: float) -> float:
    """fl = (2 Ash fyh/d)(1/s - 1/s'), s' the least lateral dimension (no enhancement for s >= s'). [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-50]"""
    return _k("confinement.review.iyengar_spiral_factor") * a_sh * f_yh / d * (1.0 / s - 1.0 / s_prime)


def iyengar_stirrup_pressure(a_sh: float, f_yh: float, a: float, s: float, s_prime: float) -> float:
    """fl = 0.174 (2 Ash fyh/a)(1/s - 1/s') for rectilinear ties. [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-51]"""
    return _k("confinement.review.iyengar_stirrup_factor") * 2.0 * a_sh * f_yh / a * (1.0 / s - 1.0 / s_prime)


def priestley_spiral_pressure(a_sp: float, f_yh: float, d_s: float, s_h: float) -> float:
    """fl = 2 Asp fyh/(ds sh): uniformly distributed steel tube (Priestley, Park and Potangaroa). [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-55]"""
    return _k("confinement.review.priestley_spiral_factor") * a_sp * f_yh / (d_s * s_h)


def leslie_park_Z(fc: float, fcc: float, rho_s: float, f_y: float) -> float:
    """Z = (N/f'cc)(f'c/(rho_s fy))^1.13, N = 107 MPa; descending slope -Z with a floor of 0.2 f'c. [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-53]"""
    return _k("confinement.review.leslie_park_N") / fcc * (fc / (rho_s * f_y)) ** _k("confinement.review.leslie_park_exp")


def vallenas_eps_cc(s: float, h2: float, rho2: float, f_yh: float, fc: float) -> float:
    """eps'cc = 0.0024 + 0.0005 (1 - 0.734 s/h'') rho'' fyh/sqrt(f'c) (Vallenas, Bertero and Popov). [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-54a]"""
    return _k("confinement.review.vallenas_e0") + _k("confinement.review.vallenas_e1") * (1.0 - _k("confinement.review.vallenas_e2") * s / h2) * rho2 * f_yh / math.sqrt(fc)


def vallenas_strength_ratio(s: float, h2: float, rho2: float, d2: float, d_bar: float, rho: float, f_yh: float, fc: float) -> float:
    """f'cc/f'c = 1 + 0.0091 (1 - 0.245 s/h'')(rho'' + d''/D rho) fyh/sqrt(f'c). [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-54b]"""
    return 1.0 + _k("confinement.review.vallenas_f0") * (1.0 - _k("confinement.review.vallenas_f1") * s / h2) * (rho2 + d2 / d_bar * rho) * f_yh / math.sqrt(fc)


def sheikh_uzumeri_strength_ratio(b: float, n_bars: int, c: float, s: float, rho_s: float, f_s: float, fc: float, a_s: float) -> float:
    """f'cc/f'c = 1 + (2.73 B^2/Pocc)[(1 - n C^2/(5.5 B^2))(1 - s/(2B))^2] sqrt(rho_s f's), Pocc = 0.85 f'c (B^2 - As). [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-56]"""
    p_occ = _k("confinement.review.pocc_factor") * fc * (b * b - a_s)
    bracket = (1.0 - n_bars * c * c / (_k("confinement.review.sheikh_uzumeri_b") * b * b)) * (1.0 - s / (2.0 * b)) ** 2
    return 1.0 + _k("confinement.review.sheikh_uzumeri_a") * b * b / p_occ * bracket * math.sqrt(rho_s * f_s)


def ahmad_shah_pressure(rho_s: float, f_yh: float, s: float, d_cc: float) -> float:
    """fl = (rho_s fyh/2)(1 - sqrt(s/(1.25 dcc))), rho_s = pi d_sh^2/(s dcc) (Eq. 3-57b). [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-57a]"""
    return rho_s * f_yh / 2.0 * (1.0 - math.sqrt(s / (_k("confinement.review.ahmad_shah_dcc_factor") * d_cc)))


def ahmad_shah_k(fl: float, fc: float) -> tuple[float, float]:
    """(k1, k2) = (6.61 fl^0.04/sqrt(f'c), 0.047 fl^0.19/(f'c)^1.2), the Sargin-form parameters of Ahmad and Shah. [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-57c, 3-57d]"""
    return (_k("confinement.review.ahmad_shah_k1_coeff") * fl ** _k("confinement.review.ahmad_shah_k1_exp") / math.sqrt(fc),
            _k("confinement.review.ahmad_shah_k2_coeff") * fl ** _k("confinement.review.ahmad_shah_k2_exp") / fc ** _k("confinement.review.ahmad_shah_k2_fc_exp"))


def shah_fafitis_strength(fc: float, a_sh: float, f_yh: float, d: float, s: float) -> float:
    """f'cc = f'c + (1.15 + 3048/f'c) fr, fr = (2 Ash fyh/d)(1/s - 1/(1.25 d)); the unit of 3048 is assumed to be psi (registry class ASSUMED), here converted to MPa; confinement vanishes beyond s = 0.25 d (contradicted by full-size tests, per the report). [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-58]"""
    fr = 2.0 * a_sh * f_yh / d * (1.0 / s - 1.0 / (_k("confinement.review.shah_fafitis_d") * d))
    return fc + (_k("confinement.review.shah_fafitis_a") + _k("confinement.review.shah_fafitis_b") / fc) * fr


def softening_model_a(eps1: float, eps2: float, fc_mpa: float) -> float:
    """Vecchio and Collins Model A beta = 1/(1 + Kc Kf), Kc = 0.35 (-eps1/eps2 - 0.28)^0.80 >= 1.0 and Kf = 0.1825 sqrt(f'c) >= 1.0 (limits as printed; eps2 compressive negative). [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-89c]"""
    base = -eps1 / eps2 - _k("softening.model_A.kc_offset")
    kc = 1.0 if base <= 0.0 else max(_k("softening.model_A.kc_coeff") * base ** _k("softening.model_A.kc_power"), 1.0)  # a base <= 0 lies below the printed lower limit Kc >= 1
    kf = max(_k("softening.model_A.kf_coeff") * math.sqrt(fc_mpa), 1.0)
    return 1.0 / (1.0 + kc * kf)


_BH = {(False, 45): ("Ks_prop_45_90", "Ke_prop_45"), (False, 90): ("Ks_prop_45_90", "Ke_prop_90"), (True, 45): ("Ks_seq_45", "Ke_seq_45"), (True, 90): ("Ks_seq_90", "Ke_seq_90")}


def belarbi_hsu_factors(eps1: float, sequential: bool, theta_deg: int) -> tuple[float, float]:
    """(beta_sigma, beta_eps) = (0.9/sqrt(1 + K_sigma eps1), 1/sqrt(1 + K_eps eps1)) with K from the report's list for proportional or sequential loading and crack angle 45 or 90 degrees. [REF docs/source/components/sections/concrete_chang_mander_1994.py.md] [REF L060 Eq. 3-89g, 3-89h]"""
    ks, ke = _BH[(sequential, theta_deg)]
    return (_k("softening.belarbi_hsu.beta_sigma_num") / math.sqrt(1.0 + _k("softening.belarbi_hsu." + ks) * eps1),
            1.0 / math.sqrt(1.0 + _k("softening.belarbi_hsu." + ke) * eps1))


# ---- L060 remaining-read pass (2026-12-05): Concrete07-type inputs ------------------------------------------------------------------------------
# The OpenSees Concrete07 material (Chang and Mander basis) takes f'c, e'c, Ec, ft, e_t, x_p, x_n and r (argument names of the OpenSees command; their
# order and signs are the solver's and are not asserted here). The keys below are magnitudes in MPa / strain; None marks a quantity L060 does not print
# for that case. Nothing is applied to the building model.
def concrete07_inputs_from_equations(fc_mpa: float, ft_basis: str = "collins_mitchell") -> dict:
    """Unconfined Concrete07-type inputs from the report's equations: Ec (Eq. 3-43), e'c (Eq. 3-44), r (Eq. 3-45), ft (Eq. 3-84 or 3-85).
    e_t, x_p and x_n are not given by any L060 equation and are returned as None (listed in 'not_in_source'). [REF L060 Eqs. 3-43 to 3-45, 3-84, 3-85]
    [REF docs/source/components/sections/concrete_chang_mander_1994.py.md]"""
    return {"fc": fc_mpa, "ec": strain_at_peak(fc_mpa), "Ec": initial_modulus(fc_mpa), "ft": tensile_strength(fc_mpa, ft_basis),
            "et": None, "xp": None, "xn": None, "r": tsai_r(fc_mpa), "not_in_source": ["et", "xp", "xn"]}


def concrete07_inputs_aycardi() -> dict:
    """Concrete07-type compression inputs of the Aycardi et al. (1992) plain concrete printed in Table 4-2 (f'co, Ec, e'co, e_spall, r), in MPa.
    x_n is not printed: 'xn_candidates' are the critical strains that reproduce the printed spalling strain through Eq. 3-129 (two roots, none chosen).
    ft, e_t and x_p are not printed for this concrete. [REF L060 Table 4-2, Eq. 3-128, 3-129]
    [REF docs/source/components/sections/concrete_chang_mander_1994.py.md]"""
    from . import concrete_cyclic_rules_chang_mander_1994 as _rules  # local import: the rules module imports this one
    fc_mpa = _v.value("chang_mander1994.aycardi.concrete.fco", "MPa")
    ec_mpa = _v.value("chang_mander1994.aycardi.concrete.Ec", "MPa")
    eps_co, r, eps_sp = _k("aycardi.concrete.eps_co"), _k("aycardi.concrete.r"), _k("aycardi.concrete.eps_spall")
    return {"fc": fc_mpa, "ec": eps_co, "Ec": ec_mpa, "ft": None, "et": None, "xp": None, "xn": None, "r": r, "eps_spall": eps_sp,
            "xn_candidates": _rules.critical_strain_roots_from_spalling(eps_sp / eps_co, ec_mpa * eps_co / fc_mpa, r),
            "not_in_source": ["ft", "et", "xp", "xn"]}
