"""Timing regression at the native-process boundary of core analysis workers."""

from io import StringIO
import json
from pathlib import Path
import queue
from types import SimpleNamespace
from unittest.mock import patch

import pytest


def _timing_rows(output):
    log = output / "00_PROCESSING_METADATA" / "Processing_Timings_V130.jsonl"
    assert log.is_file()
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]


def test_linear_runner_records_a_preflight_failure(tmp_path):
    from components.linear_time_history.runner_and_gui import _run_analysis

    with pytest.raises(RuntimeError, match="Execution is OFF"):
        _run_analysis({"gravity_profile": "SEISMIC_SOURCE", "output_dir": str(tmp_path)})
    row, = _timing_rows(tmp_path)
    assert row["stage"] == "Linear time history"
    assert row["status"] == "failed"
    assert row["elapsed_seconds"] >= 0


@pytest.mark.parametrize("canonical", [True, False], ids=["run", "flat"])
@pytest.mark.parametrize("method", ["linear", "nonlinear"])
def test_history_report_save_failure_preserves_workbook_and_accepted_history(tmp_path, monkeypatch, canonical, method):
    pytest.importorskip("openseespy.opensees")
    from matplotlib.figure import Figure
    from openpyxl import Workbook, load_workbook
    from zipfile import ZipFile

    from components.inputs.output_contract import create_case_run
    from components.model import load_case_purpose, support_case_contract
    from components.shared import eigen_solver
    from components.ui.history_review_tools import export_review_zip, saved_history_workbook

    if method == "linear":
        from components.linear_time_history import runner_and_gui as runner
        stage, version = "LTHA", "V115"
    else:
        from components.nonlinear_time_history import runner_and_gui as runner
        stage, version = "NLTHA", "V116"
        monkeypatch.setattr(runner, "_require_nonlinear_readiness", lambda config: {"path": "synthetic fixture"})
    stem = f"NBC105_{method.title()}_Time_History"

    model = tmp_path / "elastic_fixture.py"
    model.write_text(
        "import openseespy.opensees as ops\n"
        "ops.wipe()\n"
        "ops.model('basic', '-ndm', 3, '-ndf', 6)\n"
        "ops.node(1, 0., 0., 0.)\n"
        "ops.node(2, 0., 0., 3.)\n"
        "ops.fix(1, 1, 1, 1, 1, 1, 1)\n"
        "ops.fix(2, 0, 0, 1, 1, 1, 1)\n"
        "ops.mass(2, 1., 1., 0., 0., 0., 0.)\n"
        "ops.uniaxialMaterial('Elastic', 1, 100.)\n"
        "ops.element('twoNodeLink', 1, 1, 2, '-mat', 1, 1, '-dir', 1, 2,"
        " '-orient', 1., 0., 0., 0., 1., 0.)\n",
        encoding="utf-8",
    )
    motions = [{"pair_id": "Fixture", "x": [0., .01, -.01, 0.], "dt_x": .01,
                "scale": 1., "units": "g", "mode": "X_ONLY"}]
    stories = [{"story_number": 1, "story_name": "Roof", "node": 2, "elevation": 3., "height": 3.}]
    monkeypatch.setattr(runner, "_read_inputs", lambda config: (motions, stories))
    # The one-support fixture has no private project provenance.
    monkeypatch.setattr(load_case_purpose, "require_seismic_build_report", lambda report: None)
    monkeypatch.setattr(support_case_contract, "solver_reaction_support_tags", lambda report, case: [1])
    monkeypatch.setattr(eigen_solver, "solve_eigen", lambda ops, modes: ops.eigen("-fullGenLapack", modes))
    if method == "nonlinear":
        monkeypatch.setattr(Figure, "savefig", lambda *args, **kwargs: None)
    monkeypatch.setattr(runner.sys, "path", runner.sys.path.copy())
    for name in ("OPENSEES_GRAVITY_PROFILE", "OPENSEES_SUPPORT_CASE",
                 "OPENSEES_SEISMIC_MASS_POLICY", "OPENSEES_LIMIT_STATE"):
        monkeypatch.setenv(name, "")

    run = (create_case_run(tmp_path, stage, "Fixture", state="ULS", run_layout="STATE_RUN")
           if canonical else tmp_path / "flat")
    output = run / "02_RESULTS" if canonical else run
    workbook_dir = run / "03_EXCEL" if canonical else output
    workbook_dir.mkdir(parents=True, exist_ok=True)
    workbook = workbook_dir / f"{stem}_{version}.xlsx"
    prior = Workbook()
    prior.active["A1"] = "prior report"
    prior.save(workbook)
    prior_bytes = workbook.read_bytes()
    if canonical:
        # A CLI configuration can name the current results directory as '.'.
        monkeypatch.chdir(output)
    config = {
        f"execute_{method}_time_history": True, "gravity_profile": "SEISMIC_SOURCE",
        "output_dir": "." if canonical else str(output),
        "model_script": str(model), "motion_mode": "X_ONLY_SCREENING", "limit_state": "ULS",
        "torsion_sensitive": False, "T1_x_s": 1., "Tn_x_s": .1, "T1_y_s": 1., "Tn_y_s": .1,
        "damping_period_1_s": .5, "damping_period_2_s": 1., "damping_ratio_percent": 2., "modes_to_check": 1,
    }
    if method == "nonlinear":
        config["rayleigh_scope"] = "GLOBAL_LEGACY"

    def interrupt_save(_workbook, path):
        Path(path).write_bytes(b"incomplete workbook")
        raise OSError("simulated interrupted Excel save")

    with monkeypatch.context() as failures:
        failures.setattr(Workbook, "save", interrupt_save)
        runner._run_analysis(config)

    summary_path = output / f"{stem}_Summary_{version}.json"
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    record, = summary["records"]
    assert record["history_completion_gate"]["accepted_states"] == 3
    assert "simulated interrupted Excel save" in summary["output_warnings"][0]
    with pytest.raises(ValueError, match="Excel report for this summary was not published"):
        saved_history_workbook(summary_path)
    history = Path(record["history_csv"])
    history_bytes = history.read_bytes()
    assert workbook.read_bytes() == prior_bytes
    if canonical:
        assert not (output / workbook.name).exists()

    runner._run_analysis(config)
    assert history.read_bytes() == history_bytes
    published = json.loads(summary_path.read_text(encoding="utf-8"))
    assert "output_warnings" not in published
    assert saved_history_workbook(summary_path) == workbook
    with workbook.open("rb") as stream:
        verified = load_workbook(stream, read_only=True)
        try:
            assert verified.sheetnames == ["Case Summary", "NBC Aggregation", "Method and checks", "Hist1_X_ONLY"]
            assert verified["Case Summary"]["A2"].value == "Fixture_X_ONLY"
        finally:
            verified.close()
    archive_path, manifest = export_review_zip(output, method)
    matching = [row for row in manifest["files"] if row["path"].endswith(workbook.name)]
    entry, = matching
    assert entry["path"] == workbook.relative_to(run).as_posix()
    assert entry["sha256"] == published["workbook_publication"]["sha256"]
    with ZipFile(archive_path) as archive:
        assert archive.read(entry["archive_path"]) == workbook.read_bytes()
        if method == "linear":
            figures = run / "04_FIGURES" if canonical else output
            figure_names = (f"{stem}_{version}.png", f"{stem}_Roof_UX_Histories_{version}.png")
            for name in figure_names:
                figure = figures / name
                raw = figure.read_bytes()
                assert raw.startswith(b"\x89PNG\r\n\x1a\n")
                if canonical:
                    assert not (output / name).exists()
                figure_entry, = (row for row in manifest["files"] if row["path"].endswith("/" + name)
                                 or row["path"] == name)
                assert figure_entry["path"] == figure.relative_to(run).as_posix()
                assert archive.read(figure_entry["archive_path"]) == raw
    assert not list(run.rglob("*.xlsx.tmp"))
    workbook.write_bytes(prior_bytes)
    with pytest.raises(ValueError, match="does not match the workbook published for this summary"):
        saved_history_workbook(summary_path)


