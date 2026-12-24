# RESEARCH MATERIAL TRANSFER NOTE: nominal Fe500/Concrete01 and PEER FSAM cards
# are literature/assumption inputs; they are NOT project-confirmed reinforcement schedules.
# Web/core/boundary confinement, actual axial load and cyclic protocols require calibration.
# Primary benchmark: Kolozvari, Orakcal and Wallace, PEER Report 2015/12.
# Model family: Kolozvari, Lopez and Massone (2023), DOI:10.1016/j.engstruct.2023.116700.
"""Literature-informed building parameters. Research assignment, not calibration.

PEER 2015/12 Appendix B.3 supplies the ConcreteCM/SteelMPF web card.
https://peer.berkeley.edu/sites/default/files/webpeer-2015-12-kristijan_kolozvari_kutay_orakcal_john_wallace.pdf
Kolozvari, Lopez & Massone (2023), Engineering Structures 294, 116700:
https://doi.org/10.1016/j.engstruct.2023.116700
https://kkolozvari.github.io/E-SFI-MVLEM-3D/
The latter supplies the ELEMENT formulation; its SD-06 material calibration
is not claimed. No boundary-confinement enhancement is assigned to this core.
[REF R01 PEER 2015/12 Appendix B.3 and Figure 2.22 (wall steel and concrete); L031 Mander et al. (1988), doi:10.1061/(ASCE)0733-9445(1988)114:8(1804) (confined column core); NBC105-2025 §9.3.1.1, printed p. 45; OpenSees documentation: SteelMPF]
"""
from pathlib import Path
import copy, json, os, math
from components.sections.verified_source_values import value as _verified_value

ROOT=Path(__file__).resolve().parents[2]

# Open intervals from the existing PEER Appendix A.3 command-range register.
_FSAM_OPEN_BOUNDS = {
    'wall.fsam_nu': (0., _verified_value('peer2015_12.fsam.nu_range_max', '1')),
    'wall.fsam_alpha': (0., _verified_value('peer2015_12.fsam.alfadow_range_max', '1')),
}

MATERIAL_OVERRIDE_BOUNDS = {
    'brace.fy_mpa': (1., 1000.),
    'brace.E_mpa': (1000., 1000000.),
    'brace.b': (0., .5),
    'frame.cover_fc_mpa': (1., 150.),
    'frame.cover_epsc0': (-.1, -1e-8),
    'frame.cover_fcu_mpa': (0., 150.),
    'frame.cover_epsU': (-.1, -1e-8),
    'frame.core_fcc_mpa': (1., 150.),
    'frame.core_epsc0': (-.1, -1e-8),
    'frame.core_fpcu_mpa': (0., 150.),
    'frame.core_epsU': (-.1, -1e-8),
    'frame.rebar_fy_mpa': (1., 1500.),
    'frame.E0_mpa': (10000., 300000.),
    'frame.steel_b': (0., .5),
    'frame.steel_R0': (1., 50.),
    'frame.steel_cR1': (.001, .999999),
    'frame.steel_cR2': (.001, 1.),
    'wall.fpcc_mpa': (-300., -1.),
    'wall.epcc': (-.1, -1e-8),
    'wall.Ec_mpa': (1000., 100000.),
    'wall.rc': (.01, 100.),
    'wall.xcrn': (.01, 100.),
    'wall.ft_mpa': (0., 100.),
    'wall.et': (1e-8, .1),
    'wall.rt': (.01, 100.),
    'wall.xcrp': (.01, 100000.),
    'wall.fyp_mpa': (1., 1500.),
    'wall.fyn_mpa': (1., 1500.),
    'wall.E0_mpa': (10000., 300000.),
    'wall.bp': (0., .5),
    'wall.bn': (0., .5),
    'wall.R0': (1., 50.),
    'wall.cR1': (.001, .999999),
    'wall.cR2': (.001, 1.),
    'wall.a1': (0., 10.),
    'wall.a2': (0., 10.),
    'wall.a3': (0., 10.),
    'wall.a4': (0., 10.),
    'wall.rho_x': (.0001, .1),
    'wall.rho_y': (.0001, .1),
    **_FSAM_OPEN_BOUNDS,
}

