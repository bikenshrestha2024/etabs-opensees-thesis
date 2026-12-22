"""Directly execute the EXISTING ETABS-derived OpenSees nonlinear model.

Research baseline is paper-informed, NOT a licensed substitute for original
project reinforcement or a verified thesis nonlinear material calibration.
The actual native solver is imported only after source/motion preflight.
[REF docs/programs/38_DIRECT_EXISTING_MODEL_NLTHA.md]
"""
from __future__ import annotations
import argparse
import datetime
import hashlib
import json
import math
import os
import sys
import tempfile
import traceback
from pathlib import Path
from components.inputs.output_contract import (
    atomic_json, compact_case_id, create_case_run, inspect_case_manifest, record_case_status,
    stage_new_report_bundle,
)
from components.inputs.output_layout import export_root_for, owned_run_destination
from components.inputs.project_output_layout import has_incomplete_import, verify_import_completion
from components.nonlinear_time_history.source_model_handoff import (
    required_source_files, source_sha256, source_file_fingerprints, literature_section_inventory
)
from components.nonlinear_time_history.thesis_quality import (
    DEFAULT_CONVERGENCE_TOLERANCE, STRICT_CONVERGENCE_TOLERANCE,
)

# Match verify_accepted_history's absolute completion tolerance in seconds.
HISTORY_TIME_TOLERANCE_S = 1e-7

def make_research_nltha_config(*, model_folder, x_path, y_path, output_dir,
                               event, variant_id, limit_state="ULS",
                               dt_s=0.005, trial_duration_s=0.0, strict_tolerance=False):
    """[REF docs/source/components/nonlinear_time_history/direct_existing_model.py.md]
    Prepare actual existing-source XY/YX NLTHA using PEER research material law.

    Never silently label transferred specimen cards as THESIS_NLTHA approval.
    All earthquake components act simultaneously, both orientations rebuilt.
    """
    if type(strict_tolerance) is not bool:
        raise ValueError("strict_tolerance must be boolean")
    if limit_state not in ("ULS","SLS"):
        raise ValueError("limit_state must be ULS or SLS")
    if isinstance(dt_s,bool) or not isinstance(dt_s,(int,float)) or not math.isfinite(dt_s) or dt_s<=0 or dt_s>0.01:
        raise ValueError("dt_s must be positive finite seconds <= 0.01; actual digitization may require less")
    if isinstance(trial_duration_s,bool) or not isinstance(trial_duration_s,(int,float)) or not math.isfinite(trial_duration_s) or trial_duration_s<0:
        raise ValueError("trial_duration_s must be finite and nonnegative")
    for label,value in (("event",event),("variant_id",variant_id)):
        if not isinstance(value,str) or not value.strip():
            raise ValueError(label+" must be a nonempty ID")
    return dict(
        model_folder=str(Path(model_folder).expanduser().resolve()),
        output_dir=str(Path(output_dir).expanduser().resolve()),
        x_path=str(Path(x_path).expanduser().resolve()),
        y_path=str(Path(y_path).expanduser().resolve()),
        earthquake_event=event.strip(),pair_id=event.strip(),
        variant_id=variant_id.strip(),limit_state=limit_state,
        analysis_intent="RESEARCH_DIAGNOSTIC",
        nonlinear_walls=True,component_history="representative",
        material_basis="PEER_2015_12_SINGLE_SOURCE",
        steelmpf_transition="PEER_APPENDIX_EXACT",
        support_case="PHYSICAL_32",
        orientations=["XY","YX"],diagnostic_excitation="XY",
        diagnostic_zero_damping=False,diagnostic_mass_damping=False,
        source_records_already_scaled=True,scale=1.,
        soil_type="C",soil_c_primary_nltha=True,
        duration_s=float(trial_duration_s),
        dt_s=float(dt_s),max_subdivision_depth=5,
        convergence_tolerance=STRICT_CONVERGENCE_TOLERANCE if strict_tolerance else DEFAULT_CONVERGENCE_TOLERANCE,
        final_relaxed_tolerance=None,
        research_basis_not_project_approval=True,
        material_parameter_status="PEER_SPECIMEN_TRANSFER_UNCALIBRATED",
    )


def load_stage36_research_config(path, *, output_dir=None):
    """Import one generated matrix plan, not an approval or batch executor.

    Only the Stage 36 research schema and explicitly reviewed endpoint flags
    are accepted. The original bytes are fingerprinted as consumed; execution
    still goes through the existing registered-motion and native-model gates.
    [REF docs/programs/36_SOIL_C_M0_M6_RUN_MATRIX.md]
    """
    from components.nonlinear_time_history.soil_c_run_matrix import VARIANTS, STATES, EVENT_ORDER

    def unique_keys(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate matrix config key: " + repr(key))
            result[key] = value
        return result

    def reject_constant(value):
        raise ValueError("Nonfinite matrix config constant: " + value)

    source = Path(path).expanduser().resolve()
    raw = source.read_bytes()
    plan = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique_keys,
                      parse_constant=reject_constant)
    fixed = {
        "analysis_intent": "RESEARCH_DIAGNOSTIC",
        "soil_type": "C", "soil_c_primary_nltha": True,
        "source_records_already_scaled": True, "scale": 1.0,
        "orientations": ["XY", "YX"], "diagnostic_excitation": "XY",
        "nonlinear_walls": True, "duration_s": None,
        "nbc105_2025_design_evidence": None, "damping_reference_modes": None,
        "seismomatch_original_pair_scale_evidence": None,
        "rayleigh_device_exclusion_reviewed": False,
        "sls_seismic_input_basis_reviewed": False,
        "target_spectrum_kind": "SOIL_C_ULS_C_OVER_OMEGA_U",
        "input_record_class": "MATCHED_SEISMOMATCH_SOIL_C",
        "source_evidence_not_yet_complete": True,
    }
    variable = {"model_folder", "output_dir", "x_path", "y_path", "earthquake_event",
                "variant_id", "pair_id", "limit_state", "dt_s",
                "target_workbook_sha256", "gorkha_processing_reviewed",
                "loma_end_policy", "engineering_reviewer"}
    if not isinstance(plan, dict) or set(plan) != set(fixed) | variable:
        raise ValueError("Expected the exact Stage 36 research matrix configuration fields")
    for key, expected in fixed.items():
        if type(plan[key]) is not type(expected) or plan[key] != expected:
            raise ValueError("Unsupported matrix research setting: " + key)
    event = plan["earthquake_event"]
    if (event not in EVENT_ORDER or plan["pair_id"] != event
            or plan["variant_id"] not in VARIANTS or plan["limit_state"] not in STATES):
        raise ValueError("Invalid Stage 36 variant, event, pair or limit-state identity")
    for key in ("model_folder", "output_dir", "x_path", "y_path"):
        value = plan[key]
        if not isinstance(value, str) or not value.strip() or not Path(value).is_absolute():
            raise ValueError("Expected an absolute Stage 36 path for " + key)
    dt = plan["dt_s"]
    if type(dt) not in (int, float) or not math.isfinite(dt) or not 0 < dt <= .005:
        raise ValueError("Stage 36 requires positive preliminary dt <= 0.005 s")
    digest = plan["target_workbook_sha256"]
    if (not isinstance(digest, str) or len(digest) != 64
            or any(ch not in "0123456789abcdef" for ch in digest.lower())):
        raise ValueError("Invalid declared matrix target-workbook SHA256")
    gorkha = plan["gorkha_processing_reviewed"]
    loma = plan["loma_end_policy"]
    reviewer = plan["engineering_reviewer"]
    if type(gorkha) is not bool or (gorkha and event != "Gorkha"):
        raise ValueError("Invalid matrix Gorkha processing policy")
    if loma not in ("reject", "append_zero_reviewed") or (
            loma == "append_zero_reviewed" and event != "Loma Prieta"):
        raise ValueError("Invalid matrix Loma endpoint policy")
    if reviewer is not None and (not isinstance(reviewer, str) or not reviewer.strip()):
        raise ValueError("Matrix reviewer must be nonblank text or null")
    if (gorkha or loma == "append_zero_reviewed") and reviewer is None:
        raise ValueError("Named reviewer required for matrix motion processing review")
    config = make_research_nltha_config(
        model_folder=plan["model_folder"], x_path=plan["x_path"],
        y_path=plan["y_path"], output_dir=plan["output_dir"] if output_dir is None else output_dir,
        event=event, variant_id=plan["variant_id"], limit_state=plan["limit_state"],
        dt_s=dt)
    # Preserve the canonical direct-run defaults and all additional plan
    # evidence. Stage 36 null duration maps to Stage 38 zero (full record).
    config.update({key: value for key, value in plan.items() if key not in config})
    config.update(matrix_config_sha256=hashlib.sha256(raw).hexdigest(),
                  matrix_config_path=str(source),
                  matrix_planned_output_dir=plan["output_dir"])
    return config


