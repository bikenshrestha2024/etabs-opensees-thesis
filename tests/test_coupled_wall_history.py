"""Tests for the local W42 source-weight and response contracts."""
import json
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from components.nonlinear_time_history import coupled_wall_history as wall


def test_panel_weight_is_counted_once_even_at_a_shared_pier_connection():
    props = dict(thickness=.6, weight=25.)
    panels = [
        dict(area=3., nodes=[1, 2, 3, 4], properties=props),
        dict(area=2., nodes=[2, 5, 6, 3], properties=props),
    ]
    weights = wall._nodal_weights(panels)
    assert sum(weights.values()) == pytest.approx(75.)
    assert weights[2] == weights[3] == pytest.approx(18.75)
    assert weights[1] == weights[4] == pytest.approx(11.25)
    assert weights[5] == weights[6] == pytest.approx(7.50)


@pytest.mark.parametrize("area,nodes", [(0., [1, 2, 3, 4]), (2., [1, 2, 2, 4])])
def test_invalid_source_panel_cannot_supply_mass(area, nodes):
    panel = dict(area=area, nodes=nodes, properties=dict(thickness=.6, weight=25.))
    with pytest.raises(ValueError, match="positive source wall weight"):
        wall._nodal_weights([panel])


def test_wall_results_are_hash_bound_and_identical_publications_are_reused(tmp_path):
    from components.ui.opensees_studio_module import _saved_result_rows
    from components.ui.opensees_studio_runs import matching_saved_runs, native_run_artifacts

    case = SimpleNamespace(root=tmp_path / "export", model_sha256="a" * 64,
                           config_sha256="b" * 64, source_edb_sha256="c" * 64)
    case.root.mkdir()
    receipt = {key: getattr(case, key) for key in ("model_sha256", "config_sha256", "source_edb_sha256")}
    (tmp_path / wall.RECEIPT).write_text(json.dumps(receipt), encoding="utf-8")
    (tmp_path / wall.METRICS).write_text("orientation,reached_time_s\nXY,40.94\n", encoding="utf-8")
    (tmp_path / wall.HISTORY).write_text("time_s,ground_X_m_s2\n0,0\n", encoding="utf-8")
    initial = wall._publish(case, tmp_path, "BEAM", "XY", 40.94, .005)
    assert wall._publish(case, tmp_path, "BEAM", "XY", 40.94, .005) == initial
    run, = matching_saved_runs(case)
    paths = {path.name: path for path in native_run_artifacts(case, run)}
    assert _saved_result_rows(paths[wall.METRICS], wall.STATE)[1] == [["XY", "40.94"]]
    case.config_sha256 = "d" * 64
    assert matching_saved_runs(case) == []


@pytest.mark.parametrize("edition", ["openseespy", "tcl"])
def test_studio_wall_actions_use_the_converter_controls(monkeypatch, tmp_path, edition):
    from components.ui import opensees_studio_module as studio
    from components.ui import opensees_studio_native as native

    case = SimpleNamespace(root=tmp_path, model_sha256="a" * 64, config_sha256="b" * 64,
                           source_edb_sha256="c" * 64, can_launch_analyses=True)
    monkeypatch.setitem(sys.modules, "PySide6.QtWidgets", SimpleNamespace(QMessageBox=Mock()))
    monkeypatch.setattr(native, "load_case", lambda _: case)
    launch = Mock()
    monkeypatch.setattr(native.subprocess, "Popen", launch)
    assert native._ANALYSIS_ACTIONS[wall.ACTION] == wall.LABEL
    native._open_gui_stage(Mock(), case, Mock(current=lambda: True), wall.ACTION, edition=edition)
    assert launch.call_args.args[0][-4:] == ["--model-sha256", case.model_sha256, "--stage", wall.ACTION]
    control = Mock()
    monkeypatch.setattr(studio, "_open_wall_diagnostic", control)
    parent = Mock()
    studio._launch_analysis(parent, case, wall.ACTION)
    control.assert_called_once_with(parent, case)
