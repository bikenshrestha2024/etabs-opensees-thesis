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
    run=create_case_run(root,"MODAL","MODAL_X",state="ULS",model_sha256=sha,
                        run_layout="STATE_RUN")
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


def test_completed_kobe_trial_appears_as_paired_research_evidence(tmp_path):
    model = tmp_path / 'OpenSees_Complete_Model_Data_V118.json'
    model.write_text('{}', encoding='utf-8')
    digest = hashlib.sha256(model.read_bytes()).hexdigest()
    run = create_case_run(tmp_path, 'NLTHA', 'KOBE_TRIAL', state='ULS', model_sha256=digest)
    record_case_status(run, 'INCOMPLETE')
    outcome = run / '02_RESULTS' / 'DIRECT_EXISTING_NLTHA_STATUS.json'
    screen = dict(status='TRUNCATED_PAIRED_NUMERIC_SCREEN_NOT_DESIGN_APPROVAL',
                  source_model_sha256=digest, last_time_s=.1, requested_duration_s=.1,
                  full_record_duration_s=40.94, accepted_states=21)
    sidecar = dict(status='EXPLORATORY_TRUNCATED_TRIAL_ONLY', analysis_intent='RESEARCH_DIAGNOSTIC',
                   model_sha256=digest, independently_checked_case_histories={'XY': screen, 'YX': dict(screen)})
    outcome.write_text(json.dumps(sidecar), encoding='utf-8')

    results = workflow_evidence_status(tmp_path)
    assert results[7][0] == 'PAIRED RESEARCH TRIAL COMPLETE'
    assert '0.1 s' in results[7][1]
    assert results[8][0].startswith('NO FILE')

    sidecar['independently_checked_case_histories']['YX']['last_time_s'] = .05
    outcome.write_text(json.dumps(sidecar), encoding='utf-8')
    assert workflow_evidence_status(tmp_path)[7][0] == 'CANDIDATE - SOLVER COMPLETION NOT VERIFIED'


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
    for stage, state, index, layout in (("MRSM", "RUNNING", 5, "CASE_RUN"),
                                        ("MODAL", "COMPLETED_SOLVER_ONLY", 3, "STATE_RUN")):
        run = create_case_run(tmp_path, stage, "MODEL_CURRENT", state="ULS",
                              model_sha256=digest, run_layout=layout)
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


def test_excel_report_contains_all_four_tabs_from_the_snapshot(tmp_path):
    from openpyxl import load_workbook
    import OpenSees_Workflow_V144 as workflow

    facts = workflow.workflow_snapshot(tmp_path)
    facts["configuration"] = {"a/b": ["=1+1", True, 4.5, "x" * 33000], "empty": {}}
    (tmp_path / "OpenSees_Complete_Export_Report_V118.json").write_text("{}")

    target = workflow.write_inventory_workbook(facts)
    assert target.parent == tmp_path / "01_ETABS_EXPORT" / "00_MANIFEST" / "INPUT_READINESS"
    book = load_workbook(target)
    assert book.sheetnames == ["Evidence checks", "Launcher index", "Available values", "Obtain missing values"]
    assert book["Evidence checks"]["C2"].value == facts["workflow_steps"][0]["status"]
    assert book["Launcher index"].max_row == len(workflow.OPERATIONS) + 1
    rows = {}
    for key, kind, part, value in list(book["Available values"].rows)[1:]:
        rows[key.value, part.value] = (kind.value, value)
    assert rows["/engineering_acceptance", 1][1].value == "NOT_VERIFIED"
    assert rows["/configuration/a~1b/0", 1][1].data_type == "s"
    assert rows["/configuration/a~1b/0", 1][1].value == "=1+1"
    assert rows["/configuration/a~1b/1", 1][1].value is True
    assert rows["/configuration/a~1b/2", 1][1].value == 4.5
    assert "".join(rows["/configuration/a~1b/3", part][1].value for part in (1, 2, 3)) == "x" * 33000
    assert rows["/configuration/empty", 1][1].value == "{}"
    assert book["Obtain missing values"].max_row == len(workflow.GUIDE) + 1
    book.close()


def test_excel_keeps_snapshot_literals_and_escapes_xml_invalid_values(tmp_path):
    from openpyxl import load_workbook
    import OpenSees_Workflow_V144 as workflow

    source = tmp_path / "OpenSees_Complete_Model_Config_V118.json"
    note = "prefix" + "".join(map(chr, (0xD800, 0xFFFE, 0))) * 6000
    source.write_text(json.dumps({"notes": ["#N/A", note], "empty": []}), encoding="utf-8")
    snapshot = workflow.workflow_snapshot(tmp_path)
    source.unlink()

    workbook = load_workbook(workflow.write_inventory_workbook(snapshot))
    try:
        sheet = workbook["Available values"]
        cells = {(path.value, part.value): (kind.value, value)
                 for path, kind, part, value in sheet.iter_rows(min_row=2)}
        literal = cells["/configuration/notes/0", 1][1]
        assert (literal.value, literal.data_type) == ("#N/A", "s")
        assert cells["/configuration/empty", 1][1].value == "[]"
        parts = [(index, value.value) for (path, index), (kind, value) in cells.items()
                 if path == "/configuration/notes/1" and kind == "str (JSON escaped)"]
        assert len(parts) > 1
        assert json.loads("".join(part for _, part in sorted(parts))) == note
    finally:
        workbook.close()


def test_inventory_rejects_malformed_config_object(tmp_path):
    import pytest
    from OpenSees_Workflow_V144 import inventory

    (tmp_path / "OpenSees_Complete_Model_Config_V118.json").write_text("[]")
    with pytest.raises(ValueError, match="Expected JSON object"):
        inventory(tmp_path)


