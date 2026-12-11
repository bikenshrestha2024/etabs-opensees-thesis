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
