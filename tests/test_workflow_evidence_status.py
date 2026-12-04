"""Evidence-aware 1–9 workflow summary, synthetic source/manifest fixtures only.

[REF docs/source/OpenSees_Workflow_V144.py.md]
"""
import hashlib
import json
from pathlib import Path

from OpenSees_Workflow_V144 import workflow_evidence_status, workflow_status
from components.inputs.output_contract import create_case_run, record_case_status


def test_esm_review_snapshot_is_not_executed_case(tmp_path):
    root=tmp_path
    snapshot=root/"03_ESM"/"REVIEW_SNAPSHOTS"/"old"/"OpenSees_Direct_Equivalent_Static"/"ULS"/"ULS_Xminus_E0"/"JSON"
    snapshot.mkdir(parents=True)
    (snapshot/"NBC105_ESM_Calculation_ULS_X-_E0_V111.json").write_text(
        '{"calculation_only":true}')
    result=workflow_evidence_status(root)
    assert result[4][0]=="REVIEW SNAPSHOT ONLY - NOT EXECUTED"
    assert "not a solver run" in result[4][1]


def test_manifest_complete_modal_same_selected_model_not_engineering_approved(tmp_path):
    root=tmp_path
    model=root/"OpenSees_Complete_Model_Data_V118.json"
    model.write_text('{"source":"A"}')
    sha=hashlib.sha256(model.read_bytes()).hexdigest()
    run=create_case_run(root,"MODAL","MODAL_X",state="ULS",model_sha256=sha)
    (run/"02_RESULTS"/"NBC105_Modal_V111.json").write_text('{"periods":[2.4]}')
    record_case_status(run,"COMPLETED_SOLVER_ONLY")
    result=workflow_evidence_status(root)
    assert result[3][0]=="MANIFEST COMPLETED - NUMERICAL EVIDENCE UNVERIFIED"
    assert "MODEL SHA MATCHED" in result[3][1]
    assert "structural" in result[3][1].lower()


def test_wrong_model_sha_rejected(tmp_path):
    root=tmp_path
    model=root/"OpenSees_Complete_Model_Data_V118.json"
    model.write_text('{"source":"B"}')
    run=create_case_run(root,"MRSM","X_E0",state="ULS",model_sha256="a"*64)
    (run/"02_RESULTS"/"MRSM_Results_V132.json").write_text("{}")
    record_case_status(run,"COMPLETED_SOLVER_ONLY")
    result=workflow_evidence_status(root)
    assert result[5][0]=="CANDIDATE - MODEL IDENTITY MISMATCH"
    assert "SHA" in result[5][1]


def test_no_file_preserves_absence_uncertainty(tmp_path):
    assert "NO FILE" in workflow_evidence_status(tmp_path)[2][0]


def test_legacy_candidate_remains_not_verified(tmp_path):
    legacy=tmp_path/"OpenSees_Analysis_Results"/"old"
    legacy.mkdir(parents=True)
    (legacy/"NBC105_Modal_V111.json").write_text("{}")
    result=workflow_evidence_status(tmp_path)
    assert "CANDIDATE" in result[3][0]
    assert "NOT checked" in result[3][1]


def test_current_completed_mrsm_is_visible_behind_stale_and_malformed_results(tmp_path):
    model = tmp_path / "OpenSees_Complete_Model_Data_V118.json"
    model.write_text('{"project":"current"}', encoding="utf-8")
    digest = hashlib.sha256(model.read_bytes()).hexdigest()
    for case, recorded in (("AAA_STALE", "a" * 64), ("BBB_MALFORMED", digest), ("ZZZ_CURRENT", digest)):
        run = create_case_run(tmp_path, "MRSM", case, state="ULS", model_sha256=recorded)
        (run / "02_RESULTS" / "MRSM_Results_V132.json").write_text("{}", encoding="utf-8")
        record_case_status(run, "COMPLETED_SOLVER_ONLY")
        if case == "BBB_MALFORMED":
            manifest = run / "00_INPUT_SOURCE" / "CASE_MANIFEST.json"
            payload = json.loads(manifest.read_text(encoding="utf-8"))
            payload["model_sha256"] = []
            manifest.write_text(json.dumps(payload), encoding="utf-8")

    status, description = workflow_evidence_status(tmp_path)[5]
    assert status == "MANIFEST COMPLETED - NUMERICAL EVIDENCE UNVERIFIED"
    assert "ZZZ_CURRENT" in description


