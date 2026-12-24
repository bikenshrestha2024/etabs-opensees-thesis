"""NBC105:2025 horizontal XY/YX and vertical-action applicability audit.

Official NBC 105:2025 clauses 4.3, 9.3.1.1, 9.3.2.2–9.3.2.4.
https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf
OpenSees UniformExcitation: https://opensees.github.io/OpenSeesDocumentation/user/manual/model/pattern/uniformExcitationPattern.html

The absence of cantilever projection ALONE does not waive NBC §4.3:
20m spans, prestressed horizontal components, transfer beams supporting
columns and base isolation must be independently checked.
[REF NBC105-2025 §4.3, §9.3.1.1, §9.3.2.2-9.3.2.4, printed pp. 27, 45–47 (clause text as cited in this repository)]
[REF OpenSees documentation: UniformExcitation pattern]
"""
from __future__ import annotations
from components.nbc105.constants import GRAVITY_M_S2
from components.nbc105.clause_04_seismic_hazard import (
    VERTICAL_LOADING_CASES, validate_zoning_factor, vertical_spectrum_coefficient,
)
import math
from pathlib import Path
from components.inputs.output_contract import atomic_json, refuse_source_overwrite

HORIZONTAL_AXES={"X":1,"Y":2}
UNITS_TO_M_S2={"g":GRAVITY_M_S2,"m/s2":1.0}
# Stable questionnaire keys; clause descriptions come from the canonical
# Clause 4 owner so nearly-horizontal components are not silently omitted.
TRIGGERS=(
    ("unsupported_horizontal_span_ge_20m", VERTICAL_LOADING_CASES[0]),
    ("horizontal_cantilever_gt_5m", VERTICAL_LOADING_CASES[1]),
    ("prestressed_horizontal_component", VERTICAL_LOADING_CASES[2]),
    ("beam_supporting_column", VERTICAL_LOADING_CASES[3]),
    ("base_isolation", VERTICAL_LOADING_CASES[4]),
)

def vertical_acceleration_review(features, *, zoning_z=None):
    """Screen declared §4.3 features; never certify omission of vertical action.

    Parameters
    ----------
    features : dict
        Five stable feature keys, each true, false or null (missing = unknown).
        Optional _note is descriptive text, not engineering evidence.
    zoning_z : float or None
        Optional declared dimensionless zoning factor; the shared Clause 4
        coefficient is reported only, not applied as a load or record.

    Returns
    -------
    dict
        Declaration status, all five normalized answers, trigger and unknown
        lists, explicit nonapproval fields and optional spectral coefficient.

    [REF NBC105-2025 §4.3, printed p. 27]
    """
    if not isinstance(features, dict):
        raise ValueError("NBC 4.3 structural features must be an object")
    keys = {key for key, _ in TRIGGERS}
    if set(features) - keys - {"_note"}:
        raise ValueError("Unknown NBC 4.3 feature key(s): " +
                         ", ".join(sorted(map(str, set(features) - keys - {"_note"}))))
    if "_note" in features and not isinstance(features["_note"], str):
        raise ValueError("Feature _note must be text")
    found, unknown, answers = [], [], {}
    for key, note in TRIGGERS:
        value = features.get(key)
        if value is not None and type(value) is not bool:
            raise ValueError("Feature " + key + " must be true, false or null")
        answers[key] = value
        if value is True:
            found.append({"key": key, "condition": note})
        elif value is None:
            unknown.append({"key": key, "condition": note})
    if found:
        status = "VERTICAL_ACTION_CONSIDERATION_TRIGGERED"
    elif unknown:
        status = "INCOMPLETE_REVIEW_NO_VERTICAL_EXCLUSION"
    else:
        status = "NO_CLAUSE_4_3_TRIGGER_DECLARED_REVIEW_REQUIRED"
    if zoning_z is not None and isinstance(zoning_z, bool):
        raise ValueError("Z must be a numeric zoning factor, not boolean")
    declared_z = None if zoning_z is None else validate_zoning_factor(zoning_z)
    coefficient = None if declared_z is None else vertical_spectrum_coefficient(declared_z)
    return dict(status=status, clause="NBC 105:2025 §4.3",
                triggers=found, unknown=unknown, declared_features=answers,
                all_feature_answers_declared=not unknown,
                vertical_action_consideration_required=True if found else None if unknown else False,
                # Legacy capability flags, NOT a compliance or exclusion decision.
                horizontal_nltha_xy_yx_allowed=True,
                vertical_record_automatically_required=False,
                horizontal_only_design_approved=False,
                vertical_action_exclusion_approved=False,
                source_feature_evidence_verified=False,
                site_zoning_verified=False,
                engineering_review_required=True,
                declared_zoning_factor=declared_z,
                vertical_elastic_spectrum_coefficient_g=coefficient,
                vertical_spectrum_applied=False,
                engineering_scope="Declared vertical-action applicability only; horizontal research capability is not design approval; Z record requirement remains unreviewed",
                source="Official NBC 105:2025 page 27")


