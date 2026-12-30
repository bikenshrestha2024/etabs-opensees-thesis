"""Isolated dispatch checks. [REF docs/source/tests/test_brace21.py.md]"""
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "docs/validation/20261230_OUTRIGGER_BEAMS"))
import brace21 as trial


@pytest.fixture
def output(tmp_path):
    (tmp_path / trial.BASE / "Nonlinear").mkdir(parents=True)
    hold = tmp_path / "Study42/Trials/PAUSE_STARTS"
    hold.parent.mkdir(parents=True)
    hold.write_text("preserve")
    return tmp_path


def test_hold_and_duplicate_guards(output):
    base = output / trial.BASE
    hold = output / "Study42/Trials/PAUSE_STARTS"
    trial.guard(output)
    (base / "PAUSE_STARTS").touch()
    with pytest.raises(ValueError, match="B21 new starts"):
        trial.guard(output)
    (base / "PAUSE_STARTS").unlink()
    (base / "Nonlinear/Runs" / trial.JOB).mkdir(parents=True)
    with pytest.raises(ValueError, match="already exists"):
        trial.guard(output)
    assert hold.read_text() == "preserve"
    hold.unlink()
    with pytest.raises(ValueError, match="L5R40"):
        trial.guard(output)


def test_resources_must_be_consecutive(output, monkeypatch):
    def measure(value):
        return dict(ram=value, commit=8, disk=100)
    samples = iter([measure(6.2), measure(6.), measure(6.9), dict(measure(7.), commit=6.9),
                    measure(6.4), measure(6.5), measure(6.6)])
    pauses = []
    monkeypatch.setattr(trial.runner, "free", lambda: next(samples))
    monkeypatch.setattr(trial.time, "sleep", pauses.append)
    monkeypatch.setattr(trial.shutil, "disk_usage", lambda _: type("Room", (), {"free": 100 * 2**30}))
    trial.wait_free(output, "modal", trial.MODAL)
    record = trial.read(output / trial.BASE / "Progress.json")
    assert record["samples"] == 3 and record["available"]["ram"] == 6.6
    assert pauses == [15] * 6
    assert (output / "Study42/Trials/PAUSE_STARTS").read_text() == "preserve"


def test_recheck_while_waiting(output, monkeypatch):
    monkeypatch.setattr(trial.runner, "free", lambda: dict(ram=10, commit=9))
    monkeypatch.setattr(trial.time, "sleep", lambda _: (output / trial.BASE / "PAUSE_STARTS").touch())
    with pytest.raises(ValueError, match="B21 new starts"):
        trial.wait_free(output, "NLTHA", trial.runner.FREE)


def test_prepared_requires_control_settings(output, monkeypatch):
    control = dict(job=dict(plan=dict(start_s=41.785, duration_s=7.5), layout="M5"), config=dict(tolerance=1e-7))
    monkeypatch.setattr(trial, "control", lambda _: control)
    job = dict(control["job"], study=trial.STUDY, id=trial.JOB, model_sha256=trial.MODEL,
               config_sha256=trial.CONFIG, frame_sha256=trial.FRAME, design_table_sha256=trial.TABLE)
    identity = dict(job=job, config=control["config"], cuts=375, actions_per_cut=24)
    def check(**changes):
        (output / "Identity.json").write_text(json.dumps(dict(identity, **changes)))
        trial.verify_prepared(output, output)
    check()
    for changes in [dict(cuts=374), dict(job=dict(job, layout="M6")), dict(config=dict(tolerance=1e-6)),
                    dict(job=dict(job, plan=dict(start_s=0, duration_s=7.5)))]:
        with pytest.raises(ValueError):
            check(**changes)


def test_only_one_solver_and_separate_report(output, monkeypatch):
    base = output / trial.BASE
    root = base / "Nonlinear"
    header = trial.header(base)
    calls = []

    class Process:
        pid = 1

        def __init__(self, command, **kwargs):
            self.command = list(map(str, command))
            assert kwargs["cwd"] == base / "Engine"
            assert kwargs["env"]["OMP_NUM_THREADS"] == "1"
            assert kwargs["stdin"] == trial.subprocess.DEVNULL
            calls.append(self.command)
            if command[5].name == "nonlinear_demand.py":
                header.parent.mkdir(parents=True)
                header.write_bytes(b"test")
            elif command[5].name == "check_adapter.py":
                (root / "Bars").mkdir()
                trial.runner.write(root / "Bars/Verified.json", dict(verified_commands=True,
                    model_sha256=trial.MODEL, mechanical_frame_sha256=trial.FRAME, header_sha256=trial.sha(header)))
            elif "--run" in command:
                (root / "Runs" / trial.JOB).mkdir(parents=True)

        def wait(self):
            return 0

    stages = []
    monkeypatch.setattr(trial.subprocess, "Popen", Process)
    monkeypatch.setattr(trial.subprocess, "CREATE_NO_WINDOW", 0, raising=False)
    monkeypatch.setattr(trial, "wait_free", lambda _, stage, limits: stages.append((stage, limits)))
    monkeypatch.setattr(trial, "adapter", lambda _, folder, value:
                        trial.runner.write(folder / "Setup.json", dict(trial.SETTINGS, header_sha256=value)))
    monkeypatch.setattr(trial, "verify_prepared", lambda *_: None)
    monkeypatch.setattr(trial, "verify_finished", lambda *_: None)
    trial.dispatch(output)
    assert [Path(c[5]).name for c in calls] == ["brace21.py", "nonlinear_demand.py", "check_adapter.py",
                                                "nonlinear_run.py", "nonlinear_run.py", "nonlinear_report.py"]
    assert [c[-3:] for c in calls if "--run" in c] == [["Gorkha", "XY", "--run"]]
    assert stages == [("96 modes", trial.MODAL), ("NLTHA", trial.runner.FREE)]
    with pytest.raises(ValueError, match="already exists"):
        trial.dispatch(output)
    assert len(calls) == 6
    assert (output / "Study42/Trials/PAUSE_STARTS").read_text() == "preserve"
