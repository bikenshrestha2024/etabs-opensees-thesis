"""Diagonally reinforced RC coupling-beam shear hinge: literature stiffness and plastic-rotation backbone (data only, no OpenSees import).

[REF L112 Naish, Fry, Klemencic & Wallace (2013) ACI Struct J 110(6) 1067-1076: Table 5 (diagonally reinforced, plastic hinge rotations a, b and residual c, ln/h <= 2.0 rows), effective stiffness 0.15 EcIg (conclusion 1; tested 2.0 <= ln/h <= 4.0), V_n-hinge model Fig. 5(b), Fig. 6]
[REF L304 Koh, Han, Heo & Lee (2017) J. Earthq. Eng. Soc. Korea 21(6) 303-310: §4.1.2 p. 306 and Table 2 p. 308 (pinching of diagonally reinforced beams)]
[REF L046 PEER TBI Guidelines v2.03 Table 4-3: coupling beam flexure 0.07 (ln/h) EcIg capped at 0.3, shear 0.4 EcAg]
[REF docs/source/components/sections/coupling_beam_hinge.py.md]
The selected demand supplies a candidate Vn. Actual reinforcement and strength remain unverified.
[REF NBC105-2025 Annex A §5.5 pp.78–80, via components/sections/lintel_diagonal_design.py]
A shear spring does not demonstrate that the diagonal steel can carry all earthquake actions.
"""
from __future__ import annotations

import math

# Naish 2013 Table 5, diagonally reinforced: (ln/h upper limit, V/(tw lw sqrt(fc')) in psi units, a, b, c, IO, LS, CP) as printed, plastic rotations in rad.
TABLE5_LOW_ASPECT = {
    6.0: dict(a=0.045, b=0.065, c=0.30, io=0.007, ls=0.020, cp=0.045),   # ln/h <= 2.0, V/(tw lw sqrt(fc')) <= 6
    8.0: dict(a=0.035, b=0.055, c=0.30, io=0.006, ls=0.018, cp=0.035),   # ln/h <= 2.0, >= 8
}
PSI_SQRT_PER_MPA_SQRT = math.sqrt(145.0377)   # tau_psi / sqrt(fc_psi) = 12.043 * tau_MPa / sqrt(fc_MPa)
TBI_FLEX_COEFF, TBI_FLEX_CAP, TBI_SHEAR = 0.07, 0.3, 0.4
NAISH_FULL_SCALE_FLEX = 0.15


def shear_stress_ratio_psi_units(vn_kN, tw_m, depth_m, fc_cylinder_mpa):
    """V / (tw * lw * sqrt(fc')) in the psi units of Naish Table 5 (lw taken as the beam depth). The strength is the cylinder strength of ACI.

    [REF L112 Naish et al. 2013 Table 5, repo citation]
    """
    tau_mpa = vn_kN / 1000.0 / (tw_m * depth_m)
    return tau_mpa / math.sqrt(fc_cylinder_mpa) * PSI_SQRT_PER_MPA_SQRT


def table5_parameters(ratio_psi_units, ln_over_h):
    """Plastic rotations a, b, residual c for ln/h <= 2.0 (linear in the shear-stress ratio between 6 and 8, constant outside, ASCE 41 practice).

    [REF L112 Naish et al. 2013 Table 5, repo citation]
    """
    if ln_over_h > 2.0:
        raise ValueError("Table 5 low-aspect rows only: ln/h must be <= 2.0")
    lo, hi = TABLE5_LOW_ASPECT[6.0], TABLE5_LOW_ASPECT[8.0]
    t = min(1.0, max(0.0, (ratio_psi_units - 6.0) / 2.0))
    return {k: lo[k] + t * (hi[k] - lo[k]) for k in lo} | {"interpolation_t": t}


def stiffness_factors(ln_over_h, basis="TBI"):
    """(bending factor on EcIg, shear stiffness factor on G*Av_gross-basis) from a published rule.

    'TBI': 0.07 ln/h (cap 0.3) and shear 0.4 EcAg (L046). 'NAISH': 0.15 EcIg (L112, full scale, tested ln/h 2.0-4.0 only) with gross shear.
    [REF L046 Table 4-3 and L112 conclusion 1, repo citations]
    """
    if basis == "TBI":
        return min(TBI_FLEX_CAP, TBI_FLEX_COEFF * ln_over_h), TBI_SHEAR
    if basis == "NAISH":
        return NAISH_FULL_SCALE_FLEX, None
    raise ValueError("basis must be 'TBI' or 'NAISH'")


