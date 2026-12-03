"""Concrete stress-strain basis of Chang and Mander (1994), the source of the OpenSees Concrete07 and ConcreteCM family, for comparison only.

Covers the monotonic Tsai-form curve for unconfined concrete (Eqs. 3-42 to 3-46), tensile strength (Eqs. 3-83 to 3-85), the Vecchio-Collins Model B
softening factor (Eq. 3-89) and the confinement strength relations (Eqs. 3-47, 3-73 to 3-81). The scanned report was read through OCR: values are those
the OCR returned clearly and that reproduce independently (psi and MPa forms agree); the cyclic rules of Sec. 3.8-3.9 and Chapter 4 are not transcribed.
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
    """n = Ec / (Ec - f'c/eps_c) of Tsai's equation. [REF L060 Eq. 3-46b]"""
    ec = initial_modulus(fc_mpa)
    return ec / (ec - fc_mpa / strain_at_peak(fc_mpa))


def tsai_r(fc_mpa: float) -> float:
    """r = f'c/5.2 - 1.9 (MPa) for unconfined concrete; the psi form f'c/750 - 1.9 gives the same value. [REF L060 Eq. 3-45]"""
    return fc_mpa / _k("unconfined.r.mpa_divisor") - _k("unconfined.r.offset")


def tsai_stress(strain: float, fc_mpa: float, eps_c: float | None = None, n: float | None = None, r: float | None = None) -> float:
    """f = f'c x n / (n - 1 + x^r) with x = strain/eps_c (Tsai form, Eq. 3-46a). [REF L060 Eq. 3-46a]"""
    e0 = strain_at_peak(fc_mpa) if eps_c is None else eps_c
    nn = tsai_n(fc_mpa) if n is None else n
    rr = tsai_r(fc_mpa) if r is None else r
    x = strain / e0
    return fc_mpa * x * nn / (nn - 1.0 + x ** rr)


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