def component_direction_mapping(orientation):
    """Both accelerograms act simultaneously; no Z input in XY/YX. [REF NBC105-2025 §9.3.1.1, printed p. 45; OpenSees documentation: UniformExcitation pattern]"""
    if orientation=="XY":return (("A",1),("B",2))
    if orientation=="YX":return (("B",1),("A",2))
    raise ValueError("Only horizontal simultaneous XY and YX are supported")

def unit_and_scale(source_units,pair_scale,*,already_scaled=False):
    """OpenSees Path '-factor' for kN-m-s model, once and once only.

    Pair scale is dimensionless; g conversion is m/s² per 1 g.
    Reject records previously spectrum-scaled to avoid double multiplication.
    [REF OpenSees documentation: Path time series, -factor]
    """
    units=str(source_units).strip()
    if units not in UNITS_TO_M_S2:
        raise ValueError("Use source acceleration units g or m/s2")
    try:scale=float(pair_scale)
    except (ValueError,TypeError,OverflowError) as exc:
        raise ValueError("Invalid pair scale") from exc
    if not math.isfinite(scale) or scale<=0:
        raise ValueError("Pair scale must be finite positive")
    # A SeismoMatch-exported matched accelerogram already contains its
    # amplitude changes. Only UNIT conversion is permissible at import.
    if already_scaled and not math.isclose(scale,1.0,rel_tol=0,abs_tol=1e-12):
        raise ValueError("Already matched/scaled source: OpenSees pair scale must be 1.0")
    factor=UNITS_TO_M_S2[units]*scale
    if not math.isfinite(factor):
        raise ValueError("Converted acceleration factor must be finite")
    return factor

def applied_motion_manifest(*,orientation,record_a,record_b,dt_s,units_a,
                            units_b,pair_scale,already_scaled=False):
    """Create auditable exact OpenSees uniform-support command arguments.

    In a 3D -ndm 3 model, dof 1=X, dof 2=Y, dof 3=Z (unused).
    Input records ordered by original A/B, never by swapped global axis.
    [REF OpenSees documentation: UniformExcitation pattern, dof 1=X, 2=Y, 3=Z]
    """
    if not math.isfinite(float(dt_s)) or float(dt_s)<=0:
        raise ValueError("Record dt must be positive")
    profiles={
       "A":{"source_path":str(record_a),"source_units":units_a},
       "B":{"source_path":str(record_b),"source_units":units_b}}
    commands=[]
    for axis,(component,dof) in zip(("X","Y"),component_direction_mapping(orientation)):
        profile=profiles[component]
        commands.append(dict(global_axis=axis,dof=dof,source_component=component,
           source_path=profile["source_path"],source_units=profile["source_units"],
           path_factor_m_s2=unit_and_scale(profile["source_units"],pair_scale,
                                          already_scaled=already_scaled),
           path_series_tag=900000+dof,uniform_excitation_pattern_tag=900000+dof,
           path_dt_s=float(dt_s),
           opensees_time_series_command="ops.timeSeries('Path', tsTag, '-dt', dt, '-values', *values, '-factor', unit_factor * pair_scale)",
           opensees_pattern_command="ops.pattern('UniformExcitation', patternTag, dof, '-accel', tsTag)"))
    return dict(status="COMMAND_MAPPING_ONLY_NOT_NBC_DESIGN_APPROVAL",
       clause="NBC105:2025 §§9.3.2.2(d),9.3.2.3(a–c)",
       model_ndm=3,directions=[1,2],vertical_dof_3_used=False,
       simultaneous_two_horizontal_inputs=True,orientation=orientation,
       common_pair_scale_dimensionless=float(pair_scale),
       input_is_preprocessed_matched_record=bool(already_scaled),
       seismomatch_original_factor_validation="NOT_CHECKED_FROM_WAVEFORM_ALONE",
       commands=commands,
       response_reference="OpenSees UniformExcitation nodal displacement is relative to support",
       caveat="Inspect original record unit provenance and source hashes; do not apply pattern -fact additionally.")

def write_manifest(destination,**kwargs):
    """Publish a derived command manifest without replacing either source.

    [REF NBC105-2025 §9.3.1.1, printed p. 45; OpenSees documentation: UniformExcitation pattern]
    """
    path=Path(destination).expanduser()
    sources=(kwargs["record_a"],kwargs["record_b"])
    refuse_source_overwrite(path,sources)
    result=applied_motion_manifest(**kwargs)
    refuse_source_overwrite(path,sources)
    atomic_json(path,result)
    return result
