"""Coupling beam screening in kN, m, MPa and mm² per diagonal.

[REF NBC105-2025 Annex A §5.5, printed pp.78–80, R10]
[REF L112 Naish et al. 2013, Table 5, candidate nominal strength and rotations]
[REF docs/source/components/sections/lintel_diagonal_design.py.md]
Earthquake stress governs the trigger. Only a factored shear sizes the required steel.
A demand-derived hinge strength is a modelling assumption independent of installed capacity.
"""
from __future__ import annotations

import math

from components.nbc105.annex_a_rc_detailing import coupling_beam_diagonal_required
from components.sections import coupling_beam_hinge as H
from components.sections.concrete_grade import cylinder_strength

# [REF NBC105-2025 Annex A equations 5.5.2(a,b), §§5.5(2)(b), 5.5(3), printed pp. 78–79]
TRIGGER_COEFF = 0.1
ASD_COEFF = 1.74
MIN_BARS_PER_GROUP = 4
MIN_DIAMETER_MM = 8.
MAX_CONFINEMENT_SPACING_MM = 100.
ANCHORAGE_FACTOR = 1.5
PARTIAL_FACTOR = ASD_COEFF / 2.  # Two diagonals in the candidate hinge.


def _positive(**values):
    for name, x in values.items():
        if type(x) not in (float, int) or not math.isfinite(x) or x <= 0:
            raise ValueError(f"{name} must be finite and positive")


def trigger_shear_kN(*, fck_mpa, ln_m, depth_m, tw_m):
    """Return equivalent gross-section shear in kN and the stress threshold in MPa.

    [REF NBC105-2025 Annex A §5.5.2(a), printed p.78]
    Gross section tw × D is an explicit conversion assumption.
    """
    _positive(fck_mpa=fck_mpa, ln_m=ln_m, depth_m=depth_m, tw_m=tw_m)
    tau_mpa = TRIGGER_COEFF * math.sqrt(fck_mpa) * (ln_m * 1000.) / (depth_m * 1000.)
    return tau_mpa * 1000.0 * tw_m * depth_m, tau_mpa


def diagonal_area_mm2(vu_kN, fy_mpa, alpha_deg):
    """Return steel area per diagonal for factored Vu in kN and angle to horizontal.

    [REF NBC105-2025 Annex A §5.5.2(b), printed p.79]
    """
    _positive(vu_kN=vu_kN, fy_mpa=fy_mpa, alpha_deg=alpha_deg)
    if alpha_deg >= 90:
        raise ValueError("0 < alpha < 90 degrees required")
    return vu_kN * 1000. / (ASD_COEFF * fy_mpa * math.sin(math.radians(alpha_deg)))


def diagonal_shear_resistance_kN(area_mm2, fy_mpa, alpha_deg):
    """[REF NBC105-2025 Annex A Eq. 5.5.2(b), printed p.79] Invert the area rule.

    For two groups with common grade and angle use the smaller area. This
    screens steel in shear only. Anchorage and combined actions are separate.
    """
    _positive(area_mm2=area_mm2, fy_mpa=fy_mpa, alpha_deg=alpha_deg)
    if alpha_deg >= 90:
        raise ValueError("0 < alpha < 90 degrees required")
    return ASD_COEFF * area_mm2 * fy_mpa * math.sin(math.radians(alpha_deg)) / 1000.


def diagonal_detailing(*, asd_mm2=None, bar_count=None, diameter_mm=None, confinement_spacing_mm=None,
                       development_length_mm=None, anchorage_mm=None):
    """Check one uniform group, using maximum spacing and minimum anchorage at either wall.

    [REF NBC105-2025 Annex A §5.5(2)–(3), pp.79–80]
    Evaluate both groups independently. The 100 mm text governs this screen. Figure 5-1
    also labels a perpendicular spacing of 350 mm, which does not relax the text.
    A spacing check alone cannot establish §4.3 confinement or combined action resistance.
    """
    inputs = dict(asd_mm2=asd_mm2, bar_count=bar_count, diameter_mm=diameter_mm,
                  confinement_spacing_mm=confinement_spacing_mm,
                  development_length_mm=development_length_mm, anchorage_mm=anchorage_mm)
    _positive(**{k: x for k, x in inputs.items() if x is not None})
    if bar_count is not None and type(bar_count) is not int:
        raise ValueError("bar_count must be an integer")
    missing = [k for k, x in inputs.items() if x is None]
    missing.extend(["special_confinement_4_3", "diagonals_alone_resist_eq_shear_moment_axial_compression"])
    area = None if bar_count is None or diameter_mm is None else bar_count * math.pi * diameter_mm**2 / 4.
    required = None if development_length_mm is None else ANCHORAGE_FACTOR * development_length_mm
    violations = []
    if bar_count is not None and bar_count < MIN_BARS_PER_GROUP:
        violations.append("TOO_FEW_DIAGONAL_BARS")
    if diameter_mm is not None and diameter_mm < MIN_DIAMETER_MM:
        violations.append("DIAGONAL_BAR_TOO_SMALL")
    if area is not None and asd_mm2 is not None and area < asd_mm2:
        violations.append("DIAGONAL_STEEL_AREA_SHORTFALL")
    if confinement_spacing_mm is not None and confinement_spacing_mm > MAX_CONFINEMENT_SPACING_MM:
        violations.append("CONFINEMENT_SPACING_EXCEEDED")
    if required is not None and anchorage_mm is not None and anchorage_mm < required:
        violations.append("INSUFFICIENT_WALL_ANCHORAGE")
    return dict(inputs=inputs, min_bar_count=MIN_BARS_PER_GROUP, min_diameter_mm=MIN_DIAMETER_MM,
                max_confinement_spacing_mm=MAX_CONFINEMENT_SPACING_MM, anchorage_factor=ANCHORAGE_FACTOR,
                provided_area_mm2=area, required_anchorage_mm=required, violations=violations,
                missing_evidence=missing, code_accepted=False)


