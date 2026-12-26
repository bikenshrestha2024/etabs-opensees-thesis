"""Exercise both launch buttons without a display, solver or Studio."""

import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from components.nbc105 import p28_review
from components.ui import p28_panel


@pytest.fixture
def panel(tmp_path, monkeypatch):
    tk = pytest.importorskip("tkinter")
    from tkinter import messagebox, ttk

    buttons = {}

    def button(parent, **options):
        widget = Mock()
        widget.configure.side_effect = options.update
        buttons[options["text"]] = options
        return widget

    for kind in ("Frame", "Label", "LabelFrame"):
        monkeypatch.setattr(ttk, kind, Mock())
    monkeypatch.setattr(ttk, "Button", button)
    monkeypatch.setattr(tk, "StringVar", Mock())
    monkeypatch.setattr(messagebox, "showerror", Mock())
    monkeypatch.setattr(p28_panel, "_check_case", Mock())
    monkeypatch.setattr(p28_panel.webbrowser, "open", Mock())
    monkeypatch.setattr(p28_panel.tempfile, "mkdtemp", lambda **kw: str(tmp_path))
    run = Mock()
    run.return_value.poll.return_value = None
    monkeypatch.setattr(p28_panel.subprocess, "Popen", run)
    report = tmp_path / "index.html"
    report.touch()
    monkeypatch.setattr(p28_review, "page", Mock(return_value=report))
    joint = SimpleNamespace(page=Mock(return_value=report))
    monkeypatch.setitem(sys.modules, "components.nbc105.p28_joint_report", joint)
    case = SimpleNamespace(root=tmp_path / "M5", model_sha256="abc")
    window = Mock()
    p28_panel.show(window, case)
    return SimpleNamespace(
        buttons=buttons,
        case=case,
        window=window,
        run=run,
        joint=joint,
        error=messagebox.showerror,
        report=report,
    )


def test_saved_joint_link_checks_selected_layout_and_never_runs(panel):
    assert next(iter(panel.buttons)) == "Ribs & connectors"
    open_report = panel.buttons["Ribs & connectors"]["command"]
    open_report()
    panel.joint.page.assert_called_once_with(panel.case)
    panel.joint.page.return_value = None
    open_report()
    p28_panel.webbrowser.open.assert_called_once_with(panel.report.as_uri())
    panel.error.assert_called_once()
    panel.run.assert_not_called()


def test_joint_requires_completed_baseline(panel):
    p28_review.page.return_value = None
    panel.buttons["Run joint study"]["command"]()
    panel.run.assert_not_called()
    assert "baseline" in panel.error.call_args.args[1]


@pytest.mark.parametrize("joint", [True, False])
def test_linear_queues_share_stop_log_and_interlock(panel, joint):
    base = panel.buttons["Run M0–M6 baseline"]
    study = panel.buttons["Run joint study"]
    stop = panel.buttons["Stop after current jobs"]
    target = study if joint else base
    target["command"]()
    module = "p28_joint_report" if joint else "p28_pipeline"
    args = panel.run.call_args.args[0]
    assert args[-5:-1] == [
        "-m",
        "components.nbc105." + module,
        str(panel.case.root.parent),
        "--stop",
    ]
    assert base["state"] == study["state"] == "disabled"
    assert stop["state"] == panel.buttons["Open log"]["state"] == "normal"
    stop["command"]()
    assert Path(args[-1]).is_file()
    panel.run.return_value.poll.return_value = 1
    panel.window.after.call_args.args[1]()
    assert base["state"] == study["state"] == "normal"
    assert stop["state"] == "disabled"


def test_detail_queue_checks_joint_then_honours_stop(panel):
    panel.joint.page.return_value = None
    button = panel.buttons["Check detailing"]
    button["command"]()
    panel.run.assert_not_called()
    panel.joint.page.return_value = panel.report
    button["command"]()
    args = panel.run.call_args.args[0]
    assert args[-4] == "components.nbc105.p28_detail_report"
    assert button["state"] == panel.buttons["Run joint study"]["state"] == "disabled"
    panel.buttons["Stop after current jobs"]["command"]()
    assert Path(args[-1]).is_file()


