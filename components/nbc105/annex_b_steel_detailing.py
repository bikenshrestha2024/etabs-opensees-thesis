"""NBC 105:2025 Annex B structural-steel materials, connection and brace reference checks.

[REF NBC105-2025 Annex B §§7.1.1–7.1.4 printed pp.95–97]
Do not apply these capacities to SHS outriggers, BRB, FVD, generic link
objects, RC coupling beams or unverified non-seismic steel connections.
Link classification and I-section qualification require source model checks.
"""
from __future__ import annotations
import math

__all__ = ["seismic_link_rotation_limit_rad", "seismic_steel_material_review",
           "concentric_brace_slenderness", "connection_overstrength_review",
           "seismic_link_rotation_review"]

def _positive(v,name):
    if isinstance(v,bool):raise ValueError(f"{name} must be positive finite")
    try:x=float(v)
    except (ValueError,TypeError,OverflowError) as exc:
        raise ValueError(f"{name} must be positive finite") from exc
    if not math.isfinite(x) or x<=0:raise ValueError(f"{name} must be positive finite")
    return x

def seismic_link_rotation_limit_rad(*,link_length_m,mp_kNm,vp_kN,
                                    orientation,section_type,alpha=None):
    """Annex B §7.1.2–7.1.4 pp.96–97: link rotation limit by classification.

    [REF NBC105-2025 Annex B §§7.1.2–7.1.4, printed pp.96–97]
    Horizontal: short e <=1.6Mp/Vp, long e>=3Mp/Vp.
    Vertical: short e<=0.8(1+alpha)Mp/Vp, long e>=1.5(1+alpha)Mp/Vp.
    Short theta<=0.08 rad, long theta<=0.02 rad; intermediate interpolated.
    alpha (small/large end moment ratio) is needed for vertical links.
    section_type must explicitly certify that a real I-section seismic link
    is being evaluated; no SHS/FVD/BRB default is allowed. This is an
    acceptance limit ONLY, not a design/check of actual rotation.
    """
    # Annex B §7.1.1 explicitly limits seismic links to I sections.
    # A square hollow section outrigger or FVD must never be passed off as one.
    if str(section_type).strip().upper() not in ("I","I-SECTION"):
        raise ValueError("Annex B §7.1.1 permits seismic links of I section only")
    length=_positive(link_length_m,"link_length_m")
    m=_positive(mp_kNm,"mp_kNm")
    v=_positive(vp_kN,"vp_kN")
    orient=str(orientation).strip().lower()
    if orient=="horizontal":
        low=1.6*m/v;high=3.0*m/v
    elif orient=="vertical":
        if alpha is None:raise ValueError("alpha required for vertical link")
        a=float(alpha)
        if not math.isfinite(a) or not 0<=a<=1:
            raise ValueError("alpha must be a finite ratio between 0 and 1")
        low=.8*(1+a)*m/v;high=1.5*(1+a)*m/v
    else:
        raise ValueError("NBC Annex B seismic link must be horizontal/vertical EBF I-link, not a damper")
    if length<=low:return .08
    if length>=high:return .02
    return .08-(length-low)/(high-low)*(.08-.02)



def seismic_steel_material_review(*, fy_mpa, compact_or_plastic, inelastic_action=None,
                                  elongation_percent=None, charpy_at_0c_j=None, ultimate_mpa=None,
                                  measured_expected_yield_mpa=None):
    """Annex B §§2.1–2.3, printed p.86. Use grades and test data for the same steel.

    [REF NBC105-2025 Annex B §§2.1–2.3, printed p. 86]
    A missing equivalent-grade test result stays pending.
    """
    fy = _positive(fy_mpa, "fy_mpa")
    if type(compact_or_plastic) is not bool or (inelastic_action is not None and type(inelastic_action) is not bool):
        raise ValueError("Declare section class and, where necessary, expected inelastic action")
    checks = {}
    if fy not in (250, 275, 300, 350):
        checks = {
            "yield_limit_pass": fy <= 350 or (None if inelastic_action is None else not inelastic_action),
            "elongation_pass": None if elongation_percent is None else _positive(elongation_percent, "elongation_percent") >= 22,
            "charpy_at_0c_pass": None if charpy_at_0c_j is None else _positive(charpy_at_0c_j, "charpy_at_0c_j") >= 27,
            "ultimate_to_yield_pass": None if ultimate_mpa is None else _positive(ultimate_mpa, "ultimate_mpa") / fy >= 1.15,
        }
    grade_pass = False if False in checks.values() else None if None in checks.values() else True
    measured = measured_expected_yield_mpa is not None
    fye = _positive(measured_expected_yield_mpa, "measured_expected_yield_mpa") if measured else 1.25 * fy
    return dict(grade_pass=grade_pass, compact_or_plastic=compact_or_plastic,
                equivalent_grade_checks=checks, expected_yield_mpa=fye, expected_yield_measured=measured,
                material_overstrength_factor=fye/fy)


