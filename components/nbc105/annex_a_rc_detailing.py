"""NBC 105:2025 Annex A — strictly scoped RC shear-wall and column detailing helpers.

[REF NBC105-2025 Annex A §§5.1,5.3,5.5, printed pp.76–79]
These calculate only explicit, independently checkable geometric and material
minima for the user's wall interpretation. They do not design the full wall,
boundary zone, coupling beam, opening reinforcement, or verify demand/capacity.

Column helper (added 2026-12-01): [REF NBC105-2025 Annex A §§4.2.2, 4.2.3, 4.3,
printed pp.65-69, equations 4.3.1 and 4.3.3 read from the page image] geometric
and material minima for rectangular-link columns only; no capacity design,
no joint shear, no demand check.
"""
from __future__ import annotations
import math

__all__=[
    "rc_wall_detailing_minima","rc_wall_boundary_element_requirement",
    "coupling_beam_diagonal_required","rc_wall_opening_rebar_review",
    "rc_column_confinement_requirement",
]

def _positive(value,name):
    if isinstance(value,bool):
        raise ValueError(f"{name} must be finite positive")
    try: f=float(value)
    except (ValueError,TypeError,OverflowError) as exc:
        raise ValueError(f"{name} must be finite positive") from exc
    if not math.isfinite(f) or f<=0:
        raise ValueError(f"{name} must be finite positive")
    return f

def _nonnegative(value,name):
    if isinstance(value,bool):
        raise ValueError(f"{name} must be finite nonnegative")
    try: f=float(value)
    except (ValueError,TypeError,OverflowError) as exc:
        raise ValueError(f"{name} must be finite nonnegative") from exc
    if not math.isfinite(f) or f<0:
        raise ValueError(f"{name} must be finite nonnegative")
    return f

def rc_wall_detailing_minima(*,thickness_mm,wall_length_mm,coupled,
                             fck_mpa,shear_stress_mpa,horizontal_ratio,
                             vertical_ratio,bar_diameter_mm,bar_spacing_mm,
                             reinforcement_curtains):
    """Annex A §5.1 pp.76–77: minimum special RC shear wall checks.

    [REF NBC105-2025 Annex A §5.1, printed p.76]
    A fully coupled wall needs >=300 mm; otherwise special wall >=150 mm.
    l_w/t_w>=4; reinforcement ratio >=0.0025 each direction.
    Two curtains if t>=200 mm or tau_v>0.25sqrt(fck).
    Longitudinal bar diameter <=t/10; maximum spacing
    min(l_w/5,3t_w,450 mm).
    """
    t=_positive(thickness_mm,"thickness_mm")
    length=_positive(wall_length_mm,"wall_length_mm")
    if type(coupled) is not bool:raise ValueError("coupled must be bool")
    strength=_positive(fck_mpa,"fck_mpa")
    tau=_nonnegative(shear_stress_mpa,"shear_stress_mpa")
    rh=_nonnegative(horizontal_ratio,"horizontal_ratio")
    rv=_nonnegative(vertical_ratio,"vertical_ratio")
    db=_positive(bar_diameter_mm,"bar_diameter_mm")
    spacing=_positive(bar_spacing_mm,"bar_spacing_mm")
    if (isinstance(reinforcement_curtains,bool)
        or not isinstance(reinforcement_curtains,int)
        or reinforcement_curtains<1):
        raise ValueError("reinforcement_curtains must be a positive integer")
    minimum=300 if coupled else 150
    max_dia=t/10.
    max_spacing=min(length/5.,3.*t,450.)
    curtains_required=t>=200. or tau>0.25*math.sqrt(strength)
    violations=[]
    if t<minimum:violations.append("THICKNESS_LT_COUPLED_MINIMUM" if coupled
                                  else "THICKNESS_LT_SPECIAL_MINIMUM")
    if length/t<4.:violations.append("WALL_LENGTH_TO_THICKNESS_LT_4")
    if rh<.0025:violations.append("HORIZONTAL_REBAR_RATIO_LT_0_0025")
    if rv<.0025:violations.append("VERTICAL_REBAR_RATIO_LT_0_0025")
    if db>max_dia:violations.append("LONGITUDINAL_BAR_DIAMETER_TOO_LARGE")
    if spacing>max_spacing:violations.append("BAR_SPACING_TOO_LARGE")
    if curtains_required and reinforcement_curtains<2:
        violations.append("TWO_REINFORCEMENT_CURTAINS_REQUIRED")
    return {
        "geometry_and_rebar_minima_pass":not violations,
        "violations":violations,
        "min_thickness_mm":minimum,
        "min_wall_length_over_thickness":4.,
        "min_horizontal_ratio":.0025,
        "min_vertical_ratio":.0025,
        "max_bar_diameter_mm":max_dia,
        "max_bar_spacing_mm":max_spacing,
        "two_curtains_required":curtains_required,
        "scope":"ONLY_ANNEX_A_5_1_MINIMA_NOT_SHEAR_FLEXURE_OR_COUPLING_APPROVAL",
    }

