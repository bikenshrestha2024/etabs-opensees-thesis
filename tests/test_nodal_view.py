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


@pytest.mark.parametrize(
    ("layout", "midpoint"),
    [("M2", None), ("M4", None), ("M6", None), ("M6", True), ("M6", False)],
)
def test_monitor_inverted_pilot_and_reject_wrong_workers(
    tmp_path, monkeypatch, layout, midpoint
):
    import sys
    from types import SimpleNamespace

    fitted = tmp_path / "Fitted_Kobe"
    data = tmp_path / "Joint_Review/Consistency"
    data.mkdir(parents=True)
    sha = "a" * 64
    (data / "PatchedQuad.json").write_text(json.dumps({"native_module_sha256": sha}))
    plan = "Adaptive_3"
    if midpoint is not None:
        plan += "_ReleasedUpperArm" if midpoint else "_UpperArmControl"
    root = fitted / "Inverted/Verification" / sha / plan
    folder = root / ("Cube" if layout == "M6" else "Layouts/" + layout) / "YX"
    folder.mkdir(parents=True)
    trial = {"scope": layout, "device_layout": "Inverted", "bounded_intervals": 3}
    if midpoint is not None:
        trial["midpoint"] = {"released": midpoint}
    (folder / "Trial.json").write_text(json.dumps(trial))
    (folder / "Progress.json").write_text(
        json.dumps(
            {
                "worker_pid": 9,
                "orientation": "YX",
                "accepted_s": 0.01,
                "status": "DYNAMIC",
            }
        )
    )
    cmd = ["python", "layout_native", "--inverted", layout, "YX", "--pilot-steps", "3"]
    if midpoint is not None:
        cmd.append("--terminal-audit")
        if midpoint:
            cmd.append("--upper-arm-release")
    processes = SimpleNamespace(
        Process=lambda pid: SimpleNamespace(cmdline=lambda: cmd), Error=OSError
    )
    monkeypatch.setitem(sys.modules, "psutil", processes)

    def row():
        ((values, where),), _ = tab.snapshot(fitted)
        assert where == folder
        return values

    assert row()[:3] == (
        layout + " YX",
        "Inverted V / " + plan.replace("_", " "),
        "DYNAMIC",
    )
    if midpoint is not None:
        cmd.remove("--terminal-audit")
        assert "Inactive" in row()[2]
        cmd.append("--terminal-audit")
    cmd.remove("--inverted")
    assert "Inactive" in row()[2]
    cmd.append("--inverted")
    assert row()[2] == "DYNAMIC"
    cmd.append("--pilot-half")
    assert "Inactive" in row()[2]
    cmd.pop()
    cmd[2] = "M0"
    assert "Inactive" in row()[2]
    if midpoint is not None:
        progress_path = folder / "Progress.json"
        progress = json.loads(progress_path.read_bytes())
        progress["status"] = "BOUNDED SOLVER COMPLETE"
        progress_path.write_text(json.dumps(progress))
        assert row()[2] == "Check files"
        (folder / "Terminal").mkdir()
        (folder / "Terminal/Report.json").write_text(
            json.dumps(
                {
                    "released": midpoint,
                    "nodes": 20755,
                    "equations": 74100,
                    "time_s": 0.01,
                }
            )
        )
        assert row()[2] == "Pilot complete"
    (folder / "Trial.json").write_text(json.dumps(dict(trial, device_layout="TwinIn")))
    assert row()[2] == "Check files"