def concentric_brace_slenderness(*, brace_type, brace_length_mm, effective_length_factor,
                                 radius_gyration_mm, E_mpa, fy_mpa):
    """Check the concentric brace layout and KL/r limits, Eqs. 6.1.1 and 6.1.2.

    [REF NBC105-2025 Annex B §6.1.1, printed p.93]
    Use the governing effective length and radius of gyration. This is a
    slenderness check for ordinary concentric bracing.
    """
    if brace_type == "K":
        return dict(layout_allowed=False, slenderness_pass=False)
    if brace_type not in ("X", "V", "Inverted V"):
        raise ValueError("Choose X, V, inverted V or K concentric bracing")
    length = _positive(brace_length_mm, "brace_length_mm")
    k = _positive(effective_length_factor, "effective_length_factor")
    radius = _positive(radius_gyration_mm, "radius_gyration_mm")
    ratio = k*length/radius
    root = math.sqrt(_positive(E_mpa, "E_mpa")/_positive(fy_mpa, "fy_mpa"))
    lower = 4*root if brace_type == "X" else None
    upper = 6*root
    return dict(layout_allowed=True, slenderness=ratio, lower_exclusive=lower, upper_inclusive=upper,
                slenderness_pass=ratio <= upper and (lower is None or ratio > lower))


def connection_overstrength_review(*, member_plastic_resistance, connection_resistance,
                                    bolts_and_welds_share_force, gamma_ov=1.25):
    """Compare bolted or fillet-weld resistance in the same units as Ry.

    [REF NBC105-2025 Annex B §§2.2 and 3.1(c–d), printed pp.86–87]
    Resolve the resistance and each force component separately.
    """
    if type(bolts_and_welds_share_force) is not bool:
        raise ValueError("Declare whether bolts and welds share a force component")
    ry = _positive(member_plastic_resistance, "member_plastic_resistance")
    rd = _positive(connection_resistance, "connection_resistance")
    required = 1.1*_positive(gamma_ov, "gamma_ov")*ry
    return dict(required_resistance=required, provided_resistance=rd, resistance_pass=rd >= required,
                separate_force_paths=not bolts_and_welds_share_force,
                screen_pass=rd >= required and not bolts_and_welds_share_force)


def seismic_link_rotation_review(*, link_length_m, mp_kNm, vp_kN, orientation, section_type,
                                  alpha=None, rotation_rad=None):
    """Check the signed demand magnitude against the eligible I-link limit.

    [REF NBC105-2025 Annex B §§7.1.2–7.1.4, printed pp.96–97]
    """
    limit = seismic_link_rotation_limit_rad(link_length_m=link_length_m, mp_kNm=mp_kNm, vp_kN=vp_kN,
                                            orientation=orientation, section_type=section_type, alpha=alpha)
    if rotation_rad is None:
        return dict(rotation_limit_rad=limit, rotation_demand_rad=None, rotation_pass=None)
    if isinstance(rotation_rad, bool) or not math.isfinite(float(rotation_rad)):
        raise ValueError("The signed rotation demand must be finite")
    demand = abs(float(rotation_rad))
    return dict(rotation_limit_rad=limit, rotation_demand_rad=demand, rotation_pass=demand <= limit)
