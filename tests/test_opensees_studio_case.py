"""Exercise Studio's selected-export gate with actual local assembly files."""

from hashlib import sha256
import json

import pytest

from components.inputs.project_output_layout import (
    IMPORT_COMPLETED_STATUS,
    IMPORT_COMPLETION,
    IMPORT_INCOMPLETE,
)


MODEL = "OpenSees_Complete_Model_Data_V118.json"
CONFIG = "OpenSees_Complete_Model_Config_V118.json"
REPORT = "OpenSees_Complete_Export_Report_V118.json"
MANIFEST = "OpenSees_Export_Manifest_V118.json"


def _write_json(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")


def _model(root):
    _write_json(root / CONFIG, {"floor_subdivisions": 4})
    payload = {
        "config_sha256": sha256((root / CONFIG).read_bytes()).hexdigest(),
        "nodes": {"1": [0, 0, 0], "2": [1, 0, 0], "3": [1, 1, 0], "4": [0, 1, 0]},
        "frames": [{"object": "B1", "category": "BEAM", "nodes": [1, 2],
                    "properties": {"section": "B400"}}],
        "shells": [{"object": "S1", "category": "FLOOR", "nodes": [1, 2, 3, 4],
                    "properties": {"property": "P120"}}],
        "supports": {"1": [1, 1, 1, 0, 0, 0]},
        "diaphragms": [{"master_tag": 9, "master_xyz": [.5, .5, 0], "slave_node_tags": [2, 3, 4]}],
        "unfactored_patterns": {"Live": {"2": [0, 0, -25, 0, 0, 0]}},
        "nodal_mass": {"2": 1.25},
    }
    _write_json(root / MODEL, payload)
    return payload


def _report(root):
    _write_json(root / REPORT, {"elastic_assembled": True, "assembly_errors": [],
                               "mesh_nodes": 4, "frame_segments": 1, "shell_mesh_cells": 1})


def _manifest(root):
    gravity = "OpenSees_Complete_Gravity_Model.py"
    linear = "OpenSees_Complete_Linear_Model.py"
    nonlinear = "OpenSees_Complete_Nonlinear_Model.py"
    for name in (gravity, linear, nonlinear):
        # A generated runner is examined only as a file. Importing it would fail.
        (root / name).write_text("raise AssertionError('unexpected execution')\n", encoding="utf-8")
    runtime = root / "OpenSees_Runtime_V118"
    runtime.mkdir()
    (runtime / "OpenSees_Complete_Export_V118.py").write_text("raise AssertionError()\n", encoding="utf-8")
    _write_json(root / "OpenSees_Load_Conversion_Audit.json", {})
    _write_json(root / "OpenSees_Source_Model_Metadata_V118.json", {"present_units": 6})
    _write_json(root / "OpenSees_Element_Connectivity.json", {})
    _write_json(root / MANIFEST, {"report": REPORT, "elastic_assembled": True,
                                 "gravity_model_script": gravity, "modal_model_script": linear,
                                 "linear_model_script": linear, "nonlinear_model_script": nonlinear})


def _load(root):
    from components.ui import opensees_studio_case

    return opensees_studio_case.load_case(root)


def test_loads_historical_geometry_and_fingerprints_without_writes(tmp_path):
    payload = _model(tmp_path)
    before = {file.name: file.read_bytes() for file in tmp_path.iterdir()}

    case = _load(tmp_path)

    assert case.root == tmp_path
    assert case.model_path == tmp_path / MODEL
    assert case.config_path == tmp_path / CONFIG
    assert case.model_sha256 == sha256(before[MODEL]).hexdigest()
    assert case.config_sha256 == sha256(before[CONFIG]).hexdigest()
    assert case.payload == payload
    assert case.report_path is None and case.can_launch_analyses is False
    assert before == {file.name: file.read_bytes() for file in tmp_path.iterdir()}


def test_complete_legacy_manifest_resolves_selected_stage(tmp_path):
    _model(tmp_path)
    _report(tmp_path)
    _manifest(tmp_path)
    stage = tmp_path / "04_MODAL" / "RUNS"
    stage.mkdir(parents=True)

    case = _load(stage)

    assert case.root == tmp_path
    assert case.report_path == tmp_path / REPORT
    assert case.can_launch_analyses is True
    assert case.source_edb_sha256 is None


def test_preserved_v156_runtime_stays_view_only(tmp_path):
    snapshot = tmp_path / "Saved_Project_V156"
    _model(snapshot)
    _report(snapshot)
    _manifest(snapshot)

    assert _load(snapshot).can_launch_analyses is False


def test_receipt_is_validated_against_exact_report_bytes(tmp_path):
    _model(tmp_path)
    _report(tmp_path)
    _manifest(tmp_path)
    receipt = tmp_path / IMPORT_COMPLETION
    _write_json(receipt, {"status": IMPORT_COMPLETED_STATUS, "assembly_report": REPORT,
                          "assembly_report_sha256": sha256((tmp_path / REPORT).read_bytes()).hexdigest(),
                          "source_edb_sha256": "a" * 64, "elastic_assembled": True})

    assert _load(tmp_path).source_edb_sha256 == "a" * 64
    with (tmp_path / REPORT).open("a", encoding="utf-8") as report:
        report.write("\n")
    with pytest.raises(ValueError, match="receipt.*SHA-256"):
        _load(tmp_path)


def test_incomplete_worker_marker_and_failed_report_block_view(tmp_path):
    _model(tmp_path)
    _report(tmp_path)
    _write_json(tmp_path / IMPORT_INCOMPLETE, {"status": "IMPORT_INCOMPLETE"})
    with pytest.raises(ValueError, match="incomplete"):
        _load(tmp_path)
    (tmp_path / IMPORT_INCOMPLETE).unlink()
    _write_json(tmp_path / REPORT, {"elastic_assembled": False, "assembly_errors": ["failed"]})
    with pytest.raises(ValueError, match="assembly report"):
        _load(tmp_path)


def test_stale_config_and_wrong_declared_units_are_refused(tmp_path):
    payload = _model(tmp_path)
    _write_json(tmp_path / CONFIG, {"floor_subdivisions": 8})
    with pytest.raises(ValueError, match="config.*SHA-256"):
        _load(tmp_path)
    payload["config_sha256"] = sha256((tmp_path / CONFIG).read_bytes()).hexdigest()
    payload["units"] = "kN-mm-t"
    _write_json(tmp_path / MODEL, payload)
    with pytest.raises(ValueError, match="units"):
        _load(tmp_path)


@pytest.mark.parametrize("field,bad_value,expected", [
    ("nodes", {"1": [0, 0, 0], "2": [1, 0, 0]}, "shell"),
    ("supports", {"65": [1, 1, 1, 1, 1, 1]}, "support"),
    ("diaphragms", [{"master_tag": 1, "master_xyz": [0, 0, 0], "slave_node_tags": [2]}], "diaphragm"),
    ("unfactored_patterns", {"Live": {"2": [0, 0, -25]}}, "load"),
    ("nodal_mass", {"65": 1.25}, "mass"),
])
def test_bad_model_references_are_rejected(tmp_path, field, bad_value, expected):
    payload = _model(tmp_path)
    payload[field] = bad_value
    _write_json(tmp_path / MODEL, payload)
    with pytest.raises(ValueError, match=expected):
        _load(tmp_path)


def test_partial_rebuild_does_not_resolve_to_original(tmp_path):
    _model(tmp_path)
    rebuild = tmp_path / "02_MODEL" / "REBUILDS" / "VERIFIED_CLEAR_BEAM" / "run-1"
    rebuild.mkdir(parents=True)
    with pytest.raises((ValueError, FileNotFoundError), match="rebuild"):
        _load(rebuild)


def test_verified_rebuild_uses_own_model_and_source_identity(tmp_path):
    original = tmp_path / "case"
    _model(original)
    rebuild = original / "02_MODEL" / "REBUILDS" / "VERIFIED_CLEAR_BEAM" / "run-1"
    payload = _model(rebuild)
    _write_json(rebuild / CONFIG, {"etabs_beam_weight_policy": "ETABS_BEAM_CLEAR_LENGTH",
                                  "etabs_clear_beam_weight_confirmed": True})
    payload["config_sha256"] = sha256((rebuild / CONFIG).read_bytes()).hexdigest()
    payload["nodes"]["2"] = [2, 0, 0]
    _write_json(rebuild / MODEL, payload)
    _report(rebuild)
    _manifest(rebuild)
    status = rebuild / "CLEAR_BEAM_REBUILD_STATUS.json"
    _write_json(status, {"status": "EXPORT_VERIFIED_NOT_GRAVITY_SOLVED",
                         "original_source_dir": str(original),
                         "new_export_directory": str(rebuild),
                         "source_edb_sha256": "b" * 64})

    case = _load(rebuild)

    assert case.root == rebuild
    assert case.payload["nodes"]["2"] == [2, 0, 0]
    assert case.source_edb_sha256 == "b" * 64
    assert case.can_launch_analyses is True


def test_manifest_must_bind_to_local_role_scripts(tmp_path):
    _model(tmp_path)
    _report(tmp_path)
    _write_json(tmp_path / MANIFEST, {"report": REPORT, "elastic_assembled": True,
                                     "gravity_model_script": "../OpenSees_Complete_Gravity_Model.py"})
    with pytest.raises(ValueError, match="local role script"):
        _load(tmp_path)
    _write_json(tmp_path / MANIFEST, {})
    with pytest.raises(ValueError, match="completed assembly report"):
        _load(tmp_path)


def test_linked_input_is_rejected_before_reading(tmp_path):
    _model(tmp_path)
    real = tmp_path / "real model.json"
    (tmp_path / MODEL).rename(real)
    try:
        (tmp_path / MODEL).symlink_to(real)
    except OSError:
        pytest.skip("Symlink creation unavailable")
    with pytest.raises(ValueError, match="linked path"):
        _load(tmp_path)


def test_selected_edb_is_matched_by_bytes_and_stale_geometry_is_blocked(tmp_path):
    from components.model.input_identity import geometry_sha256, input_identity
    from components.ui.opensees_studio_case import load_case

    data = _model(tmp_path)
    _report(tmp_path)
    _manifest(tmp_path)
    report_path = tmp_path / REPORT
    report = json.loads(report_path.read_text())
    report.update(model_geometry_sha256=geometry_sha256(data), input_identity=input_identity(data))
    _write_json(report_path, report)
    right = tmp_path / "renamed-source.edb"
    wrong = tmp_path / "wrong-source.edb"
    right.write_bytes(b"source 13")
    wrong.write_bytes(b"source 23")
    _write_json(tmp_path / IMPORT_COMPLETION,
                dict(status=IMPORT_COMPLETED_STATUS, assembly_report=REPORT, elastic_assembled=True,
                     assembly_report_sha256=sha256(report_path.read_bytes()).hexdigest(),
                     source_edb_sha256=sha256(right.read_bytes()).hexdigest()))
    assert load_case(tmp_path, expected_edb=right).can_launch_analyses
    with pytest.raises(ValueError, match="selected ETABS EDB SHA-256"):
        load_case(tmp_path, expected_edb=wrong)
    data["nodes"]["1"][2] = 3.8
    _write_json(tmp_path / MODEL, data)
    with pytest.raises(ValueError, match="geometry SHA-256"):
        load_case(tmp_path, expected_edb=right)
