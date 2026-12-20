import json

import pytest

from tools.kobe_recovery import m6_direct_queue as q


def test_two_slot_admission():
    assert q.slot(11, 2, 90) != "Ready"
    assert q.slot(9.9, 1, 90) != "Ready"
    assert q.slot(14, 0, 59) != "Ready"
    assert q.slot(10, 1, 60) == "Ready"


def test_no_stale_eta():
    receipt = {"status": "DYNAMIC", "accepted_s": 1, "elapsed_dynamic_s": 500}
    assert q.remaining(receipt, 0, []) == pytest.approx(39.94 * 500)
    assert q.remaining(receipt, 181, []) is None
    assert q.remaining(dict(receipt, status="FAILED"), 1, []) is None
    assert q.remaining(dict(receipt, accepted_s=0.01), 1, []) is None


def test_progress_separates_trials_and_strict_reference(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    p = q.DEST / "XY"
    p.mkdir(parents=True)
    path = p / "Progress.json"
    d = {
        "orientation": "XY",
        "layout": "M6",
        "target_s": 40.94,
        "worker_pid": 13,
        "status": "DYNAMIC",
        "accepted_s": 0.5,
        "elapsed_dynamic_s": 200,
        "failed_attempts": 3,
        "gauge": {"ASSEMBLED_EQUILIBRIUM/0/max_force_kN": 17.2},
        "step_trial": q.PROFILE,
    }
    path.write_text(json.dumps(d))
    (p / "Committed_Iterations.csv").write_text("0.5,0.005,3,3,1,1,1e-07\n")

    def show(active):
        return q.show(
            p, "XY", "Trial XY", path.stat().st_mtime + 10, [], "Starting", active
        )

    row = show({13})
    assert row[1:6] == ("DYNAMIC", "0.500000", "3", "5", "17.200")
    assert show(set())[1] == "Check worker exit"
    q.publish([row], 6, "Test <note>")
    assert "Test &lt;note&gt;" in (q.DEST / "Progress.html").read_text(encoding="utf-8")
    for edit in [
        {"orientation": "YX"},
        {"status": "FULL SOLVER COMPLETE"},
        {"step_trial": dict(q.PROFILE, tolerance=0.1)},
    ]:
        path.write_text(json.dumps(dict(d, **edit)))
        with pytest.raises(ValueError):
            show({13})


@pytest.mark.parametrize(
    "guarded,carry,reuse,seven",
    [
        (False, False, False, False),
        (True, False, False, False),
        (True, True, False, False),
        (True, False, True, False),
        (False, False, False, True),
    ],
)
@pytest.mark.parametrize("performance", [False, True])
def test_isolated_early_queue_starts_both_and_compares_matching_axes(
    tmp_path, monkeypatch, guarded, carry, performance, reuse, seven
):
    dest = q.GUARDED_DEST if guarded else q.EARLY_DEST
    policy = {"guarded_cutback": True} if guarded else {"early_cutback": True}
    if seven:
        dest = q.SEVEN_DEST
        policy = {"seven_cutback": True}
    if carry:
        dest = q.CARRY_DEST
        policy["carry_halves"] = True
    if reuse:
        from tools.kobe_recovery import m6_substep_plan as grid

        dest = q.PLANNED_DEST
        policy["reuse_through"] = [3.31, 3.45]

        def read_plan(folder, axis, end):
            assert folder == q.DEST / axis
            assert end == (3.31 if axis == "XY" else 3.45)
            return {1: (1, 1)}, {"axis": axis, "through_s": end}

        monkeypatch.setattr(grid, "guarded_schedule", read_plan)
    policy["performance_cores"] = performance
    plan = {"logical_processors": {"XY": [2, 4, 6], "YX": [10, 12, 14]}}
    monkeypatch.setattr(
        q,
        "performance_plan",
        lambda: plan if performance else pytest.fail("Unrequested affinity"),
    )
    budget = 7 if seven else 10 if guarded else 8
    from types import SimpleNamespace

    psutil = pytest.importorskip("psutil")
    monkeypatch.chdir(tmp_path)
    q.DEST.mkdir(parents=True)
    marker = q.DEST / "Live.json"
    marker.write_bytes(b"preserve")
    monkeypatch.setattr(q, "running", lambda **kwargs: set())
    monkeypatch.setattr(q, "commit_gib", lambda: 12)
    monkeypatch.setattr(q, "storage_gib", lambda: 25)
    monkeypatch.setattr(
        psutil, "virtual_memory", lambda: SimpleNamespace(available=11 * 2**30)
    )
    monkeypatch.setattr(q.time, "sleep", lambda _: None)
    ticks = iter(range(100, 9000, 70))
    monkeypatch.setattr(q.time, "time", lambda: next(ticks))
    launches = []
    comparisons = []

    def start(args, **kw):
        if performance:
            assert args[3] == str(q.CORES) and json.loads(args[4]) == plan
        trial, axis, *options = args[5 if performance else 3 :]
        assert trial == str(q.TRIAL)
        assert options == (
            [
                "--seven-cutback"
                if seven
                else "--guarded-cutback"
                if guarded
                else "--early-cutback"
            ]
            + (["--carry-halves"] if carry else [])
            + (["--reuse-through", "3.31" if axis == "XY" else "3.45"] if reuse else [])
        )
        launches.append(axis)
        return SimpleNamespace(pid=77, poll=lambda: 0, returncode=0)

    def show(folder, axis, label, *args):
        assert folder.name == axis
        return (label, "DYNAMIC", "0.100000", "0", "10", "1", "Today")

    def compare(reference, trial, end, **kw):
        assert kw["early_cutback"] and end == 0.1
        assert reference.parent == q.DEST and trial.parent == dest
        assert reference.name == trial.name
        comparisons.append(trial.name)
        return {}

    monkeypatch.setattr(q, "compare", compare)
    monkeypatch.setattr(q, "show", show)
    monkeypatch.setattr(q.subprocess, "Popen", start)
    monkeypatch.setattr(q.subprocess, "CREATE_NO_WINDOW", 0, raising=False)
    with pytest.raises(ValueError):
        q.queue(alongside=True, early_cutback=True)
    q.queue(**policy)
    assert launches == comparisons == ["XY", "YX"]
    assert marker.read_bytes() == b"preserve"
    assert f"{budget} iterations at 10 ms" in (dest / "Progress.html").read_text(
        encoding="utf-8"
    )
    assert q.read(dest / "Start.json")["profile"]["full_step_max_iterations"] == budget
    start_record = q.read(dest / "Start.json")
    assert start_record["profile"].get("carry_halves", False) is carry
    if seven:
        records = q.read(dest / "Launched.json")
        assert list(records) == ["XY", "YX"]
        assert (
            start_record["started"]
            < records["XY"]["started"]
            < records["YX"]["started"]
        )
        assert records["XY"]["pid"] == 77
        assert start_record["trial"] == q.digest(q.TRIAL)
        assert "SevenCutback" in q.read(dest / "Live.json")["note"]
    if reuse:
        assert start_record["profile"]["plan_policy"] == grid.PLAN_POLICY
        assert start_record["planned_grids"] == {
            a: {"axis": a, "through_s": end}
            for a, end in zip(("XY", "YX"), policy["reuse_through"], strict=True)
        }
        assert "independent timing" in q.read(dest / "Live.json")["note"]
        assert not q.GUARDED_DEST.exists()
    else:
        assert "plan_policy" not in start_record["profile"]
        assert "planned_grids" not in start_record
    assert ("Windows P-core" in q.read(dest / "Live.json")["note"]) is performance
    if performance:
        assert start_record["affinity"] == plan
        assert start_record["affinity_helper_sha256"] == q.digest(q.CORES)
    else:
        assert "affinity" not in start_record
    with pytest.raises(FileExistsError):
        q.queue(**policy)


def test_no_reservation_if_unavailable(tmp_path, monkeypatch):
    pytest.importorskip("psutil")
    from tools.kobe_recovery import m6_performance_cores as cores

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(q, "running", lambda: set())

    def unavailable():
        raise ValueError("No classes")

    monkeypatch.setattr(cores, "plan", unavailable)
    with pytest.raises(RuntimeError, match="Omit --performance-cores"):
        q.queue(guarded_cutback=True, performance_cores=True)
    with pytest.raises(ValueError, match="requires"):
        q.queue(carry_halves=True)
    with pytest.raises(ValueError, match="combine"):
        q.queue(guarded_cutback=True, carry_halves=True, reuse_through=[0.1, 0.1])
    assert not q.HOME.exists()


def test_carry_receipt_rejects_plain_guarded_policy(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    folder = q.CARRY_DEST / "XY"
    folder.mkdir(parents=True)
    settings = dict(q.PROFILE, full_step_max_iterations=10)
    state = {
        "orientation": "XY",
        "layout": "M6",
        "target_s": q.TARGET,
        "step_trial": settings,
    }
    (folder / "Progress.json").write_text(json.dumps(state))
    with pytest.raises(ValueError, match="carry policy"):
        q.show(folder, "XY", "Carry XY", 0, [], "Starting", set())


def test_seven_queue_no_reservation_with_other_study_or_worker(tmp_path, monkeypatch):
    pytest.importorskip("psutil")
    monkeypatch.chdir(tmp_path)
    for change in (
        {"alongside": True},
        {"early_cutback": True},
        {"guarded_cutback": True},
        {"carry_halves": True},
        {"reuse_through": [1, 1]},
    ):
        with pytest.raises(ValueError):
            q.queue(seven_cutback=True, **change)
    monkeypatch.setattr(
        q, "running", lambda *, exclusive: {225} if exclusive else set()
    )
    with pytest.raises(RuntimeError, match="active"):
        q.queue(seven_cutback=True)
    assert not q.SEVEN_DEST.exists()


def test_seven_detects_second_controller_and_module_worker(tmp_path, monkeypatch):
    from types import SimpleNamespace

    psutil = pytest.importorskip("psutil")
    monkeypatch.chdir(tmp_path)
    command = ["python.exe", "-m", "tools.kobe_recovery.m6_direct_queue"]
    process = SimpleNamespace(
        pid=-2,
        info={"name": "python.exe"},
        cwd=lambda: str(tmp_path),
        cmdline=lambda: command,
    )
    monkeypatch.setattr(psutil, "process_iter", lambda _: [process])
    with pytest.raises(RuntimeError, match="controller"):
        q.running(exclusive=True)
    command[-1] = "tools.kobe_recovery.m6_direct_trial"
    assert q.running(exclusive=True) == {-2}