def test_stage_14_discovers_canonical_summary_with_script_only_provenance(tmp_path):
    run = create_case_run(tmp_path, "LTHA", "KOBE_XY", state="ULS", source_script_sha256="a" * 64)
    (run / "02_RESULTS" / "NBC105_LTH_KOBE_XY_Case_Summary.json").write_text("{}", encoding="utf-8")
    record_case_status(run, "COMPLETED_SOLVER_ONLY")

    status, description = workflow_evidence_status(tmp_path)[6]
    assert status == "CANDIDATE - ASSEMBLED MODEL IDENTITY UNVERIFIED"
    assert "Model script SHA recorded" in description
    assert "COMPLETED_SOLVER_ONLY" in description


def test_stage_38_result_is_visible_only_in_diagnostic_row(tmp_path):
    model = tmp_path / "OpenSees_Complete_Model_Data_V118.json"
    model.write_text("{}", encoding="utf-8")
    digest = hashlib.sha256(model.read_bytes()).hexdigest()
    run = create_case_run(tmp_path, "NLTHA", "KOBE_DIAGNOSTIC", state="ULS", model_sha256=digest)
    (run / "02_RESULTS" / "DIRECT_EXISTING_NLTHA_STATUS.json").write_text("{}", encoding="utf-8")
    record_case_status(run, "COMPLETED_SOLVER_ONLY")

    results = workflow_evidence_status(tmp_path)
    assert results[7][0] == "MANIFEST COMPLETED - NUMERICAL EVIDENCE UNVERIFIED"
    assert "DIRECT_EXISTING_NLTHA_STATUS.json" in results[7][1]
    assert results[8][0].startswith("NO FILE")


def test_rebuild_readiness_uses_selected_model_and_owning_runs(tmp_path):
    name = "OpenSees_Complete_Model_Data_V118.json"
    (tmp_path / name).write_text('{"model":"original"}', encoding="utf-8")
    rebuild = tmp_path / "02_MODEL" / "REBUILDS" / "VERIFIED_CLEAR_BEAM" / "fixture"
    rebuild.mkdir(parents=True)
    model = rebuild / name
    model.write_text('{"model":"rebuild"}', encoding="utf-8")
    for source_name in ("OpenSees_Complete_Export_Report_V118.json",
                        "OpenSees_Complete_Model_Config_V118.json"):
        (rebuild / source_name).write_text("{}", encoding="utf-8")
    digest = hashlib.sha256(model.read_bytes()).hexdigest()
    run = create_case_run(rebuild, "MRSM", "REBUILT", model_sha256=digest)
    (run / "02_RESULTS" / "MRSM_Results_V132.json").write_text("{}", encoding="utf-8")
    record_case_status(run, "COMPLETED_SOLVER_ONLY")

    discovered = workflow_evidence_status(rebuild)
    status, description = discovered[5]
    assert status == "MANIFEST COMPLETED - NUMERICAL EVIDENCE UNVERIFIED"
    assert "REBUILT" in description
    assert "MODEL IDENTITY MISMATCH" in workflow_evidence_status(tmp_path)[5][0]
    for index, candidate in enumerate(workflow_status(rebuild)[:2]):
        assert str(rebuild) in candidate[1]
        assert discovered[index] == candidate


def test_reads_running_manifest_before_the_current_model_has_a_result(tmp_path):
    model = tmp_path / "OpenSees_Complete_Model_Data_V118.json"
    model.write_text("{}", encoding="utf-8")
    digest = hashlib.sha256(model.read_bytes()).hexdigest()
    for stage, state, index in (("MRSM", "RUNNING", 5), ("MODAL", "COMPLETED_SOLVER_ONLY", 3)):
        run = create_case_run(tmp_path, stage, "MODEL_CURRENT", state="ULS", model_sha256=digest)
        record_case_status(run, state)
        status, description = workflow_evidence_status(tmp_path)[index]
        assert status == f"MANIFEST RECORDS {state} - RESULT FILE UNAVAILABLE"
        assert "MODEL SHA MATCHED" in description
        assert "CASE_MANIFEST.json" in description


def test_reviewed_history_manifest_reports_failure_before_result_exists(tmp_path):
    from components.inputs.output_contract import prepare_history_run

    script = tmp_path / "active_model.py"
    script.write_text("# Model fixture", encoding="utf-8")
    run = prepare_history_run(script, "NLTHA", "ULS", "reviewed_history", model_length_unit="m")
    record_case_status(run, "FAILED")

    results = workflow_evidence_status(tmp_path)
    assert results[7][0].startswith("NO FILE")
    assert results[8][0] == "SAVED RUN - ASSEMBLED MODEL IDENTITY UNVERIFIED"
    assert "FAILED" in results[8][1]


