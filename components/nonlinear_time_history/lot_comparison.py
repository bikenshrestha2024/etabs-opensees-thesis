"""Read three completed Stage 38 lots and compare their numerical responses.

[REF docs/source/components/nonlinear_time_history/lot_comparison.py.md]
"""
from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path

from components.model.support_case_contract import PROJECT_PRIMARY_32
from components.nonlinear_time_history.device_recording import active_device_catalog
from components.nonlinear_time_history.direct_existing_model import (
    HISTORY_TIME_TOLERANCE_S,
    verify_full_duration_pair_outputs,
)
from components.nonlinear_time_history.seismomatch_audit import (
    MATCHED_SOURCE_PROCESSING,
    ground_motion_pair_fingerprint,
)
from components.nonlinear_time_history.soil_c_nltha_suite import FIELD_TYPE
from components.nonlinear_time_history.source_model_handoff import (
    REQUIRED_SOURCE_FILES,
    source_file_fingerprints,
    source_sha256,
)
from components.nonlinear_time_history.variant_comparison import METRICS
from components.sections.mapping_audit import DEVICE_INPUTS, OVERRIDES


ORIENTATIONS = ("XY", "YX")
ROLES = ("conventional", "fvd", "brb")
MISSING_VARIANT_IDS = {"", "NONE", "N/A", "UNASSIGNED", "UNKNOWN", "UNSPECIFIED", "UNVERIFIED"}
STATUS_FILE = "DIRECT_EXISTING_NLTHA_STATUS.json"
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
    def reject_constant(value):
        raise ValueError(f"Nonfinite JSON constant {value}")

    try:
        result = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=_unique_fields,
                            parse_constant=reject_constant)
    except (UnicodeError, ValueError) as exc:
        raise ValueError(f"Invalid JSON evidence in {path.name}: {exc}") from exc
    if not isinstance(result, dict):
        raise ValueError(f"Expected a JSON object in {path.name}")
    return result


def _same(left, right, description):
    if left != right:
        raise ValueError(f"Mismatched {description}")


def _measure(value, description):
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
        raise ValueError(f"Invalid {description}")
    return value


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
    from components.shared.response_recorders import FRAME_SOLVER_TAG_BASE

    device_assignments = {key for key, selection in assignments.items()
                          if selection.get("target") in DEVICE_INPUTS}
    mapped = set()
    for row in catalog:
        frame = model["frames"][row["tag"] - FRAME_SOLVER_TAG_BASE]
        if frame.get("category") != "BRACE":
            raise ValueError("Device lot mapping must replace a source BRACE")
        solver_key = f"SOLVER:{row['tag']}"
        mapped.add(solver_key if solver_key in assignments else f"FRAME:{row['source_frame']}")
    _same(mapped, device_assignments, "effective staged device assignments")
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


def _read_lot(folder, role):
    status = _json(folder / STATUS_FILE)
    if (status.get("status") != "EXPLORATORY_FULL_DURATION_NUMERICAL_SCREEN"
            or status.get("native_solver_executed") is not True
            or status.get("analysis_intent") != "RESEARCH_DIAGNOSTIC"
            or sorted(status.get("case_ids", [])) != sorted(ORIENTATIONS)):
        raise ValueError(f"{role} requires a completed Stage 38 full-duration numerical screen")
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
    for expected in (preflight.get("model_files_sha256"), config.get("expected_source_fingerprints"),
                     _json(folder / "NLTHA_Isolated_Model_Source_Hashes.json")):
        _same(hashes, expected, f"{role} staged source file set or SHA256")
    model_hash = hashes[REQUIRED_SOURCE_FILES[0]]
    _same((status.get("model_sha256"), config.get("expected_model_sha256")),
          (model_hash, model_hash), f"{role} source model SHA256")
    model = _json(staged / REQUIRED_SOURCE_FILES[0])
    _same(model.get("config_sha256"), hashes[REQUIRED_SOURCE_FILES[1]], f"{role} source model configuration SHA256")
    if not {str(tag) for tag in PROJECT_PRIMARY_32}.issubset(model.get("supports", {})):
        raise ValueError(f"{role} source model lacks the physical foundation tags")
    catalog, other = _active_settings(staged, model, hashes, role)

    record_hash, digitization, duration = _registered_pair(preflight, config)
    summaries = [_json(folder / orientation / SUMMARY_FILE) for orientation in ORIENTATIONS]
    verified = verify_full_duration_pair_outputs(folder, config, summaries)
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
                                  material=material_settings, artifacts=artifacts)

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
                external=external, record_hash=record_hash)


