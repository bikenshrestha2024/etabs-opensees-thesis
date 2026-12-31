"""Order, places and pauses of the short nonlinear runs. No solver is started. [REF docs/source/components/ui/run_order.py.md]"""
import json
import os
import subprocess
import sys
import time

import pytest

from components.ui import run_order as ro

NAMES = list("abcdef")


def test_runs_move_as_a_block_and_keep_their_own_order():
    assert ro.moved(NAMES, ["e", "c"], "first") == list("ceabdf")
    assert ro.moved(NAMES, ["a", "c"], "last") == list("bdefac")
    assert ro.moved(NAMES, ["b", "c"], "up") == list("bcadef")
    assert ro.moved(NAMES, ["a", "c"], "up") == list("acbdef")                  # the first one stays, the other still moves
    assert ro.moved(NAMES, ["c", "d"], "down") == list("abecdf")
    assert ro.moved(NAMES, ["x"], "first") == NAMES


def test_the_saved_order_counts_and_new_runs_follow_at_the_end(tmp_path):
    assert ro.read(tmp_path) == dict(order=[], removed=[], workers=None)
    ro.change(tmp_path, order=["c", "a"], workers=5)
    ro.change(tmp_path, removed=["b"])
    assert ro.read(tmp_path) == dict(order=["c", "a"], removed=["b"], workers=5)
    assert ro.arranged(NAMES, ["c", "a"]) == list("cabdef")
    for text in ("no json", "[]", '{"workers": 9, "order": [1], "removed": null}', '{"workers": true}'):
        (tmp_path / ro.ORDER).write_text(text)
        assert ro.read(tmp_path) == dict(order=[], removed=[], workers=None)
    with pytest.raises(ValueError, match="1 to 6"):
        ro.change(tmp_path, workers=7)


def _run(root, name, *files, control=None):
    folder = root / "Runs" / name / "M0_x"
    (folder / "Control").mkdir(parents=True)
    for f in files:
        (root / "Runs" / name / f).write_text("{}")
    return folder


def test_pause_all_holds_new_starts_and_every_working_run(tmp_path, monkeypatch):
    asked, live = [], dict(live=True, run_id="7", pause_requested=False)
    a, b = _run(tmp_path, "a"), _run(tmp_path, "b")
    monkeypatch.setattr(ro, "read_status", lambda folder: dict(live) if folder.parent == a else {})
    monkeypatch.setattr(ro.queue_control, "request_pause", lambda folder, paused, run_id: asked.append((folder.parent, paused, run_id)))
    assert ro.pause_all(tmp_path, ["a", "b"], True) == ["b"]                    # b still builds its model
    assert asked == [(a, True, "7")] and (tmp_path / ro.HOLD).is_file() and (tmp_path / ro.ALL).is_file()
    with pytest.raises(ValueError, match="Resume all"):
        ro.pause(tmp_path, "a", False)
    monkeypatch.setattr(ro, "read_status", lambda folder: dict(live))
    assert ro.keep_paused(tmp_path, ["a", "b"]) == [] and asked[-1] == (b, True, "7")   # the queue program pauses it at its first step
    live["pause_requested"] = True
    asked.clear()
    assert ro.keep_paused(tmp_path, ["a", "b"]) == [] and not asked                     # asked once
    ro.pause_all(tmp_path, ["a", "b"], False)
    assert [x[1] for x in asked] == [False, False] and not (tmp_path / ro.HOLD).exists() and not (tmp_path / ro.ALL).exists()
    asked.clear()
    assert ro.keep_paused(tmp_path, ["a"]) == [] and not asked


def test_one_run_is_paused_alone(tmp_path, monkeypatch):
    asked = []
    folder = _run(tmp_path, "a")
    monkeypatch.setattr(ro.queue_control, "request_pause", lambda path, paused, run_id: asked.append((path, paused, run_id)))
    monkeypatch.setattr(ro, "read_status", lambda path: dict(live=True, run_id="7", pause_requested=False))
    ro.pause(tmp_path, "a", True)
    assert asked == [(folder / "Control", True, "7")] and not (tmp_path / ro.HOLD).exists()
    monkeypatch.setattr(ro, "read_status", lambda path: {})
    with pytest.raises(ValueError, match="first step"):
        ro.pause(tmp_path, "a", True)


