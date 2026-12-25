"""Exercise the Studio workbench's case-bound navigation without a GUI display."""
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from components.inputs.output_contract import create_case_run
from components.ui import opensees_studio_module as studio


def test_master_check_requires_exact_saved_diaphragm_and_real_element_nodes():
    from components.ui.opensees_studio_native import _verified_masters

    floor = dict(master_tag=4, master_xyz=[0, 0, 3], slave_node_tags=[1, 2, 3])
    case = SimpleNamespace(payload={"diaphragms": [floor]})
    master = SimpleNamespace(x=0, y=0, z=3000, support=[0, 0, 1, 1, 1, 0])
    group = SimpleNamespace(master=4, slaves=[1, 2, 3], kind="rigid_diaphragm", perp=3)
    project = SimpleNamespace(nodes={1: None, 2: None, 3: None, 4: master},
                              constraints={1: group}, springs={}, elements={1: SimpleNamespace(nodes=[1, 2, 3])})
    assert _verified_masters(project, case) == [4]
    group.slaves = [1, 2]
    assert not _verified_masters(project, case)
    group.slaves = [1, 2, 3]
    project.nodes[5] = None
    assert not _verified_masters(project, case)
    del project.nodes[5]
    master.support[5] = 1
    assert not _verified_masters(project, case)


@pytest.mark.parametrize(
    "stage, module, class_name, role, window_attr",
    [
        ("GRAVITY", "components.gravity.gui_and_reports", "GravityAnalysisGUI", "gravity_model_script", "win"),
        ("MODAL", "components.modal.gui_and_reports", "ModalAuditGUI", "modal_model_script", "root"),
        ("LTHA", "components.linear_time_history.runner_and_gui", "LinearTimeHistoryGUI", "linear_model_script", "win"),
        ("NLTHA", "components.nonlinear_time_history.runner_and_gui", "NonlinearTimeHistoryGUI", "nonlinear_model_script", "win"),
    ],
)
def test_analysis_shortcuts_bind_exact_model_without_starting_solver(
    monkeypatch, tmp_path, stage, module, class_name, role, window_attr,
):
    parent = Mock()
    constructor = Mock()
    monkeypatch.setitem(sys.modules, module, SimpleNamespace(**{class_name: constructor}))
    bound = Mock(return_value=True)
    monkeypatch.setitem(sys.modules, "OpenSees_Complete_Export_V118", SimpleNamespace(autoselect_inputs=bound))
    monkeypatch.setattr(studio, "source_limit_state", lambda root: ("SLS", "Source SLS"))
    case = SimpleNamespace(root=tmp_path, can_launch_analyses=True, model_sha256="a" * 64,
                           payload={"nodes": {}, "frames": [], "shells": []})

    analysis = studio._launch_analysis(parent, case, stage)

    constructor.assert_called_once_with(parent)
    bound.assert_called_once_with(analysis, tmp_path, role)
    analysis.run.assert_not_called()
    analysis._start.assert_not_called()
    bound.return_value = False
    with pytest.raises(ValueError, match="model builder"):
        studio._launch_analysis(parent, case, stage)
    getattr(analysis, window_attr).destroy.assert_called_once_with()


def test_stage_tool_routing_and_view_only_case(monkeypatch, tmp_path):
    parent = Mock()
    toplevel = Mock()
    esm = Mock()
    mrsm = Mock()
    monkeypatch.setitem(sys.modules, "tkinter", SimpleNamespace(Toplevel=toplevel))
    monkeypatch.setitem(sys.modules, "components.equivalent_static.calculation_and_gui", SimpleNamespace(ESMGui=esm))
    monkeypatch.setitem(sys.modules, "components.response_spectrum.model_analysis", SimpleNamespace(launch=mrsm))
    case = SimpleNamespace(root=tmp_path, can_launch_analyses=True)

    assert studio._launch_analysis(parent, case, "ESM") is esm.return_value
    toplevel.assert_called_once_with(parent)
    esm.assert_called_once_with(toplevel.return_value, export_dir=tmp_path)
    assert studio._launch_analysis(parent, case, "MRSM") is mrsm.return_value
    mrsm.assert_called_once_with(parent, tmp_path)

    case.can_launch_analyses = False
    with pytest.raises(ValueError, match="view only"):
        studio._launch_analysis(parent, case, "ESM")
    assert esm.call_count == 1


@pytest.mark.parametrize("edition", ["openseespy", "tcl"])
def test_both_studios_route_slab_review_to_the_same_bound_gui(monkeypatch, tmp_path, edition):
    from components.ui import opensees_studio_native as native

    case = SimpleNamespace(root=tmp_path, model_sha256="a" * 64, config_sha256="b" * 64,
                           source_edb_sha256="c" * 64, can_launch_analyses=True)
    monkeypatch.setitem(sys.modules, "PySide6.QtWidgets", SimpleNamespace(QMessageBox=Mock()))
    monkeypatch.setattr(native, "load_case", lambda _: case)
    launch = Mock()
    monkeypatch.setattr(native.subprocess, "Popen", launch)
    action = studio.SLAB_TRANSFER_ACTION

    assert native._ANALYSIS_ACTIONS[action] == studio.SLAB_TRANSFER_LABEL
    native._open_gui_stage(Mock(), case, Mock(current=lambda: True), action, edition=edition)
    assert launch.call_args.args[0][-4:] == ["--model-sha256", case.model_sha256, "--stage", action]

    show = Mock()
    monkeypatch.setattr(studio, "_show_slab_transfer", show)
    parent = Mock()
    studio._launch_analysis(parent, case, action)
    show.assert_called_once_with(parent, case)


def test_direct_tcl_time_history_uses_the_selected_export_runner(monkeypatch):
    from components.ui import opensees_studio_native as native

    read = Mock(return_value=("Nonlinear time history", True))
    notice = Mock()
    monkeypatch.setitem(sys.modules, "PySide6.QtWidgets", SimpleNamespace(
        QInputDialog=SimpleNamespace(getItem=read), QMessageBox=SimpleNamespace(information=notice)))
    start = Mock()
    monkeypatch.setattr(native, "_open_gui_stage", start)
    window = Mock()
    case = SimpleNamespace(can_launch_analyses=True)
    runs = SimpleNamespace(current=Mock(return_value=True))

    assert native._open_tcl_gui_history(window, case, runs)
    start.assert_called_once_with(window, case, runs, "NLTHA")
    read.return_value = ("Linear time history", False)
    assert native._open_tcl_gui_history(window, case, runs)
    assert start.call_count == 1
    runs.current.return_value = False
    assert not native._open_tcl_gui_history(window, case, runs)
    runs.current.return_value = True
    case.can_launch_analyses = False
    assert native._open_tcl_gui_history(window, case, runs)
    notice.assert_called_once()
    assert start.call_count == 1


