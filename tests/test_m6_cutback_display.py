"""Candidate evidence never uses Direct as its destination or exit signal."""

import json
import sys

import pytest

from tools.kobe_recovery import m6_direct_queue as queue
from tools.kobe_recovery import m6_response_watch as view


def prepare(monkeypatch, tmp_path, dest):
    monkeypatch.chdir(tmp_path)
    queue.DEST.mkdir(parents=True)
    for name in (
        "Evidence.json",
        "Retry_History.html",
        "Evidence.html",
        "Exit.json",
        "Level_Layout.html",
    ):
        (queue.DEST / name).write_text("original")
    dest.mkdir()
    start = {
        "trial": "a" * 64,
        "profile": queue.trial_profile(dest),
        "alongside": False,
        "pid": queue.os.getpid(),
        "reuse_through": None,
    }
    if dest == queue.PLANNED_DEST:
        import hashlib
        from pathlib import Path

        from tools.kobe_recovery import m6_substep_plan as plan

        start["reuse_through"] = [3.31, 3.45]
        start["planned_grids"] = {
            axis: {
                "axis": axis,
                "through_s": end,
                "intervals": 5,
                "substeps": 10,
                "journal_sha256": "e" * 64,
                "reference_sha256": "b" * 64,
                "grid_sha256": "c" * 64,
                "adapter_sha256": hashlib.sha256(
                    Path(plan.__file__).read_bytes()
                ).hexdigest(),
            }
            for axis, end in zip(queue.AXES, start["reuse_through"], strict=True)
        }
    (dest / "Start.json").write_text(json.dumps(start))
    rows = []
    for axis in queue.AXES:
        folder = dest / axis
        folder.mkdir()
        receipt = {
            "layout": "M6",
            "orientation": axis,
            "accepted_s": 0.15,
            "elapsed_dynamic_s": 90,
            "target_s": 40.94,
            "failed_attempts": 0,
            "step_trial": dict(start["profile"], trial_sha256=start["trial"]),
            "status": "DYNAMIC",
        }
        if dest == queue.PLANNED_DEST:
            receipt["step_trial"]["planned_grid"] = start["planned_grids"][axis]
        (folder / "Progress.json").write_text(json.dumps(receipt))
    for prefix in (queue.CUTBACK_LABELS[dest], "Direct"):
        rows.extend(
            [
                [f"{prefix} {a}", "DYNAMIC", "0.150000", "0", "10", "2", "ETA"]
                for a in queue.AXES
            ]
        )
    queue.publish(rows, 11, "Research only", dest=dest)
    calls = []

    def summary(folder, end):
        assert folder.parent == dest
        calls.append((folder.name, end))
        return {"incomplete_tail": True}

    monkeypatch.setattr(view, "summary", summary)
    monkeypatch.setattr(view, "link_studios", lambda: pytest.fail("Studio write"))
    monkeypatch.setattr(
        view, "reversal_links", lambda _: pytest.fail("Direct evidence")
    )
    return calls, rows


@pytest.mark.parametrize("dest", list(queue.CUTBACK_LIMITS))
def test_isolated_candidate(monkeypatch, tmp_path, dest):
    calls, rows = prepare(monkeypatch, tmp_path, dest)
    view.publish({}, candidate=dest.name)
    assert calls == [("XY", 0.15), ("YX", 0.15)]
    data = view.read(dest / "Evidence.json")
    assert data["candidate"] == dest.name and len(data["retry_rows"]) == 2
    for axis in queue.AXES:
        assert not data["rejections"][axis]["pending"]
    evidence = (dest / "Evidence.html").read_text(encoding="utf-8")
    history = (dest / "Retry_History.html").read_text(encoding="utf-8")
    assert dest.name in evidence and dest.name in history
    assert queue.trial_budget(dest) in evidence
    assert "Progress.html" in history and "Retry_History.html" in evidence
    queue.publish(rows, 11, "Research only", dest=dest)
    assert 'href="Evidence.html"' in (dest / "Progress.html").read_text(
        encoding="utf-8"
    )
    assert all(item.read_text() == "original" for item in queue.DEST.iterdir())


def test_watch_waits_for_candidate_exit(monkeypatch, tmp_path):
    dest = queue.CARRY_DEST
    calls, _ = prepare(monkeypatch, tmp_path, dest)
    monkeypatch.setattr(sys, "argv", ["watch", "--candidate", dest.name, "--watch"])
    ticks = iter([False, True])

    def stop(seconds):
        assert seconds == 8
        if next(ticks):
            (dest / "Exit.json").write_text("{}")

    monkeypatch.setattr(view.time, "sleep", stop)
    view.main()
    assert len(calls) == 6