def shear_hinge_backbone(*, vn_kN, ln_m, depth_m, tw_m, fc_cylinder_mpa, k_beam_kN_per_m, rigidity=200.0, residual_extent_rad=0.12):
    """Backbone of the mid-span shear hinge as (displacement m, force kN) points for the positive side.

    The hinge is rigid up to Vn (spring stiffness = rigidity x the elastic beam shear stiffness), so the elastic stiffness comes from the literature
    rule and the post-yield part from Table 5, whose a and b are PLASTIC chord rotations: plateau at Vn to a, fall to c Vn at b, then c Vn.
    [REF L112 Naish et al. 2013 Table 5 and Fig. 5(b), repo citation]
    """
    ratio = shear_stress_ratio_psi_units(vn_kN, tw_m, depth_m, fc_cylinder_mpa)
    p = table5_parameters(ratio, ln_m / depth_m)
    sy = vn_kN / (rigidity * k_beam_kN_per_m)
    pts = [(sy, vn_kN), (sy + p["a"] * ln_m, vn_kN), (sy + p["b"] * ln_m, p["c"] * vn_kN)]
    return dict(points=pts, residual_extent_m=residual_extent_rad * ln_m, shear_ratio_psi_units=ratio, table5=p,
                status="LITERATURE_HINGE_VN_IS_INPUT_REINFORCEMENT_TYPE_USER_STATED_NOT_VERIFIED")


PINCHING = ("TESTED", "NONE", "TRIAL", "D80_FIT")
CHOICES = "TESTED, NONE, TRIAL or D80_FIT"
# [REF docs/validation/R90_HISTORY_LINKS.md] D80 partial traces. Independent of the P07 Pinching4 parameters.
D80_PINCH = (0.94, 0.99)
# Illustration only, no test of a coupling beam. [REF https://opensees.berkeley.edu/OpenSees/manuals/usermanual/4052.htm]
TRIAL_PINCH = (0.8, 0.2)
# 1.0 in the paper: reloading aims at the last peak. OpenSees Pinching4 divides by zero at 1.0 itself.
RELOAD_TO_PEAK = 0.99
# Pinching4 skips an envelope branch whose slope is exactly zero and then returns forces far above Vn.
PLATEAU_RISE = 1e-4


def hinge_material(points, pinching="TESTED"):
    """OpenSees material of the shear hinge as (type, arguments after the tag), the same in both directions.

    TESTED: reloading leaves the stiff branch at a share of Vn below zero and runs straight to the last peak. The share comes from
    the short beam P07 (clear span / depth 1.5, bars at 33°). Table 5 comes from cyclic tests, so no further strength loss is added.
    NONE: reloading starts at zero force, as in runs before the pinching was added.
    D80_FIT: normalized D80-1.5 Hysteretic sensitivity.
    TRIAL: strong pinching with illustrative numbers, for a sensitivity run only.
    [REF L304 Koh et al. 2017 Table 2, printed p. 308] [REF NBC105-2025 §9.3.1.1, printed p. 45]
    """
    (s1, f1), (s2, f2), (s3, f3) = points
    if pinching not in PINCHING:
        raise ValueError("The hinge pinching must be " + CHOICES)
    if pinching != "TESTED":
        pinch = {"TRIAL": TRIAL_PINCH, "D80_FIT": D80_PINCH, "NONE": (1., 1.)}[pinching]
        return "Hysteretic", [f1, s1, f2, s2, f3, s3, -f1, -s1, -f2, -s2, -f3, -s3, *pinch, 0.0, 0.0, 0.0]
    from components.sections.verified_source_values import value

    unload = value("koh2017.P07.uForce", "1")
    no_damage = [0.0] * 15
    return "Pinching4", [f1, s1, f2 * (1 + 0.5 * PLATEAU_RISE), 0.5 * (s1 + s2), f2 * (1 + PLATEAU_RISE), s2, f3, s3,
                         RELOAD_TO_PEAK, RELOAD_TO_PEAK, unload, *no_damage, 1.0, "energy"]


def beam_shear_stiffness(*, e_kpa, nu, ln_m, depth_m, tw_m, bending_factor, shear_factor):
    """Fixed-fixed (guided) beam shear stiffness kN/m including shear flexibility; shear_factor multiplies 5/6 G A (None -> gross).

    [REF docs/source/components/sections/coupling_beam_hinge.py.md]
    """
    g = e_kpa / (2 * (1 + nu))
    area = tw_m * depth_m
    i_eff = tw_m * depth_m ** 3 / 12.0 * bending_factor
    # TBI 0.4 EcAg means the shear modulus equivalent 0.4 E, not 0.4 G
    ga = (shear_factor * e_kpa * area) if shear_factor is not None else (5.0 / 6.0 * g * area)
    return 1.0 / (ln_m ** 3 / (12.0 * e_kpa * i_eff) + ln_m / ga)
