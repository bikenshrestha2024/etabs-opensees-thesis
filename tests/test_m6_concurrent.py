"""Separate admission, paired process hold, and read-only reporting."""

from types import SimpleNamespace

import pytest

from tools.kobe_recovery import m6_direct_queue as q
from tools.kobe_recovery import m6_reference_hold as h
from tools.kobe_recovery import m6_response_watch as w


@pytest.mark.parametrize(
    "args,label",
    [
        ((4, 11, 60, 2, False), "Ready"),
        ((4, 11, 60, 3, False), "Ready"),
        ((4, 11, 60, 3, True), "First solver starting"),
        ((4, 11, 60, 4, False), "Four workers active"),
        ((1, 12, 60, 2, False), "RAM pressure"),
        ((5, 9.5, 60, 2, False), "Commit headroom"),
        ((4, 11, 10, 2, False), "Waiting for storage"),
    ],
)
def test_alongside_never_replaces_default_policy(args, label):
    assert q.concurrent_slot(*args) == label
    assert q.slot(5, 2, 100) != "Ready"


def test_hold_rejects_wrong_process_or_reused_folder(tmp_path, monkeypatch):
    monkeypatch.setattr(h, "DIRECT", tmp_path)
    folder = tmp_path / "XY"
    receipt = dict(layout="M6", orientation="XY", target_s=40.94, status="DYNAMIC")
    cmd = [
        "python",
        "-u",
        "RevisionDriver/history.py",
        "M6",
        "XY",
        str(folder),
        "96",
        "--edge",
        "--shared",
    ]
    assert h.identity_matches("XY", folder, receipt, cmd, False)
    assert not h.identity_matches("YX", folder, receipt, cmd, False)
    assert not h.identity_matches("XY", tmp_path, receipt, cmd, False)
    assert not h.identity_matches(
        "XY", folder, dict(receipt, status="FAILED"), cmd, False
    )
    assert not h.identity_matches("XY", folder, receipt, cmd, True)
    assert h.identity_matches(
        "XY",
        folder,
        dict(receipt, step_trial={"tolerance": 1e-7}),
        [
            "python",
            "-B",
            "-u",
            "StepDriverConcurrent/m6_direct_trial.py",
            "XY",
            "--alongside",
        ],
        True,
    )


def test_hold_resume_on_exit_and_exception(tmp_path, monkeypatch):
    events = []

    class Worker:
        def __init__(self, pid):
            self.pid = pid
            self.n = 0

        def create_time(self):
            return self.pid

        def is_running(self):
            self.n += 1
            return self.pid < 3 or self.n == 1 or self.pid == 4

        def suspend(self):
            events.append(("pause", self.pid))

        def resume(self):
            events.append(("resume", self.pid))

    def error(_):
        raise RuntimeError("abort monitor")

    monkeypatch.setattr(h, "STATE", tmp_path / "Hold.json")
    monkeypatch.setattr(h, "checked", lambda axis, folder, pid, trial: Worker(pid))
    monkeypatch.setattr(h, "time", SimpleNamespace(time=lambda: 111, sleep=error))
    with pytest.raises(RuntimeError, match="abort monitor"):
        h.monitor([1, 2, 3, 4])
    assert events == [("pause", 1), ("pause", 2), ("resume", 1), ("resume", 2)]
    assert h.read(h.STATE)["cases"]["YX"]["status"] == "Resumed"


def test_hold_banner_removes_stale_finish():
    data = {
        "rows": [
            ["Trial XY"],
            ["Trial YX"],
            ["Strict XY", "DYNAMIC", "Tomorrow"],
            ["Original YX", "DYNAMIC", "Today"],
        ]
    }
    held = {"updated": 50, "cases": {"XY": {"status": "Paused in memory"}}}
    assert w.override_holds(data, held, 60)["rows"][2] == [
        "Strict XY",
        "Paused in memory",
        "—",
    ]
    assert w.override_holds(data, held, 151)["rows"][2] == [
        "Strict XY",
        "Verify pause",
        "—",
    ]
    assert data["rows"][3][-1] == "Today"


def test_no_match_for_stale_studio_page(tmp_path, monkeypatch):
    monkeypatch.setattr(w, "DEST", tmp_path)
    page = tmp_path / "page.html"
    monkeypatch.setattr(w, "verify", lambda: (page, {}))
    page.write_text("<p>Invalid</p>")
    with pytest.raises(ValueError, match="linked dashboard"):
        w.link_studios()
    (tmp_path / "Evidence.html").write_text("details")
    page.write_text(
        '<h1>Results</h1><p id="m6-direct"><a href="Progress.html">old</a></p>'
    )
    w.link_studios()
    w.link_studios()
    after = page.read_text(encoding="utf8")
    assert after.count('id="m6-evidence"') == 1
    assert 'id="m6-direct"' not in after
    assert "Progress.html" in (tmp_path / "Before_Evidence_Link.html").read_text()


def test_live_peaks_stop_at_visible_clock(tmp_path, monkeypatch):
    import json

    monkeypatch.setattr(w, "DEST", tmp_path)
    cases = [["Trial " + axis, "DYNAMIC", "0.150000"] for axis in ["XY", "YX"]]
    (tmp_path / "Live.json").write_text(json.dumps(dict(rows=cases, updated="Manual")))
    for a in ["XY", "YX"]:
        d = tmp_path / a
        d.mkdir()
        (d / "Progress.json").write_text(
            json.dumps(
                dict(orientation=a, step_trial=True, accepted_s=0.16, target_s=40.94)
            )
        )
    times = []

    def inspect(folder, stop):
        times.append(stop)
        return {"incomplete_tail": True}

    monkeypatch.setattr(w, "summary", inspect)
    w.publish({})
    assert times == [0.15, 0.15]
    report = w.read(tmp_path / "Evidence.json")
    assert report["metrics"][0][1] == "—"
    assert not report["results"]
