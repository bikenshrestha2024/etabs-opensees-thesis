import csv
import json
from pathlib import Path

import pytest

from components.model.support_case_contract import PROJECT_PRIMARY_32
from components.nonlinear_time_history.direct_existing_model import make_research_nltha_config
from components.nonlinear_time_history.nbc105_horizontal_input import applied_motion_manifest
from components.nonlinear_time_history.seismomatch_audit import (
    MATCHED_SOURCE_PROCESSING,
    ground_motion_pair_fingerprint,
)
from components.nonlinear_time_history.source_model_handoff import REQUIRED_SOURCE_FILES, source_file_fingerprints, source_sha256
from components.sections.mapping_audit import OVERRIDES


VARIANT = "THIRD_STOREY_STEEL"


def _write(path, value):
    path.write_text(json.dumps(value), encoding="utf-8")


def _edit(path, **values):
    data = json.loads(path.read_text(encoding="utf-8"))
    data.update(values)
    _write(path, data)


@pytest.fixture
def lots(tmp_path, monkeypatch):
    from components.nonlinear_time_history import soil_c_nltha_suite

    motion_a, motion_b = "a" * 64, "b" * 64
    event, duration, step = "Kobe", 0.01, 0.005
    pair = dict(event=event, target_soil="C", source_sha256_A=motion_a,
                source_sha256_B=motion_b, runtime_dt_s=step, runtime_duration_s=duration)
    register = {(event, comp): dict(matched_sha256=digest, matched_dt_s=step,
                                   matched_end_time_s=duration)
                for comp, digest in [("A", motion_a), ("B", motion_b)]}
    monkeypatch.setattr(soil_c_nltha_suite, "register_rows", lambda: register)
    record_hash = ground_motion_pair_fingerprint(
        source_sha256_a=motion_a, source_sha256_b=motion_b, dt_s=step,
        source_units=["g", "g"], scale=1.0, source_processing=MATCHED_SOURCE_PROCESSING)
    out = []
    for lot, multiplier in (("conventional", 1.0), ("fvd", 0.8), ("brb", 0.9)):
        folder = tmp_path / lot
        staged = folder / "isolated_model"
        staged.mkdir(parents=True)
        for name in REQUIRED_SOURCE_FILES:
            _write(staged / name, {})
        model_path = staged / REQUIRED_SOURCE_FILES[0]
        _write(model_path, dict(frames=[dict(object="B1", nodes=[1, 2], category="BRACE"),
                                       dict(object="B2", nodes=[3, 4], category="BRACE")],
                                diaphragms=[dict(storey_number=1, master_xyz=[0, 0, 3])],
                                supports={str(tag): True for tag in PROJECT_PRIMARY_32},
                                config_sha256=source_sha256(staged / REQUIRED_SOURCE_FILES[1])))
        assignments = {}
        if lot != "conventional":
            p = (dict(K=1, Cd=1, alpha=1) if lot == "fvd" else
                 dict(Fy=1, E0=1, core_area=1, b=.01, R0=20, cR1=.9, cR2=.1,
                      a1=0, a2=1, a3=0, a4=1))
            assignments["FRAME:B1"] = dict(target="FVD_MAXWELL" if lot == "fvd" else "BRB_STEEL02",
                                           parameters=dict(p, weight_reviewed=True), citation="synthetic")
        _write(staged / OVERRIDES, dict(active=bool(assignments), assignments=assignments))
        hashes = source_file_fingerprints(staged)
        model_hash = hashes[model_path.name]
        config = make_research_nltha_config(model_folder=folder, output_dir=folder,
                                           x_path=tmp_path / "A.txt", y_path=tmp_path / "B.txt",
                                           event=event, variant_id=VARIANT)
        config.update(expected_source_fingerprints=hashes, expected_model_sha256=model_hash)
        _write(folder / "RunConfig.json", config)
        _write(folder / "NLTHA_Isolated_Model_Source_Hashes.json", hashes)
        _write(folder / "DIRECT_EXISTING_NLTHA_SOURCE_AND_SECTION_BASIS.json",
               dict(status="LOCAL_SOURCE_CHECK_ONLY_NOT_SOLVER_RUN", model_files_sha256=hashes,
                    matched_component_pair_source=pair, motion_sha256_A=motion_a, motion_sha256_B=motion_b,
                    physical_support_count=32, actual_foundation_case="PHYSICAL_32",
                    requested_dt_s=step, applied_material_basis=config["material_basis"], material_overrides={}))
        checked = {}
        for orientation in ("XY", "YX"):
            case = folder / orientation
            case.mkdir()
            gate = dict(status="FULL_DURATION_NUMERIC_SCREEN", full_record_completed=True,
                        time_monotonic=True, accepted_channels_finite=True, full_record_duration_s=duration,
                        achieved_time_s=duration, requested_duration_s=duration, accepted_states=3,
                        first_time_s=0.0, min_accepted_step_s=step, max_accepted_step_s=step)
            gate_path = case / "Accepted_History_Completion_Gate.json"
            _write(gate_path, gate)
            history_path = case / "Building_Nonlinear_history.csv"
            history_path.write_text("time_s,accepted_example\n0,0\n0.005,1\n0.01,0\n", encoding="utf-8")
            summary = case / "Case_Summary.json"
            metrics = dict.fromkeys(("peak_roof_UX_m", "peak_roof_UY_m", "max_story_drift_X",
                                     "max_story_drift_Y", "peak_base_shear_X_kN", "peak_base_shear_Y_kN",
                                     "peak_roof_torsion_rad"), multiplier)
            _write(summary, dict(orientation=orientation, status="COMPLETED_EXPLORATORY_RECORD", completion_gate=gate,
                                 physical_time_s=duration, full_record_duration_s=duration, model_sha256=model_hash,
                                 record_sha256=record_hash, pair_id=event, variant_id=VARIANT, limit_state="ULS",
                                 diagnostic_excitation="XY", diagnostic_zero_damping=False, diagnostic_mass_damping=False,
                                 rayleigh_scope="STRUCTURAL_REGION", inherent_damping_ratio=.025,
                                 wall_model="E_SFI_MVLEM_3D", frame_model="CONCRETE01", gravity_system="UmfPack",
                                 transient_system="UmfPack", material_overrides={}, **metrics))
            command_path = case / "OpenSees_Bidirectional_Input_Commands.json"
            _write(command_path, applied_motion_manifest(orientation=orientation, record_a=config["x_path"],
                   record_b=config["y_path"], dt_s=step, units_a="g", units_b="g", pair_scale=1.0,
                   already_scaled=True))
            _write(case / "Rayleigh_Damping_Assignment.json", dict(method="region_rayleigh_structural_only",
                                                                   alphaM_per_s=multiplier, betaKcomm_s=0.002))
            _write(case / "NLTHA_Active_Foundation_Supports.json",
                   dict(selected_case="PHYSICAL_32", active_count=32, active_tags=list(PROJECT_PRIMARY_32)))
            material = case / "Research_Material_Assignment_V161.json"
            _write(material, dict(serialized_model_sha256=model_hash, basis=config["material_basis"],
                                  source_card_sha256={}, column_core_confinement={"mode": "UNCONFINED"}))
            _write(case / "Material_Model_Binding.json", dict(source_model_sha256=model_hash,
                   assignment_sha256=source_sha256(material), model_config_sha256=hashes[REQUIRED_SOURCE_FILES[1]],
                   basis=config["material_basis"]))
            storey = case / "Storey_Response_Envelopes.csv"
            storey.write_text("story,channel\n", encoding="utf-8")
            if lot == "fvd":
                _edit(summary, response_artifacts_sha256={storey.name: source_sha256(storey)})
            checked[orientation] = dict(status="FULL_DURATION_NUMERIC_SCREEN_NOT_DESIGN_APPROVAL",
                                        source_model_sha256=model_hash, record_pair_sha256=record_hash,
                                        history_sha256=source_sha256(history_path), case_summary_sha256=source_sha256(summary),
                                        completion_gate_sha256=source_sha256(gate_path), accepted_states=3,
                                        full_record_duration_s=duration, first_time_s=0.0, last_time_s=duration,
                                        requested_duration_s=duration, min_accepted_step_s=step, max_accepted_step_s=step,
                                        applied_input_command_evidence=dict(command_manifest_sha256=source_sha256(command_path),
                                            digitization_interval_s=step))
        _write(folder / "DIRECT_EXISTING_NLTHA_STATUS.json",
               dict(status="EXPLORATORY_FULL_DURATION_NUMERICAL_SCREEN", native_solver_executed=True,
                    analysis_intent="RESEARCH_DIAGNOSTIC", case_ids=["XY", "YX"], model_sha256=model_hash,
                    independently_checked_case_histories=checked))
        out.append(folder)
    return out