def preflight_existing_model(config):
    """[REF docs/source/components/nonlinear_time_history/direct_existing_model.py.md]
    Audit exact local model and motion bytes; do not create solver domain.

    Source files are sensitive and remain on the user's workstation; returned
    identity manifest belongs only in its selected local run output folder.
    """
    if has_incomplete_import(config["model_folder"]):
        raise RuntimeError("ETABS model transfer is incomplete; select a completed OpenSees export")
    source=required_source_files(config["model_folder"])
    output=Path(config["output_dir"]).expanduser().resolve()
    # Selecting the transfer root requests a new managed case. Only a
    # nested source folder or the parent of the source is an invalid target.
    if output == source.parent or (output == source and export_root_for(source) != source):
        raise ValueError("Select the transfer root or a distinct analysis folder")
    if config.get("support_case")!="PHYSICAL_32":
        raise ValueError("Direct existing thesis model requires 32 real foundation supports")
    if config.get("analysis_intent")!="RESEARCH_DIAGNOSTIC":
        raise ValueError("Published PEER material transfer cannot be silently labeled calibrated THESIS_NLTHA")
    motions=[]
    for key in ("x_path","y_path"):
        path=Path(config[key]).expanduser().resolve()
        if not path.is_file():
            raise FileNotFoundError(str(path)+" — required real ground-motion component is unavailable")
        if path.stat().st_size<=0:
            raise ValueError("Empty recorded ground-motion component: "+str(path))
        motions.append(path)
    if motions[0]==motions[1] or source_sha256(motions[0])==source_sha256(motions[1]):
        raise ValueError("XY/YX requires distinct verified horizontal motion components")
    # Exact registered SeismoMatch byte hashes and A/B orientation are required
    # BEFORE the costly 25-storey model is loaded and gravity is solved.
    # Registry identity is NOT the original spectrum matching factor log.
    paired_source = None
    if config.get("soil_c_primary_nltha") is True:
        from components.nonlinear_time_history.soil_c_nltha_suite import verify_runner_pair
        paired_source = verify_runner_pair(
            motions[0], motions[1],
            registered_event=config.get("earthquake_event"),
            gorkha_processing_approved=config.get("gorkha_processing_reviewed") is True,
            reviewer=config.get("engineering_reviewer"),
            loma_end_policy=config.get("loma_end_policy", "reject"))
        requested_dt=config.get("dt_s")
        if (isinstance(requested_dt,bool) or not isinstance(requested_dt,(int,float))
                or not math.isfinite(requested_dt) or requested_dt<=0
                or requested_dt>paired_source["runtime_dt_s"]+1e-12):
            raise ValueError("Requested NLTHA step exceeds the registered waveform sampling interval or is invalid; select an admissible step before assembly")
        trial_duration = config.get("duration_s") or 0.0
        if trial_duration and paired_source["runtime_duration_s"] - trial_duration <= HISTORY_TIME_TOLERANCE_S:
            raise ValueError("Diagnostic trial must be shorter than the registered motion; use --trial-duration-s 0 for the full record")
    # Resolve the same published material baseline used by the native builder.
    # [REF docs/programs/38_DIRECT_EXISTING_MODEL_NLTHA.md]
    from components.nonlinear_time_history.material_source_sets import source_table
    from components.nonlinear_time_history.research_building_materials import validate_material_overrides
    material_rows=source_table(config["material_basis"])
    overrides=validate_material_overrides(config.get("material_overrides",{}))
    # A motion file name and registered digest alone do not independently
    # qualify the original scaling sessions or the model's spectral period range.
    config_path=source/"OpenSees_Complete_Model_Config_V118.json"
    data_path=source/"OpenSees_Complete_Model_Data_V118.json"
    fingerprints=source_file_fingerprints(source)
    report_name = "OpenSees_Complete_Export_Report_V118.json"
    completion = verify_import_completion(source, report_name=report_name, report_sha256=fingerprints[report_name])
    data=json.loads(data_path.read_text(encoding="utf-8-sig"))
    cfg=json.loads(config_path.read_text(encoding="utf-8-sig"))
    actual_sha=source_sha256(config_path)
    if data.get("config_sha256")!=actual_sha:
        raise ValueError("Model data/config SHA mismatch; refresh export rather than using stale section properties")
    from components.model.input_identity import verify_assembly_identity
    report = json.loads((source/report_name).read_text(encoding="utf-8-sig"))
    identity = verify_assembly_identity(data, report, expected=config.get("expected_outrigger_storeys"),
                                        expected_cap=config.get("expected_cap_truss_storeys"))
    try:
        _edb = json.loads((source/"OpenSees_Element_Connectivity.json").read_text(encoding="utf-8-sig")).get("source_edb")
    except (OSError, ValueError, AttributeError):
        _edb = None
    identity["source_edb"] = _edb
    print("[INPUT IDENTITY] "+identity["label"]+" | cap truss storey "+str(identity["cap_truss_storeys"])+" | model folder "+str(source)+" | source EDB "+str(_edb),flush=True)
    original={str(key) for key in data.get("supports",{})}
    from components.model.support_case_contract import PROJECT_PRIMARY_32
    if not {str(tag) for tag in PROJECT_PRIMARY_32}.issubset(original):
        raise ValueError("Physical 32 foundation tags missing in chosen source export")
    if report.get("assembly_errors"):
        raise ValueError("Selected existing model export contains assembly_errors")
    if package_source := config.get("response_package_source"):
        from components.nonlinear_time_history.lot_comparison import check_response_package_source

        check_response_package_source(source, data, fingerprints, cfg.get("display_member_roles") or {},
                                      package_source["lot"], package_source["reviewed_roles"],
                                      topology_source=package_source.get("topology_source"),
                                      include_wall_base_cut=package_source.get("include_wall_base_cut", False))
    from components.nonlinear_time_history.wall_boundary_mapping import load_boundary_plan
    boundary_plan=load_boundary_plan(data,fingerprints["OpenSees_Complete_Model_Data_V118.json"],
        config.get("wall_boundary_manifest"),int(cfg.get("wall_macro_fibers",5)),
        expected_sha256=config.get("expected_boundary_sha256"))
    if boundary_plan and (config["material_basis"]!="PEER_2015_12_SINGLE_SOURCE"
            or any(k.startswith("wall.") for k in overrides)):
        raise ValueError("Boundary mapping needs unchanged PEER single-source wall materials")
    opening_source = None
    if config.get('wall_openings_manifest'):
        from components.nonlinear_time_history.wall_topology import validate_openings

        opening_path = Path(config['wall_openings_manifest']).resolve(strict=True)
        raw_openings = opening_path.read_bytes()
        manifest = json.loads(raw_openings.decode('utf-8-sig'))
        if (not isinstance(manifest, dict) or manifest.get('assembled_model_sha256')
                != fingerprints[data_path.name]):
            raise ValueError('Wall opening manifest must match the selected assembled model SHA-256')
        declarations = manifest.get('wall_openings')
        if not declarations:
            raise ValueError('Wall opening manifest requires nonempty source declarations')
        geometry = validate_openings(data, declarations)
        if geometry['status'] != 'GEOMETRY_SCREEN_PASSED':
            raise ValueError('Wall opening manifest conflicts with the selected wall mesh')
        opening_source = {'path': str(opening_path), 'sha256': hashlib.sha256(raw_openings).hexdigest(),
                          'declared_count': len(declarations), 'status': geometry['status']}
    from components.nonlinear_time_history.taylor_case import preflight as check_taylor
    from components.nonlinear_time_history.wall_boundary_mapping import review_nbc_wall_model
    from components.model.lintel_beam_hinge import lintel_beam_hinge_basis, lintel_beam_hinge_plan
    taylor = check_taylor(source, config)
    wall_review = review_nbc_wall_model(data, fingerprints[data_path.name], boundary_plan=boundary_plan,
                                        material_basis=config["material_basis"], material_overrides=overrides)
    basis = lintel_beam_hinge_basis()
    lintels = (lintel_beam_hinge_plan(data, basis, model_dir=source, limit_state=config["limit_state"],
                                      support_case=config["support_case"]) if basis else {})
    schedule=literature_section_inventory(data,cfg)
    if source_file_fingerprints(source)!=fingerprints:
        raise ValueError("NLTHA source file set or SHA changed during preflight")
    return dict(
        status="LOCAL_SOURCE_CHECK_ONLY_NOT_SOLVER_RUN",
        checked_at=datetime.datetime.now().astimezone().isoformat(),
        model_files_sha256=fingerprints,
        input_identity=identity,
        etabs_import_completion=completion,
        motion_sha256_A=source_sha256(motions[0]),
        motion_sha256_B=source_sha256(motions[1]),
        actual_foundation_case="PHYSICAL_32",
        original_export_restrained_point_count=len(original),
        physical_support_count=32,
        wall_mesh_transfer_native_equivalence="NOT_VERIFIED",
        literature_section_inventory=schedule,
        taylor_design=taylor, nbc_wall_review=wall_review,
        lintel_basis=basis, lintel_nbc105_5_5={k:v.get("nbc105_5_5") for k,v in lintels.items()},
        wall_boundary_mapping=boundary_plan,
        wall_opening_source=opening_source,
        applied_material_basis=config["material_basis"],
        literature_material_rows=material_rows,
        material_overrides=overrides,
        requested_dt_s=config.get("dt_s"),
        requested_column_core_confinement=config.get("column_core_confinement","UNCONFINED"),
        requested_column_core_model=config.get("column_core_model","Concrete01"),
        calibration_status="RESEARCH_SPECIMEN_TRANSFER_NOT_APPROVED",
        nbc105_2025_code_acceptance="NOT_VERIFIED",
        matched_component_pair_source=paired_source,
        input_motion_spectral_matching=(
            "REGISTERED_FILE_SHA256_ONLY_ORIGINAL_SCALING_EVIDENCE_PENDING"
            if paired_source else "NOT_VERIFIED_BY_THIS_PRECHECK"),
        source_gravity_profile="AS_CONFIGURED_SEPARATE_FROM_FULL_1D_1L_COMPARISON",
        matrix_config_sha256=config.get("matrix_config_sha256"),
    )




