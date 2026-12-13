"""Diagonal-reinforcement rule for the 1.5 m lintels: code trigger, diagonal area from shear demand, nominal shear strength Vn for the hinge.

[REF NBC105-2025 Annex A 5.5.2(a) printed p.78: diagonal reinforcement alone resists the actions when tau_ve > 0.1 sqrt(fck) Ls/D (components/nbc105/annex_a_rc_detailing.py)]
[REF IS 13920:2016 Cl. 10.5.2(a), printed p.16 (L078, VERIFIED_SOURCE_VALUES is13920_2016.cl10_5_2.asd_coeff 1.74 and coupling_coeff 0.1): Asd = Vu / (1.74 fy sin alpha)]
[REF L112 Naish et al. 2013: diagonal nominal shear strength Vn = 2 Asd fy sin alpha form (ACI 318 Eq. 21-9 as cited there); 1.74 = 2 x 0.87]
[REF docs/source/components/sections/lintel_diagonal_design.py.md]
The shear demand Vu and the diagonal angle are INPUTS: they come from the ETABS spandrel/pier shear envelope and the bar layout, neither of which is in the repository.
Nothing here designs a lintel or invents reinforcement; it converts a given demand into the code diagonal area and the hinge strength, and reports the trigger.
"""
from __future__ import annotations

import math

from components.nbc105.annex_a_rc_detailing import coupling_beam_diagonal_required
from components.sections import coupling_beam_hinge as H

ASD_COEFF = 1.74          # IS 13920:2016 Cl. 10.5.2(a)
TRIGGER_COEFF = 0.1       # NBC105 Annex A 5.5.2(a) / IS 13920 Cl. 10.5.2
PARTIAL_FACTOR = 0.87     # 1.74 = 2 x 0.87


def trigger_shear_kN(*, fck_mpa, ln_m, depth_m, tw_m):
    """Shear force at which tau_ve = 0.1 sqrt(fck) ln/D: above it diagonal bars are required.

    [REF NBC105-2025 Annex A §5.5.2(a), repo citation]
    """
    tau_mpa = TRIGGER_COEFF * math.sqrt(fck_mpa) * ln_m / depth_m
    return tau_mpa * 1000.0 * tw_m * depth_m, tau_mpa


def diagonal_design(*, vu_kN, fck_mpa, fy_mpa, alpha_deg, ln_m, depth_m, tw_m, n_diagonal_groups=2):
    """Trigger, code diagonal area Asd (mm2, per diagonal group) and nominal strength Vn from a given design shear Vu (kN).

    [REF L078 IS 13920:2016 §10.5.2(a), repo citation]
    """
    if min(vu_kN, fck_mpa, fy_mpa, ln_m, depth_m, tw_m) <= 0 or not 0 < alpha_deg < 90:
        raise ValueError("positive inputs and 0 < alpha < 90 degrees required")
    sin_a = math.sin(math.radians(alpha_deg))
    tau_ve = vu_kN / 1000.0 / (tw_m * depth_m)
    trig_v, trig_tau = trigger_shear_kN(fck_mpa=fck_mpa, ln_m=ln_m, depth_m=depth_m, tw_m=tw_m)
    required = coupling_beam_diagonal_required(shear_stress_mpa=tau_ve, fck_mpa=fck_mpa, clear_span_mm=ln_m * 1000.0, depth_mm=depth_m * 1000.0)
    asd = vu_kN * 1000.0 / (ASD_COEFF * fy_mpa * sin_a)          # N / MPa = mm2 for the whole diagonal reinforcement resisting Vu
    vn = 2.0 * asd * fy_mpa * sin_a / 1000.0                       # kN, = Vu / 0.87
    return dict(tau_ve_mpa=tau_ve, trigger_tau_mpa=trig_tau, trigger_shear_kN=trig_v, diagonals_required=bool(required),
                asd_mm2=asd, vn_nominal_kN=vn, vn_over_vu=vn / vu_kN,
                status="CODE_CONVERSION_OF_A_GIVEN_DEMAND_NOT_A_DESIGN_VU_AND_ANGLE_ARE_INPUTS")


def hinge_for_demand(*, vu_kN, fck_mpa, fy_mpa, alpha_deg, ln_m=2.0, depth_m=1.5, tw_m=0.6, e_kpa=33541020.0, nu=0.2, basis="TBI"):
    """Diagonal design plus the Naish Table 5 shear hinge backbone for it (stiffness from the chosen published rule).

    [REF components/sections/coupling_beam_hinge.py shear_hinge_backbone]
    """
    d = diagonal_design(vu_kN=vu_kN, fck_mpa=fck_mpa, fy_mpa=fy_mpa, alpha_deg=alpha_deg, ln_m=ln_m, depth_m=depth_m, tw_m=tw_m)
    bf, sf = H.stiffness_factors(ln_m / depth_m, basis)
    kb = H.beam_shear_stiffness(e_kpa=e_kpa, nu=nu, ln_m=ln_m, depth_m=depth_m, tw_m=tw_m, bending_factor=bf, shear_factor=sf)
    bb = H.shear_hinge_backbone(vn_kN=d["vn_nominal_kN"], ln_m=ln_m, depth_m=depth_m, tw_m=tw_m, fc_mpa=fck_mpa, k_beam_kN_per_m=kb)
    return dict(design=d, backbone=bb, k_beam_kN_per_m=kb, stiffness_basis=basis)