def rc_wall_boundary_element_requirement(*,fck_mpa,extreme_compression_mpa,
                                          wall_length_mm,longitudinal_ratio):
    """Annex A §5.3 p.78: >0.2fck triggers boundaries, length 0.2lw each end.

    [REF NBC105-2025 Annex A §5.3, printed p.78]
    Boundary reinforcement range 0.8% to 6% (practical upper 4% noted).
    Design stress MUST be from a gross-section linear elastic calculation.
    """
    fck=_positive(fck_mpa,"fck_mpa")
    stress=_nonnegative(extreme_compression_mpa,"extreme_compression_mpa")
    length=_positive(wall_length_mm,"wall_length_mm")
    ratio=_nonnegative(longitudinal_ratio,"longitudinal_ratio")
    required=stress>.2*fck
    return {
        "boundary_required":required,
        "boundary_length_each_end_mm":.2*length,
        "ratio_pass":.008<=ratio<=.06,
        "practical_ratio_upper":.04,
        "stress_trigger_mpa":.2*fck,
        "discontinuation_stress_below_mpa":.15*fck,
        "scope":"GROSS_SECTION_LINEAR_COMPRESSION_REQUIRED_NOT_FULL_BOUNDARY_CAPACITY",
    }

def coupling_beam_diagonal_required(*,shear_stress_mpa,fck_mpa,
                                    clear_span_mm,depth_mm):
    """Annex A §5.5.2(a) p.78: tau_ve >0.1 sqrt(fck)*Ls/D.

    [REF NBC105-2025 Annex A §5.5.2(a), printed p.78]
    If true, diagonal reinforcement alone must resist induced actions;
    this function makes no claim of reinforcement or anchorage sufficiency.
    """
    stress=_nonnegative(shear_stress_mpa,"shear_stress_mpa")
    strength=_positive(fck_mpa,"fck_mpa")
    span=_positive(clear_span_mm,"clear_span_mm")
    depth=_positive(depth_mm,"depth_mm")
    return stress>.1*math.sqrt(strength)*span/depth

def rc_wall_opening_rebar_review(*,interrupted_vertical_mm2,
                                 interrupted_horizontal_mm2,
                                 additional_vertical_each_side_mm2,
                                 additional_horizontal_each_side_mm2,
                                 vertical_bars_full_storey,
                                 horizontal_bars_development_length,
                                 critical_opening_plane_shear_checked):
    """Annex A §5.6 p.79: replace interrupted steel at opening edges.

    [REF NBC105-2025 Annex A §5.6, printed p.79]
    Area of additional vertical/horizontal bars must match respective
    interrupted bars and be split at least half each side. Vertical
    extension for complete storey; horizontal development length beyond
    opening edge; critical wall horizontal-plane shear must be reviewed.
    This is a detailing checklist, NOT a reinforcement design or wall check.
    """
    inter_v=_nonnegative(interrupted_vertical_mm2,"interrupted_vertical_mm2")
    inter_h=_nonnegative(interrupted_horizontal_mm2,"interrupted_horizontal_mm2")
    add_v=_nonnegative(additional_vertical_each_side_mm2,
                       "additional_vertical_each_side_mm2")
    add_h=_nonnegative(additional_horizontal_each_side_mm2,
                       "additional_horizontal_each_side_mm2")
    flags={
        "vertical_bars_full_storey":vertical_bars_full_storey,
        "horizontal_bars_development_length":horizontal_bars_development_length,
        "critical_opening_plane_shear_checked":critical_opening_plane_shear_checked,
    }
    if any(type(v) is not bool for v in flags.values()):
        raise ValueError("opening installation and shear checks must be explicit booleans")
    missing=[]
    if add_v<inter_v/2.:
        missing.append("VERTICAL_ADDITIONAL_BAR_AREA_EACH_SIDE_INSUFFICIENT")
    if add_h<inter_h/2.:
        missing.append("HORIZONTAL_ADDITIONAL_BAR_AREA_EACH_SIDE_INSUFFICIENT")
    if not vertical_bars_full_storey:
        missing.append("VERTICAL_BARS_NOT_FULL_STOREY")
    if not horizontal_bars_development_length:
        missing.append("HORIZONTAL_TENSION_DEVELOPMENT_NOT_VERIFIED")
    if not critical_opening_plane_shear_checked:
        missing.append("CRITICAL_PLANE_SHEAR_NOT_CHECKED")
    return {
        "checklist_pass":not missing,
        "missing":missing,
        "required_vertical_each_side_mm2":inter_v/2.,
        "required_horizontal_each_side_mm2":inter_h/2.,
        "scope":"OPENING_DETAIL_CHECKLIST_NOT_COUPLED_WALL_DESIGN_CERTIFICATE",
    }