def test_compare_complete_lots_in_orientation_order(lots, tmp_path):
    from components.nonlinear_time_history.lot_comparison import main

    output = tmp_path / "comparison.csv"
    assert main([*(str(p) for p in lots), "--output", str(output)]) == 0
    with output.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    roof = [r for r in rows if r["metric"] == "peak_roof_UX_m"]
    assert [r["orientation"] for r in roof] == ["XY", "YX"]
    assert float(roof[0]["fvd_change_from_conventional_percent"]) == pytest.approx(-20)
    assert roof[0]["variant_id"] == VARIANT
    assert roof[0]["device_placement_basis"] == "SAME_REPLACEMENT_TAGS"
    assert Path(roof[0]["brb_case_summary"]).name == "Case_Summary.json"
    assert Path(roof[0]["fvd_storey_envelopes"]).name == "Storey_Response_Envelopes.csv"
    assert len(roof[0]["fvd_storey_envelopes_sha256"]) == 64
    assert roof[0]["fvd_component_envelopes"] == ""
    assert roof[0]["brb_storey_envelopes"] == ""


@pytest.mark.parametrize("changed,reason", [
    ("XY/Building_Nonlinear_history.csv", "history"),
    ("YX/Case_Summary.json", "summary"),
    ("YX/Research_Material_Assignment_V161.json", "material assignment"),
    ("XY/Storey_Response_Envelopes.csv", "supplemental response artifact"),
    ("isolated_model/" + OVERRIDES, "source"),
])
def test_reject_tampered_evidence(lots, changed, reason):
    from components.nonlinear_time_history.lot_comparison import compare_lots

    path = lots[1] / changed
    path.write_bytes(path.read_bytes() + b"\n")
    with pytest.raises(ValueError, match=reason):
        compare_lots(*lots)


