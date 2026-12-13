"""Exercise the Studio workbench's case-bound navigation without a GUI display."""
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from components.inputs.output_contract import create_case_run
from components.ui import opensees_studio_module as studio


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
    case = SimpleNamespace(root=tmp_path, can_launch_analyses=True)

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


def test_studio_cli_runs_the_canonical_program_and_writes_local_log(tmp_path, monkeypatch):
    from components.ui import studio_workflow

    script = tmp_path / "04_AUDIT_EXPORT_FOLDERS.py"
    script.write_text("import sys\nprint(repr(sys.argv[1:]))\n", encoding="utf-8")
    monkeypatch.setattr(studio_workflow, "runtime_repo_root", lambda file: tmp_path)
    process, log = studio_workflow.start_numbered_command("audit_export_folders", tmp_path, "", tmp_path)
    assert process.wait(timeout=10) == 0
    assert log.parent.name == "audit_export_folders"
    assert log.read_text(encoding="utf-8").strip() == repr([str(tmp_path)])


@pytest.mark.parametrize("option", ["--etabs-fallback", "--etabs", "--et", "--etabs-fall=true"])
def test_studio_sync_refuses_live_etabs_even_with_argparse_abbreviation(tmp_path, option):
    with pytest.raises(ValueError, match="ETABS"):
        studio.studio_workflow.command_arguments("nbc105_input_sync", tmp_path, option)


def test_import_is_separate_from_converted_model_operations(monkeypatch, tmp_path):
    workflow = studio.studio_workflow
    spawn = Mock()
    monkeypatch.setattr(workflow.subprocess, "Popen", spawn)
    with pytest.raises(ValueError, match="Import"):
        workflow.open_numbered_window(None, "main_gui", tmp_path)
    spawn.assert_not_called()
    workflow.open_numbered_window(None, "main_gui", None)
    spawn.assert_called_once()


@pytest.mark.parametrize("stage", tuple(studio._STAGES))
@pytest.mark.parametrize("edition,suffix", [("openseespy", ".osmodel"), ("tcl", ".ospj")])
def test_each_stage_hands_verified_model_to_both_studios(monkeypatch, tmp_path, stage, edition, suffix):
    import json
    from components.ui.opensees_studio_case import CONFIG, MODEL
    from hashlib import sha256

    (tmp_path / CONFIG).write_bytes(b"{}")
    payload = {
        "config_sha256": sha256(b"{}").hexdigest(),
        "nodes": {"1": [0, 0, 0], "2": [1, 0, 0]},
        "frames": [{"category": "BEAM", "nodes": [1, 2],
                    "properties": {"A": .48, "Iy": .0256, "Iz": .0144, "J": .031}}],
        "shells": [], "supports": {"1": [1] * 6},
    }
    model = tmp_path / MODEL
    model.write_text(json.dumps(payload), encoding="utf-8")
    controller = object.__new__(studio.StudioModule)
    controller.case = studio.load_case(tmp_path)
    controller._background = lambda label, work, ready: ready(work())
    controller._start_studio = Mock()
    choose = Mock(return_value=suffix)
    monkeypatch.setattr(studio.opensees_studio, "case_project_suffix", choose)
    controller._view_case(edition, review_stage=stage)
    choose.assert_called_once_with(edition)
    project = controller._start_studio.call_args.args[0]
    controller._start_studio.assert_called_once_with(project, edition=edition)
    assert project.suffix == suffix
    trace = json.loads(project.with_suffix(".materials.json").read_text(encoding="utf-8"))
    assert trace["review_stage"] == stage
    assert trace["model_sha256"] == controller.case.model_sha256
    assert trace["config_sha256"] == controller.case.config_sha256
    assert trace["scope"] == "MATERIAL_AND_GEOMETRY_REVIEW_COPY"
    data = json.loads(project.read_text(encoding="utf-8"))
    assert stage in (data["meta"]["name"] if edition == "openseespy" else data["title"])
    assert (data["analyses"] if edition == "openseespy" else data["cases"]) == []
    model.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    with pytest.raises(ValueError, match="changed"):
        controller._view_case(edition, review_stage=stage)
    controller._start_studio.assert_called_once()


@pytest.mark.parametrize("edition", ["openseespy", "tcl"])
def test_numbered_review_keeps_operation_separate_from_execution(edition):
    controller = object.__new__(studio.StudioModule)
    controller._view_case = Mock()
    controller.case = object()
    for key, route in studio.studio_workflow.ROUTES.items():
        controller._review_operation(key, edition)
        if key == "main_gui":
            controller._view_case.assert_not_called()
        else:
            stage = route.entry if route.kind == "stage" else route.title
            controller._view_case.assert_called_once_with(edition, review_stage=stage)
        controller._view_case.reset_mock()
    controller.case = None
    controller._status = Mock()
    controller._review_operation("gravity", edition)
    controller._view_case.assert_not_called()


def test_main_review_waits_for_selection_before_handoff(monkeypatch, tmp_path):
    controller = object.__new__(studio.StudioModule)
    controller._folder = Mock()
    controller._identity = Mock()
    controller._status = Mock()
    controller._background = lambda label, work, ready: ready(work())
    controller._show_case = Mock()
    controller._view_case = Mock()
    monkeypatch.setattr(studio, "existing_export_root", lambda folder: folder)
    controller._select(tmp_path, review_edition="tcl", review_stage="5. Nonlinear")
    controller._view_case.assert_not_called()
    case = object()
    monkeypatch.setattr(studio, "_selected_case", lambda folder, sha: case)
    controller._select(tmp_path, review_edition="tcl", review_stage="5. Nonlinear")
    controller._show_case.assert_called_once_with(case)
    controller._view_case.assert_called_once_with("tcl", review_stage="5. Nonlinear")
