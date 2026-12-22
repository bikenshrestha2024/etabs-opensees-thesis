"""Limit state design strength of reinforced concrete sections: flexure, shear and axial force with bending.

NBC 105:2025 Annex A gives the seismic detailing rules and refers wall strength to "the requirements of limit state design
method" (Annex A 5.4, p. 78). The section strengths therefore follow IS 456:2000. IS 456 is not stored in this repository, so
its clause numbers are given without page numbers. All values are in N, mm and MPa unless a name says otherwise;
compression is positive in this module.

[REF docs/source/components/sections/rc_limit_state_design.py.md]
"""
from __future__ import annotations

import math

import numpy as np

ES_MPA = 200000.0
GAMMA_S = 1.15                                # [REF IS 456:2000 36.4.2.1]
STEEL_FACTOR = 0.87                           # 1/1.15 as printed in the IS 456 design equations
CONCRETE_PEAK = 0.446                         # 0.67 fck / 1.5 [REF IS 456:2000 38.1(c)]
STRAIN_PEAK, STRAIN_ULTIMATE = 0.002, 0.0035  # [REF IS 456:2000 38.1(b), 39.1(a)]


def bar_area_mm2(count, diameter_mm):
    """Area of ``count`` bars.

    [REF Geometry]
    """
    return count * math.pi * diameter_mm ** 2 / 4.0


def limiting_depth_ratio(fy_mpa):
    """x_u,max / d = 0.0035 / (0.0055 + 0.87 fy / Es).

    [REF IS 456:2000 38.1(f)]
    """
    return STRAIN_ULTIMATE / (STRAIN_ULTIMATE + STRAIN_PEAK + STEEL_FACTOR * fy_mpa / ES_MPA)


def tension_steel_mm2(moment_kNm, width_mm, depth_mm, fck_mpa, fy_mpa):
    """Tension steel of a singly reinforced section; NaN when the concrete alone cannot balance the moment.

    [REF IS 456:2000 Annex G-1.1(b), solved for the steel area]
    """
    ratio = 4.6 * abs(moment_kNm) * 1e6 / (fck_mpa * width_mm * depth_mm ** 2)
    if ratio >= 1.0:
        return math.nan
    return 0.5 * fck_mpa / fy_mpa * (1.0 - math.sqrt(1.0 - ratio)) * width_mm * depth_mm


def moment_of_resistance_kNm(steel_mm2, width_mm, depth_mm, fck_mpa, fy_mpa):
    """Design moment of a singly reinforced section, limited to x_u,max.

    [REF IS 456:2000 Annex G-1.1(b) and (c)]
    """
    limit = 0.36 * limiting_depth_ratio(fy_mpa) * (1 - 0.42 * limiting_depth_ratio(fy_mpa)) * width_mm * depth_mm ** 2 * fck_mpa
    value = STEEL_FACTOR * fy_mpa * steel_mm2 * depth_mm * (1.0 - steel_mm2 * fy_mpa / (width_mm * depth_mm * fck_mpa))
    under = STEEL_FACTOR * fy_mpa * steel_mm2 / (0.36 * fck_mpa * width_mm * depth_mm) <= limiting_depth_ratio(fy_mpa)
    return (value if under else limit) / 1e6


def concrete_shear_strength_mpa(steel_percent, fck_mpa):
    """tau_c of IS 456 Table 19 (its generating equation, fck not above 40 MPa).

    NBC 105:2025 Annex A Eq. 5.2.2 (p. 77) is the same equation for walls.
    [REF IS 456:2000 Table 19]
    """
    f = 0.8 * min(fck_mpa, 40.0)
    beta = max(f / (6.89 * steel_percent), 1.0)
    return 0.85 * math.sqrt(f) * (math.sqrt(1.0 + 5.0 * beta) - 1.0) / (6.0 * beta)


def concrete_stress_mpa(strain, fck_mpa):
    """Parabola to 0.002 and a constant 0.446 fck above; no tension.

    [REF IS 456:2000 38.1(c), Figure 21]
    """
    r = np.asarray(strain, float) / STRAIN_PEAK
    return CONCRETE_PEAK * fck_mpa * ((r >= 1.0) + ((r > 0.0) & (r < 1.0)) * (2.0 * r - r * r))


def steel_stress_mpa(strain, fy_mpa):
    """Bilinear design curve with 0.87 fy, for bars with a definite yield point.

    [REF IS 456:2000 38.1(e), Figure 23B]
    """
    return np.clip(ES_MPA * np.asarray(strain, float), -STEEL_FACTOR * fy_mpa, STEEL_FACTOR * fy_mpa)


def interaction_curve(position_mm, concrete_mm2, steel_mm2, depth_mm, fck_mpa, fy_mpa, axis_depth_mm, *, reference_mm=None):
    """Axial force (kN) and moment (kN m) at the ultimate state for given neutral-axis depths.

    ``position_mm`` is the distance of every strip from the compressed edge. The edge strain is 0.0035 while the neutral axis
    lies in the section; beyond it the strain is 0.002 at 3/7 of the depth. The moment is taken about ``reference_mm``
    (mid-depth by default).

    [REF IS 456:2000 38.1, 39.1; strain compatibility required by NBC 105:2025 Annex A 5.4, p. 78]
    """
    y, ac, ast = (np.asarray(v, float) for v in (position_mm, concrete_mm2, steel_mm2))
    middle = 0.5 * depth_mm if reference_mm is None else reference_mm
    out = []
    for c in np.atleast_1d(np.asarray(axis_depth_mm, float)):
        edge = STRAIN_ULTIMATE if c <= depth_mm else STRAIN_PEAK * c / (c - 3.0 * depth_mm / 7.0)
        strain = edge * (1.0 - y / c)
        force = concrete_stress_mpa(strain, fck_mpa) * (ac - ast) + steel_stress_mpa(strain, fy_mpa) * ast
        out.append((force.sum() / 1e3, (force * (middle - y)).sum() / 1e6))
    n, m = np.array(out).T
    return n, m


def moment_capacity_kNm(axial_kN, curve_n, curve_m):
    """Linear interpolation of an interaction curve; NaN outside its axial range.

    [REF docs/source/components/sections/rc_limit_state_design.py.md]
    """
    order = np.argsort(curve_n)
    return np.interp(axial_kN, np.asarray(curve_n)[order], np.asarray(curve_m)[order], left=np.nan, right=np.nan)


def biaxial_exponent(axial_kN, gross_mm2, steel_mm2, fck_mpa, fy_mpa):
    """alpha_n of the biaxial check: 1 at Pu/Puz <= 0.2, 2 at 0.8 and above, linear between.

    [REF IS 456:2000 39.6]
    """
    squash = (0.45 * fck_mpa * (gross_mm2 - steel_mm2) + 0.75 * fy_mpa * steel_mm2) / 1e3
    return min(2.0, max(1.0, 1.0 + (axial_kN / squash - 0.2) / 0.6))
