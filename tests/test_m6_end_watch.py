"""Watch only accepted M6 milestones and preserve concurrently published receipts."""

import json

import pytest

from tools.kobe_recovery import m6_end_watch as watch


def test_schedule_transient_failure_and_full_terminal():
    assert watch.targets(2.85, False) == [2, 2.5, 2.75, 2.8]
    assert watch.targets(2.895, True)[-2:] == [2.88, 2.895]
    assert watch.targets(3.31, True).count(3.31) == 1
    assert watch.targets(40.94, True) == [
        2,
        2.5,
        2.75,
        2.8,
        2.88,
        3,
        3.31,
        *range(5, 41, 5),
        40.94,
    ]
    assert not watch.targets(0, True)


def test_commit_number_is_independent_of_step_size(tmp_path):
    ledger = tmp_path / "Committed_Iterations.csv"
    ledger.write_bytes(b"time_s,dt_s\n0.01,0.01\n0.015,0.005\n0.02,0.005\n0.03,")
    assert watch.committed(tmp_path, 0.02, 4, [0.02]) == [(3, 0.02)]
    with pytest.raises(ValueError, match="committed"):
        watch.committed(tmp_path, 0.02, 4, [0.017])
    with pytest.raises(ValueError, match="ledger"):
        watch.committed(tmp_path, 0.03, 5, [0.03])


def test_competing_publisher_owns_destination(tmp_path, monkeypatch):
    run = tmp_path / "SharedPair" / "XY"
    run.mkdir(parents=True)
    dest = tmp_path / "End_Transfer" / "XY_000003"
    events = []

    def publisher(folder, through):
        events.append("race")
        dest.mkdir(parents=True)
        raise FileExistsError

    def wait(seconds):
        events.append("wait")
        (dest / "Summary.json").write_text('{"ready":true}')

    def verify(folder, destination, info, count, t):
        assert info == {"ready": True} and folder == run and destination == dest
        events.append("verified")

    monkeypatch.setattr(watch, "audit", publisher)
    monkeypatch.setattr(watch.time, "sleep", wait)
    monkeypatch.setattr(watch, "verify", verify)
    watch.ensure(run, 3, 0.03)
    watch.ensure(run, 3, 0.03)
    assert events == ["race", "wait", "verified", "verified"]


def test_digest_excludes_later_live_appends(tmp_path):
    p = tmp_path / "record"
    p.write_bytes(b"abcdef")
    assert watch.digest(p, 3) == watch.hashlib.sha256(b"abc").hexdigest()
    with pytest.raises(ValueError, match="Short"):
        watch.digest(p, 7)


def test_existing_receipt_with_wrong_output_is_rejected(tmp_path, monkeypatch):
    run = tmp_path / "SharedPair" / "YX"
    run.mkdir(parents=True)
    dest = tmp_path / "End_Transfer" / "YX_000001"
    dest.mkdir(parents=True)
    for base, names in ((run, watch.INPUTS | watch.PREFIXES), (dest, watch.OUTPUTS)):
        for filename in names:
            path = base / filename
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"accepted")
    good = watch.hashlib.sha256(b"accepted").hexdigest()
    info = {
        "orientation": "YX",
        "committed_steps": 1,
        "through_s": 0.01,
        "watched": 16,
        "ends_per_step": 67,
        "checked_end_actions": 67,
        "projected_actions": 2,
        "inputs": dict.fromkeys(watch.INPUTS, good),
        "csv_prefixes": {name: {"bytes": 8, "sha256": good} for name in watch.PREFIXES},
        "output_sha256": dict.fromkeys(watch.OUTPUTS, good),
    }
    (dest / "Summary.json").write_text(json.dumps(info))
    monkeypatch.setattr(watch, "audit", lambda *_: pytest.fail("Unexpected re-audit"))
    watch.ensure(run, 1, 0.01)
    (dest / "Joint_Sums.csv").write_bytes(b"changed")
    with pytest.raises(ValueError, match="Changed digest"):
        watch.ensure(run, 1, 0.01)
    assert (dest / "Joint_Sums.csv").read_bytes() == b"changed"


def test_failed_at_initial_state_has_no_dynamic_snapshot(tmp_path):
    state = {
        "layout": "M6",
        "orientation": "XY",
        "status": "FAILED",
        "accepted_s": 0.0,
        "target_s": 40.94,
    }
    done = set()
    watch.process(tmp_path, tmp_path / "XY", state, done)
    assert not done


def test_wait_for_both_terminals_and_publish_only_once(tmp_path, monkeypatch):
    pair = tmp_path / "SharedPair"
    pair.mkdir()
    (pair / "Pair.json").write_text(json.dumps({"XY": "XY", "YX": "YX"}))
    calls = []

    def finish(axis):
        run = pair / axis
        run.mkdir()
        p = {
            "status": "FAILED",
            "accepted_s": 0.01,
            "accepted_states": 2,
            "target_s": 40.94,
            "orientation": axis,
            "layout": "M6",
            "scope": {"header_attachment": "SHARED_NODES"},
        }
        (run / "Progress.json").write_text(json.dumps(p))
        (run / "Committed_Iterations.csv").write_text("time_s,dt_s\n0.01,0.01\n")

    monkeypatch.setattr(watch, "ensure", lambda folder, *args: calls.append(folder.name))
    monkeypatch.setattr(watch, "refresh", lambda root: calls.append("corner"))
    done = set()
    finish("XY")
    assert watch.poll(tmp_path, done) == (False, False)
    assert watch.poll(tmp_path, done) == (False, False)
    finish("YX")
    assert watch.poll(tmp_path, done) == (True, False)
    assert calls == ["XY", "corner", "YX", "corner"]