@pytest.mark.parametrize("method", ["linear", "nonlinear"])
def test_history_parent_records_terminated_native_process_as_cancelled(method, tmp_path):
    from components.linear_time_history.runner_and_gui import LinearTimeHistoryGUI
    from components.nonlinear_time_history.runner_and_gui import NonlinearTimeHistoryGUI

    app = LinearTimeHistoryGUI if method == "linear" else NonlinearTimeHistoryGUI
    config = tmp_path / "launch.json"
    config.write_text(json.dumps({"output_dir": str(tmp_path)}), encoding="utf-8")
    gui = SimpleNamespace(
        case_board={"cancelled": True},
        win=SimpleNamespace(after=lambda *args: None),
        _append_log=lambda line: None,
        _log_queue=queue.Queue(),
        running=True,
    )
    process = SimpleNamespace(stdout=StringIO("starting native solver\n"), wait=lambda: -15,
                              poll=lambda: -15)
    with patch("subprocess.Popen", return_value=process):
        app._worker(gui, "opensees-python", config)
    row, = _timing_rows(tmp_path)
    assert row["stage"] == f"{method.capitalize()} time-history process"
    assert row["status"] == "cancelled"
    assert row["elapsed_seconds"] >= 0
    assert gui.running is False


def test_gravity_worker_marks_native_nonzero_exit_failed(tmp_path):
    from components.gravity.gui_and_reports import GravityAnalysisGUI

    callbacks = []
    gui = SimpleNamespace(win=SimpleNamespace(after=lambda *args: callbacks.append(args)))
    process = SimpleNamespace(stdout="starting native solver", stderr="nonconvergence", returncode=2)
    with patch("subprocess.run", return_value=process):
        GravityAnalysisGUI._worker(gui, "opensees-python", tmp_path / "runner.py",
                                   tmp_path / "results.json", tmp_path / "solver.log",
                                   tmp_path, "GRAVITY_1.0D_1.0L")
    row, = _timing_rows(tmp_path)
    assert row["stage"] == "Gravity solver process"
    assert row["status"] == "failed"
    assert row["elapsed_seconds"] >= 0
    assert len(callbacks) == 1
