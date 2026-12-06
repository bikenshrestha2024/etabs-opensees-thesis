"""Timing regression at the native-process boundary of core analysis workers."""

from io import StringIO
import json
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