def test_chs_levels_and_stop(panel, monkeypatch):
    from tkinter import simpledialog

    detail = SimpleNamespace(page=Mock(return_value=panel.report))
    monkeypatch.setattr("components.nbc105.p28_detail_report.page", detail.page)
    ask = Mock(side_effect=[None, "25,25", "25,11"])
    monkeypatch.setattr(simpledialog, "askstring", ask)
    move = panel.buttons["Set beam levels and run…"]
    move["command"]()
    move["command"]()
    panel.run.assert_not_called()
    panel.error.assert_called_once()
    move["command"]()
    args = panel.run.call_args.args[0]
    assert args[-7:-1] == [
        "components.nbc105.p28_move_report",
        str(panel.case.root.parent),
        "--levels",
        "11",
        "25",
        "--stop",
    ]
    assert panel.buttons["Run joint study"]["state"] == move["state"] == "disabled"
    panel.buttons["Stop after current jobs"]["command"]()
    assert Path(args[-1]).exists()


def test_current_r84_open_is_read_only_and_checks_identity(panel, tmp_path):
    from components.nbc105.p28_r84_review import LINEAR_FOLDER

    study = tmp_path / "Common480_SHS350x16_R84x15_P28"
    case = SimpleNamespace(root=study / "M5", model_sha256="abc", config_sha256="cfg")
    folder = study / "Linear_review" / LINEAR_FOLDER
    folder.mkdir(parents=True)
    report = folder / "Review.html"
    report.touch()
    from unittest.mock import patch

    from components.nbc105 import chs457_report

    panel.buttons.clear()
    with patch.object(chs457_report, "page", return_value=panel.report) as detail:
        p28_panel.show(panel.window, case)
    assert set(panel.buttons) == {
        "R84 linear review",
        "CHS 323.9 · R90, R84 & Revit",
        "Results, connection checks and R84 histories",
        "Detail trials",
        "M45 · Common bars by storey",
        "M60 wall trial · both Studios & Revit",
        "M5 · Studio Py",
        "M5 · Studio Tcl",
        "Revit IFC",
    }
    panel.buttons["Detail trials"]["command"]()
    detail.assert_called_once_with(case)
    panel.error.assert_called_once()
    p28_panel.webbrowser.open.assert_not_called()
    panel.error.reset_mock()
    panel.report.write_text('<section id="details"></section>')
    panel.buttons["Detail trials"]["command"]()
    p28_panel.webbrowser.open.assert_called_once_with(panel.report.as_uri() + "#details")
    p28_panel.webbrowser.open.reset_mock()
    panel.report.write_text('<section id="m45-bars"></section>')
    panel.buttons["M45 · Common bars by storey"]["command"]()
    p28_panel.webbrowser.open.assert_called_once_with(panel.report.as_uri() + "#m45-bars")
    p28_panel.webbrowser.open.reset_mock()
    panel.report.write_text('<section id="rerun"></section>')
    panel.buttons["M60 wall trial · both Studios & Revit"]["command"]()
    p28_panel.webbrowser.open.assert_called_once_with(panel.report.as_uri() + "#rerun")
    p28_panel.webbrowser.open.reset_mock()
    link = panel.buttons["R84 linear review"]["command"]
    source = folder / "Sources.csv"
    source.write_text("layout,model,config\nM5,abc,wrong\n")
    link()
    panel.error.assert_called_once()
    p28_panel.webbrowser.open.assert_not_called()
    source.write_text("layout,model,config\nM5,abc,cfg\n")
    link()
    p28_panel.webbrowser.open.assert_called_once_with(report.as_uri())
    panel.run.assert_not_called()
