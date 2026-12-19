"""Lopez, Massone and Kolozvari (2022): validation of the planar E-SFI wall element, registered values and hand-checkable definitions (L036).

[REF L036 Lopez, Massone and Kolozvari, Engineering Structures 252 (2022) 113590, doi:10.1016/j.engstruct.2021.113590, Secs. 2-5, Tables 1-4, Figs. 1, 3, 5]
[REF components/sections/verified_source_values.py (register keys lopez2022.*)]
[REF docs/source/components/sections/lopez_2022_esfi_validation.py.md]

REFERENCE ONLY. The paper validates the planar Efficient Shear-Flexure Interaction (E-SFI) element, a calibrated-eps_x variant of SFI-MVLEM, in an
in-house OpenSees build, against a 252-wall shear strength database and ten cyclic tests of isolated planar walls (M/(V lw) 0.44 to 3.0). The thesis wall
elements are the 3D E-SFI-MVLEM-3D element (Kolozvari, Lopez and Massone 2023, L007), unconfined FSAM web regions and PEER/nominal M30 materials, all held in
other cards. Nothing here is imported by the building model, a material card or a launcher: no default or card changes. The numbers are an E-SFI calibration
and are never merged into the FSAM/PEER card (single-source rule); where they differ from L094 / PEER 2015/12 both are kept (lopez2022.discrepancy.*).

Units: lengths in m (registry canonical), MPa, dimensionless ratios; percent as printed carries the suffix _pct.
"""
from __future__ import annotations

import math
from typing import Dict, Tuple

from components.sections import verified_source_values as vsv

SOURCE = "L036"
_P = "lopez2022."
APPLICABILITY = ("REFERENCE_ONLY: planar E-SFI element, isolated wall tests and a shear database; the thesis uses E-SFI-MVLEM-3D with other cards; "
                 "not applied to the building model, not NLTHA or engineering acceptance")
SPECIMENS: Tuple[str, ...] = ("rw2", "rw_a20_p10_s38", "rw_a20_p10_s63", "rw_a15_p10_s51", "rw_a15_p10_s78",
                              "sw_t2_s3_4", "sw_t4_s1_6", "sw_t6_s1_8", "wp_t5_n0_s1", "wp_t5_n5_s1")
TABLE4_METRICS: Tuple[str, ...] = ("vmax_ratio", "uf_max_ratio", "ush_max_ratio", "ed_ratio")


def _v(key: str, unit: str | None = None) -> float:
    return vsv.value(_P + key, unit)


def horizontal_normal_strain(rho_h: float, gamma_xy: float) -> float:
    """Sec. 2: eps_x = 0.55 (1 + rho_h)^-60 (1 - 3^(-800 |gamma_xy|)) |gamma_xy|, rho_h and eps_x dimensionless.

    The paper says only that rho_h is the horizontal reinforcement ratio of the panel; the equation is only meaningful for a ratio (0.0033), not for percent
    (0.33 gives (1.33)^-60 of order 1e-8), so a ratio is required here (ASSUMED reading of the unit, stated in the guide). Output is positive for either
    sign of gamma_xy (the printed form is even in gamma_xy). [REF docs/source/components/sections/lopez_2022_esfi_validation.py.md]
    """
    if not 0.0 <= rho_h <= 0.1:
        raise ValueError("rho_h must be a ratio (0 to 0.1), not percent")
    g = abs(float(gamma_xy))
    return (_v("esfi.epsx.coeff") * (1.0 + rho_h) ** _v("esfi.epsx.exponent")
            * (1.0 - _v("esfi.epsx.base") ** (-_v("esfi.epsx.gamma_factor") * g)) * g)


def plastic_hinge_length_m(lw_m: float, tw_m: float, m_over_vlw: float) -> float:
    """Sec. 4.2: Lp = 0.5 lw for M/(V lw) > 1.0, Lp = 2.0 tw otherwise, metres. [REF docs/source/components/sections/lopez_2022_esfi_validation.py.md]"""
    if m_over_vlw > _v("hinge.m_over_vlw_threshold"):
        return _v("hinge.lw_factor") * lw_m
    return _v("hinge.tw_factor") * tw_m


def wall_class(m_over_vlw: float) -> str:
    """Sec. 1: 'shear' below 1.5, 'flexure' above 2.5, otherwise 'medium'. [REF docs/source/components/sections/lopez_2022_esfi_validation.py.md]"""
    if m_over_vlw < _v("class.shear_controlled_below"):
        return "shear"
    if m_over_vlw > _v("class.flexure_controlled_above"):
        return "flexure"
    return "medium"