def test_snapshot_export_contains_exact_nine_statuses(tmp_path, monkeypatch):
    import OpenSees_Workflow_V144 as workflow

    expected = workflow.workflow_evidence_status(tmp_path)
    monkeypatch.setattr(workflow, "inventory", lambda selected: {"folder": str(selected)})
    facts = workflow.workflow_snapshot(tmp_path)
    assert [(row["status"], row["description"]) for row in facts["workflow_steps"]] == expected
    assert len(facts["workflow_steps"]) == 9
    assert facts["engineering_acceptance"] == "NOT_VERIFIED"
    first = workflow.write_inventory_report(facts)
    second = workflow.write_inventory_report(facts)
    assert first != second
    assert json.loads(first.read_text(encoding="utf-8")) == facts
    assert json.loads(second.read_text(encoding="utf-8")) == facts


def test_missing_selection_and_linked_ancestor_are_refused(tmp_path):
    import pytest
    import OpenSees_Workflow_V144 as workflow

    for path in ("", tmp_path / "missing"):
        for operation in (workflow.inventory, workflow.workflow_status, workflow.workflow_evidence_status):
            with pytest.raises(ValueError, match="existing export"):
                operation(path)
    outside = tmp_path / "outside"
    (outside / "case").mkdir(parents=True)
    alias = tmp_path / "alias"
    try:
        alias.symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("Directory links unavailable")
    for operation in (workflow.inventory, workflow.workflow_status, workflow.workflow_evidence_status):
        with pytest.raises(ValueError, match="linked"):
            operation(alias / "case")


def test_linked_nested_result_is_not_a_candidate(tmp_path):
    import pytest
    outside = tmp_path / "private"
    outside.mkdir()
    (outside / "NBC105_Modal_V111.json").write_text("{}")
    state = tmp_path / "04_MODAL" / "RUNS" / "ULS"
    state.mkdir(parents=True)
    try:
        (state / "outside_case").symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("Directory links unavailable")
    assert workflow_status(tmp_path)[3][0].startswith("NO FILE")
    assert workflow_evidence_status(tmp_path)[3][0].startswith("NO FILE")


def test_nonfinite_snapshot_cannot_create_report(tmp_path):
    import pytest
    from OpenSees_Workflow_V144 import write_inventory_report

    with pytest.raises(ValueError, match="JSON"):
        write_inventory_report({"folder": str(tmp_path), "bad": float("nan")})
    assert not (tmp_path / "01_ETABS_EXPORT").exists()


def test_inventory_rejects_malformed_config_object(tmp_path):
    import pytest
    from OpenSees_Workflow_V144 import inventory

    (tmp_path / "OpenSees_Complete_Model_Config_V118.json").write_text("[]")
    with pytest.raises(ValueError, match="Expected JSON object"):
        inventory(tmp_path)


def test_snapshot_worker_coalesces_pending_requests_and_reports_latest():
    from threading import Event
    from OpenSees_Workflow_V144 import _SnapshotWorker

    entered = Event()
    release = Event()
    latest = Event()
    calls = []

    def scan(folder):
        calls.append(folder)
        if folder == "first":
            entered.set()
            assert release.wait(5)
        if folder == "latest":
            latest.set()
        return folder

    worker = _SnapshotWorker(scan)
    try:
        worker.submit(1, "first")
        assert entered.wait(5)
        worker.submit(2, "superseded")
        worker.submit(3, "latest")
        release.set()
        assert latest.wait(5)
        while True:
            generation, result, error = worker.results.get(timeout=5)
            if generation == 3:
                break
        assert result == "latest" and error is None
        assert calls == ["first", "latest"]
    finally:
        release.set()
        worker.close()
        worker._thread.join(5)
    assert not worker._thread.is_alive()


def test_snapshot_worker_reports_error_without_terminating():
    from OpenSees_Workflow_V144 import _SnapshotWorker

    def scan(folder):
        if folder == "bad":
            raise ValueError("invalid fixture")
        return folder

    worker = _SnapshotWorker(scan)
    try:
        worker.submit(1, "bad")
        assert worker.results.get(timeout=5) == (1, None, "invalid fixture")
        worker.submit(2, "ok")
        assert worker.results.get(timeout=5) == (2, "ok", None)
    finally:
        worker.close()
        worker._thread.join(5)