def _verify_bidirectional_input_manifest(path, config, orientation):
    """[REF docs/source/components/nonlinear_time_history/direct_existing_model.py.md]
    Verify the commands *written by the native runner* before full-case credit.

    The same command mapping is used to create OpenSees UniformExcitation
    patterns. A manifest is strong input-provenance evidence, but cannot
    independently prove a successful numerical solution or source licensing.
    """
    from components.nonlinear_time_history.nbc105_horizontal_input import (
        component_direction_mapping, unit_and_scale)
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(
            orientation + " missing applied excitation manifest: " + str(path))
    try:
        audit = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        raise ValueError(orientation + " invalid applied excitation manifest") from exc
    if (not isinstance(audit, dict)
            or audit.get("orientation") != orientation
            or type(audit.get("model_ndm")) is not int
            or audit["model_ndm"] != 3
            or audit.get("vertical_dof_3_used") is not False
            or audit.get("directions") != [1, 2]
            or any(type(dof) is not int for dof in audit["directions"])
            or audit.get("simultaneous_two_horizontal_inputs") is not True):
        raise ValueError(orientation + " incorrect bidirectional excitation manifest")
    commands = audit.get("commands")
    if not isinstance(commands, list) or len(commands) != 2:
        raise ValueError(orientation + " manifest requires two command mappings")
    scale = float(config["scale"])
    try:
        if isinstance(audit["common_pair_scale_dimensionless"], bool):
            raise ValueError("Boolean manifest spectral scale")
        applied_scale = float(audit["common_pair_scale_dimensionless"])
    except (KeyError, TypeError, ValueError, OverflowError) as exc:
        raise ValueError(orientation + " invalid manifest source spectral scale") from exc
    if not math.isfinite(applied_scale) or not math.isclose(
            applied_scale, scale, rel_tol=0., abs_tol=1e-12):
        raise ValueError(orientation + " manifest source spectral scale mismatch")
    matched_header = audit.get("input_is_preprocessed_matched_record")
    if (config.get("soil_c_primary_nltha") is True
            and (matched_header is not True or scale != 1.0)):
        raise ValueError(orientation + " registered Soil-C input must be already matched with scale 1.0")
    sample_dts = []
    for (component, dof), axis, cmd in zip(
            component_direction_mapping(orientation), ("X", "Y"), commands):
        if not isinstance(cmd, dict):
            raise ValueError(orientation + " invalid manifest command")
        if (cmd.get("global_axis") != axis
                or type(cmd.get("dof")) is not int
                or cmd["dof"] != dof
                or cmd.get("source_component") != component
                or type(cmd.get("path_series_tag")) is not int
                or cmd["path_series_tag"] != 900000 + dof
                or type(cmd.get("uniform_excitation_pattern_tag")) is not int
                or cmd["uniform_excitation_pattern_tag"] != 900000 + dof):
            raise ValueError(orientation + " incorrect excitation component/dof mapping")
        requested = Path(config["x_path" if component == "A" else "y_path"]).expanduser().resolve()
        claimed = cmd.get("source_path")
        if not isinstance(claimed, str) or Path(claimed).expanduser().resolve() != requested:
            raise ValueError(orientation + " applied source component path mismatch")
        units = cmd.get("source_units")
        if config.get("soil_c_primary_nltha") is True and units != "g":
            raise ValueError(orientation + " registered Soil-C source requires Acc(g) units")
        try:
            if any(isinstance(cmd[key], bool) for key in
                   ("path_factor_m_s2", "path_dt_s")):
                raise ValueError("Boolean manifest unit factor or record dt")
            factor = float(cmd["path_factor_m_s2"])
            dt = float(cmd["path_dt_s"])
            expected = unit_and_scale(
                units, scale,
                already_scaled=config.get("source_records_already_scaled") is True)
        except (KeyError, TypeError, ValueError, OverflowError) as exc:
            raise ValueError(orientation + " invalid manifest unit factor or record dt") from exc
        if (not math.isfinite(factor)
                or not math.isclose(factor, expected, rel_tol=1e-12, abs_tol=1e-12)):
            raise ValueError(orientation + " incorrect acceleration unit conversion factor")
        if not math.isfinite(dt) or dt <= 0:
            raise ValueError(orientation + " invalid manifest time-sample interval")
        sample_dts.append(dt)
    if not math.isclose(sample_dts[0], sample_dts[1], rel_tol=0., abs_tol=1e-10):
        raise ValueError(orientation + " A/B manifest digitization interval mismatch")
    return dict(
        command_manifest_sha256=source_sha256(path),
        source_units=["g", "g"] if config.get("soil_c_primary_nltha") is True
                     else [cmd["source_units"] for cmd in commands],
        original_component_mapping=[
            dict(global_axis=axis, component=cmd["source_component"])
            for axis, cmd in zip(("X", "Y"), commands)],
        digitization_interval_s=sample_dts[0],
        matched_header_detected=bool(matched_header),
        independently_verified_native_solver_execution=False,
    )