def dowel_alpha(m_over_vlw: float) -> float:
    """Sec. 4.2: 0.0001 for shear-controlled walls, 0.005 for flexure-controlled and medium-rise walls. [REF docs/source/components/sections/lopez_2022_esfi_validation.py.md]"""
    return _v("fsam.alpha_shear_controlled") if wall_class(m_over_vlw) == "shear" else _v("fsam.alpha_flexure_medium")


def concrete_tension_strength_mpa(fc_mpa: float) -> float:
    """Sec. 4.2: ft = 0.31 sqrt(f'c), f'c and ft in MPa. [REF docs/source/components/sections/lopez_2022_esfi_validation.py.md]"""
    return _v("concrete.ft_coeff") * math.sqrt(float(fc_mpa))


def steel_card(specimen: str) -> Dict[str, float]:
    """Sec. 4.2 / Table 3 reinforcing steel inputs of one specimen (MPa, dimensionless); a2 is 0.0015 for rw2 only. [REF docs/source/components/sections/lopez_2022_esfi_validation.py.md]"""
    _check(specimen)
    t = _P + "table3." + specimen + "."
    return dict(E0=_v("steel.E0"), R0=_v("steel.R0"), a1=_v("steel.a1"), a2=_v("steel.a2_RW2") if specimen == "rw2" else _v("steel.a2"),
                fy_boundary=vsv.value(t + "fy_boundary"), b_boundary=vsv.value(t + "b_boundary"), fyh_web=vsv.value(t + "fyh_web"),
                fyv_web=vsv.value(t + "fyv_web"), b_web=vsv.value(t + "b_web"))


def discretisation(specimen: str) -> Tuple[int, int]:
    """Sec. 4.2: (vertical elements, horizontal macro-fibres) = (6, 6), or (8, 8) for rw2. [REF docs/source/components/sections/lopez_2022_esfi_validation.py.md]"""
    _check(specimen)
    if specimen == "rw2":
        return int(_v("mesh.elements_RW2")), int(_v("mesh.macro_fibres_RW2"))
    return int(_v("mesh.elements")), int(_v("mesh.macro_fibres"))


def aci318_19_alpha_c(hw_over_lw: float) -> float:
    """Sec. 3 (ACI 318-19 Eq. 18.10.4.1): 0.25 for hw/lw <= 1.5, 0.17 for >= 2.0, linear between. [REF docs/source/components/sections/lopez_2022_esfi_validation.py.md]"""
    a, lo, hi = float(hw_over_lw), _v("aci318.aspect_low"), _v("aci318.aspect_high")
    c_lo, c_hi = _v("aci318.alpha_c_squat"), _v("aci318.alpha_c_slender")
    if a <= lo:
        return c_lo
    if a >= hi:
        return c_hi
    return c_lo + (c_hi - c_lo) * (a - lo) / (hi - lo)


def aci318_19_shear_stress_ratio(hw_over_lw: float, rho_t: float, fyt_mpa: float, fc_mpa: float) -> float:
    """Vn / (Acv sqrt(f'c)) = min(alpha_c lambda + rho_t fyt / sqrt(f'c), 0.83) with MPa units and rho_t a ratio (Acw = Acv taken as equal).

    Sec. 3 as reported; reproduces the Table 2 column Vmax/Vn together with Vmax/(Acw sqrt(f'c)) to within about 0.02 (see the tests).
    [REF docs/source/components/sections/lopez_2022_esfi_validation.py.md]
    """
    q = aci318_19_alpha_c(hw_over_lw) * _v("aci318.lambda_normal_weight") + rho_t * fyt_mpa / math.sqrt(fc_mpa)
    return min(q, _v("aci318.vn_cap_coeff"))


def specimen(name: str) -> Dict[str, float]:
    """Table 2 and Table 3 values of one specimen as a flat dict (m, MPa, ratios, percent as printed). [REF docs/source/components/sections/lopez_2022_esfi_validation.py.md]"""
    _check(name)
    out = {}
    for k in vsv.keys(_P + "table2." + name + "."):
        out[k.rsplit(".", 1)[1]] = vsv.value(k)
    for k in vsv.keys(_P + "table3." + name + "."):
        out[k.rsplit(".", 1)[1]] = vsv.value(k)
    return out


def table4_column(metric: str) -> Tuple[float, ...]:
    """The ten printed model/test ratios of one Table 4 metric in SPECIMENS order. [REF docs/source/components/sections/lopez_2022_esfi_validation.py.md]"""
    if metric not in TABLE4_METRICS:
        raise KeyError(metric)
    return tuple(vsv.value(f"{_P}table4.{s}.{metric}") for s in SPECIMENS)


def _check(name: str) -> None:
    if name not in SPECIMENS:
        raise KeyError(name)
