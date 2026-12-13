"""Attard and Setunge (1996) full stress-strain model for unconfined and actively confined concrete, 20 to 130 MPa (L070).

[REF L070 Attard and Setunge, ACI Materials Journal 93(5) 432-441 (1996), doi:10.14359/9847, eqs. 1-27, Tables 2-3]
[REF components/sections/verified_source_values.py (register keys attard1996.*)]
[REF docs/source/components/sections/concrete_attard_setunge_1996.py.md]

REFERENCE_ONLY. Nothing here is used by the building model; the column core keeps the Mander (1988) law of column_confinement_option.
The model was calibrated on standard (normal-path) triaxial cylinder tests under ACTIVE fluid pressure fr of 1 to 20 MPa on 60-130 MPa
concretes; hoop confinement is passive, and the paper only argues the two agree for fr/f_max below about 0.15. The paper gives no
ultimate (crushing) strain: the confined curve tends to a residual f_resid = fo B/(B + 1) (eq. 4), the uniaxial curve to zero.

Equations (units MPa; strains positive in compression):
  eq. 1      Y = (A X + B X^2) / (1 + C X + D X^2),  Y = f/fo,  X = eps/eps_o            (Sargin form)
  eqs. 2-3   ascending: A = Eti eps_o / fo, B from the f_pl point, C = A - 2, D = B + 1
  eqs. 5-6   uniaxial descending: A = fic (eic - ec)^2 / (ec eic (fc - fic)), B = 0, C = A - 2, D = 1
  eqs. 7-8   Ec (ACI 318 and ACI 363R forms, unit weight rho in kg/m3)
  eqs. 9-10  eps_c = (fc/Ec) 4.26 / fc^0.25 (crushed) or 3.78 (gravel)
  eqs. 11-12 uniaxial inflection point; eqs. 26-27 extrapolated inflection point
  eqs. 13-16 confined descending constants through (eps_i, fi) and (eps_2i = 2 eps_i - eps_o, f2i)
  eqs. 17-19 fo/fc = (fr/ft + 1)^k, k = 1.25 (1 + 0.062 fr/fc) fc^-0.21; ft = 0.9 fsp
  eq. 20     eps_o/eps_c = 1 + (17 - 0.06 fc) fr/fc
  eqs. 22-25 fi/fo, eps_i/eps_o and f2i/fo as functions of fr/fc

MODEL_ASSUMPTION_NOT_IN_SOURCE: Eti/Ec is held at 1.17 below 20 MPa and at 1.0 above 100 MPa (the paper states the linear variation
between 20 and 100 MPa only).
"""
from __future__ import annotations

import math

from components.sections import verified_source_values as vsv

__all__ = [
    "elastic_modulus_aci318", "elastic_modulus_aci363", "uniaxial_peak_strain", "initial_tangent_ratio",
    "ascending_constants", "uniaxial_inflection", "extrapolated_inflection", "uniaxial_descending_constants",
    "split_tensile_strength", "tensile_strength", "confined_peak_stress", "confined_peak_strain", "confined_descending_points",
    "confined_descending_constants", "sargin_ratio", "residual_stress", "stress",
]

_P = "attard1996."


def _k(name: str) -> float:
    return vsv.value(_P + name)


def _pos(x: float, name: str) -> float:
    x = float(x)
    if not math.isfinite(x) or x <= 0.0:
        raise ValueError(f"{name} must be positive and finite")
    return x


def elastic_modulus_aci318(fc_mpa: float, unit_weight_kg_m3: float) -> float:
    """Eq. 7: Ec = 0.043 rho^1.5 sqrt(f'c), MPa. [REF L070 eq. 7; docs/source/components/sections/concrete_attard_setunge_1996.py.md]"""
    return _k("Ec_aci318.coeff") * _pos(unit_weight_kg_m3, "unit_weight") ** _k("Ec_aci318.rho_exponent") * math.sqrt(_pos(fc_mpa, "fc"))


def elastic_modulus_aci363(fc_mpa: float, unit_weight_kg_m3: float) -> float:
    """Eq. 8: Ec = (3320 sqrt(f'c) + 6900) (rho/2320)^1.5, MPa. [REF L070 eq. 8; docs/source/components/sections/concrete_attard_setunge_1996.py.md]"""
    ratio = _pos(unit_weight_kg_m3, "unit_weight") / _k("Ec_aci363.rho_ref")
    return (_k("Ec_aci363.coeff") * math.sqrt(_pos(fc_mpa, "fc")) + _k("Ec_aci363.const")) * ratio ** _k("Ec_aci318.rho_exponent")