def verify_full_duration_pair_outputs(output_dir, config, cases, *, source_pair=None):
    """Verify both saved XY/YX full histories against actual solver summaries.

    [REF NBC105-2025 §9.3.2–9.3.3; components/nonlinear_time_history/full_record_gate.py]
    This is a numerical completion / source-identity screen, NEVER a claim
    of code compliance, project reinforcement or component calibration.
    The direct runner supplies the verified Soil C source timing and hashes;
    standalone metadata-only inspection without source_pair is a limited screen.
    """
    if config.get("duration_s") not in (None, 0, 0.0):
        raise ValueError("A truncated trial is not a full record")
    return _verify_paired_saved_outputs(output_dir, config, cases, source_pair=source_pair)


def verify_truncated_pair_outputs(output_dir, config, cases, *, source_pair=None):
    """Verify both saved orientations through the explicit diagnostic end time.

    [REF docs/source/components/nonlinear_time_history/direct_existing_model.py.md]
    """
    requested = config.get('duration_s')
    if (isinstance(requested, bool) or not isinstance(requested, (int, float))
            or not math.isfinite(requested) or requested <= 0):
        raise ValueError('Expected a positive finite diagnostic duration')
    return _verify_paired_saved_outputs(output_dir, config, cases, source_pair=source_pair,
                                        trial_duration_s=requested)


