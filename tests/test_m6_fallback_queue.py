"""Admission tests use local fixtures and mocked PIDs. No real jobs start."""

import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from tools.kobe_recovery import m6_fallback_queue as q
from tools.kobe_recovery.m6_live import fallback_binding


def put(path, value="data"):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value if isinstance(value, str) else json.dumps(value))
    return path


def failed(folder, orientation, pid, source):
    names = ["NewtonLineSearch", "Newton", "KrylovNewton", "ModifiedNewton"]
    reason = "; ".join(f"{name}: return code -3" for name in names)
    scope = {
        "header_attachment": "SHARED_NODES",
        "model_sha256": source["model"],
        "input_sha256": source[q.DEMAND],
        "orientation": orientation,
        "layout": "M6",
    }
    put(
        folder / "Progress.json",
        {
            "scope": scope,
            "worker_pid": pid,
            "orientation": orientation,
            "layout": "M6",
            "target_s": 40.94,
            "status": "FAILED",
            "accepted_s": 2.8,
            "failure": f"Rejected M6 {orientation} increment toward 2.810000000 s. "
            f"Nonlinear step failed at t=2.8s, dt=7.8125e-05s after 7 subdivision levels: {reason}",
        },
    )
    put(folder / "FVD_Sizing.json")
    put(
        folder / "Last_Rejected_Step.json",
        {
            "return_code": -3,
            "analysis_time_s": 2.8,
            "algorithm": names[-1],
            "attempt_dt_s": 0.01 / 128,
            "scan_scope": "FULL_DOMAIN",
            "query_errors": [],
            "nonfinite_nodes": [],
        },
    )
    put(
        folder / "Rejected_Iterations.csv",
        "algorithm,committed_s,dt_s,code,iterations\n"
        + "".join(f"{a},2.8,{0.01 / 128},-3,49\n" for a in names),
    )


@pytest.fixture
def stage(tmp_path, monkeypatch):
    here = tmp_path / "outputs/Full/Soil/One_Metre"
    home = here / q.HOME
    repo = tmp_path / "repo"
    shared, peak = (home.parent / name for name in ["SharedPair", "PeakPair"])
    for root in (home, shared, peak):
        put(root / "Pair.json", q.PAIR)
        for path in (
            q.DEMAND,
            q.SCREEN,
            "Sizing/Plan.json",
            "Maxwell_Check.json",
            q.MODEL,
        ):
            put(root / path)
    put(home / "Queued.json", q.PAIR)
    put(home.parents[1] / q.MODEL)
    projects = {}
    for suffix in (".osmodel", ".ospj"):
        path = put(home / "Layouts/M6" / ("trial" + suffix))
        projects[suffix] = {"file": str(path), "sha256": q.sha(path)}
    put(
        home / "Studio.json",
        {
            **fallback_binding(),
            "model": q.sha(home / q.MODEL),
            "screen": q.sha(home / q.SCREEN),
            "projects": projects,
        },
    )
    put(
        home / "Controls.json",
        {
            "eligible": True,
            "histories": {name: q.sha(put(home / name)) for name in q.CONTROLS},
        },
    )
    for name in q.REQUIRED:
        put(here / "FallbackDriver" / name)
        put(repo / "tools/kobe_recovery" / name)
    for name in (
        "paths.py",
        "edge_report.py",
        "Layouts/M6_Direct_Verified.json",
        "../Run_Core.py",
        "../Build_Regular.py",
        "../Regular_M0_History.py",
    ):
        put(here / name)
    for name in (
        "Run_M6_Graded_Kobe_Diagnostic.py",
        "Run_Storey13_Coupling_Demand_OpenSeesPy.py",
    ):
        put(here.parents[2] / "Export5_RC_Detailing" / name)
    native = repo / "components/nonlinear_time_history"
    runner = put(native / "runner_and_gui.py")
    put(native / "energy_balance.py")
    monkeypatch.setattr(q, "verify_revision", lambda *_: None)
    monkeypatch.setattr(q, "worker_matches", lambda *_: True)
    monkeypatch.setattr(q.psutil, "pid_exists", lambda _pid: False)
    monkeypatch.setattr(q.psutil, "process_iter", lambda *args: [])
    monkeypatch.setattr(q, "memory", lambda: (12, 11))
    monkeypatch.setattr(
        q.subprocess, "Popen", Mock(side_effect=AssertionError("Real launch"))
    )
    source = q.verify(here, repo)
    for pid, axis in enumerate(q.PAIR, 1):
        failed(shared / axis, axis, pid, source)
        failed(peak / axis, axis, pid + 2, source)
    return SimpleNamespace(
        here=here,
        repo=repo,
        home=home,
        shared=shared,
        peak=peak,
        runner=runner,
        source=source,
    )


def update(folder, **kwargs):
    p = folder / "Progress.json"
    put(p, {**q.read(p), **kwargs})


def status(s):
    return q.admission(s.home, "XY", s.source)[0]


def test_check_never_launches_or_writes(stage):
    jobs = q.queue(stage.here, stage.repo, check=True)
    assert {v["status"] for v in jobs.values()} == {"READY"}
    assert not (stage.home / "Dispatch.json").exists()
    assert not (stage.home / "XY").exists()
    q.subprocess.Popen.assert_not_called()


def test_ineligible_controls_stop_before_dispatch(stage):
    index = stage.home / "Controls.json"
    put(index, {**q.read(index), "eligible": False})
    with pytest.raises(ValueError, match="controls"):
        q.queue(stage.here, stage.repo)
    q.subprocess.Popen.assert_not_called()