MATERIAL_PARAMETER_REFERENCES = {
    'brace.fy_mpa': {
        'meaning': 'Nominal yield stress used by the Steel01 uniaxial law for the 112 ordinary axial SHS brace idealizations.',
        'baseline_mpa': 345.,
        'baseline_basis': 'Source-model material: ETABS assigns material Fe345 to all 112 350*350*16 SHS braces (Saved_Project_V156 section assignment audit). 345 MPa is the nominal value implied by that designation; the ETABS yield value itself is not in the export and no mill test report is available. Nominal minimum, not expected strength.',
        'candidate_basis': 'Priority order: Indian/Nepal practice first. 310 and 355 MPa are the IS 4923 hollow-section grades YSt 310 and YSt 355 (2017 edition); 345 MPa is the source-model Fe345 baseline (also the ASTM A500 Grade C rectangular nominal minimum, the international fallback); 379.5 MPa = 1.1 x Fe345 is the project expected-strength convention. Standards not opened here; confirm against the project drawings.',
        'references': [
            {
                'title': 'OpenSees Steel01 Material documentation',
                'url': 'https://opensees.berkeley.edu/wiki/index.php/Steel01_Material',
                'supports': 'Meaning and role of Fy, E0, and b in the implemented material law.',
            },
            {
                'title': 'IS 4923 Hollow steel sections for structural use (grades YSt 310, YSt 355 in the 2017 edition)',
                'url': 'https://infralens.in/code/IS-4923',
                'supports': 'Indian hollow-section grades and minimum yield (priority standard for this project); third-party listing, standard text not opened.',
            },
            {
                'title': 'Steel Tube Institute: which ASTM to specify for HSS (A500 Grade C rectangular Fy 50 ksi = 345 MPa)',
                'url': 'https://steeltubeinstitute.org/resources/understanding-hss-material-specifications-which-astm-should-i-specify-for-hss/',
                'supports': 'International fallback: ASTM A500 Grade C rectangular nominal minimum yield.',
            },
            {
                'title': 'ASTM A500/A500M, Cold-Formed Welded and Seamless Carbon Steel Structural Tubing',
                'url': 'https://www.astm.org/a0500_a0500m-23.html',
                'supports': 'Product specification to check if the project SHS is specified as ASTM A500 tubing; confirm grade and thickness from project documents.',
            },
            {
                'title': 'AISC Hollow Structural Sections (HSS)',
                'url': 'https://www.aisc.org/aisc/solutions-center/hss/',
                'supports': 'HSS material/product context and applicable specification families.',
            },
        ],
    },
    'brace.b': {
        'meaning': 'Steel01 post-yield hardening ratio b=Esh/E0; it is a constitutive model input, not a steel grade property.',
        'baseline_basis': 'Default 0.01 is an explicit modeling assumption; replace it with a coupon-calibrated value when test data are available.',
        'candidate_basis': 'Sensitivity bracket 0.003 / 0.01 / 0.02: 0.003 is the Steel02 b of the Uriz and Mahin 2008 pipe specimen (uriz2008.steel02.b), 0.02 is the Carreno 2020 A615 rebar value (carreno.b_A615); neither is an SHS brace value, so the bracket is an analyst choice anchored on these two published numbers.',
        'references': [
            {
                'title': 'OpenSees Steel01 Material documentation',
                'url': 'https://opensees.berkeley.edu/wiki/index.php/Steel01_Material',
                'supports': 'Steel01 hardening parameter definition and implementation.',
            },
        ],
    },
}


FRAME_OVERRIDE_TARGETS = {
    'frame.cover_fc_mpa': 'cover_fc_mpa',
    'frame.cover_epsc0': 'cover_epsc0',
    'frame.cover_fcu_mpa': 'cover_fcu_mpa',
    'frame.cover_epsU': 'cover_epsU',
    'frame.core_fcc_mpa': 'core_fcc_mpa',
    'frame.core_epsc0': 'core_epsc0',
    'frame.core_fpcu_mpa': 'core_fpcu_mpa',
    'frame.core_epsU': 'core_epsU',
    'frame.rebar_fy_mpa': 'fy_rebar_mpa',
    'frame.E0_mpa': 'E0_mpa',
    'frame.steel_b': 'steel_b',
    'frame.steel_R0': 'steel_R0',
    'frame.steel_cR1': 'steel_cR1',
    'frame.steel_cR2': 'steel_cR2',
}

FRAME_LAYOUT_BOUNDS = {
    'cover_mm': (1., 150.),
    'tie_diameter_mm': (1., 50.),
    'bar_diameter_mm': (1., 100.),
    'bars_along_y': (2., 50.),
    'bars_along_z': (2., 50.),
    'reference_section_area_mm2': (100., 10000000.),
}

for _role in ('beam', 'column'):
    MATERIAL_OVERRIDE_BOUNDS.update({
        _role + key[len('frame'):]: MATERIAL_OVERRIDE_BOUNDS[key]
        for key in FRAME_OVERRIDE_TARGETS
    })
    MATERIAL_OVERRIDE_BOUNDS.update({
        f'{_role}.{key}': bounds for key, bounds in FRAME_LAYOUT_BOUNDS.items()
    })


def validate_frame_section_parameters(section):
    """Reject incompatible concrete curves and unphysical steel transitions.

    [REF docs/source/components/nonlinear_time_history/research_building_materials.py.md]
    For the normalized OpenSees Menegotto transition, cR1>=1 can
    drive the limiting transition curvature R below zero under cycling.
    A paper's absolute coefficient a1=18.5 must first be converted
    to cR1=a1/R0, not passed directly into Steel02/SteelMPF.
    """
    if "steel_cR1" in section:
        value=float(section["steel_cR1"])
        if not math.isfinite(value) or not 0.0 < value < 1.0:
            raise ValueError(
                "Frame Steel02 cR1 must be between 0 and 1; "
                "convert any absolute Menegotto a1 using cR1=a1/R0")
    for label, peak_key, residual_key, peak_strain_key, ultimate_key in (
        ('cover', 'cover_fc_mpa', 'cover_fcu_mpa', 'cover_epsc0', 'cover_epsU'),
        ('core', 'core_fcc_mpa', 'core_fpcu_mpa', 'core_epsc0', 'core_epsU'),
    ):
        if section[residual_key] > section[peak_key]:
            raise ValueError(f'Frame {label} residual strength must not exceed its peak strength.')
        if section[ultimate_key] >= section[peak_strain_key]:
            raise ValueError(f'Frame {label} ultimate strain must be more negative than its peak strain.')


def validate_material_overrides(values):
    """Validate explicit exploratory inputs; values use the units in their names. [REF docs/source/components/nonlinear_time_history/research_building_materials.py.md (software rule; no external source)]"""
    if not isinstance(values, dict):
        raise ValueError('material_overrides must be an object keyed by supported parameter names')
    result = {}
    for key, raw in values.items():
        if key not in MATERIAL_OVERRIDE_BOUNDS:
            raise ValueError('Unsupported material override: ' + str(key))
        if isinstance(raw, bool):
            raise ValueError('Material override must be numeric: ' + key)
        try:
            value = float(raw)
        except (TypeError, ValueError) as exc:
            raise ValueError('Material override must be numeric: ' + key) from exc
        low, high = MATERIAL_OVERRIDE_BOUNDS[key]
        if not math.isfinite(value) or not low <= value <= high:
            raise ValueError(f'{key} must be finite and between {low:g} and {high:g}')
        if key in _FSAM_OPEN_BOUNDS and not low < value < high:
            raise ValueError(f'{key} must be strictly between {low:g} and {high:g} (FSAM command range)')
        if key.split('.')[-1] in ('bars_along_y', 'bars_along_z') and not value.is_integer():
            raise ValueError(f'{key} must be a whole number including the corner bars')
        result[key] = value
    return result