def uniaxial_peak_strain(fc_mpa: float, ec_mpa: float, aggregate: str = "crushed") -> float:
    """Eqs. 9-10: eps_c = (f'c/Ec) c / f'c^(1/4), c = 4.26 crushed or 3.78 gravel. [REF L070 eqs. 9-10; docs/source/components/sections/concrete_attard_setunge_1996.py.md]"""
    keys = {"crushed": "eps_c_coeff_crushed", "gravel": "eps_c_coeff_gravel"}
    if aggregate not in keys:
        raise ValueError(f"aggregate must be one of {tuple(keys)}")
    fc = _pos(fc_mpa, "fc")
    return fc / _pos(ec_mpa, "Ec") * _k(keys[aggregate]) / fc ** 0.25


def initial_tangent_ratio(fc_mpa: float) -> float:
    """Eti/Ec, linear from 1.17 at 20 MPa to 1.0 at 100 MPa (text before eq. 2), held constant outside (MODEL_ASSUMPTION_NOT_IN_SOURCE).
    [REF L070 p. 436; docs/source/components/sections/concrete_attard_setunge_1996.py.md]"""
    lo, hi, r_lo = _k("ascending.Eti_fc_lo"), _k("ascending.Eti_fc_hi"), _k("ascending.Eti_over_Ec_at_fc_lo")
    fc = min(max(_pos(fc_mpa, "fc"), lo), hi)
    return r_lo + (1.0 - r_lo) * (fc - lo) / (hi - lo)


def ascending_constants(fo: float, eps_o: float, ec_mpa: float, eti_mpa: float, fpl: float, *, exact_fpl: bool = False) -> tuple:
    """Eqs. 2-3: (A, B, C, D) of the ascending branch; Ec is the secant modulus at f_pl, alpha = Eti/Ec.

    Default: B exactly as printed. The printed B satisfies boundary condition d (curve through eps = f_pl/Ec) only when alpha = 1;
    otherwise it differs from the exact root by (1 - alpha)/(alpha (1 - f_pl/fo)) (below it for fc < 100 MPa, where alpha > 1) (documented discrepancy attard1996.discrepancy.eq2_B_fpl_point).
    ``exact_fpl=True`` returns B solved from conditions a-d: [A^2 (1 - alpha) + r alpha A (A - 2) + r^2 alpha^2] / [r alpha^2 (1 - r)], r = f_pl/fo.
    [REF L070 eqs. 2-3, p. 436; docs/source/components/sections/concrete_attard_setunge_1996.py.md]"""
    fo, eps_o, ec, eti, fpl = (_pos(v, n) for v, n in ((fo, "fo"), (eps_o, "eps_o"), (ec_mpa, "Ec"), (eti_mpa, "Eti"), (fpl, "fpl")))
    if fpl >= fo:
        raise ValueError("fpl must be below fo")
    a = eti * eps_o / fo
    alpha = eti / ec
    r = fpl / fo
    if exact_fpl:
        b = (a * a * (1.0 - alpha) + r * alpha * a * (a - 2.0) + r * r * alpha * alpha) / (r * alpha * alpha * (1.0 - r))
    else:
        b = (a - 1.0) ** 2 / (alpha * (1.0 - r)) + a * a * (1.0 - alpha) / (alpha * alpha * r * (1.0 - r)) - 1.0
    return a, b, a - 2.0, b + 1.0


def uniaxial_inflection(fc_mpa: float, eps_c: float) -> tuple:
    """Eqs. 11-12: (eps_ic, f_ic) from standard-cylinder data. [REF L070 eqs. 11-12; docs/source/components/sections/concrete_attard_setunge_1996.py.md]"""
    fc = _pos(fc_mpa, "fc")
    lnf = math.log(fc)
    eic = _pos(eps_c, "eps_c") * (_k("uniaxial.eic_over_ec_const") - _k("uniaxial.eic_over_ec_slope") * lnf)
    fic = fc * (_k("uniaxial.fic_over_fc_const") - _k("uniaxial.fic_over_fc_slope") * lnf)
    return eic, fic


