"""Studio active-clock tests use synthetic records and never touch a solver.

[REF docs/source/components/nonlinear_time_history/active_timing.py.md]
"""
import csv
import importlib.util
import json
import os
import sys
from pathlib import Path

import pytest

from components.nonlinear_time_history import active_timing as clock, run_health, step_performance
from components.ui import queue_control, queue_pace


BUILD = Path(__file__).resolve().parents[1]/"docs/validation/20261227_DEPTH650_4000/Build"


def make_run(root, monkeypatch):
    path = root/"NONLINEAR_RC"/"YX"
    path.mkdir(parents=True)
    (root/"Control").mkdir()
    (root/"Inputs.json").write_text(json.dumps(dict(layout="M2", plan={"duration_s": 7.5, "level": "NONLINEAR_RC"})))
    (root/"Control"/"Progress.json").write_text(json.dumps(dict(run_id="current", status="RUNNING")))
    table = path/step_performance.NAME
    table.write_text(",".join(step_performance.COLUMNS)+"\n1,1,10,0,33140,8\n")
    origin = getattr(table.stat(), "st_birthtime", table.stat().st_ctime)
    monkeypatch.setattr(clock, "_sleep", lambda: [(origin+20, origin+33120)])
    data = dict(physical_time_s=1., target_time_s=7.5, solver_and_recovery_s=33140., capture_s=7., csv_s=1.,
                intervals=1, accepted_rows=2, estimated_remaining_s=58*3600)
    timer = path/"Transient_Performance.json"
    timer.write_text(json.dumps(data))
    os.utime(timer, (origin+33148, origin+33148))
    return path, data, origin


def test_solver_recording_and_overlapping_holds():
    rows = [dict(solver_s=10, recording_s=30), dict(solver_s=20, recording_s=1)]
    periods = [(0, 5), (7, 20), (19, 38), (45, 56), (60, 99)]
    # Clip the observation to [0,60], merge overlaps, exclude hold 15..20 only once.
    assert clock._deductions(rows, 0, 60, periods, [(15, 20)]) == (19, 23)
    assert clock._deductions(rows, 0, 60, [(11, 36)], [(8, 37)]) == (0, 0)
    assert clock._deductions(rows, 0, 60, [(65, 200)], []) == (0, 0)


def test_m2_hours_use_active_seconds_and_hide_paused_time(tmp_path, monkeypatch):
    path, data, origin = make_run(tmp_path, monkeypatch)
    sample = run_health.describe(tmp_path, now=origin+33148, alive=lambda _: True)
    assert sample["pace"] == "10.0 iter, 48.0 s"
    assert sample["remaining_hours"] == round(6.5*48/3600, 2)
    assert sample["s_per_interval"] == 48.0
    (tmp_path/"Control"/"PAUSE").touch()
    paused = run_health.describe(tmp_path, now=origin+40000, alive=lambda _: True)
    assert paused["state"] == "PAUSED LIVE" and paused["remaining_hours"] == "" and paused["pace"] == ""
    (tmp_path/"Control"/"PAUSE").unlink()
    # An elapsed manual pause must not enter the active counter a second time.
    data.update(physical_time_s=1.1, solver_and_recovery_s=33239, accepted_rows=22)
    timer = path/"Transient_Performance.json"
    timer.write_text(json.dumps(data))
    os.utime(timer, (origin+50000, origin+50000))
    snapshot = clock.measure(path, data)
    assert snapshot["seconds"] == pytest.approx(99/20)
    assert snapshot["rate"] == pytest.approx(.1/99)
    assert snapshot["elapsed_s"] == 147


def test_sleep_during_an_acknowledged_pause_is_not_subtracted_twice(tmp_path, monkeypatch):
    folder, data, origin = make_run(tmp_path, monkeypatch)
    control = tmp_path/"Control"
    record = dict(run_id="current", status="PAUSED_LIVE", updated=origin+18, pause_requested=True)
    monkeypatch.setattr(queue_control, "read_status", lambda p: record)
    monkeypatch.setattr(queue_control, "_request_pause", lambda *a, **k: dict(run_id="current"))
    monkeypatch.setattr(queue_control.time, "time", lambda: origin+33124)
    queue_control.request_pause(control, paused=False, run_id="current")
    data.update(solver_and_recovery_s=40.)
    sample = clock.measure(folder, data)
    assert sample["sleep_s"] == 0. and sample["elapsed_s"] == 48
    assert not clock._holds(control, dict(run_id="different"))


def test_recovery_time_is_real_work_and_refreshes_are_idempotent(tmp_path, monkeypatch):
    path, data, origin = make_run(tmp_path, monkeypatch)
    monkeypatch.setattr(clock, "_sleep", lambda: [])
    before = clock.measure(path, data)
    assert before == clock.measure(path, data)
    assert before["elapsed_s"] == 33148.
    assert before["seconds"] == 33148.


