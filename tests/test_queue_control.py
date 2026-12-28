"""Pause all, resume all, the worker limit and honest messages for closed runs. No solver starts here."""
import json
import os
import subprocess
import sys
import time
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


def test_memory_that_windows_set_aside_is_no_growth_of_a_run(monkeypatch):
    """Runs past gravity hold 2.7 GiB. Windows keeps only a part of it in memory, and the next run still has to start."""
    import psutil
    from components.nonlinear_time_history import batch_execution as batch
    gib = 2**30
    held = {1: SimpleNamespace(rss=int(1.5 * gib), private=int(2.7 * gib)), 2: SimpleNamespace(rss=2 * gib, private=gib), 3: SimpleNamespace(rss=gib)}
    monkeypatch.setattr(psutil, "Process", lambda pid: SimpleNamespace(memory_info=lambda: held[pid]))
    monkeypatch.setattr(psutil, "virtual_memory", lambda: SimpleNamespace(available=5 * gib))
    available, used = batch._memory_sample([1, 2, 3])
    assert (available, used) == (5 * gib, [int(2.7 * gib), 2 * gib, gib])
    assert batch._can_start_parallel_worker(available, used[:1] * 6, int(2.5 * gib))


def _names(queue):
    return [j["name"] for j in queue.waiting]


def test_waiting_runs_move_and_leave_the_queue_and_come_back():
    jobs, queue = _jobs("M0", "M1", "M2", "M3"), ui.Queue()
    queue.add(jobs, 4)
    ask = lambda name, move: queue.put_first(_request(next(j for j in jobs if j["name"] == name), move=move))
    for name, move, expected in (("M2", "up", "M0 M2 M1 M3"), ("M2", "up", "M2 M0 M1 M3"), ("M2", "up", "M2 M0 M1 M3"), ("M0", "down", "M2 M1 M0 M3"),
                                 ("M3", "down", "M2 M1 M0 M3"), ("M1", "last", "M2 M0 M3 M1"), ("M3", "first", "M3 M2 M0 M1"), ("M0", "remove", "M3 M2 M1")):
        ask(name, move)
        assert " ".join(_names(queue)) == expected, (name, move)
    assert [j["name"] for j in queue.removed] == ["M0"]
    ask("M0", "up")                                                           # a removed run has no place to move from
    assert _names(queue) == ["M3", "M2", "M1"]
    ask("M0", "first")
    assert _names(queue) == ["M0", "M3", "M2", "M1"] and not queue.removed


def test_removing_a_working_run_closes_only_that_one_and_the_table_names_it(tmp_path, monkeypatch):
    folder, order, closed = tmp_path / "queue", [], []
    folder.mkdir()
    jobs = _jobs("M0", "M1", "M2")
    queue = _queue(monkeypatch, tmp_path, list(jobs))
    queue.workers = 2
    monkeypatch.setattr(queue, "_close", lambda job: closed.append(job["name"]))

    def tick(_pause):
        rows = json.loads((folder / "Status.json").read_bytes())["jobs"]
        order.append({r["layout"]: r["status"] for r in rows})
        if len(order) == 2:
            control.ask_first(folder, _request(jobs[0], move="remove"))
            control.ask_first(folder, _request(jobs[2], move="remove"))
        if len(order) == 3:
            jobs[1]["end"] = True

    monkeypatch.setattr(ui.time, "sleep", tick)
    assert ui._drive_queue(folder, queue, 2, 0)[0] == "FINISHED"
    assert order[1:3] == [dict(M0="RUNNING", M1="RUNNING", M2="WAITING"), dict(M0="REMOVED", M1="RUNNING", M2="REMOVED")] and closed == ["M0"]
    done = json.loads((folder / "Status.json").read_bytes())["jobs"]
    assert {r["layout"]: r["status"] for r in done} == dict(M0="REMOVED", M1="DONE", M2="REMOVED")
    assert [j["name"] for j in ui.not_listed(jobs, [dict(jobs=done)])] == ["M0", "M1", "M2"]     # Start all may add them again


def test_a_stopped_attempt_is_hidden_when_the_same_run_works_waits_or_is_finished():
    plan = lambda event: dict(event=event, orientation="XY", peak_part=1)
    run = lambda name, layout, event, status: (layout, dict(folder=control.Path(name), card=dict(plan=plan(event)), result=dict(status=status)))
    seen = [run("M2_XY_100_1", "M2", "Kobe", "STOPPED BY USER"), run("M2_XY_200_2", "M2", "Kobe", "RUNNING"),
            run("M4_XY_100_3", "M4", "Kobe", "STOPPED BY USER"), run("M4_XY_200_4", "M4", "Kobe", "FAILED"),
            run("M6_XY_100_5", "M6", "Kobe", "STOPPED BY USER"), run("M0_XY_100_6", "M0", "Kobe", "COMPLETED_TRUNCATED_TRIAL"),
            run("M0_XY_200_7", "M0", "Kobe", "STOPPED BY USER"), run("M1_XY_100_8", "M1", "Gorkha", "STOPPED BY USER")]
    waiting = [dict(jobs=[dict(layout="M6", pair="Kobe", direction="XY", part=1, status="WAITING")])]
    assert {p.name for p in ui.replaced_attempts(seen, waiting)} == {"M2_XY_100_1", "M4_XY_100_3", "M6_XY_100_5", "M0_XY_200_7"}