def extrapolated_inflection(fc_mpa: float, fr_mpa: float, fo: float, eps_o: float) -> tuple:
    """Eqs. 26-27: (eps_i, f_i) of the regression on triaxial data; fr = 0 gives the extrapolated uniaxial point.
    [REF L070 eqs. 26-27; docs/source/components/sections/concrete_attard_setunge_1996.py.md]"""
    fc = _pos(fc_mpa, "fc")
    if fr_mpa < 0:
        raise ValueError("fr must be non-negative")
    r = fr_mpa / fc
    fi = fo * (_k("extrapolated.fi_const") - _k("extrapolated.fi_fc_coeff") * fc + _k("extrapolated.fi_fr_coeff") * r)
    ei = eps_o * (_k("extrapolated.ei_const") - _k("extrapolated.ei_fc_coeff") * fc + _k("extrapolated.ei_fr_coeff") * r)
    return ei, fi


def uniaxial_descending_constants(fc_mpa: float, eps_c: float, eps_ic: float, f_ic: float) -> tuple:
    """Eqs. 5-6: (A, 0, A - 2, 1) of the uniaxial descending branch (zero residual). [REF L070 eqs. 5-6; docs/source/components/sections/concrete_attard_setunge_1996.py.md]"""
    fc, ec, eic, fic = _pos(fc_mpa, "fc"), _pos(eps_c, "eps_c"), _pos(eps_ic, "eps_ic"), _pos(f_ic, "f_ic")
    if not (eic > ec and fic < fc):
        raise ValueError("inflection point must lie beyond the peak (eps_ic > eps_c, f_ic < fc)")
    a = fic * (eic - ec) ** 2 / (ec * eic * (fc - fic))
    return a, 0.0, a - 2.0, 1.0


def split_tensile_strength(fc_mpa: float, silica_fume: bool) -> float:
    """Eq. 19: fsp = 0.62 sqrt(fc) with silica fume, else 0.32 fc^0.67 (MPa). [REF L070 eq. 19; docs/source/components/sections/concrete_attard_setunge_1996.py.md]"""
    fc = _pos(fc_mpa, "fc")
    if silica_fume:
        return _k("fsp.sf_coeff") * math.sqrt(fc)
    return _k("fsp.no_sf_coeff") * fc ** _k("fsp.no_sf_exponent")


def tensile_strength(fc_mpa: float, silica_fume: bool) -> float:
    """ft = 0.9 fsp (text before eq. 19). [REF L070 p. 438; docs/source/components/sections/concrete_attard_setunge_1996.py.md]"""
    return _k("ft.over_fsp") * split_tensile_strength(fc_mpa, silica_fume)


def confined_peak_stress(fc_mpa: float, fr_mpa: float, ft_mpa: float) -> float:
    """Eqs. 17-18: fo = fc (fr/ft + 1)^k, k = 1.25 (1 + 0.062 fr/fc) fc^-0.21. [REF L070 eqs. 17-18; docs/source/components/sections/concrete_attard_setunge_1996.py.md]"""
    fc, ft = _pos(fc_mpa, "fc"), _pos(ft_mpa, "ft")
    if fr_mpa < 0:
        raise ValueError("fr must be non-negative")
    k = _k("fo.k_coeff") * (1.0 + _k("fo.k_fr_coeff") * fr_mpa / fc) * fc ** _k("fo.k_fc_exponent")
    return fc * (fr_mpa / ft + 1.0) ** k


def confined_peak_strain(fc_mpa: float, fr_mpa: float, eps_c: float) -> float:
    """Eq. 20: eps_o = eps_c [1 + (17 - 0.06 fc) fr/fc]. [REF L070 eq. 20; docs/source/components/sections/concrete_attard_setunge_1996.py.md]"""
    fc = _pos(fc_mpa, "fc")
    if fr_mpa < 0:
        raise ValueError("fr must be non-negative")
    return _pos(eps_c, "eps_c") * (1.0 + (_k("eo.const") - _k("eo.fc_coeff") * fc) * fr_mpa / fc)