def _frame_section_overrides(overrides, role):
    """Resolve a section role's values, with explicit role values taking precedence."""
    return {
        target: overrides.get(role + key[len('frame'):], overrides.get(key))
        for key, target in FRAME_OVERRIDE_TARGETS.items()
        if key in overrides or role + key[len('frame'):] in overrides
    }


BEAM_CORE_ENV = "OPENSEES_BEAM_CORE_CONFINEMENT"


def _apply_frame_layout(section, layout):
    """Map the specimen bar area ratio to the existing section geometry."""
    if 'reference_section_area_mm2' in layout and 'bar_diameter_mm' not in layout:
        raise ValueError('Reference section area requires the reference bar diameter')
    section.update({key: value for key, value in layout.items() if key != 'reference_section_area_mm2'})
    if 'reference_section_area_mm2' in layout:
        project_area = section['width_mm'] * section['depth_mm']
        section['bar_diameter_mm'] *= math.sqrt(project_area / layout['reference_section_area_mm2'])


def validate_frame_detailing_trial(trial):
    """Check explicit trial data without marking a proposed layout approved.

    [REF docs/source/components/nonlinear_time_history/research_building_materials.py.md]
    """
    from components.sections import definitions
    from components.sections.column_confinement_option import (
        MODE_CONSISTENT, is_column_key, resolve_core_model, resolve_ecu_coefficient, resolve_mode,
    )

    required = {"source", "column_core", "sections"}
    if (not isinstance(trial, dict) or not required <= trial.keys() <= required | {"beam_core"}
            or not isinstance(trial["source"], str) or not trial["source"].strip()):
        raise ValueError("Frame detailing trial requires a documented source, column core and sections.")
    core = trial["column_core"]
    core_fields = {"mode", "core_model", "ecu_coefficient"}
    if not isinstance(core, dict) or not core_fields <= core.keys() <= core_fields | {"engage_perimeter_bars"}:
        raise ValueError("Provide explicit confinement mode, core material and ultimate-strain coefficient.")
    mode = resolve_mode(core["mode"])
    if mode != MODE_CONSISTENT:
        raise ValueError("Use the consistent Mander confinement option for trial column detailing.")
    result = dict(source=trial["source"], column_core=dict(
        mode=mode, core_model=resolve_core_model(core["core_model"], mode=mode),
        ecu_coefficient=resolve_ecu_coefficient(core["ecu_coefficient"])), sections={})
    if "engage_perimeter_bars" in core:
        if core["engage_perimeter_bars"] is not True:
            raise ValueError("Set engage_perimeter_bars to true to model the proposed column crossties.")
        result["column_core"]["engage_perimeter_bars"] = True
    layouts = trial["sections"]
    if not isinstance(layouts, dict) or set(layouts) != set(definitions.RC_SECTION_CONFIG):
        raise ValueError("Provide a trial reinforcement layout for every RC section template.")
    for key, layout in layouts.items():
        if not isinstance(layout, dict) or set(layout) != set(FRAME_LAYOUT_BOUNDS) - {"reference_section_area_mm2"}:
            raise ValueError(f"{key} requires cover, bar diameter, hoop diameter and bar count in both directions.")
        values = validate_material_overrides({f"column.{name}": value for name, value in layout.items()})
        layout = {name.split(".", 1)[1]: value for name, value in values.items()}
        if is_column_key(key) and layout["bars_along_y"] != layout["bars_along_z"]:
            raise ValueError(f"{key} needs a symmetric grid for the Mander column model.")
        result["sections"][key] = layout
    if "beam_core" in trial:
        beam_core = trial["beam_core"]
        if not isinstance(beam_core, dict) or set(beam_core) != {
            "hoop_spacing_mm", "vertical_legs", "horizontal_legs",
        } or any(type(value) not in (int, float) or not math.isfinite(value) for value in beam_core.values()):
            raise ValueError("Provide the uniform beam hoop spacing and both leg counts.")
        for key, layout in result["sections"].items():
            if is_column_key(key):
                continue
            if (beam_core["vertical_legs"] != layout["bars_along_y"]
                    or beam_core["horizontal_legs"] != layout["bars_along_z"]):
                raise ValueError(f"{key} requires hoop legs and crossties to engage every perimeter bar.")
            section = {**definitions.RC_SECTION_CONFIG[key], **layout}
            d = section["depth_mm"] - section["cover_mm"] - section["tie_diameter_mm"] - section["bar_diameter_mm"] / 2
            limit = max(75., min(d / 4., 8. * section["bar_diameter_mm"], 100.))
            # [REF NBC 105:2025 Annex A §4.1.3(d), (f), (g), printed pp. 62–63]
            if (section["tie_diameter_mm"] < 8. or
                    not section["tie_diameter_mm"] < beam_core["hoop_spacing_mm"] <= min(limit, d / 2)):
                raise ValueError(f"{key} does not meet the Annex A hoop diameter and pitch screen.")
        result["beam_core"] = dict(beam_core)
    return result


