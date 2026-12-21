"""Desktop and offline links to the M6 nodal audit. [REF stress_tab.py.md]"""

import hashlib
import json

import pytest

from tools.kobe_recovery import stress_review as review
from tools.kobe_recovery import stress_tab as tab


def phases():
    return [
        {"phase": j, "name": k, "nodes": n, "failures": 0}
        for j, (k, n) in enumerate(
            [("Openings", 1000), ("Walls", 4000), ("Building", 12000)], 1
        )
    ]


def test_partial_phase_and_audit_flags_stay_distinct(tmp_path):
    root = tmp_path / "NodePhases"
    first = root / "Audit"
    second = root / "Selected"
    first.mkdir(parents=True)
    assert "Waiting" in tab.nodal_status(tmp_path)
    (first / "1_Openings.json").write_text(json.dumps(phases()[0]))
    assert "1/3" in tab.nodal_status(tmp_path)
    result = {"phases": phases(), "active_fvds": 40, "status": "SCREEN_COMPLETE"}
    (first / "Report.json").write_text(json.dumps(result))
    second.mkdir()
    (second / "Report.json").write_text("{")
    line = tab.nodal_status(tmp_path)
    assert (
        "3/3" in line
        and "40 FVDs" in line
        and "12,000" in line
        and "Selected · Check files" in line
    )
    result["phases"][1]["failures"] = 2
    (second / "Report.json").write_text(json.dumps(dict(result, active_fvds=20)))
    assert "Selected · Review" in tab.nodal_status(tmp_path)
    (second / "Report.json").write_text(json.dumps(dict(result, phases=phases()[:2])))
    assert "Selected · Check files" in tab.nodal_status(tmp_path)


def test_publish_link_only_for_nonempty_review(tmp_path):
    report = tmp_path / "NodePhases/Review.html"
    report.parent.mkdir()
    report.touch()
    assert not tab.nodal_file(tmp_path)
    assert "NodePhases/Review.html" not in review.render(tmp_path)
    report.write_text("<title>Nodes</title>")
    assert tab.nodal_file(tmp_path) == report
    assert '<a href="NodePhases/Review.html">Nodes + FVDs</a>' in review.render(
        tmp_path
    )


def test_earlier_audit_uses_only_digest_matched_capture_for_count(tmp_path):
    folder = tmp_path / "NodePhases/Audit"
    folder.mkdir(parents=True)
    snapshot = folder / "Capture.json"
    snapshot.write_text('{"scope":{"active_fvd_tags":[105009,105010]}}')
    report = {
        "phases": phases(),
        "status": "SCREEN_COMPLETE",
        "capture_sha256": hashlib.sha256(snapshot.read_bytes()).hexdigest(),
    }
    (folder / "Report.json").write_text(json.dumps(report))
    assert "2 FVDs" in tab.nodal_status(tmp_path)
    snapshot.write_text("{}")
    assert "Check files" in tab.nodal_status(tmp_path)


@pytest.mark.parametrize(
    "group", ["TowerRegions", "TowerSeries", "TowerSelected", "Original"]
)
def test_damped_and_earlier_local_groups_share_the_monitor(tmp_path, group):
    p = tmp_path / "KobeReversal" / group / "XY_4"
    p.mkdir(parents=True)
    receipt = {
        "axis": "XY",
        "divisions": 4,
        "complete": True,
        "balanced": True,
        "through_s": 3.6,
        "accepted_s": 3.6,
        "peak_drift_pct": 0.31,
        "retries": 1,
        "elapsed_s": 1.5,
    }
    (p / "Report.json").write_text(json.dumps(receipt))
    row, path = tab.reversal_rows(tmp_path)[0]
    assert path == p and row[:3] == (group, "XY · 2.5", "Local complete")


def test_published_report_appears_on_refresh(tmp_path, monkeypatch):
    tk = pytest.importorskip("tkinter")
    from tkinter import ttk

    try:
        window = tk.Tk()
    except tk.TclError:
        pytest.skip("Tk display unavailable")
    try:
        window.withdraw()
        callbacks, opened = [], []
        monkeypatch.setattr(tab, "snapshot", lambda _: ([], []))
        monkeypatch.setattr(tab.os, "startfile", opened.append, raising=False)
        monkeypatch.setattr(ttk.Frame, "after", lambda _, ms, fn: callbacks.append(fn))
        frame = tab.stress_tab(
            ttk.Notebook(window), tmp_path / "Fitted_Kobe", lambda: None
        )
        button = next(
            w
            for c in frame.winfo_children()
            for w in c.winfo_children()
            if isinstance(w, ttk.Button) and w["text"] == "Nodes + FVDs"
        )
        assert button.instate(["disabled"])
        path = tmp_path / "Joint_Review/Consistency/NodePhases/Review.html"
        path.parent.mkdir(parents=True)
        path.write_text("<title>FVD</title>")
        callbacks[0]()
        assert not button.instate(["disabled"])
        button.invoke()
        assert opened == [path]
    finally:
        window.destroy()
