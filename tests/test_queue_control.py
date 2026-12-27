"""Pause all, resume all, the worker limit and honest messages for closed runs. No solver starts here."""
import json
import os
from types import SimpleNamespace

import pytest

from components.nonlinear_time_history.pilot_control import PilotControl
from components.ui import queue_control as control, studio_damped_nltha as ui


def _worker(tmp_path, name, stage="STEP", **progress):
    folder = tmp_path / f"{name}_{os.getpid()}"
    worker = PilotControl(folder / "Control").__enter__()
    worker.progress.update(progress, stage=stage)
    worker._publish("RUNNING")
    return folder, worker


def test_pause_all_reaches_every_live_run_and_waits_for_those_in_setup(tmp_path):
    queue = tmp_path / "queue"
    queue.mkdir()
    (first, a), (second, b) = _worker(tmp_path, "M2", time_s=1.), _worker(tmp_path, "M3", time_s=2.)
    setup, closed = tmp_path / "M4_1", tmp_path / "M5_2"
    setup.mkdir()
    closed.mkdir()
    try:
        found = control.hold([queue], [first, second, setup], True)
        assert found == dict(held=[first, second], setup=[setup]) and control.held(queue)
        assert all((f / "Control/PAUSE").is_file() for f in (first, second))
        assert control.hold([queue], [first, second], False) == dict(held=[], setup=[]) and not control.held(queue)
        assert not any((f / "Control/PAUSE").exists() for f in (first, second))
    finally:
        a.finish()
        b.finish()
    assert control.apply([first], True) == dict(held=[], setup=[])            # a run that ended needs no pause


def test_worker_limit_is_read_while_the_queue_works_and_bad_values_change_nothing(tmp_path):
    assert control.limit(tmp_path, 4) == 4
    control.set_limit(tmp_path, 6)
    assert control.limit(tmp_path, 4) == 6
    for bad in ('{"workers": 0}', '{"workers": 8}', '{"workers": true}', '{"workers": "6"}', "{", "[]"):
        (tmp_path / control.LIMIT).write_text(bad)
        assert control.limit(tmp_path, 4) == 4
    with pytest.raises(ValueError):
        control.set_limit(tmp_path, 9)


def _queue(monkeypatch, tmp_path, jobs):
    """A queue whose processes end as soon as they are asked, with memory for all."""
    queue = ui.Queue()
    monkeypatch.setattr(queue, "_room", lambda job: len(queue.active) < queue.workers)

    def start(job):
        queue.started += 1
        job.update(process=SimpleNamespace(poll=lambda: 0 if job.get("end") else None, returncode=0), log=tmp_path / (job["name"] + ".log"))
        job["log"].write_text(f"[OUTPUT] {tmp_path / job['name']}\n")
        queue.active.append(job)

    monkeypatch.setattr(queue, "_start", start)
    queue.add(jobs, 1)
    return queue


def _jobs(*names):
    return [dict(name=n, model_sha256=n, plan=dict(event="Kobe", orientation="XY", peak_part=1)) for n in names]


def test_a_held_queue_starts_nothing_and_a_raised_limit_works_at_once(tmp_path, monkeypatch):
    folder = tmp_path / "queue"
    folder.mkdir()
    jobs = _jobs("M0", "M1", "M2")
    queue, seen, asked = _queue(monkeypatch, tmp_path, jobs), [], []
    monkeypatch.setattr(control, "apply", lambda runs, paused: asked.append((list(runs), paused)))

    def tick(_pause):
        seen.append((len(queue.active), json.loads((folder / "Status.json").read_bytes()).get("held")))
        if len(seen) == 1:
            (folder / control.HOLD).touch()
        if len(seen) == 3:
            (folder / control.HOLD).unlink()
            control.set_limit(folder, 3)
        if len(seen) == 6:
            for job in jobs:
                job["end"] = True

    monkeypatch.setattr(ui.time, "sleep", tick)
    assert ui._drive_queue(folder, queue, 1, 0)[0] == "FINISHED"
    assert seen[:3] == [(1, False), (1, True), (1, True)] and seen[4] == (3, False)
    assert asked == [([tmp_path / "M0"], True)] * 2                           # also reaches a run that was still in setup
    assert json.loads((folder / "Status.json").read_bytes())["workers"] == 3


