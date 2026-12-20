import json
import pytest
from tools.kobe_recovery import m6_direct_queue as q


def test_two_slot_admission():
    assert q.slot(11, 2, 90) != "Ready"
    assert q.slot(9.9, 1, 90) != "Ready"
    assert q.slot(14, 0, 59) != "Ready"
    assert q.slot(10, 1, 60) == "Ready"


def test_no_stale_eta():
    receipt = dict(status="DYNAMIC", accepted_s=1, elapsed_dynamic_s=500)
    assert q.remaining(receipt, 0, []) == pytest.approx(39.94 * 500)
    assert q.remaining(receipt, 181, []) is None
    assert q.remaining(dict(receipt, status="FAILED"), 1, []) is None
    assert q.remaining(dict(receipt, accepted_s=0.01), 1, []) is None


def test_progress_separates_trials_and_strict_reference(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    p = q.DEST / "XY"
    p.mkdir(parents=True)
    path = p / "Progress.json"
    d = dict(
        orientation="XY",
        layout="M6",
        target_s=40.94,
        worker_pid=13,
        status="DYNAMIC",
        accepted_s=0.5,
        elapsed_dynamic_s=200,
        failed_attempts=3,
        gauge={"ASSEMBLED_EQUILIBRIUM/0/max_force_kN": 17.2},
        step_trial=q.PROFILE,
    )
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
        dict(orientation="YX"),
        dict(status="FULL SOLVER COMPLETE"),
        dict(step_trial=dict(q.PROFILE, tolerance=0.1)),
    ]:
        path.write_text(json.dumps(dict(d, **edit)))
        with pytest.raises(ValueError):
            show({13})