def _envelope_rows(orientation, cases, placement):
    formats = {
        "storey_envelopes": ("story", "direction", "channel", "unit"),
        "component_envelopes": ("source_namespace", "source_object", "element_tag", "category", "channel"),
    }
    fields = ("min", "min_time_s", "max", "max_time_s")
    identity_columns = ("story", "direction", "source_namespace", "source_object",
                        "element_tag", "category", "channel", "unit")
    durations = [case["verified"]["full_record_duration_s"] for case in cases]
    tables = {}
    for role, case, duration in zip(ROLES, cases, durations):
        for label, keys in formats.items():
            bound = case["artifacts"].get(label)
            if not bound:
                continue
            path, digest = bound
            with Path(path).open(encoding="utf-8-sig", newline="") as stream:
                for row in csv.DictReader(stream):
                    identity = tuple(row[key] for key in keys)
                    if not all(identity):
                        raise ValueError(f"{role} {orientation}: blank {label} identity")
                    group = tables.setdefault((label, identity), {})
                    if role in group:
                        raise ValueError(f"{role} {orientation}: duplicate {label} identity")
                    values = tuple(float(row[field]) for field in fields)
                    low, low_time, high, high_time = values
                    if (not all(map(math.isfinite, values)) or low > high
                            or any(t < 0 or t > duration + HISTORY_TIME_TOLERANCE_S
                                   for t in (low_time, high_time))):
                        raise ValueError(f"{role} {orientation}: invalid {label} extrema")
                    group[role] = values
            _same(source_sha256(path), digest, f"{role} {orientation} {label} SHA256")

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


def compare_lots(conventional, fvd, brb, *, table="summary"):
    """Return per-orientation metric rows from three comparable Stage 38 runs.

    [REF docs/source/components/nonlinear_time_history/lot_comparison.py.md]
    """
    if table not in ("summary", "envelopes"):
        raise ValueError("Unknown lot comparison table")
    folders = [Path(path).expanduser().resolve() for path in (conventional, fvd, brb)]
    if len(set(folders)) != len(ROLES):
        raise ValueError("Use three distinct Stage 38 output folders")
    lots = [_read_lot(folder, role) for role, folder in zip(ROLES, folders)]
    base = lots[0]
    for role, lot in zip(ROLES[1:], lots[1:]):
        for key in ("source", "external", "record_hash", "nondevice"):
            _same(lot[key], base[key], f"{role} {key} basis")
        for key in (*SETTING_KEYS, "pair_id", "variant_id", "limit_state"):
            _same(lot["config"].get(key), base["config"].get(key), f"{role} {key}")
    tags = [sorted(row["tag"] for row in lot["catalog"]) for lot in lots]
    placement = ("SAME_REPLACEMENT_TAGS" if tags[1] == tags[2]
                 else "DIFFERENT_REPLACEMENT_TAGS_EFFECTS_CONFOUNDED")

    rows = []
    for orientation in ORIENTATIONS:
        cases = [lot["cases"][orientation] for lot in lots]
        baseline = cases[0]["summary"]
        for case in cases[1:]:
            _same(case["method"], cases[0]["method"], f"{orientation} damping method")
            _same(case["material"], cases[0]["material"], f"{orientation} effective structural material inputs")
            for key in CASE_SETTINGS:
                _same(case["summary"].get(key), baseline.get(key), f"{orientation} {key}")
        if table == "envelopes":
            rows.extend(_envelope_rows(orientation, cases, placement))
            continue
        for metric in METRICS:
            values = [_measure(case["summary"].get(metric), f"{orientation} {metric}") for case in cases]
            unit = "1" if "drift" in metric else metric.rsplit("_", 1)[-1]
            row = dict(orientation=orientation, metric=metric, unit=unit, pair_id=baseline["pair_id"],
                       variant_id=baseline["variant_id"], limit_state=baseline["limit_state"],
                       source_model_sha256=baseline["model_sha256"], record_pair_sha256=base["record_hash"],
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
                row[f"{role}_case_summary"] = str(lot["folder"] / orientation / SUMMARY_FILE)
                row[f"{role}_case_summary_sha256"] = case["verified"]["case_summary_sha256"]
                row[f"{role}_accepted_history"] = str(lot["folder"] / orientation / HISTORY_FILE)
                row[f"{role}_accepted_history_sha256"] = case["verified"]["history_sha256"]
                for label in SUPPLEMENTAL_RECORDERS:
                    path, digest = case["artifacts"].get(label, ("", ""))
                    row[f"{role}_{label}"] = path
                    row[f"{role}_{label}_sha256"] = digest
            rows.append(row)
    return rows


def main(argv=None):
    """Write a new comparison CSV without changing any source lot. [REF docs/source/components/nonlinear_time_history/lot_comparison.py.md]"""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for role in ROLES:
        parser.add_argument(role, type=Path, help=f"Completed Stage 38 {role} results directory")
    parser.add_argument("--table", choices=("summary", "envelopes"), default="summary",
                        help="Global peaks or matched signed storey and component envelopes")
    parser.add_argument("--output", required=True, type=Path, help="New comparison CSV outside all three results directories")
    args = parser.parse_args(argv)
    folders = [getattr(args, role).expanduser().resolve() for role in ROLES]
    destination = args.output.expanduser().resolve()
    if destination.suffix.lower() != ".csv" or any(destination.is_relative_to(folder) for folder in folders):
        parser.error("Output must be a new .csv file outside all Stage 38 lot directories")
    try:
        rows = compare_lots(*folders, table=args.table)
        if not rows:
            raise ValueError("No bound storey or component envelopes were found")
        with destination.open("x", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
    except (OSError, ValueError, TypeError, KeyError, csv.Error) as exc:
        parser.error(str(exc))
    print(f"Wrote {len(rows)} numerical comparison rows to {destination}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