def test_wrong_carry_receipt_and_controller(monkeypatch, tmp_path):
    dest = queue.CARRY_DEST
    calls, _ = prepare(monkeypatch, tmp_path, dest)
    path = dest / "XY/Progress.json"
    p = view.read(path)
    del p["step_trial"]["carry_halves"]
    path.write_text(json.dumps(p))
    view.publish({}, candidate=dest.name)
    data = view.read(dest / "Evidence.json")
    assert data["rejections"]["XY"]["pending"]
    assert data["rows"][0][-1] == "—"
    assert calls == [("YX", 0.15)]
    live = dest / "Live.json"
    live.write_text(json.dumps(dict(view.read(live), controller=1)))
    with pytest.raises(ValueError, match="queue"):
        view.publish({}, candidate=dest.name)


def test_cli_cannot_write_direct_or_studio(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    for options in [["Direct"], ["../Direct"], ["CarryHalves", "--link-studios"]]:
        monkeypatch.setattr(sys, "argv", ["watch", "--candidate", *options])
        with pytest.raises(SystemExit) as error:
            view.main()
        assert error.value.code == 2
    with pytest.raises(ValueError):
        view.publish({}, candidate="../Direct")
    monkeypatch.setitem(view.CANDIDATES, "CarryHalves", view.DEST)
    with pytest.raises(ValueError, match="Redirected"):
        view.publish({}, candidate="CarryHalves")
    assert not queue.DEST.exists()


def test_layout_writes_only_to_selected_queue(monkeypatch, tmp_path):
    from tools.kobe_recovery import m6_level_layout as layout

    dest = queue.GUARDED_DEST
    prepare(monkeypatch, tmp_path, dest)
    monitor = view.RetryMonitor()
    monitor.geometry = {axis: (None, None, {}) for axis in queue.AXES}
    seen = []

    def compare(folder, headers):
        seen.append(folder)
        return {"sha256": "test"}

    monkeypatch.setattr(layout, "compare", compare)
    monkeypatch.setattr(layout, "page", lambda *args, **kwargs: "guarded page")
    data = {
        "candidate": dest.name,
        "rejections": {axis: {"events": [{}]} for axis in queue.AXES},
    }
    monitor.publish_layout(data)
    assert seen == [dest] and data["level_layout"] == "test"
    assert (dest / "Level_Layout.html").read_text() == "guarded page"
    assert (queue.DEST / "Level_Layout.html").read_text() == "original"


def test_candidate_hash_and_reuse_are_per_orientation(monkeypatch, tmp_path):
    dest = queue.EARLY_DEST
    prepare(monkeypatch, tmp_path, dest)
    p = view.read(dest / "YX/Progress.json")
    start = view.read(dest / "Start.json")
    start["reuse_through"] = [2.85, 2.69]
    p["step_trial"]["planned_grid"] = {"axis": "YX", "through_s": 2.69}
    assert view.candidate_receipt(p, start)
    p["step_trial"]["planned_grid"]["through_s"] = 2.85
    assert not view.candidate_receipt(p, start)
    p["step_trial"]["planned_grid"]["through_s"] = 2.69
    p["step_trial"]["trial_sha256"] = "b" * 64
    assert not view.candidate_receipt(p, start)


def test_planned_display_rejects_missing_and_mismatched_evidence(monkeypatch, tmp_path):
    dest = queue.PLANNED_DEST
    prepare(monkeypatch, tmp_path, dest)
    start = view.read(dest / "Start.json")
    live = view.read(dest / "Live.json")
    for pair in (None, [3.31], [3.31, float("nan")], [True, 3.45], [3.32, 3.45]):
        start["reuse_through"] = pair
        (dest / "Start.json").write_text(json.dumps(start))
        with pytest.raises(ValueError):
            view.candidate_rows(dest, live)
    p = view.read(dest / "XY/Progress.json")
    start["reuse_through"] = [3.31, 3.45]
    p["step_trial"]["planned_grid"]["grid_sha256"] = "d" * 64
    assert not view.candidate_receipt(p, start)
    p["step_trial"]["planned_grid"] = start["planned_grids"]["YX"]
    assert not view.candidate_receipt(p, start)
    del p["step_trial"]["plan_policy"]
    assert not view.candidate_receipt(p, start)
