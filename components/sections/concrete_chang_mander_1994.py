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


def tsai_stress(strain: float, fc_mpa: float, eps_c: float | None = None, n: float | None = None, r: float | None = None) -> float:
    """f = f'c n x / (1 + (n - r/(r-1)) x + x^r/(r-1)), x = strain/eps_c (Tsai's equation, passes through the peak with zero slope). [REF L060 Eq. 3-17, 3-124 to 3-126]"""
    e0 = strain_at_peak(fc_mpa) if eps_c is None else eps_c
    nn = tsai_n(fc_mpa) if n is None else n
    rr = tsai_r(fc_mpa) if r is None else r
    x = strain / e0
    return fc_mpa * nn * x / (1.0 + (nn - rr / (rr - 1.0)) * x + x ** rr / (rr - 1.0))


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
    """f = fI + (e-eI)[E_I + A|e-eI|^R], R = (E_F-E_SEC)/(E_SEC-E_I), A = (E_SEC-E_I)/|eF-eI|^R. [REF L060 Eq. 3-145 to 3-149]"""
    if e == e_i:
        return f_i
    e_sec = (f_f - f_i) / (e_f - e_i)
    r = (slope_f - e_sec) / (e_sec - slope_i)
    a = (e_sec - slope_i) / abs(e_f - e_i) ** r
    return f_i + (e - e_i) * (slope_i + a * abs(e - e_i) ** r)