def test_inventory_identifies_source_file_with_invalid_json(tmp_path):
    import pytest
    from OpenSees_Workflow_V144 import inventory

    source = tmp_path / "OpenSees_Complete_Model_Data_V118.json"
    source.write_text('{"nodes":', encoding="utf-8")
    with pytest.raises(ValueError, match=source.name):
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


def test_synthetic_readiness_benchmark(tmp_path, monkeypatch):
    """Compare full synthetic inventory and report pipeline at fixed baseline.

    Timings are diagnostic only; output equivalence is the regression gate.
    [REF docs/source/OpenSees_Workflow_V144.py.md]
    """
    import copy
    import importlib
    import os
    import platform
    import statistics
    import subprocess
    import sys
    import time
    import tracemalloc
    import types
    import pytest

    if os.environ.get("RUN_READINESS_BENCHMARK") != "1":
        pytest.skip("Opt-in full inventory benchmark; executed separately in CI")

    root = tmp_path / "export"
    root.mkdir()
    (root / "OpenSees_Complete_Nonlinear_Model.py").write_text("# synthetic model")
    (root / "materials.py").write_bytes(b"#" * (8 * 1024 * 1024))
    (root / "OpenSees_Complete_Model_Config_V118.json").write_text(json.dumps({
        "nonlinear_materials_file": "materials.py",
        "gravity_factors": {"Dead": 1, "Live": 1},
        "mass_factors": {"Dead": 1, "Live": 0.3},
    }))
    model = root / "OpenSees_Complete_Model_Data_V118.json"
    model.write_text(json.dumps({
        "nodes": {str(i): [0, 0, i] for i in range(1057)},
        "frames": [{"tag": i} for i in range(750)],
        "shells": [{"category": "SHEAR WALL",
                    "properties": {"property": "W600", "thickness": 0.6}}
                   for _ in range(2900)],
        "diaphragms": [{"id": i} for i in range(25)],
        "gravity_by_pattern_kN": {"Dead": 100, "Live": 10},
    }))
    digest = hashlib.sha256(model.read_bytes()).hexdigest()
    for state in ("ULS", "SLS"):
        for i in range(12):
            p = root / "04_MODAL" / "RUNS" / state / f"case{i:02}" / "run" / "02_RESULTS" / "NBC105_Modal_V111.json"
            p.parent.mkdir(parents=True)
            p.write_text(json.dumps({
                "model_sha256": digest if i == 11 else "0" * 64,
                "limit_state": state,
                "rows": [{"mode": 1, "period_s": 2.4,
                          "UX_cumulative_percent": 91, "UY_cumulative_percent": 92}],
            }))

    baseline = "f2891404a9483fd986c8f273c4216cee8aa54b8f"
    checkout = Path(__file__).resolve().parents[1]

    def load_old(name, path):
        source = subprocess.check_output(["git", "show", f"{baseline}:{path}"], cwd=checkout)
        module = types.ModuleType(name)
        module.__file__ = str(checkout / path)
        module.__package__ = name.rpartition(".")[0]
        exec(compile(source, module.__file__, "exec"), module.__dict__)
        return module

    old_gui = load_old("components.model.readiness_gui", "components/model/readiness_gui.py")
    old_values = load_old("components.model.readiness_available_values",
                          "components/model/readiness_available_values.py")
    old_workflow = load_old("OpenSees_Workflow_V144", "OpenSees_Workflow_V144.py")
    current = importlib.import_module("OpenSees_Workflow_V144")
    importlib.import_module("OpenSees_Readiness_GUI_V134")
    importlib.import_module("components.model.readiness_available_values")

    def run(old):
        with monkeypatch.context() as patch:
            if old:
                patch.setitem(sys.modules, "OpenSees_Readiness_GUI_V134", old_gui)
                patch.setitem(sys.modules, "components.model.readiness_gui", old_gui)
                patch.setitem(sys.modules, "components.model.readiness_available_values", old_values)
            owner = old_workflow if old else current
            facts = owner.workflow_snapshot(root)
            assert facts.get("direct_available_values_error") is None
            report = owner.write_inventory_report(facts)
            loaded = json.loads(report.read_text(encoding="utf-8"))
            report.unlink()
            assert loaded == facts
            return facts

    def comparable(facts):
        data = copy.deepcopy(facts)
        modal = data["direct_available_values"]["modal_reference"]
        # New diagnostic fields are additive, and must not hide scan failures.
        assert modal.pop("rejected_candidate_count", 0) == 0
        assert modal.pop("incomplete_states", []) == []
        return data

    reference = comparable(run(True))
    assert comparable(run(False)) == reference
    timings = {"before": [], "after": []}
    for i in range(7):
        for old in ((True, False) if i % 2 == 0 else (False, True)):
            start = time.perf_counter()
            result = run(old)
            timings["before" if old else "after"].append(time.perf_counter() - start)
            assert comparable(result) == reference
    peaks = {}
    for old in (True, False):
        tracemalloc.start()
        try:
            result = run(old)
            peaks["before" if old else "after"] = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        assert comparable(result) == reference
    before, after = (statistics.median(timings[key]) for key in ("before", "after"))
    print("READINESS_BENCHMARK_JSON=" + json.dumps({
        "baseline": baseline, "candidate": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=checkout, text=True).strip(),
        "environment": platform.platform(), "python": platform.python_version(),
        "scope": "synthetic workflow_snapshot through write_inventory_report and readback",
        "repetitions": 7, "before_median_s": before, "after_median_s": after,
        "speedup": before / after, "python_allocation_peak_bytes": peaks,
        "exact_equivalence_except_additive_diagnostics": True,
        "native_engineering_verification": "NOT_VERIFIED",
    }, sort_keys=True))