def test_batch_excludes_sleep_and_holds(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("timing_queue_pace", BUILD/"queue_pace.py")
    batch = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(batch)
    monkeypatch.setattr(batch, "HERE", tmp_path)
    plans = list(csv.DictReader((BUILD/"QuickChecks.csv").open(encoding="utf8")))
    (tmp_path/"QuickChecks.csv").write_bytes((BUILD/"QuickChecks.csv").read_bytes())
    queue = tmp_path/"Batch"
    queue.mkdir()
    log = tmp_path/"job.log"
    run = tmp_path/"Case"
    path, data, origin = make_run(run, monkeypatch)
    entry = next(x for x in plans if x["layout"] == "M2" and x["event"] == "Loma Prieta" and x["orientation"] == "YX")
    jobs = [dict(p, pair=p["event"], direction=p["orientation"], status="RUNNING" if p is entry else "DONE", log=str(log)) for p in plans]
    status = dict(status="RUNNING", updated=origin+33200, jobs=jobs, workers=7)
    (queue/"Status.json").write_text(json.dumps(status))
    log.write_text(f"[OUTPUT] {run}\n[EXPLORATORY PROGRESS] YX: t=1.000/7.500s | wall=89000.0s | "
                   "bisections=1 | relaxed_steps=0 | solver_s=33180.0 | capture_s=8.0\n")
    data.update(solver_and_recovery_s=33180.)
    (path/"Transient_Performance.json").write_text(json.dumps(data))
    os.utime(path/"Transient_Performance.json", (origin+89000,)*2)
    s = batch.summary(tmp_path)
    assert s["motion_s_per_hour"] == round(3600/88, 3)
    assert s["transient_days_at_current_pace"] == round(6.5*88/86400, 2)
    assert s["active"][0]["wall_s"] == 89000.
    # Both Studios read the same clock through the Cases/Build folder convention.
    cases = tmp_path / "Study/Cases"
    build = cases.parent / "Build"
    build.mkdir(parents=True)
    manifest = build / "QuickChecks.csv"
    manifest.write_bytes((BUILD/"QuickChecks.csv").read_bytes())
    assert "Waiting for" in queue_pace.banner(cases)
    batch_dir = cases/"Nonlinear_Queue"/"test"
    batch_dir.mkdir(parents=True)
    live = batch_dir/"Status.json"
    live.write_text(json.dumps(status))
    monkeypatch.setattr(queue_pace.time, "time", lambda: status["updated"] + 3.)
    text = queue_pace.banner(cases)
    assert "132/133 complete" in text and "1 running" in text
    assert f"{s['motion_s_per_hour']:.1f} s motion/hour" in text and "active days left" in text
    (batch_dir/"HOLD").touch()
    assert "Queue on hold" in queue_pace.banner(cases)
    (batch_dir/"HOLD").unlink()
    live.write_text(json.dumps(dict(status, updated=status["updated"]-180.)))
    assert "No recent supervisor update" in queue_pace.banner(cases)
    live.write_text(json.dumps(status))
    (queue/"HOLD").touch()
    assert "motion_s_per_hour" not in batch.summary(tmp_path)
    (queue/"HOLD").unlink()
    (run/"Control/PAUSE").touch()
    assert "Estimate suspended" in queue_pace.banner(cases)
    paused = batch.summary(tmp_path)
    assert paused["active"][0]["remaining_minutes"] is None
    assert "transient_days_at_current_pace" not in paused
    (path/"Transient_Performance.json").write_text("{")
    assert "motion_s_per_hour" not in batch.summary(tmp_path)
    (run/"Control/PAUSE").unlink()
    log.write_text(f"[OUTPUT] {run}\n")
    assert "Waiting for M2 to start recording" in queue_pace.banner(cases)


def test_restricted_sleep_log_does_not_inflate_eta(tmp_path, monkeypatch):
    folder, data, origin = make_run(tmp_path, monkeypatch)
    monkeypatch.setattr(clock, "_sleep", lambda: None)
    sample = run_health.describe(tmp_path, now=origin+33148, alive=lambda _: True)
    assert "sleep log unavailable" in sample["meaning"]
    assert sample["remaining_hours"] == sample["pace"] == ""


def test_recording_sleep_and_partial_step_flush(tmp_path, monkeypatch):
    folder, data, origin = make_run(tmp_path, monkeypatch)
    data.update(solver_and_recovery_s=40., capture_s=33107.)
    monkeypatch.setattr(clock, "_sleep", lambda: [(origin+44, origin+33144)])
    first = clock.measure(folder, data, rows=[])
    after = clock.measure(folder, data, rows=[dict(solver_s=40., recording_s=33108.)])
    assert first["elapsed_s"] == after["elapsed_s"] == 48.
    assert after["solver_s"] == 40. and after["recording_s"] == 8.


def test_windows_sleep_timestamps_are_read_in_utc(monkeypatch):
    payload = b"""<Events><Event xmlns="http://schemas.microsoft.com/win/2004/08/events/event">
    <EventData><Data Name="SleepTime">2026-12-28T02:33:32.1297664Z</Data>
    <Data Name="WakeTime">2026-12-28T11:45:26.3048599Z</Data></EventData></Event></Events>"""
    monkeypatch.setenv("SystemRoot", "C:/Windows")
    monkeypatch.setattr(clock.subprocess, "CREATE_NO_WINDOW", 0, raising=False)
    monkeypatch.setattr(clock.subprocess, "check_output", lambda *args, **kw: payload)
    (start, end), = clock._windows_events()
    assert end-start == pytest.approx(33114.175093)


def test_depth650_shortcut_reuses_existing_form(monkeypatch):
    spec = importlib.util.spec_from_file_location("depth650_launcher", BUILD/"quick_gui.py")
    launcher = importlib.util.module_from_spec(spec)
    monkeypatch.setattr(sys, "path", list(sys.path))
    spec.loader.exec_module(launcher)
    monkeypatch.setattr(launcher, "_focus_studio", lambda: True)
    monkeypatch.setattr(launcher, "publish_finished", lambda: pytest.fail("duplicate publisher"))
    monkeypatch.setattr(launcher.gui, "build_tab", lambda *a, **kw: pytest.fail("duplicate window"))
    launcher.launch(False)
    launcher.launch(True)