def test_reject_swapped_device_lots_and_physics_input_change(lots):
    from components.nonlinear_time_history.lot_comparison import compare_lots

    with pytest.raises(ValueError, match="FVD"):
        compare_lots(lots[0], lots[2], lots[1])
    _edit(lots[2] / "RunConfig.json", damping_reference_modes=[1, 4])
    with pytest.raises(ValueError, match="damping_reference_modes"):
        compare_lots(*lots)


def test_different_device_locations_are_explicitly_confounded(lots):
    from components.nonlinear_time_history.lot_comparison import compare_lots

    brb = lots[2]
    overrides = brb / "isolated_model" / OVERRIDES
    previous = json.loads(overrides.read_text(encoding="utf-8"))["assignments"]["FRAME:B1"]
    _edit(overrides, assignments={"FRAME:B1": previous, "FRAME:B2": previous})
    hashes = source_file_fingerprints(overrides.parent)
    _edit(brb / "DIRECT_EXISTING_NLTHA_SOURCE_AND_SECTION_BASIS.json", model_files_sha256=hashes)
    _edit(brb / "RunConfig.json", expected_source_fingerprints=hashes)
    _write(brb / "NLTHA_Isolated_Model_Source_Hashes.json", hashes)
    first = compare_lots(*lots)[0]
    assert first["device_placement_basis"] == "DIFFERENT_REPLACEMENT_TAGS_EFFECTS_CONFOUNDED"
    assert (first["fvd_device_count"], first["brb_device_count"]) == (1, 2)


def test_compare_detail_joins_exact_sources_and_keeps_missing_rows_blank(lots):
    from components.nonlinear_time_history.lot_comparison import compare_lots

    for lot, value in zip(lots, (-15, -20, None)):
        case = lot / "XY"
        summary = case / "Case_Summary.json"
        status = lot / "DIRECT_EXISTING_NLTHA_STATUS.json"
        if value is not None:
            members = case / "Component_Response_Envelopes.csv"
            members.write_text(
                "element_tag,source_namespace,source_object,category,channel,min,min_time_s,max,max_time_s\n"
                f"100004,FRAME,4,BEAM,frame_I_My_kNm,{value},0.005,30,0.01\n", encoding="utf-8")
            _edit(summary, response_artifacts_sha256={members.name: source_sha256(members)})
            payload = json.loads(status.read_text(encoding="utf-8"))
            payload["independently_checked_case_histories"]["XY"]["case_summary_sha256"] = source_sha256(summary)
            _write(status, payload)
    rows = compare_lots(*lots, table="envelopes")
    assert len(rows) == 1
    bending = rows[0]
    assert bending["channel"] == "frame_I_My_kNm"
    assert bending["source_namespace"] == "FRAME"
    assert bending["conventional_min"] == -15
    assert bending["fvd_min_time_s"] == 0.005
    assert bending["brb_min"] is None
    assert bending["coverage"] == "PARTIAL"