def confined_descending_points(fc_mpa: float, fr_mpa: float, fo: float, eps_o: float, eps_c: float) -> dict:
    """Eqs. 22-25 (with eqs. 11-12): eps_i, f_i, eps_2i = 2 eps_i - eps_o and f_2i for fr > 0.
    [REF L070 eqs. 11-12, 22-25; docs/source/components/sections/concrete_attard_setunge_1996.py.md]"""
    fc = _pos(fc_mpa, "fc")
    r = _pos(fr_mpa, "fr") / fc
    eic, fic = uniaxial_inflection(fc, eps_c)
    f2ic = fc * (_k("f2ic.const") - _k("f2ic.slope") * math.log(fc))
    fi = fo * ((fic / fc - 1.0) / (_k("fi.a") * r ** _k("fi.b") + 1.0) + 1.0)
    ei = eps_o * ((eic / eps_c - _k("ei.limit")) / (_k("ei.a") * r ** _k("ei.b") + 1.0) + _k("ei.limit"))
    f2i = fo * ((f2ic / fc - 1.0) / (_k("f2i.a") * r ** _k("f2i.b") + 1.0) + 1.0)
    return {"eps_i": ei, "f_i": fi, "eps_2i": 2.0 * ei - eps_o, "f_2i": f2i, "eps_ic": eic, "f_ic": fic, "f_2ic": f2ic}


def confined_descending_constants(fo: float, eps_o: float, eps_i: float, f_i: float, f_2i: float) -> tuple:
    """Eqs. 13-16: (A, B, C, D) of the confined descending branch, eps_2i = 2 eps_i - eps_o.
    [REF L070 eqs. 13-16; docs/source/components/sections/concrete_attard_setunge_1996.py.md]"""
    e2i = 2.0 * eps_i - eps_o
    ei_mod, e2i_mod = f_i / eps_i, f_2i / e2i
    a = ((e2i - eps_i) / eps_o) * (e2i * ei_mod / (fo - f_i) - 4.0 * eps_i * e2i_mod / (fo - f_2i))
    b = (eps_i - e2i) * (ei_mod / (fo - f_i) - 4.0 * e2i_mod / (fo - f_2i))
    return a, b, a - 2.0, b + 1.0


def sargin_ratio(x: float, constants: tuple) -> float:
    """Eq. 1: Y = (A X + B X^2) / (1 + C X + D X^2). [REF L070 eq. 1; docs/source/components/sections/concrete_attard_setunge_1996.py.md]"""
    a, b, c, d = constants
    return (a * x + b * x * x) / (1.0 + c * x + d * x * x)


def residual_stress(fo: float, b: float) -> float:
    """Eq. 4: f_resid = fo B / (B + 1), the limit of eq. 1 for large strain with D = B + 1. [REF L070 eq. 4; docs/source/components/sections/concrete_attard_setunge_1996.py.md]"""
    return fo * b / (b + 1.0)


def stress(eps: float, fc_mpa: float, ec_mpa: float, fr_mpa: float = 0.0, *, eps_c: float | None = None,
           aggregate: str = "crushed", silica_fume: bool = False) -> float:
    """Compression stress (MPa) at strain ``eps`` (positive) from eqs. 1-25: uniaxial if fr = 0, actively confined otherwise.

    ``ec_mpa`` is the secant modulus at 0.45 fc (eps_c from eqs. 9-10 unless given). REFERENCE_ONLY; not a fibre-section material.
    [REF L070 eqs. 1-25; docs/source/components/sections/concrete_attard_setunge_1996.py.md]
    """
    if eps < 0:
        raise ValueError("eps is a compressive strain magnitude (non-negative)")
    fc, ec = _pos(fc_mpa, "fc"), _pos(ec_mpa, "Ec")
    ec_peak = uniaxial_peak_strain(fc, ec, aggregate) if eps_c is None else _pos(eps_c, "eps_c")
    if fr_mpa == 0:
        fo, eo = fc, ec_peak
    else:
        fo = confined_peak_stress(fc, fr_mpa, tensile_strength(fc, silica_fume))
        eo = confined_peak_strain(fc, fr_mpa, ec_peak)
    x = eps / eo
    if x <= 1.0:
        consts = ascending_constants(fo, eo, ec, initial_tangent_ratio(fc) * ec, _k("ascending.fpl_over_fc") * fc)
    elif fr_mpa == 0:
        eic, fic = uniaxial_inflection(fc, ec_peak)
        consts = uniaxial_descending_constants(fc, ec_peak, eic, fic)
    else:
        p = confined_descending_points(fc, fr_mpa, fo, eo, ec_peak)
        consts = confined_descending_constants(fo, eo, p["eps_i"], p["f_i"], p["f_2i"])
    return fo * sargin_ratio(x, consts)