def _verify_paired_saved_outputs(output_dir, config, cases, *, source_pair, trial_duration_s=None):
    import csv
    import re

    if (config.get("orientations") != ["XY", "YX"]
            or config.get("diagnostic_excitation") != "XY"):
        raise ValueError("A full XY/YX paired run requires bidirectional XY excitation")
    full_record = trial_duration_s is None
    expected_summary = 'COMPLETED_EXPLORATORY_RECORD' if full_record else 'COMPLETED_TRUNCATED_TRIAL'
    expected_gate = 'FULL_DURATION_NUMERIC_SCREEN' if full_record else 'TRUNCATED_DIAGNOSTIC'
    scope = 'full-duration' if full_record else 'truncated trial'
    configured_dt = config.get("dt_s", .005)
    if (isinstance(configured_dt, bool) or not isinstance(configured_dt, (int, float))
            or not math.isfinite(configured_dt) or not 0 < configured_dt <= .01):
        raise ValueError("Invalid configured integration step for full-record evidence")
    if not isinstance(cases, list) or len(cases) != 2:
        raise ValueError("Full NLTHA evidence requires two independent XY/YX cases")
    by_orientation = {c.get("orientation"): c for c in cases if isinstance(c, dict)}
    if len(by_orientation) != 2 or set(by_orientation) != {"XY", "YX"}:
        raise ValueError("Missing or duplicated XY/YX orientation summary")
    required_identity = (
        "model_sha256", "record_sha256", "pair_id", "variant_id",
        "limit_state", "diagnostic_excitation")
    for key in required_identity:
        values = [by_orientation[direction].get(key) for direction in ("XY", "YX")]
        if any(not isinstance(v, str) or not v.strip() for v in values):
            raise ValueError("Missing full-run case identity: " + key)
        if values[0] != values[1]:
            raise ValueError("XY/YX model/record case identity mismatch: " + key)
    for key in ("model_sha256", "record_sha256"):
        if not re.fullmatch(r"[0-9a-fA-F]{64}", by_orientation["XY"][key]):
            raise ValueError("Invalid SHA256 source identity: " + key)
    for key in ("pair_id", "variant_id", "limit_state"):
        if by_orientation["XY"][key] != config.get(key):
            raise ValueError("Requested model/record case identity mismatch: " + key)
    if by_orientation["XY"]["diagnostic_excitation"] != "XY":
        raise ValueError("Only simultaneous XY excitation qualifies as full record")
    results = {}
    for direction in ("XY", "YX"):
        saved = by_orientation[direction]
        gate = saved.get("completion_gate")
        if (saved.get("status") != expected_summary
                or not isinstance(gate, dict)
                or gate.get("status") != expected_gate
                or gate.get("full_record_completed") is not full_record
                or gate.get("time_monotonic") is not True
                or gate.get("accepted_channels_finite") is not True):
            raise ValueError(direction + f" is not a {scope} completed numerical case with a finite monotonic history gate")
        folder = Path(output_dir) / direction
        summary_path = folder / "Case_Summary.json"
        gate_path = folder / "Accepted_History_Completion_Gate.json"
        history_path = folder / "Building_Nonlinear_history.csv"
        for item in (summary_path, gate_path, history_path):
            if not item.is_file():
                raise FileNotFoundError(direction + " required full history evidence missing: " + str(item))
        motion_evidence = _verify_bidirectional_input_manifest(
            folder / "OpenSees_Bidirectional_Input_Commands.json",
            config, direction)
        try:
            on_disk = json.loads(summary_path.read_text(encoding="utf-8-sig"))
            disk_gate = json.loads(gate_path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError) as exc:
            raise ValueError(direction + " invalid saved case summary or completion gate") from exc
        for key in ("orientation", "status", *required_identity,
                    "physical_time_s", "full_record_duration_s"):
            if on_disk.get(key) != saved.get(key):
                raise ValueError(direction + " saved summary does not match solver case: " + key)
        if on_disk.get("completion_gate") != gate or disk_gate != gate:
            raise ValueError(direction + " saved completion gate differs from solver evidence")
        try:
            raw_times = (gate["full_record_duration_s"], gate["achieved_time_s"],
                         saved["physical_time_s"], saved["full_record_duration_s"],
                         gate["requested_duration_s"])
            if any(isinstance(v, bool) for v in raw_times):
                raise ValueError("boolean duration")
            end, last, physical_end, summary_end, requested = map(float, raw_times)
            count_expected = gate["accepted_states"]
            if type(count_expected) is not int:
                raise ValueError("accepted_states must be an integer")
        except (KeyError, ValueError, TypeError, OverflowError) as exc:
            raise ValueError(direction + f" invalid {scope} gate numbers") from exc
        expected_end = end if full_record else trial_duration_s
        if (not all(math.isfinite(v) and v > 0 for v in (end, last, physical_end, summary_end, requested))
                or count_expected < 2
                or (not full_record and end - expected_end <= HISTORY_TIME_TOLERANCE_S)
                or abs(last - expected_end) > HISTORY_TIME_TOLERANCE_S
                or abs(physical_end - expected_end) > HISTORY_TIME_TOLERANCE_S
                or abs(summary_end - end) > HISTORY_TIME_TOLERANCE_S
                or abs(requested - expected_end) > HISTORY_TIME_TOLERANCE_S):
            raise ValueError(direction + f" {scope} end/achieved time mismatch")
        if source_pair is not None:
            if abs(end - source_pair["runtime_duration_s"]) > HISTORY_TIME_TOLERANCE_S:
                raise ValueError("Full-record duration differs from verified input waveform")
            if not math.isclose(motion_evidence["digitization_interval_s"],
                                source_pair["runtime_dt_s"], rel_tol=0., abs_tol=1e-10):
                raise ValueError("Applied digitization interval differs from verified input waveform")
            if direction == "XY":
                from components.nonlinear_time_history.seismomatch_audit import (
                    MATCHED_SOURCE_PROCESSING, ground_motion_pair_fingerprint,
                )

                expected_record_sha = ground_motion_pair_fingerprint(
                    source_sha256_a=source_pair["source_sha256_A"],
                    source_sha256_b=source_pair["source_sha256_B"],
                    dt_s=source_pair["runtime_dt_s"],
                    source_units=["g", "g"],
                    scale=1.0,
                    source_processing=MATCHED_SOURCE_PROCESSING,
                )
                if saved["record_sha256"] != expected_record_sha:
                    raise ValueError("Saved record fingerprint differs from verified input waveform pair")
        if (direction == "YX" and abs(end - results["XY"]["full_record_duration_s"])
                > HISTORY_TIME_TOLERANCE_S):
            raise ValueError("XY/YX full-record durations differ for the same input pair")
        first = None
        previous = None
        count = 0
        min_step = math.inf
        max_step = 0.
        step_limit = min(configured_dt, motion_evidence["digitization_interval_s"])
        with history_path.open(encoding="utf-8-sig", newline="") as handle:
            reader = csv.reader(handle)
            channels = next(reader, [])
            width = len(channels)
            if width < 2 or "time_s" not in channels:
                raise ValueError(direction + " history has no numeric response channels")
            if len(set(channels)) != width:
                raise ValueError(direction + " history contains duplicated channel headers")
            time_column = channels.index("time_s")
            for row in reader:
                if not row:
                    continue
                if len(row) != width:
                    raise ValueError(direction + " history row has inconsistent channels")
                for key, raw in zip(channels, row):
                    try:
                        number = float(raw)
                    except (TypeError, ValueError, OverflowError) as exc:
                        raise ValueError(direction + " history contains invalid numeric response: " + key) from exc
                    if not math.isfinite(number):
                        raise ValueError(direction + " Nonfinite accepted history response: " + key)
                t = float(row[time_column])
                if previous is not None:
                    if t <= previous:
                        raise ValueError(direction + " history must have strictly increasing accepted time")
                    step = t - previous
                    # Match the committed clock guard's roundoff allowance.
                    clock_tolerance = min(.01 * step_limit,
                                          max(1e-12, step_limit * 1e-7, abs(previous) * 1e-13))
                    if step > step_limit + clock_tolerance:
                        raise ValueError(direction + " accepted history step exceeds configured integration/digitization step")
                    min_step = min(min_step, step)
                    max_step = max(max_step, step)
                if first is None:
                    first = t
                previous = t
                count += 1
        if (first is None or abs(first) > HISTORY_TIME_TOLERANCE_S or count != count_expected
                or previous is None or abs(previous - expected_end) > HISTORY_TIME_TOLERANCE_S):
            raise ValueError(direction + " accepted states / recorded duration does not match completion gate")
        # Independently compare the writer's complete numerical gate with the
        # streamed CSV. Valid adaptive substeps need not be uniform.
        for field, actual in (("first_time_s", first),
                              ("min_accepted_step_s", min_step),
                              ("max_accepted_step_s", max_step)):
            raw = gate.get(field)
            if (isinstance(raw, bool) or not isinstance(raw, (int, float))
                    or not math.isfinite(raw)
                    or (field != "first_time_s" and raw <= 0)
                    or not math.isclose(raw, actual, rel_tol=1e-8, abs_tol=1e-12)):
                raise ValueError(direction + " recorded history gate disagrees with " + field)
        results[direction] = {
            "status": ("FULL_DURATION_NUMERIC_SCREEN_NOT_DESIGN_APPROVAL" if full_record
                       else "TRUNCATED_PAIRED_NUMERIC_SCREEN_NOT_DESIGN_APPROVAL"),
            "accepted_states": count,
            "full_record_duration_s": end,
            "first_time_s": first, "last_time_s": previous,
            "requested_duration_s": requested,
            "min_accepted_step_s": min_step, "max_accepted_step_s": max_step,
            "source_model_sha256": saved["model_sha256"],
            "record_pair_sha256": saved["record_sha256"],
            "history_sha256": source_sha256(history_path),
            "completion_gate_sha256": source_sha256(gate_path),
            "case_summary_sha256": source_sha256(summary_path),
            "applied_input_command_evidence": motion_evidence,
        }
    if source_pair is not None:
        for key, label in (("x_path", "A"), ("y_path", "B")):
            if source_sha256(Path(config[key])) != source_pair["source_sha256_" + label]:
                raise ValueError("Input waveform changed after source preflight: " + label)
    return results