def test_one_small_run_may_pass_a_run_that_waits_for_much_memory(tmp_path, monkeypatch):
    """The first run of a layout needs much memory once. It is passed once, so it cannot wait for ever behind small runs."""
    queue, free = _queue(monkeypatch, tmp_path, []), [6]
    need = dict(M6=11, M0=5, M1=5, M2=5)
    monkeypatch.setattr(queue, "_room", lambda job: free[0] >= need[job["name"]] and len(queue.active) < queue.workers)
    monkeypatch.setattr(queue, "_setup_need", lambda job: need[job["name"]])
    monkeypatch.setattr(ui, "run_memory", lambda plan: 5)
    queue.add(_jobs("M6", "M0", "M1", "M2"), 4)
    working = lambda: [job["name"] for job in queue.active]
    queue.pump()
    assert (working(), _names(queue)) == (["M0"], ["M6", "M1", "M2"])
    queue.pump()
    assert working() == ["M0"]                                                # now the memory is kept for the big run
    free[0] = 11
    queue.pump()
    assert (working(), _names(queue)) == (["M0", "M6"], ["M1", "M2"])
    need["M1"], free[0] = 7, 5
    monkeypatch.setattr(ui, "run_memory", lambda plan: 7)
    queue.pump()
    assert working() == ["M0", "M6"]                                          # without the extra need every run keeps its place


def test_the_form_marks_the_studied_seconds_on_the_whole_earthquake():
    """Every run shows its first and last second and the length of the full record."""
    plan = dict(event="Loma Prieta", orientation="XY", start_s=4.355, duration_s=5.5)
    span = ui.record_span(plan, [dict(duration=39.975), dict(duration=39.97)])
    assert span == pytest.approx((4.355, 9.855, 39.975))
    assert ui.record_span(dict(event="Loma Prieta", orientation="YX", peak_part=1))[:2] == pytest.approx((4.355, 11.855))   # a waiting run
    assert ui.record_span(dict(event="Kobe", orientation="XY"), [dict(duration=40.94)]) == (0., 40.94, 40.94)               # a full record
    assert ui.record_span(dict(event="Unknown", orientation="XY")) is None
    assert ui.interval_text("Loma Prieta", "XY") == "4.4–9.9" and ui.interval_text("Kobe", "XY") == "1.3–8.8, 26.5–39.0" and ui.interval_text("Unknown", "XY") == ""
    places = ui.marker_places(400, (10., 20., 40.), 5.)
    assert places == dict(whole=(0, 400), studied=(100, 200), done=(100, 150))
    assert ui.marker_places(400, (10., 20., 40.), 99.)["done"] == (100, 200)


def test_a_queue_that_was_taken_over_is_found_again(tmp_path, monkeypatch):
    import psutil
    folder = tmp_path / "20261227_215741"
    folder.mkdir()
    (tmp_path / "Jobs_1.json").write_text(json.dumps([dict(name="M0", root=str(tmp_path))]))
    (tmp_path / "Queue_1.log").write_text(f"[QUEUE] {folder}\n")
    command = ["python", "-m", ui.__spec__.name, "--take-over", str(folder)]
    process, itself = SimpleNamespace(pid=1, cmdline=lambda: command), SimpleNamespace(pid=os.getpid(), cmdline=lambda: command)
    monkeypatch.setattr(psutil, "process_iter", lambda: [itself, process])      # a second takeover has the same command and must not end itself
    assert ui.queue_process(folder) == (process, [dict(name="M0", root=tmp_path)])
    with pytest.raises(ValueError, match="not found"):
        ui.queue_process(tmp_path / "other")


def test_a_queue_of_an_older_version_is_handed_over_and_its_solver_goes_on(tmp_path):
    """The old queue process ends. The solver that it started keeps its process, and the waiting runs keep their order."""
    import psutil
    folder, jobs = tmp_path / "20261227_215741", _jobs("M0", "M1", "M2")
    folder.mkdir()
    for job in jobs:
        job["root"] = tmp_path
    script = tmp_path / "old.py"
    script.write_text("""
import json, os, subprocess, sys, time
from pathlib import Path
folder, base = Path(sys.argv[1]), Path(sys.argv[2])
solver = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
(base / "M1.log").write_text(f"[OUTPUT] {base / ('M1_' + str(solver.pid))}\\n")
row = lambda n, status, log="": dict(layout=n, model_sha256=n, pair="Kobe", direction="XY", part=1, status=status, log=log)
while True:
    status = dict(status="RUNNING", updated=time.time(), workers=1, jobs=[row("M1", "RUNNING", str(base / "M1.log")), row("M2", "WAITING"), row("M0", "DONE")])
    (folder / "new.tmp").write_text(json.dumps(status))
    os.replace(folder / "new.tmp", folder / "Status.json")
    time.sleep(.3)
""")
    old = subprocess.Popen([sys.executable, str(script), str(folder), str(tmp_path)])
    solver = None
    try:
        end = time.monotonic() + 20
        while not (folder / "Status.json").is_file() and time.monotonic() < end:
            time.sleep(.05)
        queue, workers = ui.adopt(folder, psutil.Process(old.pid), jobs)
        solver = queue.active[0]["process"]
        assert old.wait(10) is not None and solver.poll() is None and workers == 1
        assert (queue.active[0]["name"], _names(queue), [(j["name"], j["process"].returncode) for j in queue.finished]) == ("M1", ["M2"], [("M0", 0)])
        solver.terminate()
        solver.wait(10)
        assert solver.poll() == 1                                             # it ended without a saved result
    finally:
        for process in (old, solver):
            if process is not None and process.poll() is None:
                process.terminate()
