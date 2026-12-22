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


def test_slab_transfer_review_checks_nodal_ledger_and_floor_connections(tmp_path):
    from components.model.load_audit_review import review_slab_transfer

    data = _model(tmp_path)
    data['shells'][0]['area'] = 1.0
    data['nodes'].update({str(n): [x + 3, y, 0] for n, (x, y) in
                          enumerate(((0, 0), (1, 0), (1, 1), (0, 1)), 5)})
    data['shells'].append(dict(data['shells'][0], object='S2', nodes=[5, 6, 7, 8]))
    data['load_provenance'] = [
        {'source': 'AREA:S1', 'component': 'area_load', 'pattern': 'Live', 'node': n, 'downward_kN': 5}
        for n in range(1, 5)
    ] + [{'source': 'FRAME:B1', 'component': 'frame_load', 'pattern': 'Live',
          'node': 2, 'downward_kN': 5}]
    data['unfactored_patterns']['Live'] = {
        str(n): [0, 0, -force, 0, 0, 0] for n, force in enumerate((5, 10, 5, 5), 1)
    }

    report = review_slab_transfer(data)
    assert report['ledger_max_error_kN'] == 0
    assert report['ledger_mismatch_nodes'] == 0
    floor, = report['floors']
    assert floor['slab_area_m2'] == 2.0
    assert floor['rigid_slab_nodes'] == 3
    assert floor['beam_nodes'] == 2
    assert floor['detached_slab_components'] == 1
    assert floor['slab_loads'] == {'Live': {'area_load': 20.0}}

    # Equal-and-opposite changes preserve the global load, but alter local sharing.
    data['unfactored_patterns']['Live']['1'][2] -= 1
    data['unfactored_patterns']['Live']['2'][2] += 1
    report = review_slab_transfer(data)
    assert report['ledger_mismatch_nodes'] == 2
    assert report['ledger_max_error_kN'] == 1

    del data['load_provenance']
    report = review_slab_transfer(data)
    assert report['ledger_mismatch_nodes'] is None
    assert report['floors'][0]['slab_loads'] == {}


def test_both_studio_project_formats_transfer_the_same_unfactored_loads(tmp_path):
    from components.ui.opensees_studio_project import write_case_project

    payload = _model(tmp_path)
    _write_json(tmp_path / CONFIG, {"gravity_factors": {"Dead": 1.0, "Live": 0.3}})
    payload["config_sha256"] = sha256((tmp_path / CONFIG).read_bytes()).hexdigest()
    payload["frames"][0]["properties"].update(A=0.2, Iy=0.004, Iz=0.005, J=0.003)
    payload["shells"][0]["properties"]["thickness"] = 0.2
    payload["unfactored_patterns"] = {
        "Live": {"2": [0, 0, -25, 0, 0, 0]},
        "Dead": {"2": [0, 0, -40, 1.5, -2.5, 3.0]},
    }
    _write_json(tmp_path / MODEL, payload)
    case = _load(tmp_path)
    tcl_path = write_case_project(case, ".ospj", project_name="Storey13_SLS_Tcl")
    py_path = write_case_project(case, ".osmodel", project_name="Storey13_SLS_OpenSeesPy")
    assert tcl_path.name == "Storey13_SLS_Tcl.ospj"
    assert py_path.name == "Storey13_SLS_OpenSeesPy.osmodel"
    tcl = json.loads(tcl_path.read_bytes())
    py = json.loads(py_path.read_bytes())
    assert tcl["title"] == "Storey13_SLS_Tcl"
    assert py["meta"]["name"] == "Storey13_SLS_OpenSeesPy"

    assert [row["name"] for row in tcl["cases"]] == ["Dead", "Live"]
    assert [row["name"] for row in py["load_patterns"]] == ["Dead", "Live"]
    assert len(py["time_series"]) == 1
    assert {row["time_series_id"] for row in py["load_patterns"]} == {py["time_series"][0]["id"]}
    assert tcl["nodal_loads"][0]["values"] == [0, 0, -40, 1500, -2500, 3000]
    assert py["load_patterns"][0]["nodal_loads"][0]["forces"] == [0, 0, -40, 1.5, -2.5, 3]
    assert tcl["self_weight"] == {}
    assert [row["pattern_factors"] for row in py["analyses"]] == [[1, 1], [1, 0.3], [1.2, 1.5]]
    assert [row["factors"] for row in tcl["combos"]] == [
        [["Dead", 1], ["Live", 1]], [["Dead", 1], ["Live", 0.3]],
        [["Dead", 1.2], ["Live", 1.5]],
    ]
    assert tcl["combos"][-1]["name"] == py["analyses"][-1]["name"] == "NBC105_ULS_GRAVITY"


def test_linked_pair_is_shared_by_gui_and_both_studio_formats(tmp_path, monkeypatch):
    from components.ui import opensees_studio_inputs as inputs

    _model(tmp_path)
    case = _load(tmp_path)
    digest = "a" * 64
    monkeypatch.setattr(inputs, "EVENT_ORDER", ("Kobe",))
    monkeypatch.setattr(inputs, "register_rows", lambda: {
        ("Kobe", axis): dict(source_filename=f"Kobe_{axis}.txt", matched_sha256=digest,
                             matched_dt_s=0.01, matched_end_time_s=0.02)
        for axis in ("A", "B")
    })
    monkeypatch.setattr(inputs, "read_checked_matched", lambda path, row: (
        dict(status="SOURCE_REGISTER_MATCH", sha256=digest, dt_s=0.01, samples=3, end_time_s=0.02),
        [0.0, 0.12 if path.stem.endswith("A") else -0.12, 0.0],
    ))
    link = inputs.link_registered_motions(case, tmp_path)
    assert inputs.link_registered_motions(case, tmp_path) == link
    assert len(list(link.parent.glob("*.txt"))) == 2
    py, trace = inputs.studio_input_fields(case, ".osmodel")
    tcl, tcl_trace = inputs.studio_input_fields(case, ".ospj")
    assert trace == tcl_trace
    assert [row["name"] for row in tcl["ground_motions"]] == ["Kobe A", "Kobe B"]
    assert [row["source_path"] for row in py["ground_motions"]] == [row["path"] for row in tcl["ground_motions"]]
    assert [r["factor"] for r in py["time_series"] if r["type"] == "Path"] == [9.81, 9.81]
    assert [(r["accel_series_id"], r["direction"]) for r in trace["uniform_excitation"]] == [
        (2, 1), (2, 2), (3, 1), (3, 2),
    ]
    assert inputs.linked_gui_pairs_for_export(tmp_path)[0]["x_sha256"] == digest
    (link.parent / (py["ground_motions"][0]["content_hash"] + ".txt")).write_text("123")
    with pytest.raises(ValueError, match="samples changed"):
        inputs.studio_input_fields(case, ".osmodel")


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