def test_tcl_time_history_offers_a_native_trial_from_run_controls(monkeypatch):
    from components.ui import opensees_studio_native as native

    read = Mock(return_value=(native.DIRECT_HISTORY_LABEL, True))
    monkeypatch.setitem(sys.modules, "PySide6.QtWidgets", SimpleNamespace(
        QInputDialog=SimpleNamespace(getItem=read), QMessageBox=Mock()))
    start = Mock()
    monkeypatch.setattr(native, "_open_gui_stage", start)
    window = Mock()
    case = SimpleNamespace(can_launch_analyses=True)
    runs = SimpleNamespace(current=Mock(return_value=True))

    assert native._open_tcl_gui_history(window, case, runs, allow_direct=True)
    assert read.call_args.args[3][0] == native.DIRECT_HISTORY_LABEL
    assert native.PILOT_LABEL in read.call_args.args[3]
    start.assert_called_once_with(window, case, runs, native.DIRECT_HISTORY, edition="tcl")
    assert native._stage_action(f"stage:{native.DIRECT_HISTORY}") == "Run trial"


@pytest.mark.parametrize("action, stage", [
    ("run", None), ("run_selected", None), ("run_all", studio.run_all_ui.ACTION),
])
def test_portable_studio_run_actions_use_the_bound_workflow(monkeypatch, action, stage):
    from components.ui import opensees_studio_native as native

    stock_run = Mock()

    class Controller:
        run = run_selected = run_all = stock_run

    route = Mock(return_value=True)
    monkeypatch.setattr(native, "_route_bound_run", route)
    native._install_ogunc_run_routes(Controller)
    controller = Controller()
    controller._window = object()
    getattr(controller, action)()
    route.assert_called_once_with(controller._window, stage)
    stock_run.assert_not_called()
    route.return_value = False
    getattr(controller, action)()
    stock_run.assert_called_once()


def test_studio_bound_run_never_uses_the_review_copy_as_a_solver_model(monkeypatch):
    from components.ui import opensees_studio_native as native

    window = SimpleNamespace(_gui_runs=SimpleNamespace(current=lambda: True),
                             _gui_stages=native._ANALYSIS_ACTIONS, _open_gui_stage=Mock(),
                             _is_thesis_review=lambda: False)
    picker = Mock()
    monkeypatch.setattr(native, "_linked_run_picker", picker)
    assert native._route_bound_run(window)
    picker.assert_called_once_with(window)
    assert native._route_bound_run(window, "MODAL")
    window._open_gui_stage.assert_called_once_with("MODAL")
    window._gui_runs.current = lambda: False
    assert not native._route_bound_run(window, "MODAL")
    assert window._open_gui_stage.call_count == 1
    notice = Mock()
    monkeypatch.setitem(sys.modules, "PySide6.QtWidgets", SimpleNamespace(
        QMessageBox=SimpleNamespace(information=notice)))
    window._is_thesis_review = lambda: True
    assert native._route_bound_run(window, "MODAL")
    notice.assert_called_once()
    assert window._open_gui_stage.call_count == 1


def test_main_gui_load_combinations_uses_the_same_bound_table(monkeypatch, tmp_path):
    case = SimpleNamespace(root=tmp_path, model_sha256="a" * 64, config_sha256="b" * 64,
                           source_edb_sha256="c" * 64)
    monkeypatch.setattr(studio, "_same_case", lambda candidate: candidate)
    worker = Mock()
    monkeypatch.setattr(studio.subprocess, "Popen", worker)
    assert studio._launch_analysis(Mock(), case, studio.LINEAR_COMBINATIONS_ACTION) is worker.return_value
    assert worker.call_args.args[0][2:] == [
        "components.ui.opensees_studio_native", "--linear-combinations", str(tmp_path),
        "--expected-source", case.model_sha256, case.config_sha256, case.source_edb_sha256,
    ]


@pytest.mark.parametrize("edition", ["openseespy", "tcl"])
@pytest.mark.parametrize("solver_fails", [False, True])
def test_studio_native_trial_publishes_to_the_shared_results(monkeypatch, tmp_path, edition, solver_fails):
    import json

    from components.nonlinear_time_history import taylor_native_research
    from components.ui import opensees_studio_direct_history as direct
    from components.ui.opensees_studio_runs import matching_saved_runs, native_run_artifacts

    export = tmp_path / "export"
    export.mkdir()
    workbook = tmp_path / "sizing.xlsx"
    workbook.write_bytes(b"checked workbook")
    case = SimpleNamespace(root=export, model_sha256="a" * 64, config_sha256="b" * 64,
                           source_edb_sha256="c" * 64, can_launch_analyses=True)
    monkeypatch.setattr(direct, "load_case", lambda _: case)
    monkeypatch.setattr(direct, "linked_gui_pairs", lambda _: [
        {"pair_id": "Kobe", "x_path": "A", "y_path": "B", "x_sha256": "d" * 64, "y_sha256": "e" * 64}])

    def solve(args):
        assert args[:1] == [str(export)]
        assert Path(args[1]).read_bytes() == workbook.read_bytes()
        assert args[2:4] == ["A", "B"]
        assert args[5:] == ["--orientation", "YX", "--duration-s", "0.05"]
        if solver_fails:
            raise ValueError("No accepted steps")
        out = Path(args[4])
        out.mkdir()
        (out / "Native_Trial_Summary.json").write_text(
            '{"status":"COMPLETED_NATIVE_RESEARCH_PREFIX"}', encoding="utf-8")
        (out / "Native_Device_History.csv").write_text("device,force\n1,2\n", encoding="utf-8")
        return 0

    monkeypatch.setattr(taylor_native_research, "main", solve)
    with pytest.raises(ValueError, match="linked export changed"):
        direct.run(export, ("f" * 64, case.config_sha256, case.source_edb_sha256),
                   workbook, "Kobe", "YX", .05, edition)
    assert matching_saved_runs(case) == []

    saved, status = direct.run(export, direct.case_fingerprints(case), workbook, "Kobe", "YX", .05, edition)
    row, = matching_saved_runs(case)
    assert status == row["solver_status"] == ("FAILED" if solver_fails else "COMPLETED_SOLVER_ONLY")
    assert row["run"] == str(saved)
    artifacts = {path.name: path for path in native_run_artifacts(case, row)}
    assert ("Direct_Trial_Error.log" in artifacts) is solver_fails
    assert ("Native_Device_History.csv" in artifacts) is not solver_fails
    assert artifacts["Taylor_FVD_Sizing.xlsx"].read_bytes() == workbook.read_bytes()
    receipt = json.loads(artifacts["Studio_Trial_Inputs.json"].read_bytes())
    assert (receipt["edition"], receipt["event"], receipt["orientation"]) == (edition, "Kobe", "YX")
    case.config_sha256 = "f" * 64
    assert matching_saved_runs(case) == []
    with pytest.raises(ValueError, match="no longer matches"):
        native_run_artifacts(case, row)


def test_direct_tcl_history_results_selects_history_of_linked_model_only():
    from components.ui import opensees_studio_native as native

    runs = SimpleNamespace(current=Mock(return_value=True), rows={
        "gui:modal": {"stage": "04_MODAL"},
        "gui:older": {"stage": "06_LINEAR_TIME_HISTORY"},
        "gui:latest": {"stage": "07_NONLINEAR_TIME_HISTORY"},
    })
    assert native._tcl_history_result_key(runs) == "gui:older"
    runs.current.return_value = False
    assert native._tcl_history_result_key(runs) is None


def test_explicit_esm_export_cannot_fall_back_if_removed(tmp_path):
    from components.equivalent_static.calculation_and_gui import ESMGui

    root = Mock()
    with pytest.raises(NotADirectoryError):
        ESMGui(root, export_dir=tmp_path / "missing")
    root.title.assert_not_called()