def test_start_puts_waiting_and_removed_runs_first_and_keeps_a_lost_run(tmp_path, monkeypatch):
    monkeypatch.setattr(ro, "solvers", lambda root: {})
    ro.change(tmp_path, order=list("abcd"), removed=["d"])
    ro.start_next(tmp_path, NAMES, ["d", "c"], {"d": "REMOVED", "c": "WAITING"})
    assert ro.read(tmp_path)["order"] == list("cdabef") and ro.read(tmp_path)["removed"] == []
    folder = _run(tmp_path, "e")
    (folder / "half.txt").write_text("saved steps")
    ro.start_next(tmp_path, NAMES, ["e"], {"e": "STOPPED"})
    assert not (tmp_path / "Runs/e").exists() and (tmp_path / "Interrupted/e_1/M0_x/half.txt").read_text() == "saved steps"
    assert ro.read(tmp_path)["order"][0] == "e"
    _run(tmp_path, "e")
    ro.start_next(tmp_path, NAMES, ["e"], {"e": "STOPPED"})
    assert (tmp_path / "Interrupted/e_2").is_dir()


@pytest.mark.parametrize("state", ["DONE", "RUNNING"])
def test_a_finished_or_working_run_is_never_started_again(tmp_path, state):
    with pytest.raises(ValueError, match="finished|works"):
        ro.start_next(tmp_path, NAMES, ["a"], {"a": state})
    assert not (tmp_path / ro.ORDER).exists()


def test_a_run_with_a_result_or_a_live_solver_is_never_set_aside(tmp_path, monkeypatch):
    _run(tmp_path, "a", "Finished.json")
    monkeypatch.setattr(ro, "solvers", lambda root: {})
    with pytest.raises(ValueError, match="result"):
        ro.set_aside(tmp_path, "a")
    _run(tmp_path, "b")
    monkeypatch.setattr(ro, "solvers", lambda root: {"b": object()})
    with pytest.raises(ValueError, match="works"):
        ro.set_aside(tmp_path, "b")
    assert (tmp_path / "Runs/a").is_dir() and (tmp_path / "Runs/b").is_dir()


def test_the_working_solvers_of_this_folder_are_found_by_their_log(tmp_path):
    """A new queue program takes over the runs of the one before, also while they still build their model."""
    script = tmp_path / "nonlinear_run.py"
    script.write_text("import time; time.sleep(60)")
    log = tmp_path / "Logs" / "Study_M0_Kobe_YX_ULS_1.log"
    call = [sys.executable, str(script), "x", "Kobe", "YX", "--run", "--log", str(log)]
    workers = [subprocess.Popen(call), subprocess.Popen([v for v in call if v != "--run"][:-1] + [str(log).replace(".log", "_prepare.log")])]
    try:
        for _ in range(50):
            found = ro.solvers(tmp_path)
            if found:
                break
            time.sleep(.1)
        assert list(found) == ["Study_M0_Kobe_YX_ULS_1"] and ro.solvers(tmp_path / "other") == {}
        run = ro.Adopted(found["Study_M0_Kobe_YX_ULS_1"])
        assert run.poll() is None
        workers[0].kill()
        workers[0].wait()
        assert run.poll() is not None
    finally:
        for w in workers:
            w.kill()
            w.wait()


def test_continue_queue_does_not_release_runs_that_are_all_paused(tmp_path):
    from components.ui import trial_runs

    root = tmp_path / trial_runs.QUEUE
    root.mkdir(parents=True)
    ro.pause_all(root, [], True)
    with pytest.raises(ValueError, match="Resume all"):
        trial_runs.hold_queue(tmp_path, False)
    ro.pause_all(root, [], False)
    trial_runs.hold_queue(tmp_path, True)
    trial_runs.hold_queue(tmp_path, False)
    assert not (root / ro.HOLD).exists()