def code_minimum_beam_hoops(section):
    """Annex A minimum special hoops for a beam template, with every perimeter bar held by a leg.

    The project has no beam hoop schedule, so the pitch and the leg count are ASSUMED. The pitch is
    max(75, min(d/4, 8 db, 100)) mm, not above d/2.
    [REF NBC105-2025 Annex A §4.1.3(d), (f), (g), printed pp. 62-63]
    """
    d = section["depth_mm"] - section["cover_mm"] - section["tie_diameter_mm"] - section["bar_diameter_mm"] / 2
    if section["tie_diameter_mm"] < 8:
        raise ValueError("Beam hoops need a diameter of at least 8 mm.")
    return dict(hoop_spacing_mm=min(d / 2, max(75., min(d / 4, 8. * section["bar_diameter_mm"], 100.))),
                vertical_legs=section["bars_along_y"], horizontal_legs=section["bars_along_z"])


def _confined_beam_core(section, hoops, ecu_coefficient):
    """Build the explicit beam Concrete04 core with the selected cover initial tangent.

    [REF L031 Mander, Priestley and Park (1988), doi:10.1061/(ASCE)0733-9445(1988)114:8(1804) Eqs. 5, 22–24 and 29; OpenSees Concrete04]
    """
    from components.sections.column_confinement_option import ASSUMPTIONS
    from components.sections.mander_confinement import rectangular_confinement_from_detailing

    fco = section["cover_fc_mpa"]
    eps_co = abs(section["cover_epsc0"])
    fyh = section["fy_rebar_mpa"]
    mander = rectangular_confinement_from_detailing(
        width_mm=section["width_mm"], depth_mm=section["depth_mm"], cover_mm=section["cover_mm"],
        hoop_diameter_mm=section["tie_diameter_mm"], hoop_spacing_mm=hoops["hoop_spacing_mm"],
        longitudinal_bar_diameter_mm=section["bar_diameter_mm"],
        bars_along_width=section["bars_along_y"], bars_along_depth=section["bars_along_z"],
        legs_x=hoops["horizontal_legs"], legs_y=hoops["vertical_legs"],
        fco_mpa=fco, fyh_mpa=fyh, eps_co=eps_co,
        hoop_ultimate_strain=ASSUMPTIONS["hoop_ultimate_strain"], ecu_coefficients=(ecu_coefficient,),
    )
    material = dict(core_model="Concrete04", core_patch_boundary="HOOP_CENTRELINE",
                    core_Ec_mpa=2. * fco / eps_co, core_fcc_mpa=mander["fcc_mpa"],
                    core_epsc0=-mander["eps_cc"], core_epsU=-mander["eps_cu_by_coefficient"][str(ecu_coefficient)])
    report = dict(mander=mander, detailing=hoops, assumed_hoop_yield_mpa=fyh,
                  assumed_hoop_ultimate_strain=ASSUMPTIONS["hoop_ultimate_strain"],
                  ecu_coefficient=ecu_coefficient, material=material)
    return material, report


def brace_steel_parameters(material_overrides=None):
    """Return the user-specified 345 MPa research baseline in model units. [REF docs/source/components/nonlinear_time_history/research_building_materials.py.md (source not stated in repo; physics rule to be sourced)]"""
    overrides = validate_material_overrides(material_overrides or {})
    fy_mpa = overrides.get('brace.fy_mpa', 345.)
    return {
        'fy_mpa': fy_mpa,
        'fy_kN_m2': fy_mpa * 1000.,
        'E_mpa': overrides.get('brace.E_mpa'),
        'hardening_ratio': overrides.get('brace.b', .01),
    }


def _steelmpf_transition(profile):
    if profile=='OPENSEES_DOCUMENTED':
        return dict(R0=20.,cR1=.925,cR2=.0015,
                    basis='OpenSees SteelMPF author-documented transition default; PEER appendix cR1 entry retained as an explicit alternate')
    if profile=='PEER_APPENDIX_EXACT':
        # [REF R01 PEER 2015/12 Figure 2.22 and Appendix B.3; OpenSees SteelMPF]
        # Printed a1=18.5 is the absolute form R=R0-a1*xi/(a2+xi); OpenSees uses
        # R=R0*(1-cR1*xi/(cR2+xi)) so cR1=a1/R0=0.925. cR1=18.5 gave NaN on the
        # first reversal (verified natively, 2026-11-07).
        return dict(R0=20.,cR1=18.5/20.,cR2=.0015,
                    basis='PEER 2015/12 Appendix B.3 printed a1=18.5 converted to OpenSees cR1=a1/R0=0.925; cR2 as printed')
    raise ValueError('Unknown SteelMPF transition profile')

def check_project_material_qualification(config):
    """P0 thesis gate: reject benchmark material cards as project calibration.

    Current active implementation defines PEER_WEB or M30 sensitivity
    assignments, 20mm@200mm assumed core reinforcement and a nominal Fe500
    law. Neither route is approved actual building confinement/FSAM input.
    The production calibrated-material path remains UNIMPLEMENTED.

    [REF docs/source/components/nonlinear_time_history/research_building_materials.py.md (source not stated in repo; physics rule to be sourced)]
    """
    if config.get("analysis_intent") == "THESIS_NLTHA":
        raise ValueError(
            "THESIS_NLTHA material BLOCKED: active frame/FSAM wall assignments "
            "remain literature/sensitivity templates. Implement and validate "
            "actual project boundary/web reinforcement, confinement, axial "
            "load and cyclic material evidence before enabling production.")
    return dict(
        status="LITERATURE_MATERIALS_RESEARCH_ONLY",
        source_basis=config.get("material_basis", "PUBLISHED_REFERENCE"),
        project_calibrated=False,
        native_wall_benchmark_verified=False,
    )