def test_saved_run_discovery_filters_other_models_and_unregistered_legacy(tmp_path):
    export = tmp_path.resolve()
    rebuild = export / "02_MODEL" / "REBUILDS" / "VERIFIED_CLEAR_BEAM" / "case"
    rebuild.mkdir(parents=True)
    model_sha256 = "a" * 64
    case = SimpleNamespace(root=rebuild, model_sha256=model_sha256)
    good = create_case_run(export, "MODAL", "verified", state="SLS", model_sha256=model_sha256)
    create_case_run(export, "NLTHA", "different-model", state="ULS", model_sha256="b" * 64)
    create_case_run(export, "LTHA", "legacy-no-model-digest", state="ULS")
    bad = create_case_run(export, "GRAVITY", "broken", state="ULS", model_sha256=model_sha256)
    (bad / "00_INPUT_SOURCE" / "CASE_MANIFEST.json").unlink()
    alias = good.parent / "20261210T000000_000000Z_bacdefab"
    try:
        alias.symlink_to(good, target_is_directory=True)
    except OSError:
        pass  # Windows CI may lack symlink privileges.

    runs = studio._matching_saved_runs(case)

    assert [(Path(run["run"]), run["stage"], run["state"]) for run in runs] == [(good, "04_MODAL", "SLS")]


def test_model_snapshot_changes_block_case_actions(monkeypatch, tmp_path):
    before = dict(root=tmp_path, model_sha256="a" * 64, config_sha256="b" * 64,
                  source_edb_sha256="c" * 64)
    case = SimpleNamespace(**before)
    current = SimpleNamespace(**before)
    monkeypatch.setattr(studio, "load_case", lambda path: current)

    assert studio._selected_case(tmp_path, before["model_sha256"]) is current
    with pytest.raises(ValueError, match="changed"):
        studio._selected_case(tmp_path, "e" * 64)
    assert studio._same_case(case) is current
    current.config_sha256 = "d" * 64
    with pytest.raises(ValueError, match="changed"):
        studio._same_case(case)


def test_linked_results_updates_across_stages_and_rejects_changed_outputs(tmp_path):
    from components.inputs.output_contract import record_gui_analysis_outputs
    from components.ui.opensees_studio_runs import STAGES, publish_results_page

    case = SimpleNamespace(root=tmp_path, model_sha256="a" * 64)
    page = publish_results_page(case)
    assert "No verified run links" in page.read_text(encoding="utf-8")
    report = tmp_path / "external & report.csv"
    report.write_text("time,displacement_m\n1,0.01\n", encoding="utf-8")
    record_gui_analysis_outputs(tmp_path, "GRAVITY", "MATCHED", "ULS",
                                model_sha256=case.model_sha256, status="COMPLETED_SOLVER_ONLY",
                                files=[report])
    for stage in STAGES.keys() - {"GRAVITY"}:
        create_case_run(tmp_path, stage, "SAVED_" + stage, model_sha256=case.model_sha256)
    create_case_run(tmp_path, "MODAL", "OTHER_MODEL", model_sha256="b" * 64)

    assert publish_results_page(case) == page
    text = page.read_text(encoding="utf-8")
    assert "external &amp; report.csv" in text
    assert "OTHER_MODEL" not in text
    assert all("SAVED_" + stage in text for stage in STAGES.keys() - {"GRAVITY"})
    report.write_text("different\n", encoding="utf-8")
    publish_results_page(case)
    assert "Changed or unavailable: external &amp; report.csv" in page.read_text(encoding="utf-8")
    publish_results_page(case, stale=True)
    assert "SAVED_MODAL" not in page.read_text(encoding="utf-8")


def test_both_studio_companions_can_show_model_bound_live_nltha_progress(tmp_path):
    import os

    from components.ui.opensees_studio_runs import (
        BATCH_PROGRESS, LIVE_PROGRESS, publish_live_nltha_progress, publish_results_page, read_live_nltha_progress,
    )

    case = SimpleNamespace(root=tmp_path, model_sha256="a" * 64, config_sha256="b" * 64,
                           source_edb_sha256="c" * 64)
    row = dict(case="Kobe XY", status="RUNNING", accepted="3.1", target="5",
               estimated_finish_local="23:45 (+0545)", remaining="42 min")
    page = publish_live_nltha_progress(case, title="Kobe opening refinement", observed_local="23:03", rows=[row])
    assert "23:45 (+0545)" in page.read_text(encoding="utf-8")
    assert read_live_nltha_progress(case)["rows"] == [row]
    queued = {**row, "case": "Kobe M2 YX", "status": "QUEUED"}
    assert publish_live_nltha_progress(case, title="Kobe layouts", observed_local="23:03",
                                      rows=[row, queued], batch=True) == page
    assert read_live_nltha_progress(case)["rows"] == [row, queued]
    single_file = page.with_name(LIVE_PROGRESS)
    batch_time = page.with_name(BATCH_PROGRESS).stat().st_mtime
    os.utime(single_file, (batch_time + 121, batch_time + 121))
    assert read_live_nltha_progress(case)["rows"] == [row]
    case.config_sha256 = "d" * 64
    assert read_live_nltha_progress(case) is None
    assert "23:45 (+0545)" not in publish_results_page(case).read_text(encoding="utf-8")


def test_physical_foundation_audit_is_bound_to_model_and_etabs_source(tmp_path):
    import json
    from components.inputs.output_contract import record_gui_analysis_outputs
    from components.ui.opensees_studio_runs import (
        PHYSICAL_FOUNDATION_AUDIT_RECEIPT, PHYSICAL_FOUNDATION_AUDIT_STATE,
        PHYSICAL_FOUNDATION_AUDIT_TABLE, matching_saved_runs, native_run_artifacts,
    )

    case = SimpleNamespace(root=tmp_path, model_sha256="a" * 64, source_edb_sha256="b" * 64)
    table = tmp_path / PHYSICAL_FOUNDATION_AUDIT_TABLE
    table.write_text("etabs_joint,opensees_node,match\n702,53,True\n", encoding="utf-8")
    receipt = tmp_path / PHYSICAL_FOUNDATION_AUDIT_RECEIPT
    receipt.write_text(json.dumps(dict(model_sha256=case.model_sha256,
                                       source_edb_sha256=case.source_edb_sha256)), encoding="utf-8")
    run = record_gui_analysis_outputs(
        case.root, "GRAVITY", "Foundation_Check", PHYSICAL_FOUNDATION_AUDIT_STATE,
        model_sha256=case.model_sha256, status="PREFLIGHT_ONLY_NO_SOLVER_RUN",
        files=[table, receipt], snapshot=True,
    )
    entry, = matching_saved_runs(case)
    assert run / "02_RESULTS" / table.name in native_run_artifacts(case, entry)
    assert not matching_saved_runs(SimpleNamespace(root=case.root, model_sha256=case.model_sha256,
                                                   source_edb_sha256="c" * 64))
    (run / "02_RESULTS" / receipt.name).write_text("{}", encoding="utf-8")
    assert not matching_saved_runs(case)