def rc_column_confinement_requirement(*,width_mm,depth_mm,clear_length_mm,
        cover_mm,longitudinal_bar_diameter_mm,longitudinal_bar_count,
        hoop_diameter_mm,hoop_spacing_mm,leg_spacing_mm,fck_mpa,fy_hoop_mpa):
    """Annex A §4.2.2, §4.2.3 and §4.3 minima for a rectangular-link RC column.

    [REF NBC105-2025 Annex A §§4.2.2, 4.2.3, 4.3, printed pp.65-69]
    Computed (all lengths mm, strengths MPa):
    * l_o = max(Dc, l_cl/6, 450)                       (4.3.1)
    * spacing limit = min(Bc/4, 8 d_b, 100)            (4.3 b)
    * Ash,min = max(0.18 s h (fck/fy)(Ag/Acc - 1), 0.05 s h fck/fy)   (4.3.3)
      with h = 300 mm (the printed upper bound for the longer link dimension, so
      this is the most demanding value a single link can be required to meet) and
      Acc the overall core area measured to the OUTER face of the hoops,
      ``cover_mm`` being the clear cover to the hoop's outer face.
    * Ash,provided is the area of the single bar forming a link (printed wording).
    * 4.2.2: >= 8 bars, 0.01 <= rho <= 0.04, d_b >= 12; 4.2.3: hoop >= 8 mm, leg
      spacing <= 300 mm, spacing <= half the least lateral dimension.
    fck is the characteristic CUBE strength as printed. The result is a checklist
    of printed minima, not a design, and says nothing about demand or capacity.
    """
    b=_positive(width_mm,"width_mm"); d=_positive(depth_mm,"depth_mm")
    lcl=_positive(clear_length_mm,"clear_length_mm")
    cover=_nonnegative(cover_mm,"cover_mm")
    db=_positive(longitudinal_bar_diameter_mm,"longitudinal_bar_diameter_mm")
    n=_positive(longitudinal_bar_count,"longitudinal_bar_count")
    dh=_positive(hoop_diameter_mm,"hoop_diameter_mm")
    sv=_positive(hoop_spacing_mm,"hoop_spacing_mm")
    leg=_positive(leg_spacing_mm,"leg_spacing_mm")
    fck=_positive(fck_mpa,"fck_mpa"); fy=_positive(fy_hoop_mpa,"fy_hoop_mpa")
    if 2.*cover>=min(b,d):
        raise ValueError("cover leaves no core")
    ag=b*d; acc=(b-2.*cover)*(d-2.*cover)
    dc=max(b,d); bc=min(b,d)
    lo=max(dc,lcl/6.,450.)
    spacing_limit=min(bc/4.,8.*db,100.)
    h=300.
    ash_min=max(.18*sv*h*(fck/fy)*(ag/acc-1.),.05*sv*h*fck/fy)
    ash_provided=math.pi*dh*dh/4.
    rho=n*math.pi*db*db/4./ag
    checks={
        "min_bar_count_8":n>=8,
        "rho_between_0.01_and_0.04":.01<=rho<=.04,
        "min_long_bar_diameter_12":db>=12.,
        "min_hoop_diameter_8":dh>=8.,
        "leg_spacing_le_300":leg<=300.,
        "spacing_le_half_least_dimension":sv<=bc/2.,
        "spacing_le_special_confinement_limit":sv<=spacing_limit,
        "ash_provided_ge_required":ash_provided>=ash_min,
    }
    return {
        "lo_mm":lo,"special_spacing_limit_mm":spacing_limit,
        "ash_required_mm2":ash_min,"ash_provided_mm2":ash_provided,
        "longitudinal_ratio":rho,"gross_area_mm2":ag,"core_area_outer_mm2":acc,
        "checks":checks,"all_printed_minima_pass":all(checks.values()),
        "scope":"PRINTED_MINIMA_CHECKLIST_NOT_COLUMN_DESIGN_OR_CAPACITY",
    }