def define_building_materials(ops,data,folder,material_overrides=None,*,boundary_plan=None,device_catalog=()):
    """[REF R01 PEER 2015/12 Appendix B.3; components/nonlinear_time_history/material_source_sets.py]"""
    import Define_Section_V109 as sections
    material_overrides=validate_material_overrides(material_overrides or {})
    basis=os.environ.get('OPENSEES_RESEARCH_MATERIAL_BASIS','PUBLISHED_REFERENCE')
    # [REF components/nonlinear_time_history/material_source_sets.py; R01 PEER 2015/12]
    from components.nonlinear_time_history import material_source_sets
    if basis not in material_source_sets.BASES:
        raise ValueError('Unknown research material basis')
    single=material_source_sets.peer_single_source() if basis==material_source_sets.SINGLE_SOURCE_BASIS else None
    if boundary_plan is not None and (not single or any(k.startswith('wall.') for k in material_overrides)):
        raise ValueError('PEER boundary transfer requires the unchanged single-source wall material card')
    transition_profile=os.environ.get('OPENSEES_STEELMPF_TRANSITION','OPENSEES_DOCUMENTED')
    transition=_steelmpf_transition(transition_profile)
    wall_file='M30_Fe500_SFI_MVLEM_3D.json' if basis=='M30_FE500_SENSITIVITY' else 'PEER_Web_ESFI_Patch.json'
    wall=json.loads((ROOT/'Material_Catalog'/wall_file).read_text(encoding='utf8'))
    cover=json.loads((ROOT/'Material_Catalog'/'Official_Concrete01.json').read_text(encoding='utf8'))['parameters']
    # Stage 02 — use an approved source register only when explicitly supplied.
    # No hard-coded bar layout is promoted to project verified by this feature.
    from components.model.reinforcement_mapping import (
        read_approved_frame_register, apply_approved_frame_register)
    approved_register=os.environ.get('OPENSEES_APPROVED_REINFORCEMENT_REGISTER','').strip()
    reinforcement_evidence={}
    if approved_register:
        reinforcement_evidence=read_approved_frame_register(
            approved_register,sections.RC_SECTION_CONFIG)
    # [REF L031 Mander et al. (1988) DOI 10.1061/(ASCE)0733-9445(1988)114:8(1804);
    #  NBC 105:2025 Cl. 9.3.1.1 and Annex A Cl. 4.3, printed pp. 45, 67–70] Optional confined column
    # core. Default UNCONFINED keeps the previous behaviour exactly.
    from components.sections.column_confinement_option import (
        MODE_LITERATURE, MODE_CONSISTENT, MODE_UNCONFINED_CONSISTENT, ENV_MODE, ENV_ECU_COEFFICIENT, ENV_CORE_MODEL, STATUS_LABEL, is_column_key,
        literature_core_values, consistent_core_values, consistent_unconfined_core_values, resolve_core_model, resolve_ecu_coefficient, resolve_mode)
    from components.sections.concrete_grade import selected_grade_properties,apply_to_wall_concrete
    grade_props=selected_grade_properties()
    if grade_props is None and basis=='M30_FE500_SENSITIVITY':
        # [REF IS 456:2000 Table 2 via concrete_grade.py] The M30 basis derives Ec and ft from the grade, never from the nominal card (24000 / 2.0), so the result no longer depends on whether OPENSEES_CONCRETE_GRADE was exported.
        from components.sections.concrete_grade import grade_properties,resolve_cylinder_factor
        grade_props=grade_properties('M30',resolve_cylinder_factor())
    confinement_mode=resolve_mode()
    confinement_ecu=resolve_ecu_coefficient()
    confinement_core_model=resolve_core_model(mode=confinement_mode)
    trial_json = os.environ.get("OPENSEES_RESEARCH_FRAME_DETAILING_TRIAL", "")
    detailing_trial = validate_frame_detailing_trial(json.loads(trial_json)) if trial_json else None
    if detailing_trial and (reinforcement_evidence or single):
        raise ValueError("A proposed frame layout cannot replace reviewed geometry or a single-source material card.")
    engage_column_bars = False
    if detailing_trial:
        trial_core = detailing_trial["column_core"]
        expected_core = dict(mode=confinement_mode, core_model=confinement_core_model,
                             ecu_coefficient=confinement_ecu)
        if any(trial_core[key] != value for key, value in expected_core.items()):
            raise ValueError("The active column confinement differs from the source-bound frame trial.")
        engage_column_bars = trial_core.get("engage_perimeter_bars", False)
    confinement_sections = {}
    beam_confinement_sections = {}
    beam_hoops = detailing_trial.get("beam_core") if detailing_trial else None
    beam_mode = os.environ.get(BEAM_CORE_ENV, "").strip().upper() or MODE_UNCONFINED_CONSISTENT
    if beam_mode not in (MODE_CONSISTENT, MODE_UNCONFINED_CONSISTENT, "UNCONFINED"):
        raise ValueError(f"Unknown beam core confinement {beam_mode!r}.")
    assume_beam_hoops = beam_mode == MODE_CONSISTENT and not beam_hoops
    if assume_beam_hoops and confinement_mode != MODE_CONSISTENT:
        raise ValueError("Confined beam cores need the consistent confined column option.")
    saved=copy.deepcopy(sections.RC_SECTION_CONFIG)
    try:
        if reinforcement_evidence:
            adopted=apply_approved_frame_register(sections.RC_SECTION_CONFIG,
                                                   reinforcement_evidence)
            sections.RC_SECTION_CONFIG.clear()
            sections.RC_SECTION_CONFIG.update(adopted)
        for section_key,q in sections.RC_SECTION_CONFIG.items():
            role = 'column' if is_column_key(section_key) else 'beam'
            if detailing_trial:
                layout = detailing_trial["sections"][section_key]
                _apply_frame_layout(q, layout)
                if role == "column":
                    q["bars_per_side"] = int(layout["bars_along_y"])
            section_overrides = _frame_section_overrides(material_overrides, role)
            layout = {key: material_overrides[f'{role}.{key}'] for key in FRAME_LAYOUT_BOUNDS
                      if f'{role}.{key}' in material_overrides}
            if layout:
                if reinforcement_evidence or (
                    role == 'column' and confinement_mode in (
                        MODE_LITERATURE, MODE_CONSISTENT, MODE_UNCONFINED_CONSISTENT)
                ):
                    raise ValueError('Research layout overrides require an assumption-only register and unconfined columns')
                _apply_frame_layout(q, layout)
            # Retain the existing explicit bar-layout TEMPLATE; do not invent
            # measured project reinforcement or infer it from section dimensions.
            fc=abs(cover['fpc_MPa']) if basis=='PUBLISHED_REFERENCE' else 24.0
            if grade_props:
                # [REF components/sections/concrete_grade.py] OPENSEES_CONCRETE_GRADE drives f'c for every frame section.
                fc=grade_props['fc_cylinder_mpa']
            # M30 is a cube grade. 0.8*30 cylinder strength is an ASSUMPTION,
            # not a measured conversion or a published M30 calibration.
            q.update(cover_fc_mpa=fc,core_fcc_mpa=fc,cover_epsc0=-.002,
                     core_epsc0=-.002,cover_fcu_mpa=0.,core_fpcu_mpa=0.,
                     cover_epsU=-.006,core_epsU=-.006,fy_rebar_mpa=500.,
                     E0_mpa=200000.,steel_b=.01,steel_R0=20.,
                     steel_cR1=.925,steel_cR2=.15)
            if single:
                # [REF R01 Appendix B.3] exploratory frame inputs transfer the
                # wall specimen values. Frame post-peak terms are assumptions.
                q.update(single['frame_section'])
            if confinement_mode==MODE_LITERATURE and is_column_key(section_key):
                # Core only; cover stays unconfined. f'co is the section's own
                # unconfined strength. Explicit user overrides below still win.
                lit=literature_core_values(q,fco_mpa=q['cover_fc_mpa'],
                                           fyh_mpa=q['fy_rebar_mpa'],ecu_coefficient=confinement_ecu)
                q.update({k:lit[k] for k in ('core_fcc_mpa','core_epsc0','core_fpcu_mpa','core_epsU')})
                if confinement_core_model=='Concrete04':
                    q.update(core_model='Concrete04',core_Ec_mpa=lit['core_Ec_mpa'])
                confinement_sections[section_key]=dict(
                    core_model=confinement_core_model,core_Ec_mpa=lit['core_Ec_mpa'],
                    initial_tangent_ratio_concrete01=lit['initial_tangent_ratio_concrete01'],
                    fco_mpa=q['cover_fc_mpa'],fcc_mpa=lit['core_fcc_mpa'],
                    fcc_over_fco=lit['mander']['fcc_over_fco'],eps_cc=lit['mander']['eps_cc'],
                    eps_cu=-lit['core_epsU'],detailing=lit['detailing'])
            # In the consistent mode, apply cover and steel overrides before
            # deriving the core, then preserve the explicit core override priority.
            if confinement_mode in (MODE_CONSISTENT,MODE_UNCONFINED_CONSISTENT) and is_column_key(section_key):
                q.update({key: value for key, value in section_overrides.items()
                          if not key.startswith('core_')})
                if confinement_mode==MODE_UNCONFINED_CONSISTENT:
                    if any(k.startswith('core_') for k in section_overrides):
                        raise ValueError('Matched unconfined reference disallows independent core overrides')
                    lit=consistent_unconfined_core_values(q)
                else:
                    lit=consistent_core_values(q, ecu_coefficient=confinement_ecu,
                                               engage_perimeter_bars=engage_column_bars)
                    if confinement_core_model=='Concrete04':
                        if 'core_fpcu_mpa' in section_overrides:
                            raise ValueError('Concrete04 has no residual branch; use Concrete01 for residual strength sensitivity')
                        q.update(core_model='Concrete04',core_Ec_mpa=lit['core_Ec_mpa'])
                        lit.update(concrete_law='Concrete04',residual_strength_basis='NOT_USED_CONCRETE04',
                                   core_model='Concrete04')
                q.update({k:lit[k] for k in ('core_fcc_mpa','core_epsc0','core_fpcu_mpa','core_epsU','core_patch_boundary')})
                confinement_sections[section_key]=lit
            q.update(section_overrides)
            if role == "beam" and assume_beam_hoops:
                for key in ("bars_along_y", "bars_along_z"):
                    q.setdefault(key, q["bars_per_side"])
                beam_hoops = code_minimum_beam_hoops(q)
            if role == "beam" and beam_hoops:
                if layout or any(key.startswith("core_") for key in section_overrides):
                    raise ValueError("The source-bound confined beam trial disallows layout or core overrides.")
                core, beam_confinement_sections[section_key] = _confined_beam_core(q, beam_hoops, confinement_ecu)
                q.update(core)
            if confinement_mode in (MODE_CONSISTENT,MODE_UNCONFINED_CONSISTENT) and is_column_key(section_key):
                confinement_sections[section_key]['final_core_inputs']={
                    k:q[k] for k in ('core_fcc_mpa','core_epsc0','core_fpcu_mpa','core_epsU')}
                confinement_sections[section_key]['explicit_core_overrides']={
                    key: value for key, value in material_overrides.items()
                    if key.startswith(('frame.core_', 'column.core_'))}
            validate_frame_section_parameters(q)
            # Steel02 R0/cR1/cR2 follow recommended command defaults:
            # https://opensees.github.io/OpenSeesDocumentation/user/manual/material/uniaxialMaterials/Steel02.html
            # Fy=500 MPa is NOMINAL Fe500; b=.01 is a sensitivity assumption.
            # Default: no confinement gain without actual tie details. The
            # LITERATURE_CODE_MINIMUM mode adds an ASSUMED code-minimum confined core.
        sections.define_all_fiber_sections(ops,unit_system='kN-m')
        frame=copy.deepcopy(sections.RC_SECTION_CONFIG)
    finally:
        sections.RC_SECTION_CONFIG.clear();sections.RC_SECTION_CONFIG.update(saved)
    from components.validation.parameter_studies import CM,MPF
    material=single if single else wall
    c=dict(material['wall_concrete'])
    s=dict(material['wall_steel'])
    fsam=dict(material['fsam'])
    if grade_props:
        c=apply_to_wall_concrete(c,grade_props)
    for key, value in material_overrides.items():
        if key.startswith('wall.'):
            ckey=key.split('.',1)[1]
            if ckey in ('fpcc_mpa','Ec_mpa','epcc'):
                target={'fpcc_mpa':'fpcc','Ec_mpa':'Ec','epcc':'epcc'}[ckey]
                c[target]=value
            elif ckey in ('rc','xcrn','ft_mpa','et','rt','xcrp'):
                target={'rc':'rc','xcrn':'xcrn','ft_mpa':'ft','et':'et','rt':'rt','xcrp':'xcrp'}[ckey]
                c[target]=value
    # Both transition profiles currently give the same OpenSees input values.
    # The PEER route documents the conversion of the report's printed a1.
    if not single:
        s.update(R0=transition['R0'],cR1=transition['cR1'],cR2=transition['cR2'])
    steel_targets={
        'fyp_mpa':'fyp','fyn_mpa':'fyn','E0_mpa':'E0','bp':'bp','bn':'bn',
        'R0':'R0','cR1':'cR1','cR2':'cR2','a1':'a1','a2':'a2','a3':'a3','a4':'a4',
    }
    for key, value in material_overrides.items():
        if key.startswith('wall.') and key.split('.',1)[1] in steel_targets:
            s[steel_targets[key.split('.',1)[1]]]=value
    for key, value in material_overrides.items():
        if key=='wall.fsam_nu':
            fsam['nu']=value
        elif key=='wall.fsam_alpha':
            fsam['alpha']=value
    steel_tag=961001;concrete_tag=961002
    ops.uniaxialMaterial('SteelMPF',steel_tag,*[s[k]*(1000. if k in ('fyp','fyn','E0') else 1.) for k in MPF])
    ops.uniaxialMaterial('ConcreteCM',concrete_tag,*[c[k]*(1000. if k in ('fpcc','Ec','ft') else 1.) for k in CM])
    tags={};rows=[]
    walls={e['properties']['property']:e['properties'] for e in data['shells'] if e['category']=='SHEAR WALL'}
    for i,(key,p) in enumerate(sorted(walls.items())):
        # Available layout in the historical project library: two curtains,
        # 20-mm bars at 200-mm spacing. It remains confirmation-pending.
        reference = sections.wall_reinforcement_ratios(p['thickness']*1000.)
        x = reference['fsam_rouX_horizontal']
        y = reference['fsam_rouY_vertical']
        source = 'HISTORICAL_PROJECT_WEB_LAYOUT_TEMPLATE'
        if single:
            # PEER 2015/12 B.3 FSAM 6: published WEB rhoX=rhoY=.0074.
            # The source specimen's boundary FSAM 7 is NOT applied to
            # arbitrary building wall properties without a boundary map.
            web=single['fsam_panels']['web']
            x, y = web['rho_x'], web['rho_y']
            source = 'PEER_2015_12_APPENDIX_B3_WEB_SPECIMEN_TRANSFER'
        ratios = dict(
            fsam_rouX_horizontal=material_overrides.get('wall.rho_x', x),
            fsam_rouY_vertical=material_overrides.get('wall.rho_y', y),
            rho_x_source='EXPLICIT_RESEARCH_OVERRIDE' if 'wall.rho_x' in material_overrides else source,
            rho_y_source='EXPLICIT_RESEARCH_OVERRIDE' if 'wall.rho_y' in material_overrides else source,
            steel_yield_positive_mpa=s['fyp'], steel_yield_negative_mpa=s['fyn'],
        )
        tag=962000+i;tags[key]=tag
        ops.nDMaterial('FSAM',tag,0.,steel_tag,steel_tag,concrete_tag,
                       ratios['fsam_rouX_horizontal'],ratios['fsam_rouY_vertical'],
                       fsam['nu'],fsam['alpha'])
        rows.append(dict(property=key,fsam_tag=tag,thickness_m=p['thickness'],
                         reinforcement=ratios,reference_web_layout=reference,
                         confinement=('UNCONFINED WEB MATERIAL; SEE EXPLICIT BOUNDARY MAP' if boundary_plan else 'UNCONFINED WEB THROUGHOUT'),
                         source_region=('PEER_B3_WEB_NOT_BOUNDARY' if single else 'UNVERIFIED_LAYOUT'),
                         research_transfer_only=bool(single)))
    boundary_card=None; boundary_tag=None
    if boundary_plan is not None:
        from components.nonlinear_time_history.wall_boundary_mapping import BOUNDARY_TAG, define_peer_boundary
        if BOUNDARY_TAG in tags.values():
            raise ValueError('Boundary FSAM tag collides with web material tag')
        boundary_card=define_peer_boundary(ops,steel_tag)
        boundary_tag=BOUNDARY_TAG
    brace=brace_steel_parameters(material_overrides)
    from components.nonlinear_time_history.source_model_handoff import source_sha256
    source_cards=[ROOT/'Material_Catalog'/wall_file,ROOT/'Material_Catalog'/'Official_Concrete01.json']
    source_cards.append(Path(material_source_sets.__file__))
    if single:
        source_cards.append(Path(material_source_sets.register.__file__))
        source_cards.extend(ROOT/'Material_Catalog'/name for name in material_source_sets.PEER_MATERIAL_METADATA_FILES)
    if boundary_plan is not None:
        source_cards.append(Path(__import__('components.nonlinear_time_history.wall_boundary_mapping',
                                         fromlist=['peer_boundary_materials']).__file__))
    if device_catalog:
        from components.sections.mapping_audit import OVERRIDES
        source_cards.append(Path(folder)/OVERRIDES)
    from components.nonlinear_time_history import source_purity as _purity
    purity=_purity.enforce(_purity.assess(basis,grade_selected=bool(grade_props),confinement_mode=confinement_mode,
        confinement_core_model=confinement_core_model,
        material_overrides=material_overrides,transition_profile=transition_profile,boundary_plan=boundary_plan is not None,
        device_catalog=device_catalog,designed=bool(os.environ.get('OPENSEES_REINFORCEMENT_DESIGN','').strip())))
    report=dict(source_purity=purity,concrete_grade=grade_props,basis=basis,scope='LITERATURE_INFORMED_RESEARCH_NOT_PROJECT_CALIBRATION',
        source_card_sha256={card.name:source_sha256(card) for card in source_cards},
        serialized_model_sha256=source_sha256(Path(folder)/'OpenSees_Complete_Model_Data_V118.json'),
        wall_constitutive_source=wall['source'],wall_source_locator=wall['citation'],
        wall_concrete=c,wall_steel=s,fsam=fsam,wall_regions=rows,
        wall_boundary_mapping=boundary_plan,wall_boundary_material=boundary_card,
        wall_boundary_fsam_tag=boundary_tag,
        material_overrides=material_overrides,
        brace_steel=dict(model='Steel01 corotTruss axial idealization',
                         fy_mpa=brace['fy_mpa'],
                         fy_kN_m2=brace['fy_kN_m2'],
                         E_mpa_override=brace['E_mpa'],
                         hardening_ratio=brace['hardening_ratio'],
                         parameter_references=MATERIAL_PARAMETER_REFERENCES,
                         basis=('Explicit research overrides in material_overrides.'
                                if any(k.startswith('brace.') for k in material_overrides)
                                else 'User-specified 345 MPa structural-steel baseline.')),
        steelmpf_transition_profile=transition_profile,
        steelmpf_transition_basis=transition['basis'],
        frame_sections=frame,
        column_core_confinement=dict(
            mode=confinement_mode,
            env_switch=ENV_MODE,
            default='UNCONFINED',
            ecu_coefficient=(confinement_ecu if confinement_mode in (MODE_LITERATURE,MODE_CONSISTENT) else None),
            ecu_env_switch=ENV_ECU_COEFFICIENT,
            core_model=(confinement_core_model if confinement_mode in (MODE_LITERATURE,MODE_CONSISTENT) else None),
            core_model_env_switch=ENV_CORE_MODEL,
            core_model_default='Concrete01',
            status=(STATUS_LABEL if confinement_mode in (MODE_LITERATURE,MODE_CONSISTENT) else
                    'UNCONFINED_MATCHED_REFERENCE' if confinement_mode==MODE_UNCONFINED_CONSISTENT else 'UNCONFINED_LOWER_BOUND'),
            sections=confinement_sections,
            scope='Columns only; cover, beams, joints and walls unchanged',
            law='Mander, Priestley and Park (1988) f_cc, eps_cc, eps_cu; not NBC 105',
            justification='NBC 105:2025 Cl. 9.3.1.1 (post-elastic model) and Annex A Cl. 4.3 (special confining reinforcement); applies only if the real columns meet Annex A Cl. 4.3',
            project_verified=False),
        frame_concrete_source=(single['source'] if single else 'https://opensees.berkeley.edu/OpenSees/OpenSeesExamples1.1.pdf'),
        frame_steel_basis=('PEER 2015/12 Appendix B.3 web steel card (same source as walls)' if single else
                           'Nominal Fe500 plus documented Steel02 defaults; b=0.01 assumed, not an experimental Fe500 fit'),
        material_source_table=(single['rows'] if single else None),
        frame_reinforcement_basis=('APPROVED_REGISTER_GEOMETRY_ONLY: no independently measured confined concrete law'
                                   if reinforcement_evidence else
                                   'Source-bound trial layout screened against demands and code limits'
                                   if detailing_trial else
                                   'Research layout overrides recorded in material_overrides'
                                   if any(k.split('.')[-1] in FRAME_LAYOUT_BOUNDS for k in material_overrides)
                                   else 'Existing section-layout templates; not verified project bar schedules'),
        frame_reinforcement_evidence=reinforcement_evidence,
        frame_detailing_trial=detailing_trial,
        **({"beam_core_confinement": dict(sections=beam_confinement_sections,
                                          project_verified=False,
                                          hoops=("ASSUMED_ANNEX_A_4_1_3_MINIMUM" if assume_beam_hoops else "SUPPLIED_TRIAL"),
                                          source="Mander et al. (1988), NBC 105:2025 Annex A §4.1.3")}
           if beam_confinement_sections else {}),
        element_source='https://doi.org/10.1016/j.engstruct.2023.116700',
        stress_units='kN/m2 = MPa*1000 exactly once',approval=False)
    Path(folder,'Research_Material_Assignment_V161.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    classification = 'MIXED' if purity['mixed'] else 'SINGLE_PER_COMPONENT'
    if purity['has_unclassified_devices']:
        classification = 'MIXED_AND_UNCLASSIFIED' if purity['mixed'] else 'UNCLASSIFIED_DEVICES'
    print('[SOURCE PURITY]',classification,'|',' ; '.join(r['component'].split(' (')[0]+' <- '+' + '.join(x.split(' ')[0] for x in r['sources']) for r in purity['components']),flush=True)
    print('[RESEARCH MATERIALS]',basis,'| column core',confinement_mode,'| nonlinear frames AND E_SFI_MVLEM_3D walls | material assignment exported',flush=True)
    return dict(property_tags=tags,report=report,boundary_tag=boundary_tag,
                brace_fy_mpa=brace['fy_mpa'],
                brace_b=brace['hardening_ratio'],
                material_overrides=material_overrides)