def test_combined_kobe_trial_requires_full_clock_for_completed_results(tmp_path, monkeypatch):
    import json
    from tools import publish_export_model_checks as publisher
    from components.ui.opensees_studio_runs import matching_saved_runs, native_run_artifacts

    export = tmp_path / "export"
    export.mkdir()
    case = SimpleNamespace(root=export, model_sha256="a" * 64, config_sha256="b" * 64,
                           source_edb_sha256="c" * 64)
    pair = {"runtime_dt_s": .01, "runtime_duration_s": .02}
    monkeypatch.setattr(publisher, "_motion", lambda *_: (pair, (range(3), range(3))))
    trial = tmp_path / "trial"
    trial.mkdir()
    receipt = trial / "Combined_Trial_Receipt.json"
    receipt.write_text(json.dumps(dict(model_sha256=case.model_sha256, config_sha256=case.config_sha256,
        source_edb_sha256=case.source_edb_sha256, full_building=False, brace_count=1, FVD_count=1,
        structural_acceptance="NOT_VERIFIED", status="COMPLETE_COMPONENT_TRIAL", reached_time_s=.02,
        source_motion_pair=pair)), encoding="utf-8")
    for name in ("Combined_Kobe_History.csv", "Combined_Trial_Envelopes.csv", "Combined_Trial_Gravity.csv"):
        (trial / name).write_text("time_s,measurement\n0,1\n.01,2\n", encoding="utf-8")
    with pytest.raises(ValueError, match="every registered sample"):
        publisher.link_combined_trial(case, trial)
    (trial / "Combined_Kobe_History.csv").write_text("time_s,measurement\n0,1\n.01,2\n.02,3\n", encoding="utf-8")
    run = publisher.link_combined_trial(case, trial)
    entry, = matching_saved_runs(case)
    assert run / "02_RESULTS" / "Combined_Kobe_History.csv" in native_run_artifacts(case, entry)
    (run / "02_RESULTS" / receipt.name).write_text("{}", encoding="utf-8")
    assert not matching_saved_runs(case)


def test_generated_history_link_tracks_exact_assembly(tmp_path):
    import hashlib
    import json
    from components.inputs.output_contract import inspect_case_manifest, prepare_history_run, record_case_status

    script = tmp_path / "OpenSees_Complete_Linear_Model.py"
    script.write_text("# Generated complete-model entry; units kN, m, s.\n"
                      "MODEL_REPORT = build_complete_model(HERE, mode='elastic')", encoding="utf-8")
    config = tmp_path / "OpenSees_Complete_Model_Config_V118.json"
    config.write_bytes(b"{}")
    assembly = tmp_path / "OpenSees_Complete_Model_Data_V118.json"
    initial = json.dumps({"config_sha256": hashlib.sha256(config.read_bytes()).hexdigest()}).encode()
    assembly.write_bytes(initial)
    (tmp_path / "OpenSees_Export_Manifest_V118.json").write_text(json.dumps({
        "elastic_assembled": True, "linear_model_script": script.name,
    }), encoding="utf-8")

    run = prepare_history_run(script, "LTHA", "ULS", "Suite", model_length_unit="m")
    assert inspect_case_manifest(run)["model_sha256"] == hashlib.sha256(initial).hexdigest()
    assembly.write_bytes(initial + b"\n")
    record_case_status(run, "COMPLETED_SOLVER_ONLY")
    saved = inspect_case_manifest(run)
    assert saved["valid"] and saved["model_sha256"] is None


def test_native_results_use_verified_artifacts_of_the_selected_case(tmp_path):
    from components.inputs.output_contract import inspect_case_manifest, record_gui_analysis_outputs
    from components.ui.opensees_studio_runs import native_run_artifacts

    case = SimpleNamespace(root=tmp_path, model_sha256="a" * 64)
    output = tmp_path / "response.csv"
    output.write_text("node_tag,displacement_m\n1,0.001\n", encoding="utf-8")
    run = record_gui_analysis_outputs(tmp_path, "ESM", "XY", "ULS",
                                      model_sha256=case.model_sha256, status="COMPLETED_SOLVER_ONLY",
                                      files=[output], snapshot=True)
    entry = inspect_case_manifest(run)
    snapshot = run / "02_RESULTS" / output.name
    assert snapshot in native_run_artifacts(case, entry)
    snapshot.write_text("changed", encoding="utf-8")
    assert snapshot not in native_run_artifacts(case, entry)
    other = SimpleNamespace(root=tmp_path, model_sha256="b" * 64)
    with pytest.raises(ValueError, match="no longer matches"):
        native_run_artifacts(other, entry)


def test_signed_etabs_audit_shows_in_linked_results_only_for_its_source(tmp_path):
    import csv
    import json
    from components.ui.opensees_studio_runs import matching_saved_runs, native_run_artifacts, publish_results_page
    from tools.publish_export_model_checks import link_signed_etabs_audit

    case = SimpleNamespace(root=tmp_path, model_sha256="a" * 64, config_sha256="b" * 64,
                           source_edb_sha256="c" * 64)
    eq = "EQX- P Delta"
    name = "10. DL + 0.3 LL + EQX- P Delta"
    payload = dict(source_sha256=case.source_edb_sha256, mode="audit", status="BLOCKED",
                   static={eq: {"factors": {"EQX": -1}}},
                   combos={name: {eq: -1, "Dead": 1, "Live": .3}},
                   selectors={"run_flags": {eq: False}, "case_status": {eq: 1}, "exact_case_tests": {eq: {
                       "results_selection": {"cases": [eq], "combos": []}}}})
    audit = tmp_path / "audit.json"
    audit.write_text(json.dumps(payload), encoding="utf-8")
    saved = link_signed_etabs_audit(case, audit)
    run, = matching_saved_runs(case)
    assert run["stage"] == "08_ETABS_COMPARISONS"
    assert run["solver_status"] == "PREFLIGHT_ONLY_NO_SOLVER_RUN"
    table = saved / "02_RESULTS" / "ETABS_EQ_Combination_Signs.csv"
    assert table in native_run_artifacts(case, run)
    with table.open(encoding="utf-8-sig", newline="") as stream:
        row, = csv.DictReader(stream)
    assert row["expected_factor"] == "1"
    assert row["definition_check"] == "REVIEW"
    with (saved / "02_RESULTS" / "ETABS_EQ_Case_Selections.csv").open(encoding="utf-8-sig", newline="") as stream:
        row, = csv.DictReader(stream)
    assert row["run_enabled"] == "False"
    assert row["native_status"] == "Not run"
    assert row["exact_results_selection"] == "True"
    assert table.name in publish_results_page(case).read_text(encoding="utf-8")
    case.source_edb_sha256 = "d" * 64
    assert not matching_saved_runs(case)
    with pytest.raises(ValueError, match="same source EDB"):
        link_signed_etabs_audit(case, audit)


def test_parent_owns_shared_event_loop_and_standalone_runs_its_own(monkeypatch):
    constructor = Mock()
    monkeypatch.setattr(studio, "StudioModule", constructor)
    window = constructor.return_value.window
    parent = Mock()
    assert studio.launch(parent, "source path") is constructor.return_value
    constructor.assert_called_once_with(parent, "source path", expected_model_sha256=None)
    window.mainloop.assert_not_called()
    assert studio.launch(folder="source path", expected_model_sha256="1" * 64) is constructor.return_value
    constructor.assert_called_with(None, "source path", expected_model_sha256="1" * 64)
    window.mainloop.assert_called_once_with()