def run_existing_model_nltha(config, *, check_only=False, executor=None):
    """[REF docs/source/components/nonlinear_time_history/direct_existing_model.py.md]
    Run both orientations immediately in native current interpreter.

    If OpenSees is missing the run is blocked with a saved error; never
    generate fake peak drifts, report completion, or push private model files.
    """
    preflight=preflight_existing_model(config)
    current_sha=preflight["model_files_sha256"]["OpenSees_Complete_Model_Data_V118.json"]
    completion = preflight.get("etabs_import_completion")
    if config.get("expected_model_sha256") not in (None,current_sha):
        raise ValueError("Selected model differs from the previously bound model SHA256")
    selected=Path(config["output_dir"]).expanduser()
    scope=f"{config['variant_id']}_{config['limit_state']}_{config['pair_id']}"
    case_id=compact_case_id("NLTHA",scope,current_sha)
    output=owned_run_destination(config["model_folder"],"NLTHA",case_id,selected=selected)
    managed_run=None
    if output != selected.resolve():
        managed_run=create_case_run(config["model_folder"],"NLTHA",case_id,
                                    state=config["limit_state"],model_sha256=current_sha,
                                    source_edb_sha256=completion["source_edb_sha256"] if completion else None,
                                    run_layout="STATE_RUN")
        output=managed_run/"02_RESULTS"
    config=dict(config,expected_model_sha256=current_sha,output_dir=str(output),
                expected_source_fingerprints=preflight["model_files_sha256"])
    if preflight.get("taylor_design"):
        config["expected_taylor_review"] = preflight["taylor_design"]["review_sha256"]
    if preflight.get('wall_boundary_mapping'):
        config['expected_boundary_sha256']=preflight['wall_boundary_mapping']['manifest_sha256']
    if opening_source := preflight.get('wall_opening_source'):
        config.update(wall_openings_manifest=opening_source['path'],
                      expected_wall_openings_sha256=opening_source['sha256'])
    # An existing case may contain a successful XY/YX run or first-failure
    # snapshots. Never mix a rerun into those immutable scientific records.
    if output.exists():
        if not output.is_dir():
            raise FileExistsError("NLTHA output path already exists as a file: "+str(output))
        if any(output.iterdir()):
            raise FileExistsError(
                "Refusing to overwrite existing NLTHA output evidence: "+str(output))
    output.mkdir(parents=True,exist_ok=True)
    target=output/"DIRECT_EXISTING_NLTHA_STATUS.json"
    plan=output/"DIRECT_EXISTING_NLTHA_SOURCE_AND_SECTION_BASIS.json"

    def status_record(phase, **values):
        if completion is not None:
            values["etabs_import_completion"] = completion
        return dict(status=phase, analysis_intent=config["analysis_intent"],
                    original_source_untouched=True, output_dir=str(output),
                    recorded_at=datetime.datetime.now().astimezone().isoformat(),
                    model_sha256=current_sha, matrix_config_sha256=config.get("matrix_config_sha256"),
                    **values)

    initial = status_record(
        "PREFLIGHT_ONLY_NO_SOLVER_RUN" if check_only else "NATIVE_NLTHA_STARTED",
        note=("Use a fresh run folder without --check-only to start OpenSees nonlinear transient"
              if check_only else "Not evidence that analysis completed"),
    )
    with stage_new_report_bundle(output, (plan.name, target.name)) as (_, staged):
        atomic_json(staged / plan.name, preflight)
        atomic_json(staged / target.name, initial)
    if check_only:
        if managed_run is not None:
            record_case_status(managed_run, initial["status"])
        return initial
    try:
        if managed_run is not None:
            record_case_status(managed_run, "RUNNING")
        if executor is None:
            try:
                import openseespy.opensees  # noqa: F401
            except (ImportError,OSError) as exc:
                raise RuntimeError(
                    "Native OpenSeesPy/XARA is not available in the selected Python interpreter; "
                    "install it in your thesis conda env and use that interpreter, "
                    "then rerun the same verified source/motions.") from exc
            from components.nonlinear_time_history.building_exploratory import run as executor
        result=executor(config)
        cases=result.get("cases") if isinstance(result,dict) else None
        is_full = not config.get("duration_s")
        expected_status = ("COMPLETED_EXPLORATORY_RECORD" if is_full
                           else "COMPLETED_TRUNCATED_TRIAL")
        if (not isinstance(cases,list) or len(cases)!=2
                or any(not isinstance(c, dict) or c.get("status") != expected_status
                       for c in cases)
                or {c.get("orientation") for c in cases}!={"XY","YX"}):
            raise RuntimeError(
                f"Existing NLTHA engine returned inconsistent XY/YX results for "
                f"{config['pair_id']}; expected {expected_status} in both orientations.")
        source_pair = preflight.get("matched_component_pair_source")
        if is_full and config.get("soil_c_primary_nltha") is True and source_pair is None:
            raise ValueError("Full Soil C run requires verified source waveform timing")
        verify_pair = verify_full_duration_pair_outputs if is_full else verify_truncated_pair_outputs
        verified_pair = verify_pair(output, config, cases, source_pair=source_pair)
        if any(
                c["source_model_sha256"] != preflight["model_files_sha256"]["OpenSees_Complete_Model_Data_V118.json"]
                for c in verified_pair.values()):
            raise ValueError("Saved paired case model differs from preflight source SHA256")
        outcome = status_record(
            "EXPLORATORY_FULL_DURATION_NUMERICAL_SCREEN" if is_full else "EXPLORATORY_TRUNCATED_TRIAL_ONLY",
            case_ids=[c.get("orientation") for c in cases],
            independently_checked_case_histories=verified_pair,
            native_solver_executed=True,
            thesis_materials_approved=False,
            etabs_opensees_equivalence_verified=False,
            full_thesis_nltha_accepted=False,
            note="Solver numerical screen only; independent native model/material and code gates remain open",
        )
        atomic_json(target, outcome)
        if managed_run is not None:
            record_case_status(managed_run, "COMPLETED_SOLVER_ONLY" if is_full else outcome["status"])
        return outcome
    except BaseException as exc:
        if managed_run is not None:
            try:
                case_status = "INTERRUPTED" if isinstance(exc, KeyboardInterrupt) else "FAILED"
                record_case_status(managed_run, case_status, message=str(exc))
            except (OSError, TypeError, ValueError) as write_error:
                exc.add_note(f"Could not publish NLTHA case manifest status: {write_error}")
        try:
            atomic_json(target, status_record(
                "NATIVE_NLTHA_INCOMPLETE", failed_reason=str(exc), error_type=type(exc).__name__,
                native_solver_passed=False, traceback=traceback.format_exc(limit=15)))
        except (OSError, TypeError, ValueError) as write_error:
            exc.add_note(f"Could not publish detailed NLTHA failure status: {write_error}")
        raise


def _response_package_arguments(parser, *, required=False):
    parser.add_argument("--response-package", type=Path, metavar="OUTPUT.zip|auto", required=required,
                        help="Publish a checked Module 33 ZIP after both orientations complete. "
                             "Use auto to place it in the managed run's 07_EXPORT_ZIP folder.")
    parser.add_argument("--response-lot", choices=("conventional", "fvd", "brb"),
                        help="Lot for the response package (default: conventional)")
    roles = parser.add_mutually_exclusive_group()
    roles.add_argument("--study-role-review", type=Path,
                       help="Require reviewed ETABS IDs and complete study component histories")
    roles.add_argument("--brace-role-candidates", type=Path,
                       help="Group generic braces using a source-bound topology candidate CSV")
    parser.add_argument("--include-wall-base-cut", action="store_true",
                        help="Include signed common-origin wall-base forces and moments")


def _response_package_destination(parser, path):
    if path == Path("auto"):
        return None
    package = path.expanduser().resolve()
    if package.suffix.lower() != ".zip" or package.exists() or not package.parent.is_dir():
        parser.error("--response-package requires a new .zip in an existing directory")
    return package


def _managed_response_package(results, model_sha256):
    run = results.parent
    manifest = inspect_case_manifest(run, expected_stage="NLTHA")
    if (results.name != "02_RESULTS" or not manifest["valid"]
            or not model_sha256 or manifest["model_sha256"] != model_sha256):
        raise ValueError("--response-package auto requires a source-matched managed Stage 38 02_RESULTS folder")
    package = run.resolve() / "07_EXPORT_ZIP" / "NLTHA_Response.zip"
    if package.exists() or package.is_symlink():
        raise FileExistsError("The managed response archive already exists: " + str(package))
    return package


def _matches_published_file(path, staged_stat):
    try:
        current = path.stat(follow_symlinks=False)
    except FileNotFoundError:
        return False
    return bool(staged_stat.st_ino and os.path.samestat(current, staged_stat)
                and (current.st_size, current.st_mtime_ns) == (staged_stat.st_size, staged_stat.st_mtime_ns))


