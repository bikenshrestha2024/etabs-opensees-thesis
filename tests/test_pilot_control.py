"""Live worker controls and interruption reporting, without a solver."""
import json
import subprocess
import sys
from unittest.mock import Mock

import pytest

from components.nonlinear_time_history import pilot_control as pc


def test_disabled():
    with pc.PilotControl(None) as worker:
        worker.boundary("STEP", time_s=1)
        worker.finish("COMPLETED")
    assert pc.read_status(None) == {}


@pytest.mark.parametrize("stage", ["CASE", "STEP"])
def test_pause_at_accepted_boundary(tmp_path, monkeypatch, stage):
    stream = Mock()
    with pc.PilotControl(tmp_path, layout="M1") as worker:
        saved = pc.read_status(tmp_path)
        assert saved["status"] == "RUNNING"
        assert saved["layout"] == "M1"
        rid = saved["run_id"]
        with pytest.raises(ValueError):
            pc.request_pause(tmp_path, run_id="other")
        assert pc.request_pause(tmp_path, run_id=rid)["pause_requested"]
        assert pc.read_status(tmp_path)["status"] == "RUNNING"

        def resume(_seconds):
            status = pc.read_status(tmp_path)
            assert status["status"] == "PAUSED_LIVE"
            assert status["time_s"] == 1.25
            assert status["stage"] == stage
            stream.flush.assert_called_once()
            assert not pc.request_pause(tmp_path, False, run_id=rid)["pause_requested"]

        monkeypatch.setattr(pc.time, "sleep", resume)
        worker.boundary(stage, streams=[stream], time_s=1.25)
        assert pc.read_status(tmp_path)["status"] == "RUNNING"
        stream.flush.assert_called_once()
        worker.finish("COMPLETED", steps=7)
    assert pc.read_status(tmp_path)["steps"] == 7
    assert pc.read_status(tmp_path)["status"] == "COMPLETED"
    with pytest.raises(ValueError):
        pc.request_pause(tmp_path, False, run_id=rid)


def test_interruption_preserves_latest_progress(tmp_path):
    with pytest.raises(KeyboardInterrupt):
        with pc.PilotControl(tmp_path) as worker:
            with pytest.raises(FileExistsError):
                with pc.PilotControl(tmp_path):
                    pass
            worker.boundary("STEP", time_s=1)
            worker.boundary("STEP", time_s=2)
            raise KeyboardInterrupt
    saved = pc.read_status(tmp_path)
    assert (saved["status"], saved["time_s"]) == ("INTERRUPTED", 2)


def test_abrupt_exit_cannot_resume(tmp_path):
    code = ("from components.nonlinear_time_history.pilot_control import PilotControl; "
            "import os, sys; worker = PilotControl(sys.argv[1]); worker.__enter__(); os._exit(9)")
    assert subprocess.run([sys.executable, "-c", code, str(tmp_path)]).returncode == 9
    progress = tmp_path / "Progress.json"
    assert json.loads(progress.read_text())["status"] == "RUNNING"
    assert pc.read_status(tmp_path)["status"] == "INTERRUPTED"
    with pytest.raises(ValueError):
        pc.request_pause(tmp_path, False)
    with pytest.raises(FileExistsError):
        with pc.PilotControl(tmp_path):
            pass


def test_existing_marker_is_preserved(tmp_path):
    marker = tmp_path / "PAUSE"
    marker.write_text("legacy")
    with pytest.raises(FileExistsError):
        with pc.PilotControl(tmp_path):
            pass
    assert marker.read_text() == "legacy"