def test_all_numbered_operations_have_a_studio_route():
    from components.shared.workflow_registry import OPERATIONS
    from components.ui import studio_workflow

    assert tuple(studio_workflow.ROUTES) == tuple(op.module_id for op in OPERATIONS)
    assert studio_workflow.ROUTES["input_readiness"].context == "export"
    assert studio_workflow.ROUTES["trace_failed_element"].context == "explicit"
    assert studio_workflow.ROUTES["direct_existing_nltha"].context == "assembly"


def test_studio_stiffness_and_wall_commands_preserve_input_modes(tmp_path):
    from components.ui import studio_workflow as wf

    for key, option in (
        ("stiffness_conditioning", "--matrix"), ("nodal_transfer", "--snapshot"),
        ("storey_stiffness", "--table"), ("stiffness_change", "--results"),
        ("fvd_layout_study", "--device-set"), ("coupled_wall_check", "--exports"),
    ):
        assert wf.ROUTES[key].kind == "command"
        assert wf.command_arguments(key, None, option + "\na path") == (option, "a path")
    key = "stiffness_sensitivity"
    assert wf.command_arguments(key, tmp_path, "--mode\nelastic") == (
        "--export", str(tmp_path), "--mode", "elastic")
    with pytest.raises(ValueError):
        wf.command_arguments(key, tmp_path, "--exp=other")


def test_the_storey_stiffness_command_takes_the_selected_case_unless_a_table_is_given(tmp_path):
    from components.ui import studio_workflow as wf

    key = "storey_stiffness"
    assert wf.ROUTES[key].context == "optional"
    assert wf.command_arguments(key, tmp_path, "") == ("--export", str(tmp_path))
    assert wf.command_arguments(key, tmp_path, "--states\nULS") == ("--export", str(tmp_path), "--states", "ULS")
    for own in ("--table\na path\n--out\nb path", "--table=a path\n--out\nb path", "--export\nanother case"):
        assert wf.command_arguments(key, tmp_path, own) == tuple(own.splitlines()), "typed inputs win"
    assert wf.command_arguments(key, None, "--states\nULS") == ("--states", "ULS")


def test_studio_command_locks_the_verified_model_and_preserves_windows_paths(tmp_path):
    from components.ui import studio_workflow

    model = tmp_path / "assembly with spaces"
    model.mkdir()
    motion = r"D:\Matched Records\Component A.txt"
    assert studio_workflow.command_arguments(
        "direct_existing_nltha", model, f"--x-path\n{motion}\n--check-only\n",
    ) == ("--model-folder", str(model), "--x-path", motion, "--check-only")
    for conflicting in ("--model-folder=D:/other", "--model-f\nD:/other", "--matrix-config\nD:/matrix"):
        with pytest.raises(ValueError, match="selected assembly"):
            studio_workflow.command_arguments("direct_existing_nltha", model, conflicting)
    assert studio_workflow.command_arguments("nbc105_input_sync", model, "--state\nSLS") == (
        "--export", str(model), "--state", "SLS",
    )


def test_studio_operation_runtime_includes_benchmark_and_provenance_dependencies(tmp_path):
    from components.shared.workflow_registry import package_numbered_tools

    source = Path(__file__).resolve().parents[1]
    package_numbered_tools(source, tmp_path)
    for path in (
        "tools/verification_studio/ETABS_OpenSees_Verification_Studio_ALL_IN_ONE.py",
        "tools/verification_studio/expanded_benchmarks.py",
        "tools/verify_original_matched_pairs.py",
        "tools/verify_matched_waveforms.py",
        "docs/ground_motions/seismomatch_20261104/matched_component_register.csv",
        "docs/ground_motions/seismomatch_20261104/original_component_register.csv",
    ):
        assert (tmp_path / path).read_bytes() == (source / path).read_bytes()


def test_numbered_window_owners_receive_the_selected_folder(monkeypatch, tmp_path):
    from components.ui import studio_workflow

    parent = Mock()
    owner = Mock()
    launcher = Mock(return_value=SimpleNamespace(launch=owner))
    monkeypatch.setattr(studio_workflow, "import_module", launcher)
    studio_workflow.open_numbered_window(parent, "input_readiness", tmp_path)
    launcher.assert_called_once_with("OpenSees_Workflow_V144")
    owner.assert_called_once_with(parent, tmp_path)
    owner.reset_mock()
    studio_workflow.open_numbered_window(parent, "component_results", tmp_path)
    owner.assert_called_once_with(parent, project=tmp_path)


def test_main_workbench_reopens_the_studio_case(monkeypatch, tmp_path):
    from components.ui import studio_workflow

    launcher = tmp_path / "01.py"
    popen = Mock()
    monkeypatch.setattr(studio_workflow, "_launcher_path", lambda module_id: launcher)
    monkeypatch.setattr(studio_workflow.subprocess, "Popen", popen)
    monkeypatch.setenv("OPENSEES_PROJECT_FOLDER", "previous case")

    studio_workflow.open_numbered_window(None, "main_gui", tmp_path / "current case")

    assert popen.call_args.kwargs["env"]["OPENSEES_PROJECT_FOLDER"] == str(tmp_path / "current case")
    assert studio_workflow.os.environ["OPENSEES_PROJECT_FOLDER"] == "previous case"


def test_linked_view_uses_direct_open_and_keeps_portable_option(monkeypatch):
    module = object.__new__(studio.StudioModule)
    module._view_case = Mock()
    suffix = Mock(return_value=".ospj")
    monkeypatch.setattr(studio.opensees_studio, "case_project_suffix", suffix)
    monkeypatch.setattr(studio.opensees_studio, "native_studio_source", lambda edition: None)

    module._view_linked_case()
    module._view_case.assert_called_once_with("tcl")

    module._view_case.reset_mock()
    suffix.side_effect = FileNotFoundError
    module._view_linked_case()
    module._view_case.assert_called_once_with(None)


def test_direct_open_waits_for_the_selected_case(monkeypatch, tmp_path):
    module = object.__new__(studio.StudioModule)
    module._folder = Mock()
    module._identity = Mock()
    module._status = Mock()
    module._show_case = Mock()
    module._view_linked_case = Mock()
    module._background = lambda label, work, done: done(work())
    case = Mock()
    load = Mock(return_value=case)
    monkeypatch.setattr(studio, "_selected_case", load)

    module._select(tmp_path, open_case_in_studio=True)

    module._show_case.assert_called_once_with(case)
    module._view_linked_case.assert_called_once_with()
    module._view_linked_case.reset_mock()
    load.side_effect = ValueError("No valid assembly")
    module._select(tmp_path, open_case_in_studio=True)
    module._view_linked_case.assert_not_called()


def test_studio_cli_runs_the_canonical_program_and_writes_local_log(tmp_path, monkeypatch):
    from components.ui import studio_workflow

    script = tmp_path / "04_AUDIT_EXPORT_FOLDERS.py"
    script.write_text("import sys\nprint(repr(sys.argv[1:]))\n", encoding="utf-8")
    monkeypatch.setattr(studio_workflow, "runtime_repo_root", lambda file: tmp_path)
    process, log = studio_workflow.start_numbered_command("audit_export_folders", tmp_path, "", tmp_path)
    assert process.wait(timeout=10) == 0
    assert log.parent.name == "audit_export_folders"
    assert log.read_text(encoding="utf-8").strip() == repr([str(tmp_path)])