def test_missing_peak_startup_receipt(stage):
    (stage.peak / "YX/Progress.json").unlink()
    assert status(stage) == "Waiting"
    put(stage.peak / "Dispatch.json", {"cases": {"YX": {"status": "Exited"}}})
    assert status(stage) == "Blocked"


def test_companion_must_accept_and_match_frozen_runner(stage):
    workers = {"YX": SimpleNamespace(pid=99)}
    folder = stage.home / "YX"
    assert not q.companion_ready(stage.home, workers, stage.source)
    scope = fallback_binding() | {
        "model_sha256": stage.source["model"],
        "builder_sha256": stage.source["history.py"],
        "driver_sha256": stage.source["Run_M6_Graded_Kobe_Diagnostic.py"],
        "energy_sha256": stage.source["energy_balance.py"],
        "recovery_sha256": stage.source["runner_and_gui.py"],
        "input_sha256": stage.source[q.DEMAND],
    }
    put(
        folder / "Progress.json",
        {"scope": scope, "accepted_s": 0, "worker_pid": 99, "orientation": "YX"},
    )
    assert not q.companion_ready(stage.home, workers, stage.source)
    update(folder, accepted_s=0.01)
    assert q.companion_ready(stage.home, workers, stage.source)
    update(folder, scope=scope | {"recovery_sha256": "different"})
    with pytest.raises(ValueError, match="recovery"):
        q.companion_ready(stage.home, workers, stage.source)


def test_both_queues_and_pids_must_release_slot(stage, monkeypatch):
    monkeypatch.setattr(q.psutil, "pid_exists", lambda pid: pid == 2)
    assert status(stage) == "Waiting"
    monkeypatch.setattr(q.psutil, "pid_exists", lambda pid: False)
    update(stage.shared / "YX", status="DYNAMIC")
    assert status(stage) == "Waiting"
    update(stage.shared / "YX", status="FAILED")
    update(stage.peak / "YX", status="GRAVITY", accepted_s=0)
    assert status(stage) == "Waiting"
    update(stage.peak / "YX", status="DYNAMIC", accepted_s=0.01)
    assert status(stage) == "READY"
    update(stage.peak / "XY", status="DYNAMIC")
    assert status(stage) == "Waiting"
    monkeypatch.setattr(q, "worker_matches", lambda *_: False)
    assert status(stage) == "Blocked"


def test_prior_success_and_non_solver_failures(stage):
    folder = stage.shared / "XY"
    update(folder, status="FULL SOLVER COMPLETE", accepted_s=40.94, full_record=True)
    assert status(stage) == "Skipped"
    update(folder, status="FAILED", accepted_s=2.8, failure="Energy check failed")
    assert status(stage) == "Blocked"
    failed(folder, "XY", 1, stage.source)
    rows = folder / "Rejected_Iterations.csv"
    put(rows, rows.read_text().replace("-3,49", "-3,1"))
    assert status(stage) == "Blocked"
    update(folder, accepted_s=0)
    assert status(stage) == "Blocked"


@pytest.mark.parametrize("available", [(9, 20), (20, 9), (11, float("nan"))])
def test_resource_limits(stage, monkeypatch, available):
    monkeypatch.setattr(q, "memory", lambda: available)
    assert status(stage) == "Waiting"


def test_external_worker_in_other_slot(stage, monkeypatch):
    update(stage.peak / "YX", status="DYNAMIC")
    worker = SimpleNamespace(
        info={"name": "python.exe"}, cmdline=lambda: ["python", "history.py"], pid=999
    )
    monkeypatch.setattr(q.psutil, "process_iter", lambda *args: [worker])
    assert status(stage) == "Waiting"


@pytest.mark.parametrize(
    "item",
    [
        "Layouts/M6/trial.osmodel",
        "Layouts/M6/trial.ospj",
        q.MODEL,
        q.SCREEN,
        q.DEMAND,
        "../SharedPair/Sizing/Plan.json",
        *q.CONTROLS,
        "../../../FallbackDriver/history.py",
    ],
)
def test_input_and_driver_mismatch(stage, item):
    put(stage.home / item, "changed")
    with pytest.raises(ValueError):
        q.verify(stage.here, stage.repo)


def test_runner_change_while_waiting_blocks_launch(stage, monkeypatch):
    def changed(*args):
        put(stage.runner, "changed")
        return "READY", "proposal"

    monkeypatch.setattr(q, "admission", changed)
    jobs = q.queue(stage.here, stage.repo)
    assert {v["status"] for v in jobs.values()} == {"Blocked"}
    q.subprocess.Popen.assert_not_called()


def test_fresh_output_start_failure_and_skip(stage, monkeypatch):
    update(
        stage.shared / "YX",
        status="FULL SOLVER COMPLETE",
        accepted_s=40.94,
        full_record=True,
    )
    proc = SimpleNamespace(pid=77, poll=lambda: 1)
    monkeypatch.setattr(q.subprocess, "Popen", Mock(return_value=proc))
    monkeypatch.setattr(q.subprocess, "CREATE_NO_WINDOW", 0, raising=False)
    monkeypatch.setattr(q.time, "sleep", lambda _: None)
    jobs = q.queue(stage.here, stage.repo)
    assert jobs["XY"]["status"] == "Startup failed"
    assert jobs["YX"]["status"] == "Skipped"
    q.subprocess.Popen.assert_called_once()
    call = q.subprocess.Popen.call_args
    assert call.args[0][2:] == [
        str(stage.here / "FallbackDriver/history.py"),
        "M6",
        "XY",
        str(stage.home / "XY"),
        "96",
        "--edge",
        "--shared",
        "--reversal-fallback",
    ]
    assert call.kwargs["env"]["KOBE_WORKER_REPO"] == str(stage.repo)
    with pytest.raises(FileExistsError):
        q.queue(stage.here, stage.repo)