def test_start_leaves_out_jobs_that_already_wait_in_a_live_queue():
    jobs = _jobs("M0", "M1", "M2")
    row = lambda job, status, **more: dict(layout=job["name"], pair="Kobe", direction="XY", part=1, model_sha256=job["model_sha256"], status=status, **more)
    queues = [dict(jobs=[row(jobs[0], "WAITING"), row(jobs[1], "FAILED")])]
    assert ui.not_listed(jobs, queues) == jobs[1:]
    other = dict(jobs[2], plan=dict(jobs[2]["plan"], tolerance=1e-8))         # another setting is another job
    queues = [dict(jobs=[row(jobs[2], "RUNNING", asked=ui.plan_key(jobs[2]["plan"]))])]
    assert ui.not_listed([jobs[2], other], queues) == [other]


def test_stop_and_resume_say_that_a_closed_run_starts_again_from_zero():
    rows = [("M2", "Loma Prieta", "XY", 5.4, 5.5, 2.86), ("M4", "Kobe", "YX", None, 6., None)]
    text = control.stop_text("20261227_215741", rows, 127)
    assert "M2 Loma Prieta XY at 5.40 of 5.50 s after 2.9 h" in text and "M4 Kobe YX in setup" in text
    assert "127" in text and "again from 0 s" in text and "Pause all" in text
    text = control.closed_text("M3", "Loma Prieta", "XY", 3.4625, 5.5, running=True)
    assert "stopped at 3.46 of 5.50 s" in text and "again from 0 s" in text and "already running" in text
    assert "Press Start selected" in control.closed_text("M3", "Loma Prieta", "XY", None, None, running=False)


def _request(run, **more):
    return dict(layout=run["name"], model_sha256=run["model_sha256"], asked=ui.plan_key(run["plan"]), **more)


def test_start_selected_moves_a_waiting_run_to_the_front_and_adds_a_closed_one(tmp_path, monkeypatch):
    folder = tmp_path / "queue"
    folder.mkdir()
    jobs = _jobs("M0", "M1", "M2")
    closed = dict(_jobs("M3")[0], root=str(tmp_path))
    queue, order = _queue(monkeypatch, tmp_path, list(jobs)), []
    (folder / "First_0.json").write_text("{")                                 # a broken request changes nothing

    def tick(_pause):
        order.append([j["name"] for j in queue.active + queue.waiting])
        if len(order) == 1:
            control.ask_first(folder, _request(jobs[2]))                      # waits already
            control.ask_first(folder, _request(closed, job=closed))           # was stopped
            control.ask_first(folder, _request(jobs[0], job=dict(_jobs("M0")[0], root=str(tmp_path))))   # works already
        if len(order) == 2:
            for job in jobs + queue.waiting:
                job["end"] = True

    monkeypatch.setattr(ui.time, "sleep", tick)
    assert ui._drive_queue(folder, queue, 1, 0)[0] == "FINISHED"
    assert order[:2] == [["M0", "M1", "M2"], ["M0", "M3", "M2", "M1"]]
    assert not list(folder.glob("First_*.json")) and len(queue.finished) == 4


def test_start_all_adds_new_runs_behind_the_waiting_ones_once():
    jobs, queue = _jobs("M0", "M1"), ui.Queue()
    queue.add(jobs[:1], 4)
    request = _request(jobs[1], job=dict(jobs[1], root="."), last=True)
    for _ in range(2):
        queue.put_first(request)
    assert [j["name"] for j in queue.waiting] == ["M0", "M1"]


def test_a_second_queue_waits_for_memory_beside_a_working_one(monkeypatch):
    from components.nonlinear_time_history import batch_execution as batch
    queue, job = ui.Queue(), dict(_jobs("M2")[0], plan=dict(level="NONLINEAR_RC", reinforcement="DESIGNED", limit_state="ULS"))
    queue.workers = 1
    monkeypatch.setattr(batch, "_memory_sample", lambda pids: (5 * 2**30, []))
    assert queue._room(job)                                                   # alone it may always start
    queue.beside = True
    assert not queue._room(job)
    monkeypatch.setattr(batch, "_memory_sample", lambda pids: (14 * 2**30, []))
    assert queue._room(job)
