"""Module 46, the numbered start of the run form. [REF docs/source/tests/test_main_nltha_run.py.md]"""
import runpy
from pathlib import Path

import pytest

from components.shared.workflow_registry import CANONICAL, resolve_launcher
from components.ui import trial_runs

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def started(monkeypatch):
    calls = []
    monkeypatch.setattr(trial_runs, "main", lambda argv: calls.append(argv))
    return calls, runpy.run_path(str(ROOT / "46_MAIN_NLTHA_RUN.py"))["main"]


def test_the_number_belongs_to_the_run_form(started, tmp_path):
    calls, main = started
    assert CANONICAL[46] == "46_MAIN_NLTHA_RUN.py" and resolve_launcher("main_nltha_run") == "46_MAIN_NLTHA_RUN.py"
    main([str(tmp_path)])
    main([str(tmp_path), "--dampers"])
    main([str(tmp_path), "--list"])
    assert calls == [[str(tmp_path), "--gui", "--replace"], [str(tmp_path), "--dampers", "--gui", "--replace"], [str(tmp_path)]]


def test_without_a_folder_it_finds_the_saved_runs(started, tmp_path, monkeypatch):
    calls, main = started
    found = tmp_path / "Documents/ChatGPT/Opensees/outputs"
    # Isolate both lookup paths even in a checkout next to the live queue.
    monkeypatch.setitem(main.__globals__, "__file__", str(tmp_path / "copy" / "46_MAIN_NLTHA_RUN.py"))
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    with pytest.raises(SystemExit, match="saved runs"):
        main([])
    (found / trial_runs.QUEUE).mkdir(parents=True)
    main([])
    assert calls == [[str(found), "--gui", "--replace"]]


def test_both_double_click_files_start_the_same_program():
    own, earlier = ((ROOT / name).read_text(encoding="utf-8") for name in ("46 MAIN NLTHA RUN.cmd", "Live NLTHA trials.cmd"))
    assert '"%PYW%" -B "46_MAIN_NLTHA_RUN.py"' in own
    assert 'call "46 MAIN NLTHA RUN.cmd"' in earlier and "pythonw" not in earlier
