"""Read three completed Stage 38 lots and compare their numerical responses.

[REF docs/source/components/nonlinear_time_history/lot_comparison.py.md]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import os
import re
from bisect import bisect_left
from functools import partial
from itertools import chain, groupby, zip_longest
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, BadZipFile, ZipFile

from components.model.display_ids import member_identity
from components.model.support_case_contract import PROJECT_PRIMARY_32
from components.nonlinear_time_history.component_response import (
    NATIVE as COMPONENT_NATIVE, NUMERIC as COMPONENT_NUMERIC,
    REQUESTED_CATEGORIES, REQUIRED_COMPONENT_CHANNELS, ROLE_NAMES, WALL_ACTIONS, force_displacement_reversals,
    select_components,
)
from components.nonlinear_time_history.device_recording import active_device_catalog
from components.nonlinear_time_history.direct_existing_model import (
    HISTORY_TIME_TOLERANCE_S,
    verify_full_duration_pair_outputs,
    verify_truncated_pair_outputs,
)
from components.nonlinear_time_history.seismomatch_audit import (
    MATCHED_SOURCE_PROCESSING,
    ground_motion_pair_fingerprint,
)
from components.nonlinear_time_history.soil_c_nltha_suite import FIELD_TYPE
from components.nonlinear_time_history.source_model_handoff import (
    ELEMENT_MAP_FILE,
    REQUIRED_SOURCE_FILES,
    source_file_fingerprints,
    source_sha256,
)
from components.nonlinear_time_history.variant_comparison import METRICS
from components.sections.mapping_audit import DEVICE_INPUTS, OVERRIDES
from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE, REACTION_COMPONENTS
from components.validation.reaction_common_cut import _resultant, _sum


ORIENTATIONS = ("XY", "YX")
ROLES = ("conventional", "fvd", "brb")
_HISTORY_TABLES = ("building_history", "component_history", "device_history", "curves")
_SINGLE_WORKBOOK_TABLES = ("coverage", *_HISTORY_TABLES, "device_demands")
_SINGLE_TABLES = (*_SINGLE_WORKBOOK_TABLES, "response_curves", "hysteresis", "wall_base_cut")
REPORT_TABLES = ("summary", "envelopes", *_SINGLE_TABLES)
_PACKAGE_TABLES = ("coverage", "building_history", "component_history", "device_history",
                   "device_demands", "response_curves")
MISSING_VARIANT_IDS = {"", "NONE", "N/A", "UNASSIGNED", "UNKNOWN", "UNSPECIFIED", "UNVERIFIED"}
STATUS_FILE = "DIRECT_EXISTING_NLTHA_STATUS.json"
RESPONSE_RECEIPT_FILE = "NLTHA_Response_Package.json"
COMPLETED_PACKAGE_SCOPES = {
    "EXPLORATORY_FULL_DURATION_NUMERICAL_SCREEN": "FULL_RECORD_NUMERICAL_SCREEN",
    "EXPLORATORY_TRUNCATED_TRIAL_ONLY": "TRUNCATED_DIAGNOSTIC",
}
PREFLIGHT_FILE = "DIRECT_EXISTING_NLTHA_SOURCE_AND_SECTION_BASIS.json"
HISTORY_FILE = "Building_Nonlinear_history.csv"
SUMMARY_FILE = "Case_Summary.json"
SETTING_KEYS = (
    "analysis_intent", "dt_s", "nonlinear_walls", "material_basis", "steelmpf_transition",
    "material_overrides", "column_core_confinement", "column_core_model", "column_confinement_ecu_coefficient",
    "support_case", "gravity_profile", "seismic_mass_policy", "gravity_system", "transient_system",
    "initial_modes", "maximum_initial_modes", "damping_reference_modes", "rayleigh_excluded_element_tags",
    "refine_research_dt", "max_subdivision_depth", "recovery_strategy", "convergence_tolerance",
    "transient_max_iterations", "final_relaxed_tolerance", "diagnostic_suspect_tags",
    "diagnostic_first_step_wall", "diagnostic_wall_probe", "loma_end_policy",
)
CASE_SETTINGS = ("wall_model", "frame_model", "gravity_system", "transient_system",
                 "diagnostic_zero_damping", "diagnostic_mass_damping", "rayleigh_scope",
                 "inherent_damping_ratio", "material_overrides")
MATERIAL_SETTINGS = ("concrete_grade", "wall_concrete", "wall_steel", "fsam", "wall_regions",
                     "wall_boundary_material", "brace_steel", "frame_sections", "column_core_confinement",
                     "steelmpf_transition_profile")
SUPPLEMENTAL_RECORDERS = {
    "storey_envelopes": "Storey_Response_Envelopes.csv",
    "component_envelopes": "Component_Response_Envelopes.csv",
    "component_accepted_history": "Component_Accepted_History.csv",
    "component_coverage": "Component_Recorder_Coverage.json",
    "component_force_displacement": "Component_Force_Displacement.png",
    "support_gravity_reference": "Support_Gravity_Reference.json",
    "base_shear_roof_displacement": "BaseShear_RoofDisplacement_{orientation}.csv",
    "device_accepted_history": "Device_Accepted_Step_History.csv",
    "device_demand": "Device_Demand_Summary.csv",
}


def _unique_fields(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("Duplicate JSON field")
    return fields


def _json(path):
    return _json_evidence(path.read_bytes(), path.name)


def _json_evidence(payload, name):
    def reject_constant(value):
        raise ValueError(f"Nonfinite JSON constant {value}")

    try:
        result = json.loads(payload.decode("utf-8-sig"), object_pairs_hook=_unique_fields,
                            parse_constant=reject_constant)
    except (UnicodeError, ValueError) as exc:
        raise ValueError(f"Invalid JSON evidence in {name}: {exc}") from exc
    if not isinstance(result, dict):
        raise ValueError(f"Expected a JSON object in {name}")
    return result


def _same(left, right, description):
    if left != right:
        raise ValueError(f"Mismatched {description}")


def _etabs_import_completion(value):
    if value is None:
        return None
    fields = ("source_edb_sha256", "assembly_report_sha256", "receipt_sha256")
    if not isinstance(value, dict) or any(
        not isinstance(value.get(field), str) or re.fullmatch(r"[0-9a-f]{64}", value[field]) is None
        for field in fields
    ):
        raise ValueError("Invalid Stage 38 ETABS import completion fingerprints")
    return {field: value[field] for field in fields}


def _measure(value, description):
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
        raise ValueError(f"Invalid {description}")
    return value


def verify_linked_response_package(results, package=None):
    """Verify a published Stage 38 receipt and ZIP. [REF docs/source/components/nonlinear_time_history/lot_comparison.py.md]"""
    folder = Path(results).expanduser().resolve()
    receipt = _json(folder / RESPONSE_RECEIPT_FILE)
    role = receipt.get("lot")
    if receipt.get("status") != "RESPONSE_PACKAGE_PUBLISHED" or role not in ROLES:
        raise ValueError("Expected a published single-lot Stage 38 receipt")
    saved_bytes = (folder / STATUS_FILE).read_bytes()
    _same(hashlib.sha256(saved_bytes).hexdigest(), receipt.get("solver_status_sha256"), "solver-status SHA256")
    saved = _json_evidence(saved_bytes, STATUS_FILE)
    scope = COMPLETED_PACKAGE_SCOPES.get(saved.get("status"))
    if scope is None or saved.get("native_solver_executed") is not True:
        raise ValueError("The linked solver status requires completed Stage 38 XY/YX results")
    package = Path(package if package is not None else receipt["response_package_path"]).expanduser().resolve()
    with package.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
        _same(digest, receipt.get("response_package_sha256"), "response ZIP SHA256")
        with ZipFile(stream) as archive:
            name = "manifest.json"
            _same(archive.namelist().count(name), 1, "response ZIP manifest count")
            manifest = _json_evidence(archive.read(name), name)

    _same((manifest.get("schema"), manifest.get("report_scope"), manifest.get("lot"),
           manifest.get("comparison_scope")),
          ("nltha-response-package-v1", "SINGLE_LOT", role, scope), "response ZIP schema, lot or scope")
    completion = _etabs_import_completion(saved.get("etabs_import_completion"))
    if "etabs_import_completion_by_lot" in manifest:
        _same(manifest["etabs_import_completion_by_lot"], {role: completion} if completion else {},
              "response ZIP ETABS import completion")
    checked = saved["independently_checked_case_histories"]
    by_orientation = {case["orientation"]: case for case in manifest["cases"]}
    _same((set(checked), len(manifest["cases"]), set(by_orientation)),
          (set(ORIENTATIONS), len(ORIENTATIONS), set(ORIENTATIONS)), "response ZIP XY/YX evidence")
    identity_fields = ("source_model_sha256", "record_pair_sha256", "case_summary_sha256")
    duration = _measure(manifest["analyzed_duration_s"], "response ZIP duration")
    short_trial = scope == "TRUNCATED_DIAGNOSTIC"
    endpoints = {}
    for orientation in ORIENTATIONS:
        recorded, case = checked[orientation], by_orientation[orientation]
        endpoint = _measure(recorded["last_time_s"], f"{orientation} saved endpoint")
        requested = _measure(recorded["requested_duration_s"], f"{orientation} requested duration")
        full_duration = _measure(recorded["full_record_duration_s"], f"{orientation} full-record duration")
        archived_endpoint = _measure(case["analyzed_duration_s"], f"{orientation} response ZIP endpoint")
        _same((case["lot"], case["accepted_history_sha256"], archived_endpoint,
               *(case[key] for key in identity_fields)),
              (role, recorded["history_sha256"], endpoint, *(recorded[key] for key in identity_fields)),
              f"{orientation} response ZIP identity or endpoint")
        scope_matches = (endpoint < full_duration - HISTORY_TIME_TOLERANCE_S if short_trial else
                         abs(endpoint - full_duration) <= HISTORY_TIME_TOLERANCE_S)
        if (endpoint <= 0 or abs(endpoint - duration) > HISTORY_TIME_TOLERANCE_S
                or abs(endpoint - requested) > HISTORY_TIME_TOLERANCE_S or not scope_matches):
            raise ValueError(f"{orientation} response ZIP duration differs from the saved analysis scope")
        endpoints[orientation] = endpoint
    outcome = dict(status="RESPONSE_PACKAGE_VERIFIED", lot=role, comparison_scope=scope,
                orientation_endpoints_s=endpoints, response_package_path=str(package),
                response_package_sha256=digest, solver_status_sha256=receipt["solver_status_sha256"])
    if completion is not None:
        outcome["etabs_import_completion"] = completion
    return outcome


def _registered_pair(preflight, config):
    from components.nonlinear_time_history.soil_c_nltha_suite import register_rows

    pair = preflight.get("matched_component_pair_source")
    event = config.get("earthquake_event")
    if (not isinstance(pair, dict) or event not in FIELD_TYPE or pair.get("event") != event
            or pair.get("target_soil") != "C" or config.get("soil_c_primary_nltha") is not True
            or config.get("source_records_already_scaled") is not True or config.get("scale") != 1.0):
        raise ValueError("A registered Soil C record pair at scale 1.0 is required")
    if event == "Loma Prieta" and (pair.get("loma_end_policy") != "append_zero_reviewed"
                                  or config.get("loma_end_policy") != "append_zero_reviewed"):
        raise ValueError("Missing reviewed Loma Prieta end policy")
    if event == "Gorkha" and pair.get("gorkha_provenance_reviewed") is not True:
        raise ValueError("Missing Gorkha processing review")
    register = register_rows()
    a, b = (register[event, component] for component in ("A", "B"))
    for component, entry in (("A", a), ("B", b)):
        digest = entry["matched_sha256"]
        _same((pair.get(f"source_sha256_{component}"), preflight.get(f"motion_sha256_{component}")),
              (digest, digest), f"registered motion {component} SHA256")
    step = _measure(pair.get("runtime_dt_s"), "record digitization interval")
    duration = _measure(pair.get("runtime_duration_s"), "record duration")
    if (step <= 0 or any(not math.isclose(step, float(row["matched_dt_s"]), rel_tol=0, abs_tol=1e-10)
                         for row in (a, b))
            or abs(duration - max(float(row["matched_end_time_s"]) for row in (a, b)))
            > HISTORY_TIME_TOLERANCE_S):
        raise ValueError("Saved duration or step differs from the registered record pair")
    digest = ground_motion_pair_fingerprint(
        source_sha256_a=a["matched_sha256"], source_sha256_b=b["matched_sha256"], dt_s=step,
        source_units=["g", "g"], scale=1.0, source_processing=MATCHED_SOURCE_PROCESSING)
    return digest, step, duration


def _active_settings(staged, model, hashes, role):
    if OVERRIDES not in hashes:
        if (staged / OVERRIDES).exists() or (staged / OVERRIDES).is_symlink():
            raise ValueError("Unbound device overrides in isolated model")
        scenario = {"active": False, "assignments": {}}
    else:
        scenario = _json(staged / OVERRIDES)
    if type(scenario.get("active")) is not bool or not isinstance(scenario.get("assignments"), dict):
        raise ValueError("Invalid staged device override scenario")
    assignments = scenario["assignments"] if scenario["active"] else {}
    if any(not isinstance(selection, dict) for selection in assignments.values()):
        raise ValueError("Invalid active device override selection")
    catalog = active_device_catalog(staged, model["frames"], scenario=scenario)
    expected = set() if role == "conventional" else {role.upper()}
    _same({row["kind"] for row in catalog}, expected,
          "lot device mapping for " + (role.upper() if expected else "conventional"))
    device_assignments = {key for key, selection in assignments.items()
                          if selection.get("target") in DEVICE_INPUTS}
    for row in catalog:
        frame = model["frames"][row["tag"] - FRAME_SOLVER_TAG_BASE]
        if frame.get("category") != "BRACE":
            raise ValueError("Device lot mapping must replace a source BRACE")
    other = {key: val for key, val in assignments.items() if key not in device_assignments}
    return catalog, other


def _response_artifacts(case, summary, orientation):
    declared = summary.get("response_artifacts_sha256", {})
    if not isinstance(declared, dict):
        raise ValueError(f"{orientation}: invalid supplemental response artifact hashes")
    result = {}
    for label, template in SUPPLEMENTAL_RECORDERS.items():
        name = template.format(orientation=orientation)
        if name in declared:
            path = case / name
            if not path.is_file() or path.resolve().parent != case.resolve():
                raise ValueError(f"{orientation}: missing or nonlocal supplemental response artifact {name}")
            _same(source_sha256(path), declared[name], f"{orientation} supplemental response artifact {name} SHA256")
            result[label] = str(path), declared[name]
    return result


def read_study_role_review(path):
    """Read reviewed IDs and bind digests. [REF docs/source/components/nonlinear_time_history/lot_comparison.py.md]"""
    digest = source_sha256(path)
    review = _json(path)
    _same(source_sha256(path), digest, "ETABS brace role review SHA256")
    workbook = review.get("etabs_workbook_sha256")
    roles = review.get("display_member_roles")
    if (review.get("scope") != "SOURCE_ROLE_REVIEW_ONLY"
            or not isinstance(workbook, str) or len(workbook) != 64
            or any(c not in "0123456789abcdef" for c in workbook)
            or not isinstance(roles, dict)
            or any(not obj.strip() or obj != obj.strip() or code not in ("CO", "BT", "CT")
                   for obj, code in roles.items())
            or set(roles.values()) != {"CO", "BT", "CT"}):
        raise ValueError("ETABS brace role review requires a workbook SHA256 and CO, BT and CT assignments")
    return roles, dict(etabs_brace_review_sha256=digest, etabs_reference_workbook_sha256=workbook)


def _topology_roles(path, digest, model, connectivity, hashes, member_roles):
    """Bind provisional display roles to every ordered brace in the saved source."""
    source_braces = [frame for frame in model["frames"] if frame["category"] == "BRACE"]
    braces = {str(frame["object"]): frame for frame in source_braces}
    if not braces or len(braces) != len(source_braces):
        raise ValueError("Topology role CSV requires an unsegmented, nonempty source brace roster")
    lines = [element for element in connectivity["elements"]
             if element["dimension"] == "line_2_node" and str(element["etabs_object"]) in braces]
    by_object = {str(element["etabs_object"]): element for element in lines}
    if len(lines) != len(by_object) or by_object.keys() != braces.keys():
        raise ValueError("Topology role CSV requires exactly one connectivity record per source brace")
    roles = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        columns = reader.fieldnames or []
        required = {"source_etabs_object", "section", "node_i", "node_j", "source_category",
                    "proposed_role", "status", "assembled_model_sha256", "connectivity_sha256"}
        if not required.issubset(columns) or len(set(columns)) != len(columns):
            raise ValueError("Invalid topology role CSV header")
        for row in reader:
            if None in row or None in row.values():
                raise ValueError("Invalid topology role CSV row width")
            obj, role = row["source_etabs_object"], row["proposed_role"]
            if obj not in braces or obj in roles or role not in ("CO", "BT", "CT"):
                raise ValueError("Topology role CSV has an unknown or duplicate brace or role")
            _same(row["status"], "TOPOLOGY_CANDIDATE_REVIEW_REQUIRED", "topology role review status")
            _same((row["assembled_model_sha256"], row["connectivity_sha256"]),
                  (hashes[REQUIRED_SOURCE_FILES[0]], hashes[REQUIRED_SOURCE_FILES[5]]),
                  "topology role source hashes")
            frame, line = braces[obj], by_object[obj]
            _same((line["node_tags"], line["assigned_section"], line["category"]),
                  (frame["nodes"], frame["properties"]["section"], "BRACE"),
                  f"topology role assembled nodes, section and category for {obj}")
            _same((row["node_i"], row["node_j"], row["section"], row["source_category"]),
                  (*map(str, line["node_names"]), line["assigned_section"], "BRACE"),
                  f"topology role ordered nodes, section and category for {obj}")
            native_role = member_identity("BRACE", member_roles.get(obj))["brace_role"]
            if native_role not in ("BR", role):
                raise ValueError(f"Topology candidate conflicts with the staged role for {obj}")
            roles[obj] = role
    _same(roles.keys(), braces.keys(), "complete topology brace roster")
    _same(source_sha256(path), digest, "topology role CSV SHA256")
    return roles


def _report_category(case, obj, category):
    if category == "BRACE":
        return ROLE_NAMES[case.get("topology_roles", {}).get(str(obj), "BR")]
    return category


def _study_targets(role, model, member_roles, reviewed_roles, catalog):
    all_targets = select_components(model, member_roles, mode="all")
    brace_roles = {category: code for code, category in ROLE_NAMES.items()}
    actual = {t["source_object"]: brace_roles[t["category"]]
              for t in all_targets if t["category"] in brace_roles}
    missing = reviewed_roles.keys() - actual.keys()
    unexpected = actual.keys() - reviewed_roles.keys()
    different = sum(actual[obj] != reviewed_roles[obj] for obj in actual.keys() & reviewed_roles.keys())
    if missing or unexpected or different:
        raise ValueError(f"{role}: mismatched ETABS brace roles "
                         f"({len(missing)} missing objects, {len(unexpected)} unreviewed objects, "
                         f"{different} different roles)")
    if not {"BEAM", "COLUMN", "SHEAR WALL"}.issubset(t["category"] for t in all_targets):
        raise ValueError(f"{role}: study model requires source beams, columns and shear walls")
    replacements = {item["tag"] for item in catalog}
    return {t["element_tag"]: (t["source_namespace"], t["source_object"], t["category"])
            for t in all_targets if t["element_tag"] not in replacements}


def _source_topology_roles(source, topology_source, model, hashes, member_roles):
    candidate, digest = topology_source
    path = source / REQUIRED_SOURCE_FILES[5]
    connectivity = _json(path)
    _same(source_sha256(path), hashes[path.name], "topology source connectivity SHA256")
    return _topology_roles(Path(candidate), digest, model, connectivity, hashes, member_roles)


def check_response_package_source(source, model, hashes, member_roles, lot, reviewed_roles, *,
                                  topology_source=None, include_wall_base_cut=False):
    """Check source lot and roles. [REF docs/source/components/nonlinear_time_history/lot_comparison.py.md]"""
    catalog, _ = _active_settings(source, model, hashes, lot)
    if reviewed_roles is not None:
        _study_targets(lot, model, member_roles, reviewed_roles, catalog)
    if topology_source is not None:
        _source_topology_roles(source, topology_source, model, hashes, member_roles)
    if include_wall_base_cut:
        _wall_base_edges(model)


def _check_study_case(role, orientation, case, targets):
    required = {"base_shear_roof_displacement", "component_coverage", "component_accepted_history"}
    if case["catalog"]:
        required.update(("device_accepted_history", "device_demand"))
    missing = required.difference(case["artifacts"])
    if missing:
        raise ValueError(f"{role} {orientation}: missing study response artifacts {', '.join(sorted(missing))}")
    if not case["storeys"] or case["component_mode"] != "all":
        raise ValueError(f"{role} {orientation}: study export requires diaphragms and --component-history all")
    coverage = _component_coverage(case)
    recorded = {item["element_tag"]: (item["source_namespace"], item["source_object"], item["category"])
                for item in coverage}
    if len(coverage) != len(recorded) or recorded != targets:
        raise ValueError(f"{role} {orientation}: component recorder targets differ from the study model")
    for item in coverage:
        channels = set(REQUIRED_COMPONENT_CHANNELS[item["category"]])
        absent = channels.difference(item.get("all_accepted_channels", ()))
        if absent:
            raise ValueError(f"{role} {orientation}: element {item['element_tag']} missing accepted channels "
                             + ", ".join(sorted(absent)))
    case["study_responses"] = True


def _read_lot(folder, role, *, short_trial=False, reviewed_roles=None, topology_source=None):
    status = _json(folder / STATUS_FILE)
    expected_status = ("EXPLORATORY_TRUNCATED_TRIAL_ONLY" if short_trial
                       else "EXPLORATORY_FULL_DURATION_NUMERICAL_SCREEN")
    if (status.get("status") != expected_status
            or status.get("native_solver_executed") is not True
            or status.get("analysis_intent") != "RESEARCH_DIAGNOSTIC"
            or sorted(status.get("case_ids", [])) != sorted(ORIENTATIONS)):
        scope = "truncated diagnostic" if short_trial else "full-duration numerical screen"
        raise ValueError(f"{role} requires a completed Stage 38 {scope}")
    checked = status.get("independently_checked_case_histories")
    if not isinstance(checked, dict) or set(checked) != set(ORIENTATIONS):
        raise ValueError(f"{role} requires independently checked XY and YX histories")
    config = _json(folder / "RunConfig.json")
    preflight = _json(folder / PREFLIGHT_FILE)
    variant_id = config.get("variant_id")
    if (not isinstance(variant_id, str) or variant_id.strip().upper() in MISSING_VARIANT_IDS
            or config.get("limit_state") not in ("ULS", "SLS")
            or config.get("support_case") != "PHYSICAL_32" or config.get("analysis_intent") != status["analysis_intent"]
            or preflight.get("physical_support_count") != 32 or preflight.get("actual_foundation_case") != "PHYSICAL_32"):
        raise ValueError(f"{role} has invalid project variant, limit state, support case or analysis intent")
    _same(preflight.get("requested_dt_s"), config.get("dt_s"), f"{role} preflight integration step")
    _same(preflight.get("applied_material_basis"), config.get("material_basis"), f"{role} material basis")
    _same(preflight.get("material_overrides"), config.get("material_overrides", {}), f"{role} material overrides")

    staged = folder / "isolated_model"
    hashes = source_file_fingerprints(staged)
    source_manifest = preflight.get("model_files_sha256")
    # Older runners put their generated map in the staged folder. A map bound
    # at source preflight is still checked like every other selected input.
    if isinstance(source_manifest, dict) and ELEMENT_MAP_FILE not in source_manifest:
        hashes.pop(ELEMENT_MAP_FILE, None)
    for expected in (source_manifest, config.get("expected_source_fingerprints"),
                     _json(folder / "NLTHA_Isolated_Model_Source_Hashes.json")):
        _same(hashes, expected, f"{role} staged source file set or SHA256")
    completion = _etabs_import_completion(preflight.get("etabs_import_completion"))
    _same(_etabs_import_completion(status.get("etabs_import_completion")), completion,
          f"{role} status and preflight ETABS import completion")
    if completion is not None:
        _same(completion["assembly_report_sha256"], hashes[REQUIRED_SOURCE_FILES[2]],
              f"{role} ETABS import completion assembly report SHA256")
    model_hash = hashes[REQUIRED_SOURCE_FILES[0]]
    _same((status.get("model_sha256"), config.get("expected_model_sha256")),
          (model_hash, model_hash), f"{role} source model SHA256")
    model = _json(staged / REQUIRED_SOURCE_FILES[0])
    _same(model.get("config_sha256"), hashes[REQUIRED_SOURCE_FILES[1]], f"{role} source model configuration SHA256")
    if not {str(tag) for tag in PROJECT_PRIMARY_32}.issubset(model.get("supports", {})):
        raise ValueError(f"{role} source model lacks the physical foundation tags")
    catalog, other = _active_settings(staged, model, hashes, role)
    member_roles = _json(staged / REQUIRED_SOURCE_FILES[1]).get("display_member_roles") or {}
    if not isinstance(member_roles, dict):
        raise ValueError(f"{role}: invalid staged display_member_roles")
    topology = {}
    if topology_source:
        topology = _source_topology_roles(staged, topology_source, model, hashes, member_roles)
    targets = None if reviewed_roles is None else _study_targets(role, model, member_roles, reviewed_roles, catalog)
    for device in catalog:
        obj = device["source_frame"]
        device["source_brace_role"] = topology.get(obj) or member_identity("BRACE", member_roles.get(obj))["brace_role"]
    diaphragms = sorted(model.get("diaphragms", ()), key=lambda group: group["master_xyz"][2])
    storeys = tuple(f"Storey_{group['storey_number']}" for group in diaphragms)
    roof_story = storeys[-1] if storeys else None

    record_hash, digitization, duration = _registered_pair(preflight, config)
    summaries = [_json(folder / orientation / SUMMARY_FILE) for orientation in ORIENTATIONS]
    verify = verify_truncated_pair_outputs if short_trial else verify_full_duration_pair_outputs
    verified = verify(folder, config, summaries)
    cases = {}
    for orientation, summary in zip(ORIENTATIONS, summaries):
        case = folder / orientation
        evidence = checked[orientation]
        actual = verified[orientation]
        for key, label in (("case_summary_sha256", "case summary"), ("history_sha256", "accepted history"),
                           ("completion_gate_sha256", "completion gate"), ("status", "checked completion status"),
                           ("accepted_states", "accepted-state count"), ("source_model_sha256", "source model"),
                           ("record_pair_sha256", "record pair")):
            _same(evidence.get(key), actual[key], f"{role} {orientation} {label}")
        if short_trial:
            for key in ("requested_duration_s", "last_time_s"):
                _same(evidence.get(key), actual[key], f"{role} {orientation} {key}")
        _same(actual["source_model_sha256"], model_hash, f"{role} {orientation} source model")
        _same(actual["record_pair_sha256"], record_hash, f"{role} {orientation} registered record pair")
        clocks = (actual["full_record_duration_s"], evidence.get("full_record_duration_s"))
        if any(abs(_measure(clock, "checked duration") - duration) > HISTORY_TIME_TOLERANCE_S for clock in clocks):
            raise ValueError(f"{role} {orientation} history duration differs from the registered record")
        applied = actual["applied_input_command_evidence"]
        saved_input = evidence.get("applied_input_command_evidence", {})
        _same(applied["command_manifest_sha256"], saved_input.get("command_manifest_sha256"),
              f"{role} {orientation} applied input commands SHA256")
        if abs(applied["digitization_interval_s"] - digitization) > 1e-10:
            raise ValueError(f"{role} {orientation} applied input step differs from the registered record")
        foundation = _json(case / "NLTHA_Active_Foundation_Supports.json")
        if (foundation.get("selected_case") != "PHYSICAL_32" or foundation.get("active_count") != 32
                or sorted(foundation.get("active_tags", [])) != sorted(PROJECT_PRIMARY_32)):
            raise ValueError(f"{role} {orientation} active foundation differs from the 32-support case")
        method = _json(case / "Rayleigh_Damping_Assignment.json").get("method")
        if method not in {"region_rayleigh_structural_only", "global_rayleigh_legacy", "none_diagnostic_zero_damping"}:
            raise ValueError(f"{role} {orientation} has no recognized damping method")
        _measure(summary.get("inherent_damping_ratio"), f"{role} {orientation} inherent damping ratio")
        material_settings = None
        if config.get("nonlinear_walls") is True:
            assignment_path = case / "Research_Material_Assignment_V161.json"
            binding = _json(case / "Material_Model_Binding.json")
            _same(binding.get("assignment_sha256"), source_sha256(assignment_path),
                  f"{role} {orientation} material assignment SHA256")
            _same((binding.get("source_model_sha256"), binding.get("model_config_sha256")),
                  (model_hash, hashes[REQUIRED_SOURCE_FILES[1]]), f"{role} {orientation} material model binding")
            assignment = _json(assignment_path)
            _same(assignment.get("serialized_model_sha256"), model_hash, f"{role} {orientation} material assignment model")
            _same((assignment.get("basis"), binding.get("basis")), (config["material_basis"],) * 2,
                  f"{role} {orientation} effective material basis")
            material_settings = {key: assignment.get(key) for key in MATERIAL_SETTINGS}
            material_settings["source_cards"] = {key: val for key, val in assignment["source_card_sha256"].items()
                                                  if key != OVERRIDES}
        artifacts = _response_artifacts(case, summary, orientation)
        cases[orientation] = dict(summary=summary, verified=actual, method=method,
                                  material=material_settings, artifacts=artifacts,
                                  history=case / HISTORY_FILE, catalog=catalog, roof_story=roof_story, storeys=storeys,
                                  topology_roles=topology, model=model,
                                  component_mode=config.get("component_history", "off"))
        if targets is not None:
            _check_study_case(role, orientation, cases[orientation], targets)

    external = {}
    for config_key, hash_key in (("wall_openings_manifest", "expected_wall_openings_sha256"),
                                 ("wall_boundary_manifest", "expected_boundary_sha256")):
        value = config.get(hash_key)
        if bool(config.get(config_key)) != bool(value) or (value and (
                not isinstance(value, str) or len(value) != 64 or any(c not in "0123456789abcdef" for c in value))):
            raise ValueError(f"{role} has unbound {config_key}")
        source_key, digest_key = (("wall_opening_source", "sha256") if config_key == "wall_openings_manifest"
                                  else ("wall_boundary_mapping", "manifest_sha256"))
        _same(value, (preflight.get(source_key) or {}).get(digest_key), f"{role} preflight {config_key} SHA256")
        external[hash_key] = value
    reinforcement = staged / "Approved_ETABS_Frame_Reinforcement.csv"
    if bool(config.get("approved_frame_reinforcement_csv")) != reinforcement.is_file():
        raise ValueError(f"{role} lacks the expected staged reinforcement register")
    external["reinforcement_register_sha256"] = source_sha256(reinforcement) if reinforcement.is_file() else None
    return dict(folder=folder, config=config, cases=cases, catalog=catalog, nondevice=other,
                source={key: sha for key, sha in hashes.items() if key != OVERRIDES},
                external=external, record_hash=record_hash, etabs_import_completion=completion,
                trial_duration_s=config["duration_s"] if short_trial else None)


def _checked_history(case):
    path = case["history"]
    with path.open(encoding="utf-8-sig", newline="") as stream:
        yield from csv.DictReader(stream)
    _same(source_sha256(path), case["verified"]["history_sha256"], "accepted history SHA256")


def _history_clocks_and_support_extrema(case):
    clocks = []
    bounds = {}
    for row in _checked_history(case):
        time = float(row["time_s"])
        clocks.append(time)
        for key in REACTION_COMPONENTS:
            if key not in row:
                continue
            value = float(row[key])
            low, high = bounds.get(key, ((value, time), (value, time)))
            bounds[key] = (min(low, (value, time)), (value, time) if value > high[0] else high)
    extrema = [((key, key.rsplit("_", 1)[-1]), (*low, *high)) for key, (low, high) in bounds.items()]
    return clocks, extrema


def _saved_extrema(bound, keys, clocks):
    path, digest = bound
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            identity = tuple(row[key] for key in keys)
            values = tuple(float(row[field]) for field in ("min", "min_time_s", "max", "max_time_s"))
            low, low_time, high, high_time = values
            if not all(identity) or not all(map(math.isfinite, values)) or low > high:
                raise ValueError(f"Invalid envelope identity or extrema in {Path(path).name}")
            for time in (low_time, high_time):
                index = bisect_left(clocks, time - HISTORY_TIME_TOLERANCE_S)
                if time < 0 or index == len(clocks) or clocks[index] > time + HISTORY_TIME_TOLERANCE_S:
                    raise ValueError(f"{Path(path).name}: envelope timestamp is outside the accepted time grid")
            yield identity, values
    _same(source_sha256(path), digest, f"{Path(path).name} SHA256")


def _envelope_rows(orientation, cases, placement):
    formats = {
        "storey_envelopes": ("story", "direction", "channel", "unit"),
        "component_envelopes": ("source_namespace", "source_object", "element_tag", "category", "channel"),
        "support_reaction_envelopes": ("channel", "unit"),
    }
    fields = ("min", "min_time_s", "max", "max_time_s")
    identity_columns = ("story", "direction", "source_namespace", "source_object",
                        "element_tag", "category", "channel", "unit")
    tables = {}
    for role, case in zip(ROLES, cases):
        clocks, support_extrema = _history_clocks_and_support_extrema(case)
        for label, keys in formats.items():
            if label == "support_reaction_envelopes":
                extrema = support_extrema
            elif label in case["artifacts"]:
                extrema = _saved_extrema(case["artifacts"][label], keys, clocks)
            else:
                continue
            for identity, values in extrema:
                if label == "component_envelopes":
                    namespace, obj, tag, category, channel = identity
                    identity = (namespace, obj, tag, _report_category(case, obj, category), channel)
                group = tables.setdefault((label, identity), {})
                if role in group:
                    raise ValueError(f"{role} {orientation}: duplicate {label} identity")
                group[role] = values

    result = []
    for (label, identity), group in sorted(tables.items()):
        source = dict(zip(formats[label], identity))
        source.setdefault("unit", source["channel"].rsplit("_", 1)[-1])
        baseline = cases[0]["summary"]
        row = dict(orientation=orientation, response=label, pair_id=baseline["pair_id"],
                   variant_id=baseline["variant_id"], limit_state=baseline["limit_state"],
                   source_model_sha256=baseline["model_sha256"], record_pair_sha256=baseline["record_sha256"],
                   device_placement_basis=placement, coverage="ALL_LOTS" if len(group) == 3 else "PARTIAL")
        row.update((column, source.get(column)) for column in identity_columns)
        for role in ROLES:
            row.update((f"{role}_{field}", value)
                       for field, value in zip(fields, group.get(role, (None,) * len(fields))))
        result.append(row)
    return result


def _component_coverage(case):
    bound = case["artifacts"].get("component_coverage")
    if not bound:
        return []
    path, digest = bound
    coverage = _json(Path(path))
    _same(source_sha256(path), digest, "component coverage SHA256")
    _same(coverage["recording_status"], "SAMPLING_ENDED", "component recorder completion status")
    if "accepted_samples" in coverage:
        _same(coverage["accepted_samples"], case["verified"]["accepted_states"], "component recorder sample count")
    return coverage["components"]


def _case_context(orientation, role, case):
    summary = case["summary"]
    return dict(orientation=orientation, lot=role, pair_id=summary["pair_id"],
                variant_id=summary["variant_id"], limit_state=summary["limit_state"],
                source_model_sha256=summary["model_sha256"], record_pair_sha256=summary["record_sha256"])


def _artifact_rows(orientation, role, case, artifact):
    if artifact not in case["artifacts"]:
        return
    path, digest = case["artifacts"][artifact]
    if artifact == "component_accepted_history":
        expected = {str(item["element_tag"]): (item["source_namespace"], str(item["source_object"]), item["category"])
                    for item in _component_coverage(case)}
    elif artifact == "device_accepted_history":
        expected = {str(item["tag"]): ("FRAME", item["source_frame"], item["kind"]) for item in case["catalog"]}
    else:
        expected = {"": ("", "", "GLOBAL")}
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        header = reader.fieldnames or ()
        if "time_s" not in header or len(set(header)) != len(header):
            raise ValueError(f"{role} {orientation}: invalid {artifact} header")
        groups = groupby(reader, key=lambda row: float(row["time_s"]))
        for accepted, group in zip_longest(_checked_history(case), groups):
            if accepted is None or group is None or not math.isclose(
                    float(accepted["time_s"]), group[0], rel_tol=0, abs_tol=HISTORY_TIME_TOLERANCE_S):
                raise ValueError(f"{role} {orientation}: {artifact} does not match the accepted-time grid")
            seen = set()
            for row in group[1]:
                if None in row or None in row.values():
                    raise ValueError(f"{role} {orientation}: invalid {artifact} row width")
                if artifact == "component_accepted_history":
                    tag = row["element_tag"]
                    identity = (row["source_namespace"], row["source_object"], row["category"])
                elif artifact == "device_accepted_history":
                    tag = row["element_tag"]
                    identity = ("FRAME", row["source_frame"], row["device_kind"])
                else:
                    tag, identity = "", ("", "", "GLOBAL")
                if tag in seen or expected.get(tag) != identity:
                    raise ValueError(f"{role} {orientation}: invalid or duplicate {artifact} identity {tag}")
                seen.add(tag)
                yield accepted, row, tag, identity
            if seen != expected.keys():
                raise ValueError(f"{role} {orientation}: incomplete {artifact} element coverage")
    _same(source_sha256(path), digest, f"{role} {orientation} {artifact} SHA256")


def _curve_rows(orientation, role, case, table):
    base = "base_shear_roof_displacement"
    specs = {base: [(axis, f"roof_U{axis}_m", f"base_shear_{axis}_kN") for axis in "XY"]}
    if table == "curves":
        specs.update(component_accepted_history=None, device_accepted_history=None)
    if base in case["artifacts"] and case["roof_story"] is None:
        raise ValueError(f"{role} {orientation}: missing source roof diaphragm")
    common = _case_context(orientation, role, case)
    device_roles = {str(item["tag"]): item["source_brace_role"] for item in case["catalog"]}
    component_roles = {category: code for code, category in ROLE_NAMES.items()}
    for artifact, base_channels in specs.items():
        profiles = {}
        for accepted, row, tag, (namespace, obj, category) in _artifact_rows(orientation, role, case, artifact):
            active = []
            for curve, x_key, y_key in _curve_channels(artifact, category, base_channels):
                x, y = row.get(x_key, ""), row.get(y_key, "")
                if not x or not y:
                    if base_channels or artifact == "device_accepted_history":
                        raise ValueError(f"{role} {orientation}: missing {artifact} response channel")
                    continue
                displacement, force = float(x), float(y)
                if not math.isfinite(displacement) or not math.isfinite(force):
                    raise ValueError(f"{role} {orientation}: nonfinite {artifact} response")
                if base_channels:
                    accepted_keys = (f"{case['roof_story']}_U{curve}_m", y_key)
                    _same((displacement, force), tuple(float(accepted[key]) for key in accepted_keys),
                          f"{role} {orientation} accepted roof displacement and base shear")
                active.append(curve)
                report_category = _report_category(case, obj, category)
                yield dict(**common, time_s=float(accepted["time_s"]), category=report_category, element_tag=tag,
                           source_namespace=namespace, source_object=obj,
                           source_brace_role=device_roles.get(tag, component_roles.get(report_category, "")),
                           curve=curve, displacement_m=displacement, force_kN=force,
                           displacement_channel=x_key, force_channel=y_key,
                           force_sign=row.get("sign_convention") or
                           ("TENSION_POSITIVE" if y_key == "axial_force_tension_positive_kN" else "AS_RECORDED"))
            if profiles.setdefault(tag, active) != active:
                raise ValueError(f"{role} {orientation}: {artifact} curve channels change within the record")


def _curve_channels(artifact, category, base_channels):
    if base_channels:
        return base_channels
    if artifact == "device_accepted_history":
        return [("axial_device", "relative_displacement_m", "signed_force_kN")]
    if category == "SHEAR WALL":
        return [(axis, f"wall_U{axis}_top_minus_bottom_m", f"wall_bottom_F{axis.lower()}_kN") for axis in "XY"]
    return [("axial_member", "axial_extension_m", "axial_force_tension_positive_kN")]


def _building_history_rows(orientation, role, case):
    common = _case_context(orientation, role, case)
    common["accepted_history_sha256"] = case["verified"]["history_sha256"]
    storeys = case["storeys"]
    adjacent_storeys = tuple(zip((None, *storeys), storeys))
    required = set()
    if case.get("study_responses"):
        required.update(REACTION_COMPONENTS, ("base_shear_X_kN", "base_shear_Y_kN"),
                        (f"{case['roof_story']}_{key}" for key in ("UZ_m", "RZ_rad")),
                        (f"{story}_{key}" for story in storeys for key in ("UX_m", "UY_m", "drift_X", "drift_Y")))
    for row in _checked_history(case):
        if required:
            missing = required.difference(row)
            if missing:
                raise ValueError(f"{role} {orientation}: missing building channels {', '.join(sorted(missing))}")
            required.clear()
        sample = dict(**common, time_s=float(row["time_s"]))
        for channel, value in row.items():
            family = None
            unit = channel.rsplit("_", 1)[-1]
            if channel.startswith("Storey_"):
                storey = "_".join(channel.split("_", 2)[:2])
                quantity = channel.removeprefix(storey + "_")
                family = "ROOF" if storey == case["roof_story"] and quantity in ("UX_m", "UY_m", "UZ_m", "RZ_rad") else "STOREY"
                if quantity.startswith("drift_"):
                    unit = "1"
                elif quantity.endswith("_m_s2"):
                    unit = "m/s²"
            elif channel in REACTION_COMPONENTS or channel.startswith("base_shear_"):
                family, storey = "BASE", ""
            elif channel in ("ground_AccelX_m_s2", "ground_AccelY_m_s2"):
                family, storey, unit = "INPUT", "", "m/s²"
            if family is not None:
                yield dict(**sample, response_family=family,
                           storey=storey, channel=channel, unit=unit, value=float(value))
        for below, storey in adjacent_storeys:
            for axis in "XY":
                upper = _optional_response(row, f"{storey}_U{axis}_m")
                lower = 0.0 if below is None else _optional_response(row, f"{below}_U{axis}_m")
                if upper is not None and lower is not None:
                    yield dict(**sample, response_family="STOREY", storey=storey, unit="m",
                               channel=f"{storey}_interstorey_U{axis}_m", value=upper - lower)


def _optional_response(row, channel):
    raw = row.get(channel, "")
    if raw == "":
        return None
    value = float(raw)
    if not math.isfinite(value):
        raise ValueError(f"Nonfinite recorded response for {channel}")
    return value


def _component_history_rows(orientation, role, case):
    artifact = "component_accepted_history"
    if artifact not in case["artifacts"]:
        return
    common = _case_context(orientation, role, case)
    common.update(accepted_history_sha256=case["verified"]["history_sha256"],
                  recorder_sha256=case["artifacts"][artifact][1])
    component_roles = {category: code for code, category in ROLE_NAMES.items()}
    for accepted, raw, tag, (namespace, obj, category) in _artifact_rows(
            orientation, role, case, artifact):
        category = _report_category(case, obj, category)
        result = dict(**common, time_s=float(accepted["time_s"]), element_tag=tag, source_namespace=namespace,
                      source_object=obj, category=category, source_brace_role=component_roles.get(category, ""))
        result.update((key, _optional_response(raw, key)) for key in COMPONENT_NUMERIC)
        if case.get("study_responses"):
            missing = [key for key in REQUIRED_COMPONENT_CHANNELS[category] if result[key] is None]
            if missing:
                raise ValueError(f"{role} {orientation}: missing recorded response for element {tag}: "
                                 + ", ".join(missing))
        vectors = {}
        for channel in COMPONENT_NATIVE:
            saved = raw.get(channel, "")
            values = json.loads(saved) if saved else []
            if not isinstance(values, list) or not all(type(v) in (int, float) and math.isfinite(v) for v in values):
                raise ValueError(f"Invalid recorded vector for {channel}")
            vectors[channel] = values
            result[channel] = saved or None
        force = vectors["section_1_force_native"]
        deformation = vectors["section_1_deformation_native"]
        # FiberSection3d uses P, Mz, My, T, with the same deformation order.
        paired = category in ("BEAM", "COLUMN") and len(force) == len(deformation) == 4
        result.update(section_1_Mz_kNm=force[1] if paired else None,
                      section_1_My_kNm=force[2] if paired else None,
                      section_1_curvature_z_1_per_m=deformation[1] if paired else None,
                      section_1_curvature_y_1_per_m=deformation[2] if paired else None)
        yield result


def _device_history_rows(orientation, role, case):
    artifact = "device_accepted_history"
    if artifact not in case["artifacts"]:
        return
    common = _case_context(orientation, role, case)
    common.update(accepted_history_sha256=case["verified"]["history_sha256"],
                  recorder_sha256=case["artifacts"][artifact][1])
    device_roles = {str(item["tag"]): item["source_brace_role"] for item in case["catalog"]}
    required = ("relative_displacement_m", "relative_velocity_m_s", "signed_force_kN")
    for accepted, raw, tag, (namespace, obj, category) in _artifact_rows(
            orientation, role, case, artifact):
        result = dict(**common, time_s=float(accepted["time_s"]), element_tag=tag, source_namespace=namespace,
                      source_object=obj, category=category, source_brace_role=device_roles[tag])
        for key in (*required, "brb_native_core_strain", "brb_native_fatigue_damage"):
            result[key] = _optional_response(raw, key)
        if case.get("study_responses"):
            missing = [key for key in required if result[key] is None]
            if missing:
                raise ValueError(f"{role} {orientation}: missing recorded response for device {tag}: "
                                 + ", ".join(missing))
        for key in ("force_response_type", "sign_convention", "qualification", "fatigue_recorder_status"):
            result[key] = raw.get(key) or None
        yield result


def _response_curve_rows(orientation, role, case):
    """Export signed response pairs in accepted order, with units and source identity."""
    common = _case_context(orientation, role, case)
    common["accepted_history_sha256"] = case["verified"]["history_sha256"]

    def point(row, artifact, family, curve, x, y, *, y_sign):
        x_channel, x_value, x_unit, x_reference = x
        y_channel, y_value, y_unit, y_reference = y
        return dict(**common, time_s=row["time_s"], category=row["category"], element_tag=row["element_tag"],
                    source_namespace=row["source_namespace"], source_object=row["source_object"],
                    source_brace_role=row["source_brace_role"], recorder_sha256=case["artifacts"][artifact][1],
                    curve_family=family, curve=curve,
                    x_channel=x_channel, x_value=x_value, x_unit=x_unit, x_reference=x_reference,
                    y_channel=y_channel, y_value=y_value, y_unit=y_unit, y_reference=y_reference, y_sign=y_sign)

    for row in _curve_rows(orientation, role, case, "curves"):
        category = row["category"]
        artifact = {"GLOBAL": "base_shear_roof_displacement",
                    "FVD": "device_accepted_history", "BRB": "device_accepted_history"}.get(
                        category, "component_accepted_history")
        force_reference = "FROZEN_GRAVITY_RELATIVE" if category == "GLOBAL" else "NATIVE_ELEMENT_RESPONSE"
        yield point(row, artifact, "FORCE_DISPLACEMENT", row["curve"],
                    (row["displacement_channel"], row["displacement_m"], "m", "FROZEN_GRAVITY_RELATIVE"),
                    (row["force_channel"], row["force_kN"], "kN", force_reference),
                    y_sign=row["force_sign"])

    flexure_recorded = {}
    for row in _component_history_rows(orientation, role, case):
        if row["category"] not in ("BEAM", "COLUMN"):
            continue
        tag = row["element_tag"]
        paired = row["section_1_Mz_kNm"] is not None
        if flexure_recorded.setdefault(tag, paired) != paired:
            raise ValueError(f"{role} {orientation}: inconsistent section 1 flexure coverage for element {tag}")
        if not paired:
            continue
        for axis in "zy":
            x_channel, y_channel = f"section_1_curvature_{axis}_1_per_m", f"section_1_M{axis}_kNm"
            yield point(row, "component_accepted_history", "MOMENT_CURVATURE", f"section_1_{axis}",
                        (x_channel, row[x_channel], "1/m", "NATIVE_LOCAL_SECTION"),
                        (y_channel, row[y_channel], "kNm", "NATIVE_LOCAL_SECTION"), y_sign="AS_RECORDED")

    if role == "fvd":
        for row in _device_history_rows(orientation, role, case):
            velocity, force = row["relative_velocity_m_s"], row["signed_force_kN"]
            if velocity is None or force is None:
                raise ValueError(f"{role} {orientation}: missing force–velocity sample for device {row['element_tag']}")
            yield point(row, "device_accepted_history", "FORCE_VELOCITY", "axial_device",
                        ("relative_velocity_m_s", velocity, "m/s", "RELATIVE_AXIAL_VELOCITY"),
                        ("signed_force_kN", force, "kN", "NATIVE_ELEMENT_RESPONSE"),
                        y_sign=row["sign_convention"] or "AS_RECORDED")


def _hysteresis_rows(orientation, role, case):
    curves = {}
    for row in _curve_rows(orientation, role, case, "curves"):
        key = (row["category"], row["element_tag"], row["curve"])
        point = (row.pop("displacement_m"), row.pop("force_kN"))
        row.pop("time_s")
        _, points = curves.setdefault(key, (row, []))
        points.append(point)
    for identity, points in curves.values():
        yield {**identity, **force_displacement_reversals(points)}


def _coverage_rows(orientation, role, case):
    components = [
        {**item, "category": _report_category(case, item["source_object"], item["category"])}
        for item in _component_coverage(case)
    ]
    for category in (*REQUESTED_CATEGORIES, "FVD", "BRB", "GLOBAL"):
        channel_coverage = ""
        complete_count = None
        missing = set()
        if category == "GLOBAL":
            matches = []
            status = ("BOUND" if "base_shear_roof_displacement" in case["artifacts"] else "UNAVAILABLE")
        elif category in ("FVD", "BRB"):
            matches = [item["tag"] for item in case["catalog"] if item["kind"] == category]
            status = ("NOT_ASSIGNED" if not matches else
                      "BOUND" if "device_accepted_history" in case["artifacts"] else "UNAVAILABLE")
        else:
            selected = [item for item in components if item["category"] == category]
            matches = [item["element_tag"] for item in selected if item["recorded_channels"]]
            status = "BOUND" if matches and "component_accepted_history" in case["artifacts"] else "UNAVAILABLE"
            if status == "BOUND" and all("all_accepted_channels" in item for item in selected):
                required = set(REQUIRED_COMPONENT_CHANNELS[category])
                gaps = [required.difference(item["all_accepted_channels"]) for item in selected]
                missing = set().union(*gaps)
                complete_count = sum(not gap for gap in gaps)
                channel_coverage = "INCOMPLETE" if missing else "COMPLETE_FOR_SELECTED"
            elif status == "BOUND":
                channel_coverage = "LEGACY_SAMPLE_COVERAGE_UNKNOWN"
        yield dict(orientation=orientation, lot=role, category=category, status=status,
                   component_recording_mode=case["component_mode"],
                   element_count=len(matches), element_tags=",".join(map(str, matches)),
                   channel_coverage=channel_coverage, complete_element_count=complete_count,
                   missing_channels=",".join(sorted(missing)))


def _device_demands(orientation, role, case):
    bound = case["artifacts"].get("device_demand")
    if not bound:
        return
    quantities = (
        "peak_force_kN", "peak_displacement_m", "peak_velocity_m_s",
        "signed_force_velocity_work_kNm", "signed_force_displacement_work_kNm",
        "maxwell_dashpot_energy_estimate_kNm", "maxwell_spring_energy_change_kNm", "maxwell_energy_residual_kNm",
        "brb_normalized_incremental_axial_work", "brb_peak_incremental_total_ductility",
        "brb_peak_abs_native_core_strain", "brb_peak_native_fatigue_damage",
    )
    catalog = {str(item["tag"]): item for item in case["catalog"]}
    path, digest = bound
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            tag = row["element_tag"]
            device = catalog.pop(tag, None)
            if (device is None or row["source_frame"] != device["source_frame"]
                    or row["device_kind"] != device["kind"]
                    or int(row["samples"]) != case["verified"]["accepted_states"]):
                raise ValueError(f"{role} {orientation}: device demand differs from the checked case")
            values = {name: float(row[name]) if row.get(name) else None for name in quantities}
            if any(not math.isfinite(value) for value in values.values() if value is not None):
                raise ValueError(f"{role} {orientation}: nonfinite device demand")
            yield dict(orientation=orientation, lot=role, element_tag=tag,
                       source_object=device["source_frame"], category=device["kind"],
                       source_brace_role=device["source_brace_role"], samples=int(row["samples"]), **values,
                       energy_sign_approved=row.get("energy_sign_approved"),
                       fatigue_validated=row.get("fatigue_validated"),
                       literature_diagnostic_status=row.get("literature_diagnostic_status"),
                       fatigue_recorder_status=row.get("fatigue_recorder_status"))
    if catalog:
        raise ValueError(f"{role} {orientation}: missing device demand rows")
    _same(source_sha256(path), digest, f"{role} {orientation} device demand SHA256")


def _comparison(conventional, fvd, brb, *, short_trial=False, reviewed_roles=None, topology_source=None):
    folders = [Path(path).expanduser().resolve() for path in (conventional, fvd, brb)]
    if len(set(folders)) != len(ROLES):
        raise ValueError("Use three distinct Stage 38 output folders")
    lots = [_read_lot(folder, role, short_trial=short_trial, reviewed_roles=reviewed_roles,
                      topology_source=topology_source)
            for role, folder in zip(ROLES, folders)]
    source_edbs = {completion["source_edb_sha256"] for lot in lots
                   if (completion := lot["etabs_import_completion"]) is not None}
    if len(source_edbs) > 1:
        raise ValueError("Mismatched source EDB SHA256 across Stage 38 lots")
    base = lots[0]
    for role, lot in zip(ROLES[1:], lots[1:]):
        _same(lot["trial_duration_s"], base["trial_duration_s"], f"{role} diagnostic duration")
        for key in ("source", "external", "record_hash", "nondevice"):
            _same(lot[key], base[key], f"{role} {key} basis")
        for key in (*SETTING_KEYS, "pair_id", "variant_id", "limit_state"):
            _same(lot["config"].get(key), base["config"].get(key), f"{role} {key}")
    tags = [sorted(row["tag"] for row in lot["catalog"]) for lot in lots]
    placement = ("SAME_REPLACEMENT_TAGS" if tags[1] == tags[2]
                 else "DIFFERENT_REPLACEMENT_TAGS_EFFECTS_CONFOUNDED")

    for orientation in ORIENTATIONS:
        cases = [lot["cases"][orientation] for lot in lots]
        baseline = cases[0]["summary"]
        for case in cases[1:]:
            _same(case["method"], cases[0]["method"], f"{orientation} damping method")
            _same(case["material"], cases[0]["material"], f"{orientation} effective structural material inputs")
            for key in CASE_SETTINGS:
                _same(case["summary"].get(key), baseline.get(key), f"{orientation} {key}")
    return lots, tags, placement


def _wall_cut_row(edges, actions, origin):
    _same(actions.keys(), edges.keys(), "complete wall-base panel coverage")
    return _sum(_resultant({"xyz": coords, "reaction": actions[tag]}, origin)
                for tag, coords in edges.items())


def _wall_base_edges(data):
    base = data["base_z_m"]
    if type(base) not in (float, int) or not math.isfinite(base):
        raise ValueError("Invalid source wall base elevation")
    origin = (0., 0., base)
    edges = {}
    for tag, panel in enumerate(data["shells"], FRAME_SOLVER_TAG_BASE + len(data["frames"])):
        if panel["category"] != "SHEAR WALL":
            continue
        bottom = [data["nodes"][str(node)] for node in panel["nodes"]
                  if math.isclose(data["nodes"][str(node)][2], base, rel_tol=0., abs_tol=1e-8)]
        if bottom:
            if len(panel["nodes"]) != 4 or len(bottom) != 2:
                raise ValueError(f"Wall panel {tag} has no unambiguous edge at source base elevation")
            edges[str(tag)] = tuple((a + b) / 2 for a, b in zip(*bottom, strict=True))
    if not edges:
        raise ValueError("Source model has no wall edges at its declared base")
    return origin, edges


def _wall_base_cut_rows(orientation, role, case):
    """Recover signed wall-only base actions about global (0, 0, base Z)."""
    artifact = "component_accepted_history"
    if artifact not in case["artifacts"]:
        raise ValueError("Wall base cut requires a bound accepted component history")
    origin, edges = _wall_base_edges(case["model"])

    common = _case_context(orientation, role, case)
    common.update(recorder_sha256=case["artifacts"][artifact][1],
                  accepted_history_sha256=case["verified"]["history_sha256"],
                  origin_x_m=origin[0], origin_y_m=origin[1], origin_z_m=origin[2],
                  panel_count=len(edges), force_reference="NATIVE_WALL_LOWER_EDGE_TOTAL")
    channels = tuple(k.replace("wall_bottom_", "wall_cut_", 1) for k in WALL_ACTIONS)
    groups = groupby(_artifact_rows(orientation, role, case, artifact), key=lambda sample: sample[0]["time_s"])
    for time, samples in groups:
        values = {tag: [_optional_response(raw, key) for key in WALL_ACTIONS]
                  for _, raw, tag, _ in samples if tag in edges}
        if any(value is None for vector in values.values() for value in vector):
            raise ValueError("Wall base cut requires all six recorded actions for each base panel")
        yield dict(**common, time_s=float(time), **dict(zip(channels, _wall_cut_row(edges, values, origin))))


def _case_table_rows(orientation, role, case, table):
    readers = {
        "coverage": _coverage_rows, "device_demands": _device_demands, "hysteresis": _hysteresis_rows,
        "building_history": _building_history_rows, "component_history": _component_history_rows,
        "device_history": _device_history_rows, "response_curves": _response_curve_rows,
        "wall_base_cut": _wall_base_cut_rows,
    }
    if table in readers:
        yield from readers[table](orientation, role, case)
    else:
        yield from _curve_rows(orientation, role, case, table)


def _single_report_rows(lot, role, table, scope):
    for orientation in ORIENTATIONS:
        for row in _case_table_rows(orientation, role, lot["cases"][orientation], table):
            yield {**row, **scope}


def _numeric_rows(comparison, table):
    lots, tags, placement = comparison
    for orientation in ORIENTATIONS:
        cases = [lot["cases"][orientation] for lot in lots]
        baseline = cases[0]["summary"]
        if table == "envelopes":
            yield from _envelope_rows(orientation, cases, placement)
            continue
        if table != "summary":
            for role, case in zip(ROLES, cases):
                yield from _case_table_rows(orientation, role, case, table)
            continue
        for metric in METRICS:
            values = [_measure(case["summary"].get(metric), f"{orientation} {metric}") for case in cases]
            unit = "1" if "drift" in metric else metric.rsplit("_", 1)[-1]
            row = dict(orientation=orientation, metric=metric, unit=unit, pair_id=baseline["pair_id"],
                       variant_id=baseline["variant_id"], limit_state=baseline["limit_state"],
                       source_model_sha256=baseline["model_sha256"], record_pair_sha256=lots[0]["record_hash"],
                       device_placement_basis=placement, status="EXPLORATORY_NUMERIC_COMPARISON_NO_APPROVAL")
            for role, lot, case, value, lot_tags in zip(ROLES, lots, cases, values, tags):
                if role != "conventional":
                    delta = (value - values[0]) / values[0] * 100.0 if values[0] else None
                    if delta is not None and not math.isfinite(delta):
                        raise ValueError(f"Nonfinite {role} change for {orientation} {metric}")
                    row[f"{role}_change_from_conventional_percent"] = delta
                row[role] = value
                row[f"{role}_device_count"] = len(lot_tags)
                row[f"{role}_device_solver_tags"] = ",".join(map(str, lot_tags))
                completion = lot["etabs_import_completion"] or {}
                row[f"{role}_source_edb_sha256"] = completion.get("source_edb_sha256")
                row[f"{role}_etabs_import_receipt_sha256"] = completion.get("receipt_sha256")
                row[f"{role}_assembly_report_sha256"] = completion.get("assembly_report_sha256")
                row[f"{role}_case_summary"] = str(lot["folder"] / orientation / SUMMARY_FILE)
                row[f"{role}_case_summary_sha256"] = case["verified"]["case_summary_sha256"]
                row[f"{role}_accepted_history"] = str(lot["folder"] / orientation / HISTORY_FILE)
                row[f"{role}_accepted_history_sha256"] = case["verified"]["history_sha256"]
                for label in SUPPLEMENTAL_RECORDERS:
                    path, digest = case["artifacts"].get(label, ("", ""))
                    row[f"{role}_{label}"] = path
                    row[f"{role}_{label}_sha256"] = digest
            yield row


def _scope_fields(duration):
    if duration is None:
        return {}
    return dict(comparison_scope="TRUNCATED_DIAGNOSTIC", analyzed_duration_s=duration)


def _report_rows(comparison, table):
    scope = _scope_fields(comparison[0][0]["trial_duration_s"])
    for row in _numeric_rows(comparison, table):
        row.update(scope)
        if scope and table == "summary":
            row["status"] = "EXPLORATORY_SHORT_TRIAL_COMPARISON_NO_APPROVAL"
        yield row


def _study_report_rows(report_rows, provenance, table):
    for row in report_rows(table):
        yield {**row, **provenance}


def _check_omitted_study_tables(report_rows, selected):
    if "curves" in selected or "response_curves" in selected:
        selected = (*selected, "base_curves")
    if "response_curves" in selected:
        selected = (*selected, "component_history")
    for table in ("building_history", "component_history", "device_history", "base_curves", "device_demands"):
        if table not in selected:
            for _ in report_rows(table):
                pass


def compare_lots(conventional, fvd, brb, *, table="summary", short_trial=False):
    """Return checked numerical response rows for one variant, record pair and limit state.

    [REF docs/source/components/nonlinear_time_history/lot_comparison.py.md]
    Use the CLI for streaming large curve tables.
    """
    if table not in REPORT_TABLES:
        raise ValueError("Unknown lot comparison table")
    if table == "hysteresis" and not short_trial:
        raise ValueError("The hysteresis table requires short-trial mode")
    return list(_report_rows(_comparison(conventional, fvd, brb, short_trial=short_trial), table))


def _write_csv_rows(stream, first, rows):
    writer = csv.DictWriter(stream, fieldnames=list(first), lineterminator="\n")
    writer.writeheader()
    writer.writerow(first)
    count = 1
    for count, row in enumerate(rows, 2):
        writer.writerow(row)
    return count


def _write_csv(path, rows):
    first = next(rows, None)
    if first is None:
        raise ValueError("No bound rows available for the selected comparison table")
    with path.open("w", encoding="utf-8", newline="") as stream:
        return _write_csv_rows(stream, first, rows)


class _DigestingZipMember(io.BufferedIOBase):
    """Hash the encoded bytes sent to an open ZIP member."""

    def __init__(self, member):
        self.member = member
        self.digest = hashlib.sha256()

    def writable(self):
        return True

    def write(self, data):
        written = self.member.write(data)
        self.digest.update(memoryview(data)[:written])
        return written


def _write_response_package(path, report_rows, tables, scope, lots, roles):
    cases = []
    for role, lot in zip(roles, lots):
        for orientation in ORIENTATIONS:
            case = lot["cases"][orientation]
            verified = case["verified"]
            cases.append(dict(**_case_context(orientation, role, case),
                              accepted_history_sha256=verified["history_sha256"],
                              case_summary_sha256=verified["case_summary_sha256"],
                              analyzed_duration_s=verified["last_time_s"]))

    transfers = {role: lot["etabs_import_completion"] for role, lot in zip(roles, lots)
                 if lot["etabs_import_completion"] is not None}
    inventory = {}
    with ZipFile(path, "x", compression=ZIP_DEFLATED, compresslevel=3) as archive:
        for table in tables:
            rows = _study_report_rows(report_rows, scope, table)
            first = next(rows, None)
            if first is None:
                inventory[table] = dict(status="NO_BOUND_ROWS", rows=0)
                continue
            name = f"{table}.csv"
            with archive.open(name, "w", force_zip64=True) as member:
                encoded = _DigestingZipMember(member)
                with io.TextIOWrapper(encoded, encoding="utf-8", newline="") as stream:
                    count = _write_csv_rows(stream, first, rows)
            inventory[table] = dict(status="EXPORTED", rows=count, file=name, sha256=encoded.digest.hexdigest())
        manifest = dict(schema="nltha-response-package-v1", **scope,
                        engineering_acceptance="NOT_VERIFIED", cases=cases, tables=inventory)
        if transfers:
            manifest["etabs_import_completion_by_lot"] = transfers
        archive.writestr("manifest.json", json.dumps(manifest, indent=2))
    with ZipFile(path) as archive:
        invalid = archive.testzip()
        if invalid is not None:
            raise ValueError(f"Failed to verify packaged table {invalid}")


def _write_workbook(path, report_rows, selected, scope):
    from openpyxl import Workbook
    from openpyxl.cell import WriteOnlyCell
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    titles = {"summary": "Global peaks", "envelopes": "Signed envelopes", "coverage": "Coverage",
              "base_curves": "Base curves", "curves": "Force displacement", "device_demands": "Device demand",
              "hysteresis": "Branch comparison", "building_history": "Building history",
              "component_history": "Component history", "device_history": "Device history",
              "response_curves": "Response curves", "wall_base_cut": "Wall base cut"}
    book = Workbook(write_only=True)
    header_font = Font(color="FFFFFF", bold=True)
    header_fill = PatternFill("solid", fgColor="203451")

    def sheet_for(title, fields):
        sheet = book.create_sheet(title)
        sheet.freeze_panes = "C2"
        sheet.sheet_view.showGridLines = False
        sheet.row_dimensions[1].height = 30
        for column, field in enumerate(fields, 1):
            sheet.column_dimensions[get_column_letter(column)].width = min(42, max(14, len(field) + 2))
        heading = [WriteOnlyCell(sheet, value=name) for name in fields]
        for cell in heading:
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = Alignment(wrap_text=True, vertical="center")
        sheet.append(heading)
        return sheet

    try:
        for key in selected:
            rows = report_rows(key)
            first = next(rows, None)
            if first is None:
                empty = dict(status="NO_BOUND_ROWS", **scope)
                sheet = sheet_for(titles[key], empty)
                sheet.append(list(empty.values()))
                continue
            fields = list(first)
            sheet = sheet_for(titles[key], fields)
            for index, row in enumerate(chain((first,), rows)):
                # Reserve one row for the header on every sheet.
                if index and index % 1_048_575 == 0:
                    sheet = sheet_for(f"{titles[key]} {1 + index // 1_048_575}", fields)
                cells = []
                for field in fields:
                    value = row.get(field)
                    if isinstance(value, str):
                        cell = WriteOnlyCell(sheet, value=value)
                        cell.data_type = "s"
                        cells.append(cell)
                    else:
                        cells.append(value)
                sheet.append(cells)
        book.save(path)
    finally:
        for sheet in book.worksheets:
            if not sheet.closed:
                sheet.close()
        book.close()


def main(argv=None, *, announce=True):
    """Publish a new comparison outside the evidence folders. [REF docs/source/components/nonlinear_time_history/lot_comparison.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("lots", type=Path, nargs="*", help="Conventional, FVD and BRB results directories in that order")
    parser.add_argument("--lot", nargs=2, metavar=("ROLE", "RESULTS"),
                        help="Export one checked conventional, fvd or brb lot")
    parser.add_argument("--short-trial", action="store_true",
                        help="Read completed truncated diagnostics with identical endpoints per comparison")
    parser.add_argument("--table", choices=REPORT_TABLES, help="Select one table. XLSX also supports a default bundle.")
    parser.add_argument("--include-histories", action="store_true",
                        help="Include checked time series in the three-lot XLSX bundle")
    roles = parser.add_mutually_exclusive_group()
    roles.add_argument("--study-role-review", type=Path,
                       help="Require reviewed ETABS roles and complete response histories")
    roles.add_argument("--brace-role-candidates", type=Path,
                       help="Group recorded generic braces by a source-bound topology candidate CSV")
    parser.add_argument("--include-wall-base-cut", action="store_true",
                        help="Add a checked common-origin wall base cut to an XLSX or response ZIP")
    parser.add_argument("--output", required=True, type=Path,
                        help="New .csv, .xlsx or response .zip outside the Stage 38 lot directories")
    args = parser.parse_args(argv)
    if args.table == "hysteresis" and not args.short_trial:
        parser.error("The hysteresis table requires short-trial mode")
    if args.lot:
        role, folder = args.lot
        if role not in ROLES or args.lots or (args.table and args.table not in _SINGLE_TABLES):
            parser.error("Use --lot with one conventional, fvd or brb results folder and a single-lot table")
        folders = [Path(folder).expanduser().resolve()]
    else:
        if len(args.lots) != len(ROLES):
            parser.error("Supply three results directories or select --lot ROLE RESULTS")
        folders = [folder.expanduser().resolve() for folder in args.lots]
    destination = args.output.expanduser().resolve()
    suffix = destination.suffix.lower()
    if suffix not in (".csv", ".xlsx", ".zip") or any(destination.is_relative_to(folder) for folder in folders):
        parser.error("Output must be a new .csv, .xlsx or .zip file outside all Stage 38 lot directories")
    if destination.exists():
        parser.error("Output already exists")
    if args.lot and suffix == ".csv" and args.table is None:
        parser.error("Select --table for a single-lot CSV")
    if args.include_histories and (args.lot or args.table or suffix != ".xlsx"):
        parser.error("--include-histories requires the three-lot XLSX bundle without --table")
    if suffix == ".zip" and args.table:
        parser.error("A response ZIP includes all applicable tables; omit --table")
    if args.include_wall_base_cut and (args.table or suffix == ".csv"):
        parser.error("Use --table wall_base_cut for a standalone table or --include-wall-base-cut for a bundle")
    if args.study_role_review and suffix == ".csv" and not args.table:
        parser.error("Select --table for a study CSV")
    try:
        reviewed_roles, study_provenance = (None, {})
        topology_source = None
        if args.study_role_review:
            reviewed_roles, study_provenance = read_study_role_review(args.study_role_review.expanduser())
        if args.brace_role_candidates:
            path = args.brace_role_candidates.expanduser().resolve()
            digest = source_sha256(path)
            topology_source = (path, digest)
            study_provenance = dict(brace_role_basis="TOPOLOGY_CANDIDATE_REVIEW_REQUIRED",
                                    brace_role_candidate_sha256=digest)
        if args.lot:
            lot = _read_lot(folders[0], role, short_trial=args.short_trial, reviewed_roles=reviewed_roles,
                            topology_source=topology_source)
            window = _scope_fields(lot["trial_duration_s"]) or {
                "comparison_scope": "FULL_RECORD_NUMERICAL_SCREEN",
                "analyzed_duration_s": lot["cases"]["XY"]["verified"]["last_time_s"],
            }
            scope = dict(report_scope="SINGLE_LOT", lot=role, **window)
            report_rows = partial(_single_report_rows, lot, role, scope=scope)
            default_tables = _SINGLE_WORKBOOK_TABLES
        else:
            comparison = _comparison(*folders, short_trial=args.short_trial, reviewed_roles=reviewed_roles,
                                     topology_source=topology_source)
            scope = _scope_fields(comparison[0][0]["trial_duration_s"])
            report_rows = partial(_report_rows, comparison)
            default_tables = ("summary", "envelopes", "coverage", "base_curves", "device_demands")
            if args.include_histories:
                default_tables += _HISTORY_TABLES
        selected = (args.table,) if args.table else default_tables
        if suffix == ".zip":
            package_lots, package_roles = ([lot], (role,)) if args.lot else (comparison[0], ROLES)
            scope = dict(report_scope="SINGLE_LOT" if args.lot else "THREE_LOTS",
                         comparison_scope="FULL_RECORD_NUMERICAL_SCREEN",
                         analyzed_duration_s=package_lots[0]["cases"]["XY"]["verified"]["last_time_s"]) | scope
            selected = _PACKAGE_TABLES if args.lot else ("summary", "envelopes", *_PACKAGE_TABLES)
            if args.short_trial:
                selected += ("hysteresis",)
        if args.include_wall_base_cut:
            selected += ("wall_base_cut",)
        if study_provenance:
            if reviewed_roles is not None:
                _check_omitted_study_tables(report_rows, selected)
            report_rows = partial(_study_report_rows, report_rows, study_provenance)
            scope.update(study_provenance)
        with TemporaryDirectory(prefix=".nltha_comparison_", dir=destination.parent) as staging:
            staged = Path(staging) / destination.name
            if suffix == ".xlsx":
                _write_workbook(staged, report_rows, selected, scope)
            elif suffix == ".zip":
                _write_response_package(staged, report_rows, selected, scope, package_lots, package_roles)
            else:
                _write_csv(staged, report_rows(args.table or "summary"))
            # Publish a complete new file atomically. Neither operation replaces a concurrent target.
            if os.name == "nt":
                staged.rename(destination)
            else:
                os.link(staged, destination)
    except (OSError, ValueError, TypeError, KeyError, csv.Error, BadZipFile) as exc:
        parser.error(str(exc))
    description = "single-lot response export" if args.lot else (
        "short-trial comparison" if args.short_trial else "numerical comparison")
    if announce:
        print(f"Wrote {description} to {destination}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