def _publish_saved_responses(parser, opts, results, package, *, role_hash=None):
    from components.nonlinear_time_history import lot_comparison

    lot = opts.response_lot or "conventional"
    solver_status = results / lot_comparison.STATUS_FILE
    filename = lot_comparison.RESPONSE_RECEIPT_FILE
    if package is not None and package.is_relative_to(results.resolve()):
        parser.error("Place the response package outside the solver results directory")
    try:
        status_bytes = solver_status.read_bytes()
        saved = json.loads(status_bytes.decode("utf-8-sig"))
        status = saved.get("status") if isinstance(saved, dict) else None
        if status not in lot_comparison.COMPLETED_PACKAGE_SCOPES:
            raise ValueError(f"Saved run requires completed XY/YX results (current status: {status})")
        if package is None:
            package = _managed_response_package(results, saved.get("model_sha256"))
        report_args = ["--lot", lot, str(results)]
        if status == "EXPLORATORY_TRUNCATED_TRIAL_ONLY":
            report_args.append("--short-trial")
        if role_path := opts.study_role_review or opts.brace_role_candidates:
            role_path = role_path.expanduser().resolve()
            if role_hash is not None and source_sha256(role_path) != role_hash:
                raise ValueError("The brace role input changed during the run; recheck it before exporting")
            role_flag = "--study-role-review" if opts.study_role_review else "--brace-role-candidates"
            report_args.extend((role_flag, str(role_path)))
        if opts.include_wall_base_cut:
            report_args.append("--include-wall-base-cut")
        status_hash = hashlib.sha256(status_bytes).hexdigest()
        with tempfile.TemporaryDirectory(prefix=".nltha_response_", dir=package.parent) as directory:
            staged_zip = Path(directory) / "response.zip"
            archive_published = False
            try:
                with stage_new_report_bundle(results, (filename,)) as (_, staged):
                    lot_comparison.main([*report_args, "--output", str(staged_zip)], announce=False)
                    link = dict(status="RESPONSE_PACKAGE_PUBLISHED", lot=lot, solver_status_sha256=status_hash,
                                response_package_path=str(package), response_package_sha256=source_sha256(staged_zip))
                    staged_receipt = staged / filename
                    atomic_json(staged_receipt, link)
                    archive_stat, receipt_stat = staged_zip.stat(), staged_receipt.stat()
                    if source_sha256(solver_status) != status_hash:
                        raise ValueError("The saved solver status changed during response export")
                    if os.name == "nt":
                        staged_zip.rename(package)
                    else:
                        os.link(staged_zip, package)
                    archive_published = True
            except BaseException:
                if archive_published:
                    # The receipt is published last. Roll back only the archive this attempt installed.
                    try:
                        if (not _matches_published_file(results / filename, receipt_stat)
                                and _matches_published_file(package, archive_stat)):
                            package.unlink()
                    except OSError as rollback_error:
                        print(f"Could not confirm response ZIP rollback at {package}: {rollback_error}", file=sys.stderr)
                raise
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    except SystemExit:
        print(f"Response export stopped. Saved solver evidence remains at {results}", file=sys.stderr)
        raise
    return {**saved, "output_dir": str(results), "response_package": link}


def _run_and_publish(parser, opts, config):
    needs_components = opts.study_role_review or opts.brace_role_candidates or opts.include_wall_base_cut
    if opts.response_package is None:
        if opts.response_lot or needs_components:
            parser.error("Response lot, brace role and wall base cut options require --response-package")
        return run_existing_model_nltha(config, check_only=opts.check_only)
    if opts.check_only:
        parser.error("--response-package requires an actual XY/YX run; omit --check-only")
    package = _response_package_destination(parser, opts.response_package)
    selected = Path(config["output_dir"]).expanduser()
    if package is None or package.is_relative_to(selected.resolve()):
        try:
            managed_destination = owned_run_destination(config["model_folder"], "NLTHA",
                                                        "response-package", selected=selected)
        except ValueError as exc:
            parser.error(str(exc))
        if managed_destination == selected.resolve():
            if package is None:
                parser.error("--response-package auto requires a new managed Stage 38 run. "
                             "Select the transfer root for --output-dir or specify a new OUTPUT.zip.")
            parser.error("Place the response package outside the solver results directory")

    from components.nonlinear_time_history import lot_comparison

    lot = opts.response_lot or "conventional"
    if needs_components:
        if config.get("component_history") == "off":
            parser.error("Brace role and wall base cut options require component recording")
        config = {**config, "component_history": "all"}

    package_source = {"lot": lot, "reviewed_roles": None, "include_wall_base_cut": opts.include_wall_base_cut}
    role_hash = None
    try:
        if opts.study_role_review:
            package_source["reviewed_roles"], provenance = lot_comparison.read_study_role_review(
                opts.study_role_review.expanduser().resolve())
            role_hash = provenance["etabs_brace_review_sha256"]
        if opts.brace_role_candidates:
            candidate = opts.brace_role_candidates.expanduser().resolve()
            role_hash = source_sha256(candidate)
            package_source["topology_source"] = (str(candidate), role_hash)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(str(exc))

    config = {**config, "response_package_source": package_source}
    outcome = run_existing_model_nltha(config, check_only=False)
    results = Path(outcome["output_dir"])
    publication = _publish_saved_responses(parser, opts, results, package, role_hash=role_hash)
    return {**outcome, "response_package": publication["response_package"]}


