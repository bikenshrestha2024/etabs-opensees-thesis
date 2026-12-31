"""NBC 105:2025 Annex A — strictly scoped RC shear-wall and column detailing helpers.

[REF NBC105-2025 Annex A §§5.1–5.9, printed pp.76–80]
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
    "rc_column_confinement_requirement","rc_wall_shear_design",
    "rc_wall_construction_joint","rc_wall_boundary_length_mm",
    "rc_wall_detailing_screen","boundary_steel_screen",
    "rc_material_review","coupling_beam_diagonal_area",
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

def rc_material_review(*, building_height_m, concrete_grade_mpa, rebar_grade_mpa,
                       actual_ultimate_mpa, actual_yield_or_proof_mpa,
                       deformed_tmt=None, elongation_percent=None):
    """Check the reported concrete grade and reinforcement test data.

    [REF NBC105-2025 Annex A §§2.1–2.2, printed p.58]
    Elongation is a percentage. Yield can be the actual 0.2% proof stress.
    """
    height = _positive(building_height_m, "building_height_m")
    concrete = _positive(concrete_grade_mpa, "concrete_grade_mpa")
    grade = _positive(rebar_grade_mpa, "rebar_grade_mpa")
    ultimate = _positive(actual_ultimate_mpa, "actual_ultimate_mpa")
    yield_strength = _positive(actual_yield_or_proof_mpa, "actual_yield_or_proof_mpa")
    if deformed_tmt is not None and type(deformed_tmt) is not bool:
        raise ValueError("Confirm whether the steel is deformed and thermo-mechanically treated")
    elongation = None if elongation_percent is None else _nonnegative(elongation_percent, "elongation_percent")
    minimum_concrete = 25 if height > 12 else 20
    strength_ratio = ultimate / yield_strength
    if grade <= 415:
        grade_pass = True
    elif deformed_tmt is False or (elongation is not None and elongation <= 14.5):
        grade_pass = False
    elif deformed_tmt is True and elongation is not None:
        grade_pass = True
    else:
        grade_pass = None
    return dict(minimum_concrete_grade_mpa=minimum_concrete, concrete_grade_pass=concrete >= minimum_concrete,
                reinforcement_grade_pass=grade_pass, actual_ultimate_to_yield_ratio=strength_ratio,
                minimum_actual_strength_ratio=1.15, actual_strength_ratio_pass=strength_ratio >= 1.15)


def coupling_beam_diagonal_area(*, factored_shear_kn, fy_mpa, diagonal_angle_deg, tension_development_mm):
    """Compute the steel area and anchorage for each required diagonal.

    [REF NBC105-2025 Annex A §5.5.2(b) and §5.5(3), printed p.79]
    Apply after the §5.5.2(a) trigger or independent diagonal design decision.
    Enter the independently determined tension development length in mm.
    """
    shear = _nonnegative(factored_shear_kn, "factored_shear_kn")
    fy = _positive(fy_mpa, "fy_mpa")
    angle = _positive(diagonal_angle_deg, "diagonal_angle_deg")
    development = _positive(tension_development_mm, "tension_development_mm")
    if angle >= 90:
        raise ValueError("The diagonal angle to the horizontal must be below 90 degrees")
    area = (1000 * shear) / (1.74 * fy * math.sin(math.radians(angle)))
    return dict(design_area_each_diagonal_mm2=area,
                minimum_area_each_diagonal_mm2=max(area, 4 * math.pi * 8**2 / 4),
                minimum_bars_each_diagonal=4, minimum_bar_diameter_mm=8,
                maximum_confinement_spacing_mm=100, minimum_anchorage_mm=1.5 * development)


WALL_WEB_MIN_RATIO = .0025
BOUNDARY_VERTICAL_MIN_RATIO = .008
BOUNDARY_VERTICAL_MAX_RATIO = .06
BOUNDARY_PRACTICAL_UPPER_RATIO = .04


def rc_wall_shear_design(*, thickness_mm, wall_length_mm, fck_mpa, fy_mpa,
                         vertical_ratio, horizontal_spacing_mm, factored_shear_kn,
                         rectangular=False, effective_depth_mm=None):
    """Factored shear magnitude (kN) and total horizontal steel per spacing (mm²).

    [REF NBC105-2025 Annex A Eqs. 5.2.1–5.2.4, printed p.77]
    An effective depth is compulsory unless an explicitly rectangular section is
    declared. The code uses percent vertical steel, inputs are fractional ratios.
    """
    t = _positive(thickness_mm, "thickness_mm")
    length = _positive(wall_length_mm, "wall_length_mm")
    fck = _positive(fck_mpa, "fck_mpa")
    fy = _positive(fy_mpa, "fy_mpa")
    pt = 100 * _positive(vertical_ratio, "vertical_ratio")
    if pt >= 100 or type(rectangular) is not bool:
        raise ValueError("Expected a fractional steel ratio and explicit rectangular flag")
    spacing = _positive(horizontal_spacing_mm, "horizontal_spacing_mm")
    force_n = 1000 * _nonnegative(factored_shear_kn, "factored_shear_kn")
    if effective_depth_mm is None and rectangular:
        effective_depth_mm = .8 * length
    d = _positive(effective_depth_mm, "effective_depth_mm")
    if d > length:
        raise ValueError("Effective depth exceeds wall length")
    tau = force_n / (t*d)
    # fck is the cube strength. The 0.8 is printed in these two formulas and stays 0.8, whatever the conversion to cylinder strength is.
    beta = max(.8*fck/(6.89*pt), 1.)
    tc = .85*math.sqrt(.8*fck)*(math.sqrt(1+5*beta)-1)/(6*beta)
    limit = .62*math.sqrt(fck)
    minimum = WALL_WEB_MIN_RATIO*t*spacing
    required = max(minimum, (force_n-tc*t*d)/(.87*fy*(d/spacing)))
    # Printed §5.2(4) distinguishes > and < only. Flag exact equality.
    return dict(effective_depth_mm=d, shear_stress_mpa=tau, beta=beta,
                concrete_shear_strength_mpa=tc, maximum_shear_strength_mpa=limit,
                redesign_required=tau > limit, at_maximum_review=tau == limit,
                minimum_horizontal_mm2=minimum,
                calculated_horizontal_mm2=required, required_horizontal_mm2=required if tau < limit else None)


def rc_wall_construction_joint(*, gross_area_mm2, shear_stress_mpa, axial_force_kn, fy_mpa):
    """Horizontal construction joint only. Signed Pu in kN, compression positive.

    [REF NBC105-2025 Annex A Eq. 5.7 printed p.80]
    A nonpositive expression does not waive the requirement for crossing bars.
    """
    area = _positive(gross_area_mm2, "gross_area_mm2")
    tau = _nonnegative(shear_stress_mpa, "shear_stress_mpa")
    fy = _positive(fy_mpa, "fy_mpa")
    if isinstance(axial_force_kn, bool):
        raise ValueError("axial_force_kn must be finite")
    pu = float(axial_force_kn)
    if not math.isfinite(pu):
        raise ValueError("axial_force_kn must be finite")
    ratio = max(0., .92/fy*(tau-1000*pu/area))
    return dict(minimum_vertical_ratio=ratio, minimum_vertical_mm2=ratio*area,
                crossing_vertical_bars_required=True)


def rc_wall_boundary_length_mm(wall_length_mm):
    """Each physical end of a required zone. [REF NBC105-2025 Annex A §5.3(2), printed p. 78]"""
    return .2 * _positive(wall_length_mm, "wall_length_mm")


def rc_wall_detailing_minima(*,thickness_mm,wall_length_mm,coupled,
                             fck_mpa,shear_stress_mpa,horizontal_ratio,
                             vertical_ratio,bar_diameter_mm,bar_spacing_mm,
                             reinforcement_curtains):
    """Annex A §5.1 pp.76–77: minimum special RC shear wall checks.

    [REF NBC105-2025 Annex A §5.1, printed p.76]
    A building with coupled walls needs >=300 mm; otherwise special wall >=150 mm.
    l_w/t_w>=4; reinforcement ratio >=0.0025 each direction.
    Two curtains if t>=200 mm or tau_v>0.25sqrt(fck).
    Longitudinal bar diameter <=t/10; maximum spacing
    min(l_w/5,3t_w,450 mm).
    """
    if any(x is None for x in (coupled, fck_mpa, shear_stress_mpa, horizontal_ratio,
                                vertical_ratio, bar_diameter_mm, bar_spacing_mm, reinforcement_curtains)):
        raise ValueError("Complete wall minima require all inputs")
    return rc_wall_detailing_screen(thickness_mm=thickness_mm, wall_length_mm=wall_length_mm,
        coupled=coupled, fck_mpa=fck_mpa, shear_stress_mpa=shear_stress_mpa,
        horizontal_ratio=horizontal_ratio, vertical_ratio=vertical_ratio,
        bar_diameter_mm=bar_diameter_mm, bar_spacing_mm=bar_spacing_mm,
        reinforcement_curtains=reinforcement_curtains)


def rc_wall_detailing_screen(*, thickness_mm, wall_length_mm, coupled=None,
                             fck_mpa=None, shear_stress_mpa=None, horizontal_ratio=None,
                             vertical_ratio=None, bar_diameter_mm=None, bar_spacing_mm=None,
                             reinforcement_curtains=None):
    """Partial §5.1 screen. No pass is possible with incomplete inputs.

    [REF NBC105-2025 Annex A §5.1 printed p.76]
    Coupled denotes a building with coupled walls. Use the maximum spacing
    across directions and maximum longitudinal bar size in the wall part.
    """
    t = _positive(thickness_mm, "thickness_mm")
    length = _positive(wall_length_mm, "wall_length_mm")
    if coupled is not None and type(coupled) is not bool:
        raise ValueError("coupled must be bool")
    minimum = 300 if coupled else 150
    max_dia = t/10.
    max_spacing = min(length/5., 3.*t, 450.)
    violations = []
    missing = []
    if coupled is None:
        missing.append("coupled")
    if t < minimum:
        violations.append("THICKNESS_LT_COUPLED_MINIMUM" if coupled else "THICKNESS_LT_SPECIAL_MINIMUM")
    if length/t < 4.:
        violations.append("WALL_LENGTH_TO_THICKNESS_LT_4")
    for name, ratio in (("horizontal", horizontal_ratio), ("vertical", vertical_ratio)):
        if ratio is None:
            missing.append(name+"_ratio")
        elif _nonnegative(ratio, name+"_ratio") < WALL_WEB_MIN_RATIO:
            violations.append(name.upper()+"_REBAR_RATIO_LT_0_0025")
        elif float(ratio) >= 1:
            raise ValueError("Expected fractional area ratios below 1")
    for name, value, limit, violation in (
        ("bar_diameter_mm", bar_diameter_mm, max_dia, "LONGITUDINAL_BAR_DIAMETER_TOO_LARGE"),
        ("bar_spacing_mm", bar_spacing_mm, max_spacing, "BAR_SPACING_TOO_LARGE"),
    ):
        if value is None:
            missing.append(name)
        elif _positive(value, name) > limit:
            violations.append(violation)
    curtains_required = True if t >= 200 else None
    tau = None if shear_stress_mpa is None else _nonnegative(shear_stress_mpa, "shear_stress_mpa")
    strength = None if fck_mpa is None else _positive(fck_mpa, "fck_mpa")
    if tau is not None and strength is not None:
        curtains_required = t >= 200 or tau > .25 * math.sqrt(strength)
    elif curtains_required is None:
        missing.append("factored_shear_and_fck_for_curtains")
    if reinforcement_curtains is None:
        missing.append("reinforcement_curtains")
    elif type(reinforcement_curtains) is not int or reinforcement_curtains < 1:
        raise ValueError("reinforcement_curtains must be a positive integer")
    elif curtains_required and reinforcement_curtains < 2:
        violations.append("TWO_REINFORCEMENT_CURTAINS_REQUIRED")
    return {
        "geometry_and_rebar_minima_pass":not violations and not missing,
        "violations":violations, "missing_evidence":missing,
        "min_thickness_mm":minimum if coupled is not None else None,
        "min_wall_length_over_thickness":4.,
        "min_horizontal_ratio":WALL_WEB_MIN_RATIO,
        "min_vertical_ratio":WALL_WEB_MIN_RATIO,
        "max_bar_diameter_mm":max_dia,
        "max_bar_spacing_mm":max_spacing,
        "two_curtains_required":curtains_required,
        "scope":"ONLY_ANNEX_A_5_1_MINIMA_NOT_SHEAR_FLEXURE_OR_COUPLING_APPROVAL",
    }


def boundary_steel_screen(longitudinal_ratio):
    """[REF NBC105-2025 Annex A §5.3(4), p.78] 4% is a congestion advisory."""
    ratio = None if longitudinal_ratio is None else _nonnegative(longitudinal_ratio, "longitudinal_ratio")
    return dict(ratio_pass=None if ratio is None else BOUNDARY_VERTICAL_MIN_RATIO <= ratio <= BOUNDARY_VERTICAL_MAX_RATIO,
                practical_ratio_exceeded=None if ratio is None else ratio > BOUNDARY_PRACTICAL_UPPER_RATIO,
                practical_ratio_upper=BOUNDARY_PRACTICAL_UPPER_RATIO,
                minimum_vertical_ratio=BOUNDARY_VERTICAL_MIN_RATIO, maximum_vertical_ratio=BOUNDARY_VERTICAL_MAX_RATIO)


def rc_wall_boundary_element_requirement(*,fck_mpa,extreme_compression_mpa,
                                          wall_length_mm,longitudinal_ratio=None,
                                          boundary_below=False):
    """Annex A §5.3 p.78: >0.2fck triggers boundaries, length 0.2lw each end.

    [REF NBC105-2025 Annex A §5.3, printed p.78]
    Boundary reinforcement range 0.8% to 6% (practical upper 4% noted).
    Design stress MUST be from a gross-section linear elastic calculation.
    """
    fck=_positive(fck_mpa,"fck_mpa")
    stress=_nonnegative(extreme_compression_mpa,"extreme_compression_mpa")
    length=_positive(wall_length_mm,"wall_length_mm")
    if type(boundary_below) is not bool:
        raise ValueError("boundary_below must be bool")
    required=stress>.2*fck or (boundary_below and stress>=.15*fck)
    return {
        "boundary_required":required,
        "boundary_length_each_end_mm":rc_wall_boundary_length_mm(length),
        "may_discontinue":stress<.15*fck,
        **boundary_steel_screen(longitudinal_ratio),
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
    if add_v<=0 or add_v<inter_v/2.:
        missing.append("VERTICAL_ADDITIONAL_BAR_AREA_EACH_SIDE_INSUFFICIENT")
    if add_h<=0 or add_h<inter_h/2.:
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


def rc_closed_link(*, gross_area_mm2, core_area_mm2, long_side_mm, short_side_mm,
                   spacing_mm, longitudinal_diameter_mm, link_diameter_mm,
                   fck_mpa, fy_hoop_mpa, section_least_dimension_mm=None):
    """Check one rectangular link with an explicitly drawn tributary cell.

    [REF NBC105-2025 Annex A §4.3(b),(c), Eq. 4.3.3, printed pp.68–69]
    The sides and core area use the outer hoop face. A link wider than the
    printed limit fails even when its steel area is adequate. Supply the least
    gross section dimension for clause 4.3(b). The hoop short side is used
    as a conservative limit when that dimension is unavailable. The caller
    must verify bar engagement and consistent tributary areas.
    """
    gross = _positive(gross_area_mm2, "gross_area_mm2")
    core = _positive(core_area_mm2, "core_area_mm2")
    h = _positive(long_side_mm, "long_side_mm")
    b = _positive(short_side_mm, "short_side_mm")
    spacing = _positive(spacing_mm, "spacing_mm")
    db = _positive(longitudinal_diameter_mm, "longitudinal_diameter_mm")
    dt = _positive(link_diameter_mm, "link_diameter_mm")
    fck = _positive(fck_mpa, "fck_mpa")
    fy = _positive(fy_hoop_mpa, "fy_hoop_mpa")
    if core > gross or b > h or not math.isclose(core, h*b, rel_tol=1e-9):
        raise ValueError("Use an ordered, rectangular hoop with matching core and gross areas")
    bc = b if section_least_dimension_mm is None else _positive(
        section_least_dimension_mm, "section_least_dimension_mm")
    if bc < b:
        raise ValueError("Gross section dimension cannot be smaller than the hoop short side")
    limit = min(bc/4., 8.*db, 100.)
    strength_term = spacing*h*fck/fy
    ash = strength_term*max(.18*(gross/core - 1.), .05)
    provided = math.pi*dt**2/4.
    checks = {"link_dimension": h <= 300., "spacing": spacing <= limit,
              "link_diameter": dt >= 8., "link_area": provided >= ash}
    return {"ash_required_mm2": ash, "ash_provided_mm2": provided,
            "max_spacing_mm": limit, "checks": checks, "pass": all(checks.values())}


def rc_straight_diagonal_ends(*, span_mm, depth_mm, axis_offset_mm, tension_development_mm):
    """Project straight diagonal development from both wall faces.

    [REF NBC105-2025 Annex A §5.5(3), Fig. 5-1, printed pp.79–80]
    Coordinates are relative to the beam soffit and opening faces. The returned
    axial path is 1.5 Ld. Check the full cage and covers against the actual
    adjacent wall geometry before assigning any anchorage.
    """
    span = _positive(span_mm, "span_mm")
    depth = _positive(depth_mm, "depth_mm")
    offset = _positive(axis_offset_mm, "axis_offset_mm")
    length = 1.5*_positive(tension_development_mm, "tension_development_mm")
    if offset >= depth/2.:
        raise ValueError("Diagonal endpoints must have positive vertical separation")
    theta = math.atan2(depth - 2.*offset, span)
    rise = length*math.sin(theta)
    return {"angle_deg": math.degrees(theta), "length_mm": length,
            "horizontal_mm": length*math.cos(theta), "rise_mm": rise,
            "upper_end_z_mm": depth - offset + rise, "lower_end_z_mm": offset - rise}
