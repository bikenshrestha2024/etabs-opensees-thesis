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
def lots(tmp_path, monkeypatch, request):
    from components.nonlinear_time_history import soil_c_nltha_suite

    motion_a, motion_b = "a" * 64, "b" * 64
    trial = getattr(request, "param", None) == "short"
    topology = getattr(request, "param", None) == "topology"
    study = getattr(request, "param", None) == "study" or topology
    event, endpoint, step = "Northridge", 0.01, 0.005
    duration = 0.02 if trial else endpoint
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
        member_roles = {"B1": "CO", "B2": "BT", "B3": "CT"} if study else {"B1": "CO"}
        if topology:
            member_roles = {}
        _write(staged / REQUIRED_SOURCE_FILES[1], dict(display_member_roles=member_roles))
        model_path = staged / REQUIRED_SOURCE_FILES[0]
        frames = [dict(object="B1", nodes=[1, 2], category="BRACE"),
                  dict(object="B2", nodes=[3, 4], category="BRACE")]
        if study:
            frames += [dict(object=obj, nodes=[1, 2], category=category)
                       for obj, category in (("B3", "BRACE"), ("M1", "BEAM"), ("C1", "COLUMN"))]
        model = dict(frames=frames, shells=[dict(object="W1", nodes=[1, 2, 3, 4], category="SHEAR WALL")],
                     diaphragms=[dict(storey_number=1, master_xyz=[0, 0, 3])],
                     supports={str(tag): True for tag in PROJECT_PRIMARY_32},
                     config_sha256=source_sha256(staged / REQUIRED_SOURCE_FILES[1]))
        if topology:
            model.update(base_z_m=0, nodes={"1": [0, 0, 0], "2": [2, 0, 0], "3": [2, 0, 3], "4": [0, 0, 3]})
            lines = []
            for frame in frames:
                if frame["category"] == "BRACE":
                    frame["properties"] = {"section": "SHS"}
                    lines.append(dict(dimension="line_2_node", etabs_object=frame["object"],
                                      node_tags=frame["nodes"], node_names=list(map(str, frame["nodes"])),
                                      assigned_section="SHS", category="BRACE"))
            _write(staged / REQUIRED_SOURCE_FILES[5], {"elements": lines})
        _write(model_path, model)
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
                                           event=event, variant_id=VARIANT,
                                           trial_duration_s=endpoint if trial else 0.)
        config.update(expected_source_fingerprints=hashes, expected_model_sha256=model_hash)
        if study:
            config["component_history"] = "all"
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
            gate = dict(status="TRUNCATED_DIAGNOSTIC" if trial else "FULL_DURATION_NUMERIC_SCREEN",
                        full_record_completed=not trial,
                        time_monotonic=True, accepted_channels_finite=True, full_record_duration_s=duration,
                        achieved_time_s=endpoint, requested_duration_s=endpoint, accepted_states=3,
                        first_time_s=0.0, min_accepted_step_s=step, max_accepted_step_s=step)
            gate_path = case / "Accepted_History_Completion_Gate.json"
            _write(gate_path, gate)
            history_path = case / "Building_Nonlinear_history.csv"
            history_path.write_text("time_s,accepted_example\n0,0\n0.005,1\n0.01,0\n", encoding="utf-8")
            summary = case / "Case_Summary.json"
            metrics = dict.fromkeys(("peak_roof_UX_m", "peak_roof_UY_m", "max_story_drift_X",
                                     "max_story_drift_Y", "peak_base_shear_X_kN", "peak_base_shear_Y_kN",
                                     "peak_roof_torsion_rad"), multiplier)
            _write(summary, dict(orientation=orientation,
                                 status="COMPLETED_TRUNCATED_TRIAL" if trial else "COMPLETED_EXPLORATORY_RECORD",
                                 completion_gate=gate, physical_time_s=endpoint,
                                 full_record_duration_s=duration, model_sha256=model_hash,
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
            checked[orientation] = dict(status=("TRUNCATED_PAIRED_NUMERIC_SCREEN_NOT_DESIGN_APPROVAL" if trial
                                                else "FULL_DURATION_NUMERIC_SCREEN_NOT_DESIGN_APPROVAL"),
                                        source_model_sha256=model_hash, record_pair_sha256=record_hash,
                                        history_sha256=source_sha256(history_path), case_summary_sha256=source_sha256(summary),
                                        completion_gate_sha256=source_sha256(gate_path), accepted_states=3,
                                        full_record_duration_s=duration, first_time_s=0.0, last_time_s=endpoint,
                                        requested_duration_s=endpoint, min_accepted_step_s=step, max_accepted_step_s=step,
                                        applied_input_command_evidence=dict(command_manifest_sha256=source_sha256(command_path),
                                            digitization_interval_s=step))
        _write(folder / "DIRECT_EXISTING_NLTHA_STATUS.json",
               dict(status=("EXPLORATORY_TRUNCATED_TRIAL_ONLY" if trial
                            else "EXPLORATORY_FULL_DURATION_NUMERICAL_SCREEN"), native_solver_executed=True,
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
    assert roof[0]["conventional_source_edb_sha256"] == ""


def _record_etabs_completion(lot, *, edb="1" * 64, receipt="2" * 64, report=None):
    from components.nonlinear_time_history.lot_comparison import PREFLIGHT_FILE, STATUS_FILE

    completion = dict(source_edb_sha256=edb, receipt_sha256=receipt,
                      assembly_report_sha256=report or source_sha256(lot / "isolated_model" / REQUIRED_SOURCE_FILES[2]))
    for name in (PREFLIGHT_FILE, STATUS_FILE):
        _edit(lot / name, etabs_import_completion=completion)
    return completion


def test_comparison_records_available_etabs_transfer_evidence(lots, tmp_path):
    from zipfile import ZipFile
    from components.nonlinear_time_history.lot_comparison import compare_lots, main

    conventional = _record_etabs_completion(lots[0])
    brb = _record_etabs_completion(lots[2], receipt="3" * 64)
    row = next(iter(compare_lots(*lots)))
    assert row["conventional_source_edb_sha256"] == conventional["source_edb_sha256"]
    assert row["fvd_source_edb_sha256"] is None
    assert row["brb_etabs_import_receipt_sha256"] == brb["receipt_sha256"]
    output = tmp_path / "Comparison.zip"
    assert main([*map(str, lots), "--output", str(output)]) == 0
    with ZipFile(output) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        assert manifest["etabs_import_completion_by_lot"] == {"conventional": conventional, "brb": brb}


def test_comparison_rejects_conflicting_edbs_even_if_baseline_is_legacy(lots):
    from components.nonlinear_time_history.lot_comparison import compare_lots

    _record_etabs_completion(lots[1])
    _record_etabs_completion(lots[2], edb="4" * 64)
    with pytest.raises(ValueError, match="source EDB"):
        list(compare_lots(*lots))


def test_comparison_binds_etabs_completion_to_both_stage38_files_and_staged_report(lots):
    from components.nonlinear_time_history.lot_comparison import STATUS_FILE, compare_lots

    _record_etabs_completion(lots[0], report="5" * 64)
    with pytest.raises(ValueError, match="assembly report"):
        list(compare_lots(*lots))
    _record_etabs_completion(lots[0])
    _edit(lots[0] / STATUS_FILE, etabs_import_completion=None)
    with pytest.raises(ValueError, match="ETABS import completion"):
        list(compare_lots(*lots))


@pytest.mark.parametrize("lots", ["short"], indirect=True)
def test_completed_short_trials_are_explicit_and_label_every_table(lots, tmp_path):
    from components.nonlinear_time_history.lot_comparison import compare_lots
    import runpy

    for lot in lots:
        _base_evidence(lot)
    with pytest.raises(ValueError, match="full-duration"):
        compare_lots(*lots)
    for table in ("summary", "envelopes", "curves", "coverage", "hysteresis"):
        rows = compare_lots(*lots, short_trial=True, table=table)
        assert rows and {row["comparison_scope"] for row in rows} == {"TRUNCATED_DIAGNOSTIC"}
        assert {row["analyzed_duration_s"] for row in rows} == {0.01}
    rows = compare_lots(*lots, short_trial=True, table="hysteresis")
    assert len(rows) == 6
    assert {row["orientation"] for row in rows} == {"XY"}
    assert {row["curve"] for row in rows} == {"X", "Y"}
    assert all(row["sample_count"] == 3 for row in rows)
    assert {row["status"] for row in compare_lots(*lots, short_trial=True)} == {
        "EXPLORATORY_SHORT_TRIAL_COMPARISON_NO_APPROVAL"}
    output = tmp_path / "Trial_comparison.xlsx"
    launcher = runpy.run_path(str(Path(__file__).resolve().parents[1] / "33_COMPARE_OUTRIGGERS.py"))
    assert launcher["main"](["--lots", *map(str, lots), "--short-trial", "--output", str(output)]) == 0
    branch_csv = tmp_path / "Trial_hysteresis.csv"
    assert launcher["main"](["--lots", *map(str, lots), "--short-trial", "--table", "hysteresis",
                             "--output", str(branch_csv)]) == 0
    with branch_csv.open(newline="", encoding="utf-8") as stream:
        assert len(list(csv.DictReader(stream))) == len(rows)
    from openpyxl import load_workbook
    book = load_workbook(output, read_only=True)
    try:
        for sheet in book:
            header, row, *_ = sheet.values
            assert row[header.index("comparison_scope")] == "TRUNCATED_DIAGNOSTIC"
            assert row[header.index("analyzed_duration_s")] == 0.01
    finally:
        book.close()


@pytest.mark.parametrize("lots", ["short"], indirect=True)
def test_rejects_two_individually_complete_trials_with_different_endpoints(lots):
    from components.nonlinear_time_history.lot_comparison import compare_lots

    brb = lots[2]
    endpoint = 0.005
    _edit(brb / "RunConfig.json", duration_s=endpoint)
    receipt = brb / "DIRECT_EXISTING_NLTHA_STATUS.json"
    checked = json.loads(receipt.read_bytes())["independently_checked_case_histories"]
    for orientation, evidence in checked.items():
        case = brb / orientation
        gate_path = case / "Accepted_History_Completion_Gate.json"
        _edit(gate_path, requested_duration_s=endpoint, achieved_time_s=endpoint, accepted_states=2)
        summary = case / "Case_Summary.json"
        _edit(summary, physical_time_s=endpoint, completion_gate=json.loads(gate_path.read_bytes()))
        history = case / "Building_Nonlinear_history.csv"
        history.write_text("time_s,accepted_example\n0,0\n0.005,1\n", encoding="utf-8")
        evidence.update(accepted_states=2, requested_duration_s=endpoint, last_time_s=endpoint,
                        history_sha256=source_sha256(history), case_summary_sha256=source_sha256(summary),
                        completion_gate_sha256=source_sha256(gate_path))
    _edit(receipt, independently_checked_case_histories=checked)
    with pytest.raises(ValueError, match="diagnostic duration"):
        compare_lots(*lots, short_trial=True)


def test_rejects_full_records_in_short_trial_mode(lots):
    from components.nonlinear_time_history.lot_comparison import compare_lots

    with pytest.raises(ValueError, match="truncated diagnostic"):
        compare_lots(*lots, short_trial=True)
    with pytest.raises(ValueError, match="requires short-trial mode"):
        compare_lots(*lots, table="hysteresis")


def test_legacy_runtime_map_absent_from_source_receipts_is_derived_output(lots):
    from components.nonlinear_time_history.lot_comparison import compare_lots

    name = "OpenSees_Complete_Element_Map_V118.json"
    for index, lot in enumerate(lots):
        _write(lot / "isolated_model" / name, {"FRAME:B1": [100001 + index]})
    assert compare_lots(*lots)
    lot = lots[0]
    manifest = lot / "DIRECT_EXISTING_NLTHA_SOURCE_AND_SECTION_BASIS.json"
    hashes = json.loads(manifest.read_bytes())["model_files_sha256"]
    hashes[name] = "f" * 64
    _edit(manifest, model_files_sha256=hashes)
    with pytest.raises(ValueError, match="staged source file"):
        compare_lots(*lots)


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


def _bind(lot, orientation, *artifacts, history_changed=False):
    case = lot / orientation
    summary = case / "Case_Summary.json"
    declared = {name: source_sha256(case / name) for name in artifacts}
    _edit(summary, response_artifacts_sha256=declared)
    status = lot / "DIRECT_EXISTING_NLTHA_STATUS.json"
    payload = json.loads(status.read_text(encoding="utf-8"))
    checked = payload["independently_checked_case_histories"][orientation]
    checked["case_summary_sha256"] = source_sha256(summary)
    if history_changed:
        checked["history_sha256"] = source_sha256(case / "Building_Nonlinear_history.csv")
    _write(status, payload)


def _base_evidence(lot, *, curve_times=(0, 0.005, 0.01)):
    from components.shared.response_recorders import REACTION_COMPONENTS

    case = lot / "XY"
    history = case / "Building_Nonlinear_history.csv"
    with history.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(("time_s", *REACTION_COMPONENTS, "Storey_1_UX_m", "Storey_1_UY_m",
                         "base_shear_X_kN", "base_shear_Y_kN"))
        for time, value in ((0, 0), (0.005, -12), (0.01, 5)):
            writer.writerow((time, value, -value, 0, value * 2, 0, 0,
                             0.002 if time else 0, -0.001 if time else 0, -value, value))
    name = "BaseShear_RoofDisplacement_XY.csv"
    with (case / name).open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(("time_s", "roof_UX_m", "roof_UY_m", "base_shear_X_kN", "base_shear_Y_kN"))
        for time in curve_times:
            shear = {0: 0, .005: 12, .01: -5}[time]
            writer.writerow((time, 0.002 if time else 0, -0.001 if time else 0, shear, -shear))
    _bind(lot, "XY", name, history_changed=True)


def test_compare_signed_reactions_and_export_excel_bundle(lots, tmp_path):
    from openpyxl import load_workbook
    from components.nonlinear_time_history.lot_comparison import compare_lots, main

    _base_evidence(lots[0])
    rows = compare_lots(*lots, table="envelopes")
    force = next(row for row in rows if row["channel"] == "support_reaction_Fx_kN")
    moment = next(row for row in rows if row["channel"] == "support_reaction_Mx_kNm")
    assert (force["conventional_min"], force["conventional_min_time_s"], force["conventional_max"]) == (-12, 0.005, 5)
    assert force["fvd_min"] is None
    assert moment["unit"] == "kNm"
    assert moment["conventional_min"] == -24
    output = tmp_path / "comparison.xlsx"
    assert main([*(str(path) for path in lots), "--output", str(output)]) == 0
    with output.open("rb") as stream:
        book = load_workbook(stream, read_only=True)
        assert {"Global peaks", "Signed envelopes", "Coverage", "Base curves"} <= set(book.sheetnames)
        points = book["Base curves"].values
        fields = next(points)
        point = next(item for item in map(lambda row: dict(zip(fields, row)), points)
                     if item["time_s"] == 0.005 and item["curve"] == "X")
        assert point["lot"] == "conventional"
        assert point["displacement_m"] == 0.002
        assert point["force_kN"] == 12
        book.close()


def _bound_member_history(lot, *, last_time=.01):
    case = lot / "XY"
    member = dict(element_tag=100003, source_namespace="FRAME", source_object="4", category="BEAM")
    coverage = "Component_Recorder_Coverage.json"
    history = "Component_Accepted_History.csv"
    _write(case / coverage, dict(recording_status="SAMPLING_ENDED", accepted_samples=3,
                                 components=[dict(**member, recorded_channels=["frame_I_My_kNm"])]))
    with (case / history).open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=("time_s", *member, "frame_I_Vy_kN", "frame_I_My_kNm",
                                                    "section_1_force_native", "section_1_deformation_native"))
        writer.writeheader()
        for time in (0, .005, last_time):
            writer.writerow(dict(time_s=time, **member, frame_I_Vy_kN=-7, frame_I_My_kNm=15,
                                 section_1_force_native="[1,-40,50,0]",
                                 section_1_deformation_native="[0,-0.001,0.002,0]"))
    _base_evidence(lot)
    _bind(lot, "XY", coverage, history, "BaseShear_RoofDisplacement_XY.csv")


@pytest.mark.parametrize("lots", ["short"], indirect=True)
def test_single_lot_workbook_retains_clock_signs_and_short_scope(lots, tmp_path):
    import runpy
    from openpyxl import load_workbook

    _bound_member_history(lots[0])
    launcher = runpy.run_path(str(Path(__file__).resolve().parents[1] / "33_COMPARE_OUTRIGGERS.py"))
    output = tmp_path / "single.xlsx"
    args = ["--lot", "conventional", str(lots[0]), "--output", str(output)]
    with pytest.raises(SystemExit):
        launcher["main"](args)
    assert not output.exists()
    assert launcher["main"]([*args, "--short-trial"]) == 0
    book = load_workbook(output, read_only=True, data_only=True)
    try:
        actions = book["Component history"].values
        header = next(actions)
        action = dict(zip(header, list(actions)[1]))
        assert (action["time_s"], action["frame_I_Vy_kN"], action["frame_I_My_kNm"]) == (.005, -7, 15)
        assert (action["section_1_Mz_kNm"], action["section_1_curvature_z_1_per_m"]) == (-40, -.001)
        assert action["report_scope"] == "SINGLE_LOT" and action["comparison_scope"] == "TRUNCATED_DIAGNOSTIC"
        building = book["Building history"].values
        header = next(building)
        rows = [dict(zip(header, row)) for row in building]
        assert any(r["channel"] == "support_reaction_Fx_kN" and r["value"] == -12 for r in rows)
        assert any(r["channel"] == "Storey_1_UX_m" and r["response_family"] == "ROOF" for r in rows)
        interstorey = next(r for r in rows if r["channel"] == "Storey_1_interstorey_UX_m" and r["time_s"] == .005)
        assert (interstorey["response_family"], interstorey["unit"], interstorey["value"]) == ("STOREY", "m", .002)
        assert {"Coverage", "Force displacement", "Device history"} <= set(book.sheetnames)
    finally:
        book.close()


def test_component_history_rejects_off_grid_evidence(lots, tmp_path, capsys):
    from components.nonlinear_time_history.lot_comparison import main

    _bound_member_history(lots[0], last_time=.012)
    output = tmp_path / "invalid.xlsx"
    with pytest.raises(SystemExit):
        main([*map(str, lots), "--table", "component_history", "--output", str(output)])
    assert not output.exists()
    assert "does not match the accepted-time grid" in capsys.readouterr().err


def test_three_lot_workbook_can_include_checked_histories(lots, tmp_path):
    from openpyxl import load_workbook
    from components.nonlinear_time_history.lot_comparison import main

    _bound_member_history(lots[0])
    output = tmp_path / "comparison_with_histories.xlsx"
    assert main([*map(str, lots), "--include-histories", "--output", str(output)]) == 0
    book = load_workbook(output, read_only=True)
    try:
        assert {"Global peaks", "Signed envelopes", "Building history", "Component history",
                "Device history", "Force displacement"} <= set(book.sheetnames)
        records = book["Component history"].values
        header = next(records)
        rows = [dict(zip(header, row)) for row in records]
        assert len(rows) == 3 and {row["lot"] for row in rows} == {"conventional"}
        assert all(len(row["recorder_sha256"]) == 64 for row in rows)
    finally:
        book.close()


@pytest.mark.parametrize("lots", ["short"], indirect=True)
def test_module_33_packages_checked_three_lot_tables(lots, tmp_path):
    from hashlib import sha256
    from runpy import run_path
    from zipfile import ZipFile

    _bound_member_history(lots[0])
    module_33 = run_path(str(Path(__file__).resolve().parents[1] / "33_COMPARE_OUTRIGGERS.py"))["main"]
    output = tmp_path / "Comparison.zip"
    assert module_33(["--lots", *map(str, lots), "--short-trial", "--output", str(output)]) == 0
    with ZipFile(output) as archive:
        assert archive.testzip() is None
        manifest = json.loads(archive.read("manifest.json"))
        assert manifest["comparison_scope"] == "TRUNCATED_DIAGNOSTIC"
        assert manifest["analyzed_duration_s"] == 0.01
        assert manifest["engineering_acceptance"] == "NOT_VERIFIED"
        assert {(entry["lot"], entry["orientation"]) for entry in manifest["cases"]} == {
            (role, direction) for role in ("conventional", "fvd", "brb") for direction in ("XY", "YX")}
        assert set(manifest["tables"]) == {"summary", "envelopes", "coverage", "building_history",
                                            "component_history", "device_history", "device_demands",
                                            "response_curves", "hysteresis"}
        expected_files = {"manifest.json"}
        for entry in manifest["tables"].values():
            if entry["status"] == "NO_BOUND_ROWS":
                assert entry == {"status": "NO_BOUND_ROWS", "rows": 0}
                continue
            expected_files.add(entry["file"])
            data = archive.read(entry["file"])
            assert sha256(data).hexdigest() == entry["sha256"]
            rows = list(csv.DictReader(data.decode("utf-8").splitlines()))
            assert len(rows) == entry["rows"]
            assert {row["comparison_scope"] for row in rows} == {"TRUNCATED_DIAGNOSTIC"}
        assert set(archive.namelist()) == expected_files
        assert manifest["tables"]["device_history"]["status"] == "NO_BOUND_ROWS"
        curves = list(csv.DictReader(archive.read("response_curves.csv").decode("utf-8").splitlines()))
        assert {row["curve_family"] for row in curves} == {"FORCE_DISPLACEMENT", "MOMENT_CURVATURE"}


def test_package_rejects_invalid_bound_history_without_publication(lots, tmp_path, capsys):
    from components.nonlinear_time_history.lot_comparison import main

    _bound_member_history(lots[0], last_time=.012)
    output = tmp_path / "Incomplete.zip"
    with pytest.raises(SystemExit):
        main(["--lot", "conventional", str(lots[0]), "--output", str(output)])
    assert "does not match the accepted-time grid" in capsys.readouterr().err
    assert not output.exists()
    assert not list(tmp_path.glob(".nltha_comparison_*"))


@pytest.mark.parametrize("lots,short", [(None, False), ("short", True)], indirect=["lots"])
def test_stage38_hands_verified_managed_results_to_module33(lots, short, tmp_path, monkeypatch):
    from zipfile import ZipFile
    from components.nonlinear_time_history import direct_existing_model

    results = lots[0]
    _bound_member_history(results)
    saved = results / "DIRECT_EXISTING_NLTHA_STATUS.json"
    receipt = json.loads(saved.read_text())
    monkeypatch.setattr(direct_existing_model, "run_existing_model_nltha",
                        lambda config, **kwargs: {**receipt, "output_dir": str(results)})
    package = tmp_path / "Run_Responses.zip"
    args = ["--model-folder", str(results / "isolated_model"), "--output-dir", str(tmp_path / "stage"),
            "--x-path", "matched_a.txt", "--y-path", "matched_b.txt", "--event", "Northridge",
            "--variant-id", VARIANT, "--response-package", str(package)]
    if short:
        args.extend(("--trial-duration-s", "0.01"))
    result = direct_existing_model.main(args)
    assert result["status"] == receipt["status"]
    link = json.loads((results / "NLTHA_Response_Package.json").read_text())
    assert link == result["response_package"]
    assert link["response_package_sha256"] == source_sha256(package)
    assert link["solver_status_sha256"] == source_sha256(saved)
    assert json.loads(saved.read_text()) == receipt
    with ZipFile(package) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        assert manifest["comparison_scope"] == ("TRUNCATED_DIAGNOSTIC" if short else "FULL_RECORD_NUMERICAL_SCREEN")
        assert {item["orientation"] for item in manifest["cases"]} == {"XY", "YX"}


def test_stage38_postprocessing_failure_keeps_verified_solver_status(lots, tmp_path, monkeypatch, capsys):
    from components.nonlinear_time_history import direct_existing_model

    results = lots[0]
    _bound_member_history(results, last_time=.012)
    saved = results / "DIRECT_EXISTING_NLTHA_STATUS.json"
    receipt = json.loads(saved.read_text())
    monkeypatch.setattr(direct_existing_model, "run_existing_model_nltha",
                        lambda config, **kwargs: {**receipt, "output_dir": str(results)})
    package = tmp_path / "Invalid_Responses.zip"
    with pytest.raises(SystemExit):
        direct_existing_model.main([
            "--model-folder", str(results / "isolated_model"), "--output-dir", str(results),
            "--x-path", "matched_a.txt", "--y-path", "matched_b.txt", "--event", "Northridge",
            "--variant-id", VARIANT, "--response-package", str(package),
        ])
    assert "does not match the accepted-time grid" in capsys.readouterr().err
    assert json.loads(saved.read_text()) == receipt
    assert not (results / "NLTHA_Response_Package.json").exists()
    assert not package.exists()


@pytest.mark.parametrize("mode", ["new", "saved", "different_model"])
def test_stage38_auto_package_uses_managed_run_export_folder(lots, tmp_path, monkeypatch, capsys, mode):
    import shutil

    from components.inputs.output_contract import create_case_run
    from components.nonlinear_time_history import direct_existing_model

    saved_results = lots[0]
    _bound_member_history(saved_results)
    status = json.loads((saved_results / "DIRECT_EXISTING_NLTHA_STATUS.json").read_text())
    export = tmp_path / "transfer"
    export.mkdir()
    model_sha256 = "0" * 64 if mode == "different_model" else status["model_sha256"]
    run = create_case_run(export, "NLTHA", "fixture", state="ULS", run_layout="STATE_RUN",
                          model_sha256=model_sha256)
    results = run / "02_RESULTS"
    shutil.copytree(saved_results, results, dirs_exist_ok=True)

    if mode != "new":
        monkeypatch.setattr(direct_existing_model, "run_existing_model_nltha",
                            lambda *args, **kwargs: pytest.fail("Saved publication started the solver"))
        args = ["--package-results", str(results)]
    else:
        monkeypatch.setattr(direct_existing_model, "run_existing_model_nltha",
                            lambda config, **kwargs: {**status, "output_dir": str(results)})
        args = ["--model-folder", str(export), "--output-dir", str(export),
                "--x-path", "matched_a.txt", "--y-path", "matched_b.txt", "--event", "Northridge",
                "--variant-id", VARIANT]
    args.extend(("--response-package", "auto"))
    package = run / "07_EXPORT_ZIP" / "NLTHA_Response.zip"
    if mode == "different_model":
        with pytest.raises(SystemExit):
            direct_existing_model.main(args)
        assert "requires a source-matched managed Stage 38" in capsys.readouterr().err
        assert not package.exists()
        assert not (results / "NLTHA_Response_Package.json").exists()
        return

    outcome = direct_existing_model.main(args)
    assert Path(outcome["response_package"]["response_package_path"]) == package
    verified = direct_existing_model.main(["--verify-package-results", str(results)])
    assert verified["response_package_sha256"] == source_sha256(package)


def test_stage38_auto_package_rejects_custom_output_before_solver(lots, tmp_path, monkeypatch, capsys):
    from components.nonlinear_time_history import direct_existing_model

    monkeypatch.setattr(direct_existing_model, "run_existing_model_nltha",
                        lambda *args, **kwargs: pytest.fail("Invalid output started the solver"))
    custom = tmp_path / "external"
    with pytest.raises(SystemExit):
        direct_existing_model.main(["--model-folder", str(lots[0]), "--output-dir", str(custom),
                                    "--x-path", "matched_a.txt", "--y-path", "matched_b.txt",
                                    "--event", "Northridge", "--variant-id", VARIANT,
                                    "--response-package", "auto"])
    assert "requires a new managed Stage 38 run" in capsys.readouterr().err
    assert not custom.exists()


def test_stage38_auto_package_rejects_unmanaged_saved_output(lots, tmp_path, capsys):
    from components.nonlinear_time_history import direct_existing_model

    results = lots[0]
    with pytest.raises(SystemExit):
        direct_existing_model.main(["--package-results", str(results), "--response-package", "auto"])
    assert "requires a source-matched managed Stage 38" in capsys.readouterr().err
    assert not (tmp_path / "07_EXPORT_ZIP").exists()


@pytest.mark.parametrize("lots,short", [(None, False), ("short", True)], indirect=["lots"])
def test_stage38_packages_saved_pair_without_starting_solver(lots, short, tmp_path, monkeypatch):
    from zipfile import ZipFile
    from components.nonlinear_time_history import direct_existing_model

    results = lots[0]
    _bound_member_history(results)
    status = results / "DIRECT_EXISTING_NLTHA_STATUS.json"
    original = status.read_bytes()
    package = tmp_path / "Saved_Responses.zip"
    monkeypatch.setattr(direct_existing_model, "run_existing_model_nltha",
                        lambda *args, **kwargs: pytest.fail("Packaging must never start the solver"))
    args = ["--package-results", str(results), "--response-package", str(package)]
    outcome = direct_existing_model.main(args)
    link = json.loads((results / "NLTHA_Response_Package.json").read_text())
    assert link == outcome["response_package"]
    assert link["response_package_sha256"] == source_sha256(package)
    assert link["solver_status_sha256"] == source_sha256(status)
    assert status.read_bytes() == original
    with ZipFile(package) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        assert manifest["comparison_scope"] == ("TRUNCATED_DIAGNOSTIC" if short else "FULL_RECORD_NUMERICAL_SCREEN")
        assert {item["orientation"] for item in manifest["cases"]} == {"XY", "YX"}
    duplicate = tmp_path / "Duplicate_Responses.zip"
    with pytest.raises(SystemExit):
        direct_existing_model.main([*args[:-1], str(duplicate)])
    assert not duplicate.exists()


def test_stage38_refuses_to_package_active_pair(lots, tmp_path, capsys):
    from components.nonlinear_time_history import direct_existing_model

    results = lots[0]
    _write(results / "DIRECT_EXISTING_NLTHA_STATUS.json", {"status": "NATIVE_NLTHA_STARTED"})
    package = tmp_path / "Active_Responses.zip"
    with pytest.raises(SystemExit):
        direct_existing_model.main(["--package-results", str(results), "--response-package", str(package)])
    assert "NATIVE_NLTHA_STARTED" in capsys.readouterr().err
    assert not (results / "NLTHA_Response_Package.json").exists()
    assert not package.exists()


@pytest.mark.parametrize("lots,short", [(None, False), ("short", True)], indirect=["lots"])
def test_stage38_verifies_published_package_after_move(lots, short, tmp_path, capsys):
    from components.nonlinear_time_history import direct_existing_model

    results = lots[0]
    _bound_member_history(results)
    package = tmp_path / "Checked_Responses.zip"
    direct_existing_model.main(["--package-results", str(results), "--response-package", str(package)])
    receipt_path = results / "NLTHA_Response_Package.json"
    saved_receipt = receipt_path.read_bytes()
    args = ["--verify-package-results", str(results)]
    verdict = direct_existing_model.main(args)
    assert verdict["status"] == "RESPONSE_PACKAGE_VERIFIED"
    assert verdict["comparison_scope"] == ("TRUNCATED_DIAGNOSTIC" if short else "FULL_RECORD_NUMERICAL_SCREEN")
    assert verdict["orientation_endpoints_s"] == {"XY": .01, "YX": .01}

    moved = package.rename(tmp_path / "Transferred ZIP.zip")
    args.extend(("--response-package", str(moved)))
    assert direct_existing_model.main(args)["response_package_sha256"] == source_sha256(moved)
    assert receipt_path.read_bytes() == saved_receipt

    solver_status = results / "DIRECT_EXISTING_NLTHA_STATUS.json"
    original = solver_status.read_bytes()
    _edit(solver_status, note="changed after publication")
    with pytest.raises(SystemExit):
        direct_existing_model.main(args)
    assert "solver-status SHA256" in capsys.readouterr().err
    solver_status.write_bytes(original)

    with moved.open("ab") as stream:
        stream.write(b"trailing bytes")
    with pytest.raises(SystemExit):
        direct_existing_model.main(args)
    assert "response ZIP SHA256" in capsys.readouterr().err


@pytest.mark.parametrize("lots,scope", [(None, "FULL_RECORD_NUMERICAL_SCREEN"),
                                        ("short", "TRUNCATED_DIAGNOSTIC")], indirect=["lots"])
def test_private_workbook_checks_local_response_package_scope(lots, scope, tmp_path):
    from openpyxl import load_workbook

    from components.nonlinear_time_history import direct_existing_model
    from tools.build_thesis_delivery_workbook import main as workbook_main

    root = tmp_path / "selected_evidence"
    run = root / "transferred"
    results = run / "02_RESULTS"
    package = run / "07_EXPORT_ZIP" / "NLTHA_Response.zip"
    package.parent.mkdir(parents=True)
    native = lots[0]
    _bound_member_history(native)
    completion = (_record_etabs_completion(native) if scope == "FULL_RECORD_NUMERICAL_SCREEN" else {})
    direct_existing_model.main(["--package-results", str(native), "--response-package", str(package)])
    native.rename(results)
    receipt = results / "NLTHA_Response_Package.json"
    _edit(receipt, response_package_path=r"D:\WindowsRun\07_EXPORT_ZIP\NLTHA_Response.zip")
    preserved_receipt = receipt.read_bytes()

    def checked_row(filename):
        output = tmp_path / filename
        workbook_main(["--evidence-root", str(root), "--output", str(output), "--verify-response-packages"])
        book = load_workbook(output)
        try:
            row = book["Saved runs"][2]
            return [cell.value for cell in row[6:]], row[8].hyperlink
        finally:
            book.close()

    values, link = checked_row("verified.xlsx")
    assert values == ["RESPONSE_PACKAGE_VERIFIED", scope, "Open verified ZIP", None,
                      "conventional", source_sha256(package), completion.get("source_edb_sha256"),
                      completion.get("assembly_report_sha256"), completion.get("receipt_sha256")]
    assert link.target == package.as_uri()
    assert receipt.read_bytes() == preserved_receipt

    package.write_bytes(package.read_bytes() + b"changed")
    values, link = checked_row("changed.xlsx")
    assert values == ["VERIFICATION_FAILED", None, None, "Mismatched response ZIP SHA256", *([None] * 5)]
    assert link is None

    outside = package.rename(tmp_path / package.name)
    _edit(receipt, response_package_path=str(outside))
    values, link = checked_row("outside.xlsx")
    assert values[:3] == ["ZIP_NOT_FOUND_LOCALLY", None, None]
    assert link is None


def test_private_workbook_finds_receipt_matching_zip_after_stale_copy(lots, tmp_path):
    from openpyxl import load_workbook

    from components.nonlinear_time_history import direct_existing_model
    from tools.build_thesis_delivery_workbook import main as workbook_main

    root = tmp_path / "selected_evidence"
    run = root / "transferred"
    results = run / "02_RESULTS"
    package = run / "NLTHA_Response.zip"
    stale = run / "07_EXPORT_ZIP" / package.name
    stale.parent.mkdir(parents=True)
    native = lots[0]
    _bound_member_history(native)
    direct_existing_model.main(["--package-results", str(native), "--response-package", str(package)])
    native.rename(results)
    receipt = results / "NLTHA_Response_Package.json"
    _edit(receipt, response_package_path=r"D:\WindowsRun\07_EXPORT_ZIP\NLTHA_Response.zip")
    stale.write_bytes(package.read_bytes() + b"stale copy")
    published_bytes = {path: path.read_bytes() for path in (receipt, package, stale)}

    output = tmp_path / "delivery.xlsx"
    workbook_main(["--evidence-root", str(root), "--output", str(output), "--verify-response-packages"])
    book = load_workbook(output)
    try:
        row = book["Saved runs"][2]
        assert row[6].value == "RESPONSE_PACKAGE_VERIFIED"
        assert row[7].value == "FULL_RECORD_NUMERICAL_SCREEN"
        assert row[8].hyperlink.target == package.as_uri()
        assert row[11].value == source_sha256(package)
    finally:
        book.close()
    assert {path: path.read_bytes() for path in published_bytes} == published_bytes


@pytest.mark.parametrize("field,new_value", [
    ("accepted_history_sha256", "0" * 64),
    ("analyzed_duration_s", .005),
])
def test_stage38_verifier_binds_each_orientation_to_saved_status(lots, tmp_path, capsys, field, new_value):
    from zipfile import ZipFile

    from components.nonlinear_time_history import direct_existing_model

    results = lots[0]
    _bound_member_history(results)
    package = tmp_path / "Checked_Responses.zip"
    direct_existing_model.main(["--package-results", str(results), "--response-package", str(package)])
    with ZipFile(package) as archive:
        members = {name: archive.read(name) for name in archive.namelist()}
    manifest = json.loads(members["manifest.json"])
    next(case for case in manifest["cases"] if case["orientation"] == "YX")[field] = new_value
    members["manifest.json"] = json.dumps(manifest)
    with ZipFile(package, "w") as archive:
        for name, value in members.items():
            archive.writestr(name, value)
    _edit(results / "NLTHA_Response_Package.json", response_package_sha256=source_sha256(package))
    with pytest.raises(SystemExit):
        direct_existing_model.main(["--verify-package-results", str(results)])
    assert "YX response ZIP" in capsys.readouterr().err


def test_stage38_verifier_checks_archived_etabs_transfer_against_saved_status(lots, tmp_path):
    from zipfile import ZipFile
    from components.nonlinear_time_history import direct_existing_model
    from components.nonlinear_time_history.lot_comparison import verify_linked_response_package

    results = lots[0]
    completion = _record_etabs_completion(results)
    package = tmp_path / "Checked_Responses.zip"
    direct_existing_model.main(["--package-results", str(results), "--response-package", str(package)])
    assert verify_linked_response_package(results)["etabs_import_completion"] == completion
    with ZipFile(package) as archive:
        members = {name: archive.read(name) for name in archive.namelist()}
    manifest = json.loads(members["manifest.json"])
    transfer = manifest.pop("etabs_import_completion_by_lot")
    assert transfer == {"conventional": completion}

    def rewrite_package():
        members["manifest.json"] = json.dumps(manifest)
        with ZipFile(package, "w") as archive:
            for name, value in members.items():
                archive.writestr(name, value)
        _edit(results / "NLTHA_Response_Package.json", response_package_sha256=source_sha256(package))

    rewrite_package()
    assert verify_linked_response_package(results)["etabs_import_completion"] == completion
    manifest["etabs_import_completion_by_lot"] = {"conventional": dict(completion, source_edb_sha256="5" * 64)}
    rewrite_package()
    with pytest.raises(ValueError, match="response ZIP ETABS import completion"):
        verify_linked_response_package(results)


def test_stage38_receipt_write_failure_allows_same_destination_retry(lots, tmp_path, monkeypatch, capsys):
    from components.nonlinear_time_history import direct_existing_model

    results = lots[0]
    _bound_member_history(results)
    solver_status = results / "DIRECT_EXISTING_NLTHA_STATUS.json"
    expected = solver_status.read_bytes()
    receipt = results / "NLTHA_Response_Package.json"
    package = tmp_path / "Kobe full responses.zip"
    args = ["--package-results", str(results), "--response-package", str(package)]

    def fail_receipt_write(*args, **kwargs):
        raise OSError("receipt write failed")

    with monkeypatch.context() as failure:
        failure.setattr(direct_existing_model, "atomic_json", fail_receipt_write)
        with pytest.raises(SystemExit):
            direct_existing_model.main(args)
    assert "receipt write failed" in capsys.readouterr().err
    assert not package.exists()
    assert not receipt.exists()
    assert solver_status.read_bytes() == expected
    assert direct_existing_model.main(args)["response_package"]["response_package_sha256"] == source_sha256(package)


@pytest.mark.parametrize("replace_archive", [False, True])
def test_stage38_receipt_collision_preserves_concurrent_files(lots, tmp_path, monkeypatch, replace_archive):
    from contextlib import contextmanager

    from components.nonlinear_time_history import direct_existing_model

    results = lots[0]
    _bound_member_history(results)
    receipt = results / "NLTHA_Response_Package.json"
    package = tmp_path / "Responses.zip"
    original_stage = direct_existing_model.stage_new_report_bundle

    @contextmanager
    def collide_at_receipt_commit(*args, **kwargs):
        with original_stage(*args, **kwargs) as staging:
            yield staging
            assert package.is_file()
            receipt.write_bytes(b"concurrent receipt")
            if replace_archive:
                replacement = tmp_path / "Concurrent.zip"
                replacement.write_bytes(b"concurrent archive")
                replacement.replace(package)

    monkeypatch.setattr(direct_existing_model, "stage_new_report_bundle", collide_at_receipt_commit)
    with pytest.raises(SystemExit):
        direct_existing_model.main(["--package-results", str(results), "--response-package", str(package)])
    assert receipt.read_bytes() == b"concurrent receipt"
    if replace_archive:
        assert package.read_bytes() == b"concurrent archive"
    else:
        assert not package.exists()


def test_response_package_checks_selected_lot_before_execution(lots):
    from components.nonlinear_time_history.lot_comparison import check_response_package_source

    staged = lots[1] / "isolated_model"
    model = json.loads((staged / REQUIRED_SOURCE_FILES[0]).read_text())
    source_hashes = source_file_fingerprints(staged)
    check_response_package_source(staged, model, source_hashes, {}, "fvd", None)
    with pytest.raises(ValueError, match="lot device mapping"):
        check_response_package_source(staged, model, source_hashes, {}, "conventional", None)


def test_response_preflight_checks_solver_tag_binding(lots):
    from components.nonlinear_time_history.lot_comparison import check_response_package_source

    staged = lots[1] / "isolated_model"
    model_path = staged / REQUIRED_SOURCE_FILES[0]
    model = json.loads(model_path.read_text())
    model["frames"][0]["properties"] = {"section": "SHS"}
    _write(model_path, model)
    override_path = staged / OVERRIDES
    selection = json.loads(override_path.read_text())["assignments"]["FRAME:B1"]
    selection.update(source_frame="B1", source_nodes=[1, 2], source_property="SHS",
                     source_model_sha256=source_sha256(model_path))
    _edit(override_path, assignments={"SOLVER:100001": selection})
    check_response_package_source(staged, model, source_file_fingerprints(staged), {}, "fvd", None)

    selection["source_nodes"] = [2, 1]
    _edit(override_path, assignments={"SOLVER:100001": selection})
    with pytest.raises(ValueError, match="source binding"):
        check_response_package_source(staged, model, source_file_fingerprints(staged), {}, "fvd", None)


def _study_review(path, roles):
    _write(path, dict(scope="SOURCE_ROLE_REVIEW_ONLY", etabs_workbook_sha256="c" * 64,
                      display_member_roles=roles))
    return path


def test_topology_role_csv_binds_the_complete_ordered_source_roster(tmp_path):
    from components.nonlinear_time_history.lot_comparison import _topology_roles

    path = tmp_path / "candidates.csv"
    hashes = {REQUIRED_SOURCE_FILES[0]: "a" * 64, REQUIRED_SOURCE_FILES[5]: "b" * 64}
    model = {"frames": [{"object": "B1", "nodes": [2, 3], "category": "BRACE",
                         "properties": {"section": "SHS"}}]}
    header = ("source_etabs_object,section,node_i,node_j,source_category,proposed_role,status,"
              "assembled_model_sha256,connectivity_sha256")
    connectivity = {"elements": [{"dimension": "line_2_node", "etabs_object": "B1",
                                    "node_tags": [2, 3], "node_names": ["21", "31"],
                                    "assigned_section": "SHS", "category": "BRACE"}]}
    row = f"B1,SHS,21,31,BRACE,CO,TOPOLOGY_CANDIDATE_REVIEW_REQUIRED,{'a' * 64},{'b' * 64}"
    path.write_text(f"{header}\n{row}\n")
    assert _topology_roles(path, source_sha256(path), model, connectivity, hashes, {}) == {"B1": "CO"}
    with pytest.raises(ValueError, match="staged role"):
        _topology_roles(path, source_sha256(path), model, connectivity, hashes, {"B1": "BT"})
    path.write_text(f"{header}\n{row.replace(',21,31,', ',31,21,')}\n")
    with pytest.raises(ValueError, match="ordered"):
        _topology_roles(path, source_sha256(path), model, connectivity, hashes, {})


def test_wall_base_cut_translates_to_one_origin_and_rejects_gaps():
    from components.nonlinear_time_history.lot_comparison import _wall_cut_row

    # A vertical force on each side contributes a moment about global Y.
    edges = {"1": (2., 0., 0.), "2": (4., 0., 0.)}
    action = {"1": [4., 0., -8., 0., 3., 0.], "2": [-4., 0., -6., 0., 5., 0.]}
    result = _wall_cut_row(edges, action, (0., 0., 0.))
    assert result == [0., 0., -14., 0., 48., 0.]
    with pytest.raises(ValueError, match="complete"):
        _wall_cut_row(edges, {"1": action["1"]}, (0., 0., 0.))


def test_launcher_routes_topology_candidates_and_wall_cut(monkeypatch):
    from runpy import run_path
    from components.nonlinear_time_history import lot_comparison

    calls = []
    monkeypatch.setattr(lot_comparison, "main", calls.append)
    launcher = run_path(str(Path(__file__).resolve().parents[1] / "33_COMPARE_OUTRIGGERS.py"))["main"]
    launcher(["--lot", "conventional", "case", "--short-trial", "--output", "output.zip",
              "--brace-role-candidates", "roles.csv", "--include-wall-base-cut"])
    assert "--include-wall-base-cut" in calls[0]
    assert calls[0][-2:] == ["--brace-role-candidates", "roles.csv"]


def test_response_package_writes_zip64_csv_without_staging_plaintext(tmp_path, monkeypatch):
    import hashlib
    from zipfile import ZipFile
    from components.nonlinear_time_history import lot_comparison

    def refuse_plaintext(*args, **kwargs):
        pytest.fail("A full-duration package must not stage an uncompressed table")

    csv_reads = []

    class CountingZipFile(ZipFile):
        def open(self, name, mode="r", *args, **kwargs):
            filename = getattr(name, "filename", name)
            if mode == "r" and filename.endswith(".csv"):
                csv_reads.append(filename)
            return super().open(name, mode, *args, **kwargs)

    monkeypatch.setattr(lot_comparison, "_write_csv", refuse_plaintext)
    monkeypatch.setattr(lot_comparison, "ZipFile", CountingZipFile)
    path = tmp_path / "response.zip"
    source = "Wall μ\nline" + "x" * 17000
    values = {"responses": [{"source": source, "value": 3.5}], "empty": []}
    lot_comparison._write_response_package(path, lambda key: iter(values[key]),
                                          tuple(values), {}, [], [])
    assert csv_reads == ["responses.csv"]
    with ZipFile(path) as archive:
        assert archive.testzip() is None
        data = archive.read("responses.csv")
        assert list(csv.DictReader(data.decode("utf-8-sig").splitlines(keepends=True))) == [
            {"source": source, "value": "3.5"}
        ]
        assert archive.getinfo("responses.csv").extract_version >= 45
        tables = json.loads(archive.read("manifest.json"))["tables"]
        assert tables["responses"]["sha256"] == hashlib.sha256(data).hexdigest()
        assert tables["empty"] == {"status": "NO_BOUND_ROWS", "rows": 0}
    assert list(tmp_path.iterdir()) == [path]


def _study_responses(lot, orientation, kind):
    from components.nonlinear_time_history.component_response import (
        REQUIRED_COMPONENT_CHANNELS, select_components,
    )
    from components.shared.response_recorders import REACTION_COMPONENTS

    source = lot / "isolated_model"
    model = json.loads((source / REQUIRED_SOURCE_FILES[0]).read_text())
    roles = json.loads((source / REQUIRED_SOURCE_FILES[1]).read_text())["display_member_roles"]
    case = lot / orientation
    times = (0, .005, .01)

    def save(name, fields, rows):
        with (case / name).open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)
        return name

    base_fields = ("base_shear_X_kN", "base_shear_Y_kN")
    building_fields = ("Storey_1_UX_m", "Storey_1_UY_m", "Storey_1_UZ_m", "Storey_1_RZ_rad",
                       "Storey_1_drift_X", "Storey_1_drift_Y", *base_fields, *REACTION_COMPONENTS)
    save("Building_Nonlinear_history.csv", ("time_s", *building_fields),
         [dict(time_s=time, **dict.fromkeys(building_fields, time)) for time in times])
    curve_fields = ("roof_UX_m", "roof_UY_m", *base_fields)
    base = save(f"BaseShear_RoofDisplacement_{orientation}.csv", ("time_s", *curve_fields),
                [dict(time_s=time, **dict.fromkeys(curve_fields, time)) for time in times])
    device = 100001 if kind else None
    targets = select_components(model, roles, mode="all", device_tags=[device] if device else [])
    components = []
    for target in targets:
        item = {k: v for k, v in target.items() if k != "nodes"}
        channels = list(REQUIRED_COMPONENT_CHANNELS[item["category"]])
        components.append(dict(**item, recorded_channels=channels, all_accepted_channels=channels))
    coverage = "Component_Recorder_Coverage.json"
    _write(case / coverage, dict(recording_status="SAMPLING_ENDED", accepted_samples=len(times),
                                 components=components))
    component = save("Component_Accepted_History.csv",
                     ("time_s", "element_tag", "source_namespace", "source_object", "category",
                      *sorted({channel for item in components for channel in item["recorded_channels"]})),
                     [dict(time_s=time, **{k: v for k, v in item.items() if not k.endswith("_channels")},
                           **dict.fromkeys(item["recorded_channels"], time))
                      for time in times for item in components])
    artifacts = [base, coverage, component]
    if kind:
        identity = dict(element_tag=device, source_frame="B1", device_kind=kind)
        fields = ("relative_displacement_m", "relative_velocity_m_s", "signed_force_kN")
        artifacts += [save("Device_Accepted_Step_History.csv", ("time_s", *identity, *fields),
                           [dict(time_s=time, **identity, **dict.fromkeys(fields, time)) for time in times]),
                      save("Device_Demand_Summary.csv", (*identity, "samples"),
                           [dict(**identity, samples=len(times))])]
    _bind(lot, orientation, *artifacts, history_changed=True)
    return artifacts


@pytest.mark.parametrize("lots", ["topology"], indirect=True)
@pytest.mark.parametrize("saved_only", [False, True])
def test_stage38_packages_topology_and_wall_cut(lots, saved_only, tmp_path, monkeypatch):
    from zipfile import ZipFile
    from components.nonlinear_time_history import direct_existing_model, lot_comparison

    results = lots[0]
    source = results / "isolated_model"
    for orientation in ("XY", "YX"):
        _study_responses(results, orientation, "")
    candidate = tmp_path / "roles.csv"
    status = results / "DIRECT_EXISTING_NLTHA_STATUS.json"
    hashes = source_file_fingerprints(source)
    connectivity = json.loads((source / REQUIRED_SOURCE_FILES[5]).read_text())
    with candidate.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(("source_etabs_object", "section", "node_i", "node_j", "source_category",
                         "proposed_role", "status", "assembled_model_sha256", "connectivity_sha256"))
        for line, role in zip(connectivity["elements"], ("CO", "BT", "CT"), strict=True):
            writer.writerow((line["etabs_object"], "SHS", *line["node_names"], "BRACE", role,
                             "TOPOLOGY_CANDIDATE_REVIEW_REQUIRED", hashes[REQUIRED_SOURCE_FILES[0]],
                             hashes[REQUIRED_SOURCE_FILES[5]]))

    def solve(config, *, check_only):
        assert not saved_only and not check_only
        assert config["component_history"] == "all"
        requested = config["response_package_source"]
        assert requested["topology_source"] == (str(candidate), source_sha256(candidate))
        assert requested["include_wall_base_cut"] is True
        model = json.loads((source / REQUIRED_SOURCE_FILES[0]).read_text())
        lot_comparison.check_response_package_source(source, model, hashes, {}, "conventional", None,
                    topology_source=requested["topology_source"], include_wall_base_cut=True)
        return {**json.loads(status.read_text()), "output_dir": str(results)}

    monkeypatch.setattr(direct_existing_model, "run_existing_model_nltha", solve)
    args = (["--package-results", str(results)] if saved_only else
            ["--model-folder", str(source), "--output-dir", str(tmp_path / "new_run"),
             "--x-path", "A.txt", "--y-path", "B.txt", "--event", "Northridge", "--variant-id", VARIANT])
    package = tmp_path / "Complete.zip"
    outcome = direct_existing_model.main([*args, "--response-package", str(package),
                                         "--brace-role-candidates", str(candidate), "--include-wall-base-cut"])
    assert outcome["response_package"]["response_package_sha256"] == source_sha256(package)
    with ZipFile(package) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        assert manifest["brace_role_candidate_sha256"] == source_sha256(candidate)
        rows = list(csv.DictReader(archive.read("wall_base_cut.csv").decode("utf-8-sig").splitlines()))
        assert len(rows) == 6
        assert {row["orientation"] for row in rows} == {"XY", "YX"}
        assert {row["panel_count"] for row in rows} == {"1"}
        members = csv.DictReader(archive.read("component_history.csv").decode("utf-8-sig").splitlines())
        assert {row["category"] for row in members} == {
            "BEAM", "COLUMN", "SHEAR WALL", "CONVENTIONAL OUTRIGGER", "BELT TRUSS", "CAP TRUSS"}


@pytest.mark.parametrize("lots", ["study"], indirect=True)
def test_study_workbook_requires_reviewed_roles_and_complete_member_histories(lots, tmp_path, capsys):
    from runpy import run_path
    from openpyxl import load_workbook

    launcher = run_path(str(Path(__file__).resolve().parents[1] / "33_COMPARE_OUTRIGGERS.py"))["main"]
    reference = tmp_path / "role_review.json"
    output = tmp_path / "study.xlsx"
    args = ["--lots", *map(str, lots), "--study-role-review", str(reference), "--output", str(output)]
    _study_review(reference, {"B1": "BT", "B2": "CO", "B3": "CT"})
    with pytest.raises(SystemExit):
        launcher(args)
    assert "ETABS brace roles" in capsys.readouterr().err
    assert not output.exists()
    _study_review(reference, {"B1": "CO", "B2": "BT", "B3": "CT"})
    with pytest.raises(SystemExit):
        launcher(args)
    assert "missing study response artifacts" in capsys.readouterr().err

    for lot, kind in zip(lots, ("", "FVD", "BRB")):
        for orientation in ("XY", "YX"):
            artifacts = _study_responses(lot, orientation, kind)
    case = lots[-1] / "YX"
    coverage = case / "Component_Recorder_Coverage.json"
    original_coverage = coverage.read_text()
    reduced = json.loads(original_coverage)
    reduced["components"].pop()
    _write(coverage, reduced)
    _bind(lots[-1], "YX", *artifacts, history_changed=True)
    with pytest.raises(SystemExit):
        launcher(args)
    assert "component recorder targets differ from the study model" in capsys.readouterr().err
    assert not output.exists()
    coverage.write_text(original_coverage)

    history = case / "Component_Accepted_History.csv"
    original = history.read_text()
    rows = list(csv.reader(original.splitlines()))
    row = next(row for row in reversed(rows[1:]) if row[rows[0].index("category")] == "BEAM")
    row[rows[0].index("frame_I_My_kNm")] = ""
    with history.open("w", newline="", encoding="utf-8") as output_stream:
        csv.writer(output_stream).writerows(rows)
    _bind(lots[-1], "YX", *artifacts, history_changed=True)
    with pytest.raises(SystemExit):
        launcher(args)
    assert "frame_I_My_kNm" in capsys.readouterr().err
    assert not output.exists()
    history.write_text(original)
    _bind(lots[-1], "YX", *artifacts, history_changed=True)

    assert launcher(args) == 0
    with output.open("rb") as stream:
        book = load_workbook(stream, read_only=True)
        assert "Coverage" in book.sheetnames and "Component history" not in book.sheetnames
        book.close()
    output = tmp_path / "study_histories.xlsx"
    assert launcher([*args[:-1], str(output), "--include-histories"]) == 0
    with output.open("rb") as stream:
        book = load_workbook(stream, read_only=True)
        rows = book["Device history"].values
        fields = next(rows)
        records = [dict(zip(fields, row)) for row in rows]
        assert {(r["orientation"], r["category"], r["source_brace_role"]) for r in records} == {
            (o, k, "CO") for o in ("XY", "YX") for k in ("FVD", "BRB")}
        assert {r["etabs_brace_review_sha256"] for r in records} == {source_sha256(reference)}
        assert {"Building history", "Component history", "Force displacement", "Coverage"} <= set(book.sheetnames)
        book.close()
    output = tmp_path / "components.csv"
    assert launcher(["--lot", "conventional", str(lots[0]), "--study-role-review", str(reference),
                     "--table", "component_history", "--output", str(output)]) == 0
    with output.open(newline="", encoding="utf-8") as stream:
        records = list(csv.DictReader(stream))
    assert {r["category"] for r in records} == {
        "BEAM", "COLUMN", "CONVENTIONAL OUTRIGGER", "BELT TRUSS", "CAP TRUSS", "SHEAR WALL"}


def test_export_curves_rejects_clock_gap_without_publishing(lots, tmp_path):
    from components.nonlinear_time_history.lot_comparison import main

    _base_evidence(lots[0], curve_times=(0, 0.01))
    output = tmp_path / "curves.csv"
    with pytest.raises(SystemExit):
        main([*(str(path) for path in lots), "--table", "curves", "--output", str(output)])
    assert not output.exists()


def test_exports_bound_component_and_device_curves_through_module_33(lots, tmp_path):
    from runpy import run_path
    from openpyxl import load_workbook

    case = lots[0] / "XY"
    component = "Component_Accepted_History.csv"
    coverage = "Component_Recorder_Coverage.json"
    component_path = case / component
    component_path.write_text(
        "time_s,element_tag,source_namespace,source_object,category,axial_extension_m,axial_force_tension_positive_kN\n"
        "0,100001,FRAME,B1,CONVENTIONAL OUTRIGGER,0,0\n"
        "0.005,100001,FRAME,B1,CONVENTIONAL OUTRIGGER,-0.01,-10\n"
        "0.01,100001,FRAME,B1,CONVENTIONAL OUTRIGGER,0.01,20\n", encoding="utf-8")
    _write(case / coverage, dict(recording_status="SAMPLING_ENDED", components=[
        dict(element_tag=100001, source_namespace="FRAME", source_object="B1",
             category="CONVENTIONAL OUTRIGGER", recorded_channels=["axial_extension_m",
                                                                  "axial_force_tension_positive_kN"])]))
    _bind(lots[0], "XY", component, coverage)
    case = lots[1] / "XY"
    device = "Device_Accepted_Step_History.csv"
    demand = "Device_Demand_Summary.csv"
    (case / device).write_text(
        "time_s,element_tag,source_frame,device_kind,relative_displacement_m,signed_force_kN,sign_convention\n"
        "0,100001,B1,FVD,0,0,UNVERIFIED\n"
        "0.005,100001,B1,FVD,-0.02,-30,UNVERIFIED\n"
        "0.01,100001,B1,FVD,0.03,40,UNVERIFIED\n", encoding="utf-8")
    (case / demand).write_text(
        "element_tag,source_frame,device_kind,samples,peak_force_kN,peak_displacement_m\n"
        "100001,B1,FVD,3,40,0.03\n", encoding="utf-8")
    _bind(lots[1], "XY", device, demand)
    module_33 = run_path(str(Path(__file__).resolve().parents[1] / "33_COMPARE_OUTRIGGERS.py"))["main"]
    output = tmp_path / "all curves.csv"
    args = ["--lots", *(str(path) for path in lots)]
    assert module_33([*args, "--table", "curves", "--output", str(output)]) == 0
    with output.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    assert [(row["lot"], row["source_object"], row["force_sign"]) for row in rows[::3]] == [
        ("conventional", "B1", "TENSION_POSITIVE"), ("fvd", "B1", "UNVERIFIED")]
    assert [float(row["force_kN"]) for row in rows] == [0, -10, 20, 0, -30, 40]
    assert {row["source_brace_role"] for row in rows} == {"CO"}
    workbook = tmp_path / "report.xlsx"
    assert module_33([*args, "--output", str(workbook)]) == 0
    book = load_workbook(workbook, read_only=True)
    try:
        rows = book["Device demand"].values
        summary = dict(zip(next(rows), next(rows)))
        assert summary["peak_force_kN"] == 40
        assert summary["peak_displacement_m"] == 0.03
        assert summary["source_brace_role"] == "CO"
    finally:
        book.close()

    component_path.write_text(component_path.read_text(encoding="utf-8").replace(
        "-0.01,-10", "-0.01,"), encoding="utf-8")
    _bind(lots[0], "XY", component, coverage)
    rejected = tmp_path / "rejected.csv"
    with pytest.raises(SystemExit):
        module_33([*args, "--table", "curves", "--output", str(rejected)])
    assert not rejected.exists()


def test_response_curves_export_native_flexure_and_damper_velocity(lots, tmp_path):
    from runpy import run_path
    from openpyxl import load_workbook

    _bound_member_history(lots[0])
    device = "Device_Accepted_Step_History.csv"
    (lots[1] / "XY" / device).write_text(
        "time_s,element_tag,source_frame,device_kind,relative_displacement_m,relative_velocity_m_s,signed_force_kN,sign_convention\n"
        "0,100001,B1,FVD,0,0,0,UNVERIFIED\n"
        "0.005,100001,B1,FVD,-0.02,-0.4,-30,UNVERIFIED\n"
        "0.01,100001,B1,FVD,0.03,0.6,40,UNVERIFIED\n", encoding="utf-8")
    _bind(lots[1], "XY", device)
    module_33 = run_path(str(Path(__file__).resolve().parents[1] / "33_COMPARE_OUTRIGGERS.py"))["main"]
    output = tmp_path / "response curves.xlsx"
    args = ["--lots", *map(str, lots), "--table", "response_curves", "--output", str(output)]
    assert module_33(args) == 0
    book = load_workbook(output, read_only=True)
    try:
        rows = book["Response curves"].values
        headers = next(rows)
        middle = [dict(zip(headers, row)) for row in rows if row[headers.index("time_s")] == 0.005]
        assert {r["curve_family"] for r in middle} == {"FORCE_DISPLACEMENT", "MOMENT_CURVATURE", "FORCE_VELOCITY"}
        moment = next(r for r in middle if r["y_channel"] == "section_1_Mz_kNm")
        assert (moment["x_value"], moment["x_unit"], moment["y_value"], moment["y_unit"]) == (-0.001, "1/m", -40, "kNm")
        velocity = next(r for r in middle if r["curve_family"] == "FORCE_VELOCITY")
        assert (velocity["source_object"], velocity["source_brace_role"], velocity["x_value"],
                velocity["x_unit"], velocity["y_value"], velocity["y_sign"]) == ("B1", "CO", -0.4, "m/s", -30, "UNVERIFIED")
        assert all(len(r["accepted_history_sha256"]) == len(r["recorder_sha256"]) == 64 for r in middle)
    finally:
        book.close()


def test_response_curves_refuse_a_partial_section_series(lots, tmp_path, capsys):
    from components.nonlinear_time_history.lot_comparison import main

    _bound_member_history(lots[0])
    case = lots[0] / "XY"
    name = "Component_Accepted_History.csv"
    path = case / name
    with path.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.reader(stream))
    rows[-1][rows[0].index("section_1_deformation_native")] = ""
    with path.open("w", newline="", encoding="utf-8") as stream:
        csv.writer(stream).writerows(rows)
    _bind(lots[0], "XY", name, "Component_Recorder_Coverage.json", "BaseShear_RoofDisplacement_XY.csv")
    output = tmp_path / "rejected.csv"
    with pytest.raises(SystemExit):
        main([*map(str, lots), "--table", "response_curves", "--output", str(output)])
    assert "inconsistent section 1 flexure coverage" in capsys.readouterr().err
    assert not output.exists()


def test_coverage_reports_partial_response_for_recorded_member(lots):
    from components.nonlinear_time_history.lot_comparison import compare_lots

    case = lots[0] / "XY"
    history = "Component_Accepted_History.csv"
    coverage = "Component_Recorder_Coverage.json"
    (case / history).write_text("time_s\n", encoding="utf-8")
    _write(case / coverage, dict(recording_status="SAMPLING_ENDED", accepted_samples=3,
        components=[dict(element_tag=100001, source_namespace="FRAME", source_object="B1",
                         category="CONVENTIONAL OUTRIGGER",
                         recorded_channels=["axial_extension_m", "axial_force_tension_positive_kN"],
                         all_accepted_channels=["axial_extension_m"])]))
    _bind(lots[0], "XY", history, coverage)
    rows = compare_lots(*lots, table="coverage")
    brace = next(row for row in rows if row["orientation"] == "XY" and
                 row["lot"] == "conventional" and row["category"] == "CONVENTIONAL OUTRIGGER")
    assert brace["channel_coverage"] == "INCOMPLETE"
    assert brace["complete_element_count"] == 0
    assert brace["missing_channels"] == "axial_force_tension_positive_kN"


def test_rejects_bound_envelope_time_between_accepted_steps(lots):
    from components.nonlinear_time_history.lot_comparison import compare_lots

    case = lots[0] / "XY"
    name = "Component_Response_Envelopes.csv"
    (case / name).write_text(
        "element_tag,source_namespace,source_object,category,channel,min,min_time_s,max,max_time_s\n"
        "100001,FRAME,B1,CONVENTIONAL OUTRIGGER,axial_force_tension_positive_kN,-1,0.0025,3,0.01\n",
        encoding="utf-8")
    _bind(lots[0], "XY", name)
    with pytest.raises(ValueError, match="accepted time grid"):
        compare_lots(*lots, table="envelopes")