def main(argv=None):
    """[REF docs/source/components/nonlinear_time_history/direct_existing_model.py.md] Execute the one-file local NLTHA CLI."""
    argv = list(sys.argv[1:] if argv is None else argv)
    if any(arg == "--verify-package-results" or arg.startswith("--verify-package-results=") for arg in argv):
        from zipfile import BadZipFile

        from components.nonlinear_time_history.lot_comparison import verify_linked_response_package

        verify = argparse.ArgumentParser(description="Verify a published Stage 38 package", allow_abbrev=False)
        verify.add_argument("--verify-package-results", type=Path, metavar="RESULTS", required=True,
                            help="Directory with the solver status and publication receipt")
        verify.add_argument("--response-package", type=Path, metavar="ARCHIVE.zip",
                            help="Existing archive path if it has moved")
        opts = verify.parse_args(argv)
        try:
            result = verify_linked_response_package(opts.verify_package_results, opts.response_package)
        except (OSError, ValueError, TypeError, KeyError, BadZipFile) as exc:
            verify.error(str(exc))
        print(json.dumps(result, indent=2, allow_nan=False))
        return result
    if any(arg == "--package-results" or arg.startswith("--package-results=") for arg in argv):
        publish = argparse.ArgumentParser(description="Publish the responses of one saved Stage 38 run",
                                          allow_abbrev=False)
        publish.add_argument("--package-results", type=Path, metavar="RESULTS", required=True,
                             help="Directory containing the detailed Stage 38 solver status and XY/YX results")
        _response_package_arguments(publish, required=True)
        opts = publish.parse_args(argv)
        results = opts.package_results.expanduser().absolute()
        package = _response_package_destination(publish, opts.response_package)
        result = _publish_saved_responses(publish, opts, results, package)
        print(json.dumps(result, indent=2, allow_nan=False))
        return result
    if any(arg == "--matrix-config" or arg.startswith("--matrix-config=") for arg in argv):
        # Deliberately separate accepted options: never silently ignore a
        # conflicting source, material, scale, trial or solver CLI override.
        matrix = argparse.ArgumentParser(description="Run one Stage 36 research matrix plan")
        matrix.add_argument("--matrix-config", required=True)
        matrix.add_argument("--output-dir", help="Explicit fresh destination; required for check-only")
        matrix.add_argument("--check-only", action="store_true")
        _response_package_arguments(matrix)
        opts = matrix.parse_args(argv)
        config = load_stage36_research_config(opts.matrix_config, output_dir=opts.output_dir)
        if opts.check_only and (opts.output_dir is None or Path(config["output_dir"]).resolve()
                                == Path(config["matrix_planned_output_dir"]).resolve()):
            matrix.error("--check-only requires a separate fresh --output-dir")
        result = _run_and_publish(matrix, opts, config)
        print(json.dumps(result, indent=2, allow_nan=False))
        return result
    p=argparse.ArgumentParser(
        description="Run the already exported 3D OpenSees model with literature-baseline nonlinear RC walls and XY/YX motions; research-only until calibrated.",
        epilog="Alternatively use --matrix-config PLAN.json [--output-dir DIR] [--check-only], "
               "--package-results RESULTS --response-package OUTPUT.zip|auto, "
               "or --verify-package-results RESULTS [--response-package ARCHIVE.zip].")
    p.add_argument("--model-folder",required=True)
    p.add_argument("--taylor-workbook",type=Path,
                   help="Require this exact Excel design and its separately reviewed 40-link case")
    p.add_argument("--x-path",required=True,help="Existing matched horizontal component A, NOT a fabricated motion")
    p.add_argument("--y-path",required=True,help="Existing matched horizontal component B")
    p.add_argument("--output-dir",required=True)
    p.add_argument("--event",required=True)
    p.add_argument("--variant-id",required=True,help="Original source model variant ID; use UNVERIFIED if not established")
    p.add_argument("--limit-state",choices=("ULS","SLS"),default="ULS")
    p.add_argument("--dt-s",type=float,default=0.005)
    p.add_argument("--trial-duration-s",type=float,default=0.,
                   help="0 means full record; >0 is an explicit diagnostic trial")
    p.add_argument("--strict-tolerance",action="store_true",
                   help="Use strict NormDispIncr 1e-7 instead of exploratory default 1e-6")
    from components.nonlinear_time_history.runner_and_gui import RECOVERY_STRATEGIES
    p.add_argument("--recovery-strategy", choices=RECOVERY_STRATEGIES,
                   default="EARLY_ALTERNATIVES",
                   help="Select the exploratory retry order at the original and reduced time steps")
    from components.nonlinear_time_history.material_source_sets import BASES
    from components.sections.column_confinement_option import CORE_MODELS, MODES
    p.add_argument("--material-basis",choices=BASES,default="PEER_2015_12_SINGLE_SOURCE",
                   help="Research transfer profile; no automatic project calibration")
    p.add_argument("--column-core-confinement",choices=MODES,default="UNCONFINED",
                   help="Mander code-minimum confinement is an explicit assumed-detailing sensitivity")
    p.add_argument("--column-confinement-ecu-coefficient",type=float,choices=(0.6,1.4),default=0.6)
    p.add_argument('--wall-openings-manifest',type=Path,
                   help='Local ETABS opening declarations bound to the assembled model SHA-256')
    p.add_argument("--wall-boundary-manifest",type=Path,help="Local source-bound PEER wall boundary map; omit for web-only reference")
    p.add_argument("--column-core-model",choices=CORE_MODELS,default="Concrete01",
                   help="Confined-core material; Concrete04 keeps the cover elastic modulus and requires a confined profile")
    p.add_argument("--material-overrides-json",type=Path,
                   help="Optional local JSON object of explicit research material sensitivity overrides")
    p.add_argument("--engineering-reviewer",
                   help="Named reviewer for expressly reviewed source motion processing")
    p.add_argument("--gorkha-processing-reviewed",action="store_true")
    p.add_argument("--loma-end-policy",choices=("reject","append_zero_reviewed"),default="reject")
    p.add_argument("--refine-research-dt",action="store_true",
                   help="Reduce requested step to available nonlinear modal limits, without modifying source motion")
    p.add_argument("--require-single-source",action="store_true",
                   help="Refuse a run in which one component (wall or frame) mixes values from more than one source")
    p.add_argument("--component-history", choices=("representative", "all", "off"),
                   default="representative",
                   help="Record all accepted times for one tag per sourced category, every eligible tag, or disable component capture")
    from components.sections.definitions import RC_FIBER_MESHES
    from components.shared.component_history import MODES as TRANSFER_MODES
    p.add_argument("--component-transfer", choices=TRANSFER_MODES, default="every_step",
                   help="Record load transfer and component, member, support, storey and section demands at every accepted step")
    p.add_argument("--component-transfer-history-step-s", type=float, default=0.,
                   help="Least time between two rows of the component history file; the peaks always use every step")
    p.add_argument("--rc-fiber-mesh", choices=tuple(RC_FIBER_MESHES), default="REFERENCE",
                   help="Fibre counts of the RC sections; EFFICIENT is faster (docs/validation/nltha_sensitivity)")
    p.add_argument("--expect-cap-storey",nargs="+",type=int,default=None,metavar="N")
    p.add_argument("--expect-outrigger-storey",nargs="+",type=int,default=None,metavar="N",
                   help="Declare the outrigger storey(s) you intend to run; the run refuses a model folder whose braces sit elsewhere")
    p.add_argument("--check-only",action="store_true",
                   help="Write input/section preflight only; no OpenSees solver call")
    p.add_argument("--first-step-focus-tags",nargs="+",type=int,default=None,
                   help="Opt into four-stage wall diagnostics using verified live solver element tags")
    _response_package_arguments(p)
    opts=p.parse_args(argv)
    if opts.require_single_source:
        os.environ['OPENSEES_REQUIRE_SINGLE_SOURCE']='1'
    config=make_research_nltha_config(
        model_folder=opts.model_folder,x_path=opts.x_path,
        y_path=opts.y_path,output_dir=opts.output_dir,
        event=opts.event,variant_id=opts.variant_id,
        limit_state=opts.limit_state,dt_s=opts.dt_s,
        trial_duration_s=opts.trial_duration_s,strict_tolerance=opts.strict_tolerance)
    if opts.taylor_workbook:
        config["taylor_workbook"] = str(opts.taylor_workbook.resolve(strict=True))
    config["recovery_strategy"] = opts.recovery_strategy
    config["refine_research_dt"] = opts.refine_research_dt
    if opts.expect_cap_storey is not None:
        config["expected_cap_truss_storeys"] = opts.expect_cap_storey
    if opts.expect_outrigger_storey is not None:
        config["expected_outrigger_storeys"] = opts.expect_outrigger_storey
    config["component_history"] = opts.component_history
    config.update(component_transfer=opts.component_transfer, rc_fiber_mesh=opts.rc_fiber_mesh,
                  component_transfer_history_step_s=opts.component_transfer_history_step_s)
    config.update(material_basis=opts.material_basis,
                  material_parameter_status="RESEARCH_TRANSFER_OR_SENSITIVITY_UNCALIBRATED",
                  column_core_confinement=opts.column_core_confinement,
                  column_confinement_ecu_coefficient=opts.column_confinement_ecu_coefficient,
                  column_core_model=opts.column_core_model,
                  engineering_reviewer=opts.engineering_reviewer,
                  gorkha_processing_reviewed=opts.gorkha_processing_reviewed,
                  loma_end_policy=opts.loma_end_policy)
    if opts.wall_boundary_manifest is not None:
        config['wall_boundary_manifest']=str(opts.wall_boundary_manifest.resolve())
    if opts.wall_openings_manifest is not None:
        config['wall_openings_manifest']=str(opts.wall_openings_manifest.resolve())
    if opts.material_overrides_json is not None:
        from components.nonlinear_time_history.research_building_materials import validate_material_overrides
        config["material_overrides"]=validate_material_overrides(
            json.loads(opts.material_overrides_json.read_text(encoding="utf-8-sig")))
    if opts.first_step_focus_tags is not None:
        from components.nonlinear_time_history.first_step_transition import diagnostic_focus_tags
        config.update(diagnostic_first_step_wall=True,
                      first_step_focus_tags=diagnostic_focus_tags(
                          {"first_step_focus_tags":opts.first_step_focus_tags}))
    result=_run_and_publish(p, opts, config)
    print(json.dumps(result,indent=2,allow_nan=False))
    return result


if __name__=="__main__":
    main()