def test_saved_operation_continuation_matches_all_three_fingerprints(tmp_path):
    import json
    import os
    from dataclasses import replace

    from components.ui import studio_workflow
    from components.ui.opensees_studio_case import StudioCase

    case = StudioCase(tmp_path, tmp_path / "model", tmp_path / "config", None,
                      "a" * 64, "b" * 64, {}, "c" * 64, True)
    command = studio_workflow.remember_operation(
        case, entry="direct_existing_nltha", arguments="--motion-x\nD:/Kobe A.txt\n")
    os.utime(command, (100, 100))
    stage = studio_workflow.remember_operation(case, entry="GRAVITY", stage=True)
    os.utime(stage, (200, 200))
    assert studio_workflow.most_recent_operation(case)["entry"] == "GRAVITY"
    broken = stage.with_name("broken.json")
    broken.write_text("{", encoding="utf-8")
    assert studio_workflow.most_recent_operation(case)["entry"] == "GRAVITY"
    stage_receipt = json.loads(stage.read_bytes())
    stage_receipt["source_edb_sha256"] = "d" * 64
    stage.write_text(json.dumps(stage_receipt), encoding="utf-8")
    restored = studio_workflow.most_recent_operation(case)
    assert restored["entry"] == "direct_existing_nltha"
    assert restored["arguments"] == "--motion-x\nD:/Kobe A.txt\n"
    assert studio_workflow.most_recent_operation(replace(case, config_sha256="e" * 64)) is None


def test_resume_dispatch_reopens_the_original_form_without_running_it():
    from unittest.mock import patch

    from components.ui import studio_workflow

    module = object.__new__(studio.StudioModule)
    module._use_case = lambda callback: callback(case)
    module._open_operation = Mock()
    module._open_analysis = Mock()
    case = Mock()
    with patch.object(studio_workflow, "most_recent_operation",
                      return_value={"entry": "GRAVITY", "stage": True, "arguments": ""}):
        module._continue_workflow()
    module._open_analysis.assert_called_once_with("GRAVITY")
    with patch.object(studio_workflow, "most_recent_operation",
                      return_value={"entry": "audit_export_folders", "stage": False, "arguments": "--hash"}):
        module._continue_workflow()
    module._open_operation.assert_called_once_with("audit_export_folders", arguments="--hash")


def test_pilot_finish_estimate_waits_for_a_transient_sampling_interval():
    from collections import deque
    from datetime import datetime
    from components.ui.opensees_studio_pilot import _finish_estimate

    now = datetime.now().timestamp()
    history = deque(maxlen=5)
    record = dict(status="RUNNING", phase="DYNAMIC", attempt="Attempt_1",
                  accepted_steps=0, prescribed_steps=500)
    assert _finish_estimate(history, record, now - 50, "case") == "Measuring"
    assert _finish_estimate(history, dict(record, accepted_steps=1), now - 45, "case") == "Measuring"
    assert _finish_estimate(history, dict(record, accepted_steps=25), now, "case") != "Measuring"


def test_pilot_eta_retains_enough_samples_with_per_step_progress_receipts():
    from collections import deque
    from time import time

    from components.ui.opensees_studio_pilot import _finish_timestamp

    history = deque(maxlen=5)
    now = time()
    record = dict(status="RUNNING", phase="DYNAMIC", attempt="Trial", prescribed_steps=500,
                  motion=dict(runtime_dt_s=.01))
    for step in range(27):
        estimate = _finish_timestamp(history, dict(record, accepted_steps=step), now - 26 + step, "case")
    assert isinstance(estimate, float)
    substep = dict(record, accepted_steps=26, reached_time_s=.265, retry_analysis_rebuilds=1)
    assert _finish_timestamp(history, substep, now, "case") == "Recovering · ETA pending"


def test_pilot_monitor_labels_distinguish_same_model_and_orientation(tmp_path):
    from components.ui.opensees_studio_pilot import _pilot_run_title

    record = {"building_edge_native_repair_sha256": "a" * 64, "orientation": "YX"}
    control, refined = tmp_path / "control", tmp_path / "refined"
    labels = ((control, "Edge-repaired control"), (refined, "Opening refinement"))
    assert _pilot_run_title(record, control / "compatible" / "5s", labels) == "Edge-repaired control"
    assert _pilot_run_title(record, refined / "compatible" / "5s", labels) == "Opening refinement"
    assert _pilot_run_title(record, tmp_path / "refined_unrelated", labels) == "Export 5 · repaired wall and slab edges"


def test_pilot_finish_estimate_resets_on_pause_and_new_attempt():
    from collections import deque
    from datetime import datetime

    from components.ui.opensees_studio_pilot import _finish_estimate

    history = deque(maxlen=5)
    now = datetime.now().timestamp()
    running = dict(status="RUNNING", phase="DYNAMIC", attempt="Attempt_A", accepted_steps=100, prescribed_steps=200)
    assert _finish_estimate(history, running, now - 35, "case") == "Measuring"
    local = datetime.fromtimestamp(now + 109.).strftime("%H:%M (%b %d)")
    assert _finish_estimate(history, dict(running, accepted_steps=125), now + 1, "case") == local
    assert _finish_estimate(history, dict(running, status="PAUSED_LIVE"), now + 2, "case") == ""
    assert not history
    assert _finish_estimate(history, dict(running, attempt="Attempt_B"), now + 3, "case") == "Measuring"


def test_watch_parent_finds_both_run_groups_and_filters_other_exports(tmp_path):
    import json
    from types import SimpleNamespace

    from components.ui.opensees_studio_pilot import _watched_progress

    case = SimpleNamespace(model_sha256="model", config_sha256="config", source_edb_sha256="edb")
    identity = vars(case)
    for group in ("replay", "confined"):
        for name in ("FVD40_XY", "FVD40_YX", "Modified_010"):
            path = tmp_path / group / name / "Progress.json"
            path.parent.mkdir(parents=True)
            payload = identity if name.startswith("FVD") else dict(identity, model_sha256="different")
            path.write_text(json.dumps(payload), encoding="utf-8")
    results = _watched_progress(tmp_path, case)
    assert {(root.name, name) for root, name, _, _ in results} == {
        (folder, name) for folder in ("replay", "confined") for name in ("FVD40_XY", "FVD40_YX")
    }


def test_watch_export5_pair_finds_both_durations_below_the_profile(tmp_path):
    import json
    from types import SimpleNamespace

    from components.ui.opensees_studio_pilot import _watched_progress

    case = SimpleNamespace(model_sha256="model", config_sha256="config", source_edb_sha256="edb")
    profile = tmp_path / "compatible_confined"
    for duration in ("5s", "40p94s"):
        worker = profile / duration / "FVD40_XY"
        worker.mkdir(parents=True)
        (worker / "Progress.json").write_text(json.dumps(vars(case)), encoding="utf-8")
    assert {row[0] for row in _watched_progress(tmp_path, case)} == {
        profile / "5s", profile / "40p94s",
    }