def diagonal_design(*, vu_kN, fck_mpa, fy_mpa, alpha_deg, ln_m, depth_m, tw_m,
                    tau_ve_mpa=None, n_diagonal_groups=2):
    """Check earthquake stress separately from factored Vu and compute area per diagonal.

    [REF NBC105-2025 Annex A §5.5.2(a,b), printed pp.78–79]
    Missing earthquake stress leaves the trigger indeterminate even for a large Vu.
    """
    if n_diagonal_groups != 2:
        raise ValueError("The nominal strength model assumes two diagonals")
    trig_v, trig_tau = trigger_shear_kN(fck_mpa=fck_mpa, ln_m=ln_m, depth_m=depth_m, tw_m=tw_m)
    required = None if tau_ve_mpa is None else coupling_beam_diagonal_required(
        shear_stress_mpa=tau_ve_mpa, fck_mpa=fck_mpa, clear_span_mm=ln_m * 1000., depth_mm=depth_m * 1000.)
    asd = diagonal_area_mm2(vu_kN, fy_mpa, alpha_deg)
    vn = 2. * asd * fy_mpa * math.sin(math.radians(alpha_deg)) / 1000.
    return dict(tau_ve_mpa=tau_ve_mpa, trigger_tau_mpa=trig_tau, trigger_shear_kN=trig_v,
                diagonals_required=required, asd_mm2=asd, vn_nominal_kN=vn, vn_over_vu=vn / vu_kN,
                status="CONDITIONAL_DIAGONAL_SIZING_NOT_CAPACITY_VERIFICATION")


def hinge_for_demand(*, vu_kN, fck_mpa, fy_mpa, alpha_deg, ln_m=2.0, depth_m=1.5, tw_m=0.6,
                     e_kpa=33541020.0, nu=0.2, basis="TBI", tau_ve_mpa=None, rigidity=200.0, fc_cylinder_mpa=None):
    """Candidate strength for a research hinge. Modal demand is only a sizing proxy. ``fck_mpa`` is the cube strength, as NBC 105 uses it.

    The rotation limits of the hinge come from an American table, so they get the cylinder strength. ``fc_cylinder_mpa`` replaces it only to
    repeat an archived result: until 31 December 2026 the cube strength stood in its place.

    [REF components/sections/coupling_beam_hinge.py shear_hinge_backbone]
    """
    d = diagonal_design(vu_kN=vu_kN, fck_mpa=fck_mpa, fy_mpa=fy_mpa, alpha_deg=alpha_deg,
                        ln_m=ln_m, depth_m=depth_m, tw_m=tw_m, tau_ve_mpa=tau_ve_mpa)
    bf, sf = H.stiffness_factors(ln_m / depth_m, basis)
    kb = H.beam_shear_stiffness(e_kpa=e_kpa, nu=nu, ln_m=ln_m, depth_m=depth_m, tw_m=tw_m, bending_factor=bf, shear_factor=sf)
    bb = H.shear_hinge_backbone(vn_kN=d["vn_nominal_kN"], ln_m=ln_m, depth_m=depth_m, tw_m=tw_m, fc_cylinder_mpa=fc_cylinder_mpa or cylinder_strength(fck_mpa), k_beam_kN_per_m=kb,
                                rigidity=rigidity)
    return dict(design=d, backbone=bb, k_beam_kN_per_m=kb, stiffness_basis=basis)
