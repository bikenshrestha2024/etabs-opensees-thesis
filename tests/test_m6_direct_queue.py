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


def test_isolated_early_queue_starts_both_and_compares_matching_axes(
    tmp_path, monkeypatch
):
    from types import SimpleNamespace

    psutil = pytest.importorskip("psutil")
    monkeypatch.chdir(tmp_path)
    q.DEST.mkdir(parents=True)
    marker = q.DEST / "Live.json"
    marker.write_bytes(b"preserve")
    monkeypatch.setattr(q, "running", lambda: set())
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
        assert args[-1] == "--early-cutback"
        launches.append(args[-2])
        return SimpleNamespace(pid=77, poll=lambda: 0, returncode=0)

    def show(folder, axis, label, *args):
        assert folder.name == axis
        return (label, "DYNAMIC", "0.100000", "0", "10", "1", "Today")

    def compare(reference, trial, end, **kw):
        assert kw["early_cutback"] and end == 0.1
        assert reference.parent == q.DEST and trial.parent == q.EARLY_DEST
        assert reference.name == trial.name
        comparisons.append(trial.name)
        return {}

    monkeypatch.setattr(q, "compare", compare)
    monkeypatch.setattr(q, "show", show)
    monkeypatch.setattr(q.subprocess, "Popen", start)
    monkeypatch.setattr(q.subprocess, "CREATE_NO_WINDOW", 0, raising=False)
    with pytest.raises(ValueError):
        q.queue(alongside=True, early_cutback=True)
    q.queue(early_cutback=True)
    assert launches == comparisons == ["XY", "YX"]
    assert marker.read_bytes() == b"preserve"
    assert "8 iterations at 10 ms" in (q.EARLY_DEST / "Progress.html").read_text(
        encoding="utf-8"
    )
    assert (
        q.read(q.EARLY_DEST / "Start.json")["profile"]["full_step_max_iterations"] == 8
    )
    with pytest.raises(FileExistsError):
        q.queue(early_cutback=True)