def test_pause_and_play_only_change_the_selected_pilot_worker(tmp_path, monkeypatch):
    import json
    from types import SimpleNamespace

    from components.ui import opensees_studio_pilot as pilot

    case = SimpleNamespace(model_sha256="model", config_sha256="config", source_edb_sha256="edb")
    monkeypatch.setattr(pilot, "_worker_is_alive", lambda pid: pid == 1)
    active = dict(vars(case), status="RUNNING", pid=1)
    xy, yx = [tmp_path / name for name in ("FVD40_XY", "FVD40_YX")]
    for worker in (xy, yx):
        worker.mkdir()
        (worker / "Progress.json").write_text(json.dumps(active), encoding="utf-8")
    pilot._set_worker_pause(case, tmp_path, xy.name, True)
    pilot._set_worker_pause(case, tmp_path, yx.name, True)
    assert (xy / "PAUSE").is_file()
    assert (yx / "PAUSE").is_file()
    assert not (tmp_path / "PAUSE").exists()
    pilot._set_worker_pause(case, tmp_path, xy.name, False)
    assert not (xy / "PAUSE").exists()
    assert (yx / "PAUSE").is_file()
    (xy / "Progress.json").write_text(json.dumps(dict(active, status="FAILED")), encoding="utf-8")
    with pytest.raises(ValueError, match="live worker"):
        pilot._set_worker_pause(case, tmp_path, xy.name, True)


def test_saving_watch_folders_preserves_model_bound_nltha_settings(tmp_path):
    from types import SimpleNamespace

    from components.ui import opensees_studio_pilot as pilot

    case = SimpleNamespace(root=tmp_path, model_sha256="model", config_sha256="config", source_edb_sha256="edb")
    pilot._save_settings(case, mode=pilot.RC_FULL_LABEL, workers=1, energy_balance=True,
                         rc_replay_line_search=True)
    pilot._save_settings(case, watched=[str(tmp_path / "run")])
    saved = pilot._settings(case)
    assert (saved["mode"], saved["workers"], saved["energy_balance"], saved["rc_replay_line_search"]) == (
        pilot.RC_FULL_LABEL, 1, True, True,
    )
    assert saved["watched"] == [str(tmp_path / "run")]
    assert pilot._settings(SimpleNamespace(**(vars(case) | {"config_sha256": "other"}))) == {}


def test_repaired_pilot_uses_the_executed_layered_wall_assignment(tmp_path):
    import json

    from components.ui.opensees_studio_pilot import _pilot_model_setup, _pilot_run_title

    record = dict(attempt="Attempt_1", model_sha256="model", source_edb_sha256="edb",
                  building_edge_native_repair_sha256="repair")
    attempt = tmp_path / "FVD40_XY" / record["attempt"]
    attempt.mkdir(parents=True)
    (attempt / "Layered_Core_Transfer.json").write_text(
        json.dumps(dict(model_sha256="model", source_edb_sha256="edb", wall_panel_count=3400,
                        confined_boundary_panel_count=1200)), encoding="utf-8")
    assert _pilot_model_setup(tmp_path, "FVD40_XY", record)["Shear walls"] == (
        "3,400 layered shell panels, 1,200 with confined boundaries")
    assert "repaired wall and slab edges" in _pilot_run_title(record, tmp_path)
    assert _pilot_model_setup(tmp_path, "FVD40_XY", dict(record, source_edb_sha256="other"))["Shear walls"] == (
        "Awaiting material assignment")


def test_selected_pilot_shows_active_model_materials(tmp_path):
    import json
    from components.nonlinear_time_history.taylor_uls_pilot import RC_MATERIALS
    from components.ui.opensees_studio_pilot import _pilot_model_setup, _pilot_run_title

    record = dict(attempt="Attempt_123", model_sha256="model", native_opensees="3.8.0",
                  variant="FVD40", coupling_hinge_count=100, wall_corner_transfer_count=100,
                  rc_coupling=dict(frame_detailing_trial=dict(beam_core={"hoop_spacing_mm": 100},
                      column_core=dict(engage_perimeter_bars=True))))
    materials = dict(serialized_model_sha256="model",
                     frame_sections={"BEAM": {"core_model": "Concrete04"}},
                     beam_core_confinement=dict(sections={"BEAM": {}}),
                     column_core_confinement=dict(core_model="Concrete04", sections={"COLUMN": {}}),
                     frame_detailing_trial=record["rc_coupling"]["frame_detailing_trial"],
                     wall_regions=[dict(confinement="UNCONFINED WEB THROUGHOUT")],
                     brace_steel=dict(model="Steel01 corotTruss axial idealization"))
    path = tmp_path / "FVD40_XY" / record["attempt"] / "model" / RC_MATERIALS
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(materials), encoding="utf-8")

    setup = _pilot_model_setup(tmp_path, "FVD40_XY", record)
    assert setup == {
        "Beams": "Confined fiber cores (Concrete04)",
        "Columns": "Confined fiber cores (Concrete04) with crossties",
        "Shear walls": "Nonlinear E-SFI-MVLEM-3D, unconfined web concrete, 100 corner transfers",
        "Coupling beams": "100 shear hinges",
        "Braces": "Steel01 corotTruss axial idealization",
        "Dampers": "40 active Maxwell FVDs",
    }
    assert _pilot_run_title(record, tmp_path) == "Confined beams and columns"
    native = dict(record, retry_profile="WALL479_COUPLED_SFI_3D_ACCEPTED_REPLAY")
    scaled = dict(record, linear_solver_after_replay="PYTHONSPARSE_SUPERLU_ROW_BALANCE")
    assert _pilot_run_title(native, tmp_path) == "Native solver replay"
    assert _pilot_run_title(scaled, tmp_path) == "Equilibrated replay"
    assert _pilot_model_setup(tmp_path, "FVD40_XY", dict(record, model_sha256="different"))["Columns"] == (
        "Awaiting material assignment")


def test_pilot_saved_view_reads_reaction_and_device_previews(tmp_path):
    from components.nonlinear_time_history.taylor_uls_pilot import PILOT_STATE
    from components.ui.opensees_studio_module import _saved_result_rows

    comparison = tmp_path / "Braced_vs_40_FVD_Comparison.csv"
    comparison.write_text("orientation,direction,response,original_braced,active_40_fvd,change_percent\nXY,X,peak_roof_m,1,0.5,-50\n")
    headings, rows, clipped = _saved_result_rows(comparison, PILOT_STATE)
    assert "40 FVDs" in headings
    assert rows == [["XY", "X", "peak_roof_m", "1", "0.5", "-50"]]
    assert not clipped


    reactions = tmp_path / "Physical_32_Reactions.csv"
    reactions.write_text("time_s,support_tag,Fx_kN\n" + "0.25,1,20.5\n" * 300)
    headings, rows, clipped = _saved_result_rows(reactions, PILOT_STATE)
    assert headings == ["time_s", "support_tag", "Fx_kN"]
    assert rows[0] == ["0.25", "1", "20.5"]
    assert len(rows) == 250 and clipped

    devices = tmp_path / "Native_Device_History.csv"
    devices.write_text("time_s,element_tag,signed_force_kN\n0.25,103814,-72.3\n")
    headings, rows, clipped = _saved_result_rows(devices, PILOT_STATE)
    assert headings[-1] == "signed_force_kN"
    assert rows[0] == ["0.25", "103814", "-72.3"]
    assert not clipped

def test_five_second_results_publish_through_shared_model_bound_contract(tmp_path):
    import json
    from types import SimpleNamespace
    from components.nonlinear_time_history.taylor_uls_pilot import (
        FIVE_SECOND_COMPLETE, FIVE_SECOND_METRICS, FIVE_SECOND_STATE, PILOT_RESULT, _publish,
    )
    from components.ui.opensees_studio_module import _saved_result_rows
    from components.ui.opensees_studio_runs import matching_saved_runs, native_run_artifacts

    export = tmp_path / "export"
    export.mkdir()
    case = SimpleNamespace(root=export, model_sha256="a"*64, config_sha256="b"*64, source_edb_sha256="c"*64)
    receipt = tmp_path / PILOT_RESULT
    result = dict(model_sha256=case.model_sha256, config_sha256=case.config_sha256,
                  source_edb_sha256=case.source_edb_sha256, status=FIVE_SECOND_COMPLETE,
                  outputs={FIVE_SECOND_METRICS: "independent fixture"})
    receipt.write_text(json.dumps(result), encoding="utf-8")
    (tmp_path / FIVE_SECOND_METRICS).write_text("endpoint_s,force_kN\n5.0,20\n", encoding="utf-8")
    for _ in range(2):
        _publish(case, tmp_path, {"Newton_010": (receipt, result)}, five_second=True)
    run, = matching_saved_runs(case)
    assert run["state"] == FIVE_SECOND_STATE
    rows = {p.name: p for p in native_run_artifacts(case, run)}
    assert _saved_result_rows(rows[FIVE_SECOND_METRICS], FIVE_SECOND_STATE)[1] == [["5.0", "20"]]
    case.config_sha256 = "d"*64
    assert matching_saved_runs(case) == []


@pytest.mark.parametrize("coupling_pilot", [False, True])
def test_rc_receipt_keeps_research_history_bound_to_its_source(tmp_path, coupling_pilot):
    import json
    from types import SimpleNamespace
    from components.inputs.output_contract import record_gui_analysis_outputs
    from components.ui.opensees_studio_module import _saved_result_rows
    from components.ui.opensees_studio_runs import (
        RC_COUPLING_PILOT_RECEIPT, RC_COUPLING_PILOT_STATE, RC_STARTUP_RECEIPT, RC_STARTUP_STATE, RC_STARTUP_REACTIONS,
        matching_saved_runs, native_run_artifacts,
    )

    export = tmp_path / "export"
    export.mkdir()
    identity = dict(model_sha256="a"*64, config_sha256="b"*64, source_edb_sha256="c"*64)
    case = SimpleNamespace(root=export, **identity)
    state = RC_COUPLING_PILOT_STATE if coupling_pilot else RC_STARTUP_STATE
    receipt = tmp_path / (RC_COUPLING_PILOT_RECEIPT if coupling_pilot else RC_STARTUP_RECEIPT)
    receipt.write_text(json.dumps(identity), encoding="utf-8")
    csv_path = tmp_path / RC_STARTUP_REACTIONS
    csv_path.write_text("time_s,support_tag,Fx_kN\n0.10,32,0.25\n", encoding="utf-8")
    label = "RESEARCH_STARTUP_XY_WITH_A_FULL_HUMAN_READABLE_CASE_LABEL"
    record_gui_analysis_outputs(export, "NLTHA", label, state,
                                model_sha256=case.model_sha256, files=[receipt, csv_path],
                                snapshot=True, status="COMPLETED_SOLVER_ONLY")
    entry, = matching_saved_runs(case)
    assert entry["case_label"] == label
    assert len(entry["case_id"]) <= 48
    files = {artifact.name: artifact for artifact in native_run_artifacts(case, entry)}
    assert _saved_result_rows(files[RC_STARTUP_REACTIONS], state)[1] == [["0.10", "32", "0.25"]]
    case.config_sha256 = "d"*64
    assert matching_saved_runs(case) == []


def test_kobe_play_recovers_only_selected_failed_direction(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from components.ui import opensees_studio_pilot as pilot

    workbook = tmp_path / "Original sizing.xlsx"
    demand = tmp_path / "Archived demand.json"
    for path in (workbook, demand):
        path.touch()
    monkeypatch.setattr(pilot, "time_ns", lambda: 123)
    root = tmp_path / "Old case"
    record = dict(attempt="Attempt_12", status="FAILED", reached_time_s=2.39, recovery_workbook=str(workbook),
                  rc_full_record=True, energy_balance_recording=True, rc_coupling={"input_file": str(demand)})
    target, command = pilot._recovery_command(SimpleNamespace(root=tmp_path / "Export"), root, "FVD40_YX", record,
                                              "", line_search=True)
    assert target == tmp_path / "KobeRecovery_FVD40_YX_123"
    assert command[command.index("--recover-case") + 1] == "FVD40_YX"
    assert command[command.index("--replay-attempt") + 1] == "Attempt_12"
    assert command[command.index("--rc-replay-prefix") + 1] == str(root)
    assert {"--rc-full-record", "--energy-balance", "--rc-replay-line-search"}.issubset(command)
    for incompatible in ({"status": "RUNNING"}, {"retry_profile": "UNREGISTERED_DOMAIN"}, {"reached_time_s": 0.}):
        with pytest.raises(ValueError, match="accepted transient steps"):
            pilot._recovery_command(SimpleNamespace(root=tmp_path / "Export"), root, "FVD40_YX",
                                    dict(record, **incompatible), "", line_search=True)


def test_pilot_time_left_and_overall_summary_use_the_same_estimate():
    from datetime import datetime

    from components.ui.opensees_studio_pilot import _overall_summary, _time_left

    now = datetime(2026, 12, 17, 10, 0, 0).timestamp()
    assert _time_left(now + 45, now) == "45 s"
    assert _time_left(now + 125, now) == "2 min 05 s"
    assert _time_left(now + 3 * 3600 + 7 * 60, now) == "3 h 07 min"
    assert _time_left(now - 5, now) == "0 s"
    assert _time_left("Measuring", now) == "Measuring"
    assert _overall_summary([], now) == ""
    both = _overall_summary([(0.4, now + 600), (0.2, now + 3600)], now)
    assert "2 live workers" in both and "mean 30.0%" in both and "about 1 h 00 min left" in both
    assert "still being measured" in _overall_summary([(0.4, now + 600), (None, "Measuring")], now)
    assert "1 live worker " in _overall_summary([(None, "Measuring")], now) + " "


def test_main_gui_offers_the_shared_outrigger_and_pilot_forms():
    import inspect

    from components.ui import application, opensees_studio_module as module
    from components.ui.opensees_studio_outrigger import ACTION as outrigger
    from components.ui.opensees_studio_pilot import PILOT_ACTION

    source = inspect.getsource(application)
    assert "_open_linked_studio_stage" in source and '"OUTRIGGER_LAYOUT"' in source
    assert outrigger == "OUTRIGGER_LAYOUT"
    assert "--stage" in inspect.getsource(module.main) and PILOT_ACTION
