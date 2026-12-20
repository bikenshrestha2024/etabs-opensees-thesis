"""Native evidence is published once for Tk and both Studio links."""

import json

import pytest

from tools.kobe_recovery import m6_response_watch as w


def case(folder):
    p = {
        "orientation": "XY",
        "layout": "M6",
        "target_s": 40.94,
        "status": "DYNAMIC",
        "accepted_s": 2.48,
        "elapsed_dynamic_s": 4400,
        "failed_attempts": 5,
        "step_trial": w.PROFILE,
    }
    (folder / "Progress.json").write_text(json.dumps(p))
    (folder / "Rejected_Iterations.csv").write_text(
        "failure_index,attempt\n"
        + "".join(f"{i},{i + 250}\n" for i in range(1, 7))
        + "7,"
    )
    return p, ["Trial XY", "DYNAMIC", "2.480000", "5", "5", "1.2", "Tomorrow"]


def events():
    r = {
        "start_s": 2.48,
        "target_s": 2.49,
        "dt_s": 0.01,
        "node": 24055,
        "dof": "RY",
        "xyz": [15.5, 11.5, 64.6],
        "members": ["FLOOR <876>"],
        "limit": 1.0e-7,
        "norm": 0.001,
        "algorithm": "Newton",
        "iterations": 24,
        "code": -3,
        "norm_deltaR": 100.0,
        "next_dt_s": None,
        "next_s": None,
        "recovered": False,
        "correction": 1.0e-4,
        "unit": "rad",
        "rollback40": True,
        "header": {"object": "831", "story": 17, "correction_j_minus_i_m": -0.00015},
    }
    return {
        "events": [
            dict(r, failure_index=i, start_s=t)
            for i, t in enumerate([2.2, 2.42, 2.42, 2.46, 2.47, 2.48], 1)
        ],
        "pending": False,
    }


def test_new_failure_before_next_commit_and_half_step(tmp_path, monkeypatch):
    m = w.RetryMonitor()
    p, row = case(tmp_path)
    info = events()
    monkeypatch.setattr(m, "events", lambda *_: info)
    now = (tmp_path / "Progress.json").stat().st_mtime
    _, v = m.inspect(tmp_path, "XY", p, row, now, False)
    assert row[1] == "Retrying" and row[3] == "6" and row[-1] == "—"
    assert v[1:6] == ("3", "—", "2.49", "24055 RY", "831")
    assert v[-1] == "Unreached"
    info["events"][-1].update(next_dt_s=0.005, next_s=2.485)
    assert w.retry_row("XY", info, 2.485, "—")[-2:] == ("5", "Unreached")
    info["events"][-1]["recovered"] = True
    assert w.retry_row("XY", info, 2.49, "—")[-1] == "Reached"


@pytest.mark.parametrize(
    "status,stale", [("FAILED", False), ("Check worker exit", False), ("DYNAMIC", True)]
)
def test_never_predict_stale_or_stopped(tmp_path, monkeypatch, status, stale):
    p, row = case(tmp_path)
    row[1] = status
    m = w.RetryMonitor()
    monkeypatch.setattr(m, "events", lambda *_: events())
    _, v = m.inspect(tmp_path, "XY", p, row, 100, stale)
    assert row[-1] == v[2] == "—"
    if status != "DYNAMIC":
        assert row[1] == status


def test_eta_uses_recent_slow_rate_and_ends_at_milestone(tmp_path, monkeypatch):
    p, row = case(tmp_path)
    p["failed_attempts"] = 6
    (tmp_path / "Progress.json").write_text(json.dumps(p))
    m = w.RetryMonitor()
    m.samples["XY"] = [(3800, 2.45)]
    monkeypatch.setattr(m, "events", lambda *_: events())
    now = (tmp_path / "Progress.json").stat().st_mtime
    _, v = m.inspect(tmp_path, "XY", p, row, now, False)
    assert v[2] == w.stamp(now + 0.97 * 600 / 0.03)
    p["accepted_s"] = 3.45
    p["elapsed_dynamic_s"] += 2500
    row[2] = "3.450000"
    (tmp_path / "Progress.json").write_text(json.dumps(p))
    assert m.inspect(tmp_path, "XY", p, row, now, False)[1][2] == "Reached"


def test_linked_views_share_snapshot_and_escape_native_names(tmp_path, monkeypatch):
    _p, _row = case(tmp_path)
    info = events()
    d = {
        "sample_npt": "NPT",
        "audit": "",
        "rejections": {"XY": info},
        "retry_rows": [w.retry_row("XY", info, 2.48, "—")],
    }
    html = w.history_html(d)
    assert "FLOOR &lt;876&gt;" in html and "<876>" not in html
    assert "j−i mm" in html and "40 matched" in html
    assert "Retry_History.html" in w.retry_table(d)
    info["pending"] = True
    assert w.retry_row("XY", info, 2.48, "—")[-1] == "Pending"
    assert w.retry_row("XY", {"events": [], "pending": False}, 1, "—")[1] == "Before"


def test_changed_source_hides_estimate_without_breaking_receipt(tmp_path, monkeypatch):
    monkeypatch.setattr(w, "DEST", tmp_path)
    d = tmp_path / "XY"
    d.mkdir()
    _p, row = case(d)
    (tmp_path / "Live.json").write_text(json.dumps({"rows": [row], "updated": "test"}))
    monkeypatch.setattr(w, "summary", lambda *_: {"incomplete_tail": True})
    w.publish({})
    data = json.loads((tmp_path / "Evidence.json").read_bytes())
    assert data["retry_rows"][0][-1] == "Pending"
    assert data["rows"][0][-1] == "—"
    assert data["audit"].startswith("XY")


def test_replace_only_recognized_temporary_frame(tmp_path, monkeypatch):
    page = tmp_path / "results.html"
    old = '<section id="m6-evidence"><iframe id="m6-window-watch" src="Window_245_345/Window.html"></iframe><iframe src="Evidence.html"></iframe></section>'
    monkeypatch.setattr(w, "DEST", tmp_path)
    monkeypatch.setattr(w, "verify", lambda: (page, {}))
    (tmp_path / "Retry_History.html").write_text("history")
    page.write_text(old.replace("Window.html", "Other.html"))
    with pytest.raises(ValueError):
        w.link_studios()
    page.write_text(old)
    w.link_studios()
    w.link_studios()
    assert (tmp_path / "Before_Retry_Link.html").read_text() == old
    assert "m6-window-watch" not in page.read_text()
    assert page.read_text().count("Evidence.html") == 1


def test_device_work_includes_smaller_steps():
    from tools.kobe_recovery.m6_committed_summary import devices

    history = [
        {
            "time_s": t,
            "element_tag": 7,
            "source_frame": "15",
            "force_response_type": "basicForce",
            "signed_force_kN": force,
            "relative_displacement_m": x,
        }
        for t, force, x in [(0.0, 0.0, 0.0), (0.005, 4.0, 0.001), (0.01, 0.0, 0.002)]
    ]
    report = {"devices": {}, "fvd": {}, "energy": {"device_kJ": 0.0}}
    it = devices(history, {7: {"source_frame": 15}}, {7: 1e5}, report)
    for work in (0, 0.002, 0.004):
        report["energy"]["device_kJ"] = work
        next(it)
    assert report["energy"]["integrated_device_kJ"] == pytest.approx(0.004)
    assert report["energy"]["device_work_difference_kJ"]["peak_abs"] == 0


def test_live_queue_and_studio_agree_on_pending_retry(tmp_path, monkeypatch):
    from tools.kobe_recovery import m6_direct_queue as q

    monkeypatch.setattr(q, "DEST", tmp_path)
    d = tmp_path / "XY"
    d.mkdir()
    p, _ = case(d)
    p["worker_pid"] = 7
    path = d / "Progress.json"
    path.write_text(json.dumps(p))
    row = q.show(d, "XY", "Trial XY", path.stat().st_mtime + 1, [], "Starting", {7})
    assert row[1] == "Retrying" and row[3] == "6" and row[-1] == "—"
    (d / "Rejected_Iterations.csv").write_text("failure_index,attempt\n2,2\n")
    broken = q.show(d, "XY", "Trial XY", path.stat().st_mtime + 1, [], "Starting", {7})
    assert broken[1] == "Verify retries" and broken[-1] == "—"


def test_slow_window_does_not_revert_to_fast_startup_average():
    p = {"status": "DYNAMIC", "accepted_s": 2.48, "elapsed_dynamic_s": 4400}
    samples = [(3800, 2.45), (3960, 2.465), (4090, 2.475)]
    assert w.remaining(p, 1, samples) == pytest.approx(
        (40.94 - 2.48) * (0.6 * 4400 / 2.48 + 0.4 * 600 / 0.03)
    )


def test_xy_control_links_only_follow_matching_recovered_event(tmp_path, monkeypatch):
    monkeypatch.setattr(w, "DEST", tmp_path / "Direct")
    e = {"header": {"object": "722"}, "start_s": 2.54, "recovered": True, "node": 22167}
    data = {"rejections": {"XY": {"events": [e]}}}
    directory = tmp_path / "Direct_W42"
    directory.mkdir()
    report = directory / "W42.json"
    assert not w.reversal_links(data)
    report.write_text(json.dumps({"direct_event": e}))
    assert not w.reversal_links(data)
    (directory / "W42.png").touch()
    assert "../Direct_W42/W42.png" in w.reversal_links(data)
    e["header"].update(depth_m=1.5, spandrel="S4")
    assert "../Direct_W42/W42.png" in w.reversal_links(data)
    e["header"]["element"] = 9000099
    assert not w.reversal_links(data)
    del e["header"]["element"]
    data["rejections"]["XY"]["pending"] = True
    assert not w.reversal_links(data)
    data["rejections"]["XY"]["pending"] = False
    e["node"] = 200
    assert not w.reversal_links(data)
    report.write_text("{")
    assert not w.reversal_links(data)


def test_group_status_cannot_use_a_smaller_success_or_out_of_window_attempt():
    r = events()
    r["events"][-1]["recovered"] = True
    r["intervals"] = [
        {
            "failures": [5, 6],
            "start_s": 2.47,
            "target_s": 2.49,
            "recovered": False,
            "steps": [{"time_s": 2.485, "dt_s": 0.005, "iterations": 3}],
        }
    ]
    r["events"].append(
        {
            **r["events"][-1],
            "failure_index": 7,
            "start_s": 3.45,
            "target_s": 3.46,
            "node": 98765,
            "recovered": False,
        }
    )
    r["intervals"].append(
        {
            "failures": [7],
            "start_s": 3.45,
            "target_s": 3.46,
            "steps": [],
            "recovered": False,
        }
    )
    display = w.interval_text("YX", r)
    assert "2.49 s still open" in display and "3.46" not in display
    attempt = w.retry_row("YX", r, 3.45, "Reached")
    assert attempt[3] == "2.49" and attempt[-1] == "Reached"
    assert "98765" not in w.retry_table(
        {"retry_rows": [attempt], "rejections": {"YX": r}}
    )
    assert "3.46" in w.interval_table({"rejections": {"YX": r}})
    r["pending"] = True
    assert not w.interval_table({"rejections": {"YX": r}})
    assert "Checking" in w.interval_text("YX", r)


def test_iteration_cost_only_shown_for_audited_attempts():
    from tools.kobe_recovery.m6_retry_audit import iteration_cost

    report = events()
    report["intervals"] = [
        {
            "failures": [6],
            "start_s": 2.48,
            "target_s": 2.49,
            "recovered": False,
            "steps": [],
        }
    ]
    report["cost"] = iteration_cost(
        [{"time_s": 2.48, "dt_s": 0.01, "iterations": 8}],
        report["events"],
        {"max_iterations": 24},
    )
    data = {"rejections": {"XY": report}}
    assert "90% of window iterations" in w.interval_text("XY", report)
    assert "90.0%" in w.cost_table(data)
    report["pending"] = True
    assert w.cost_table(data) == ""
    assert "%" not in w.interval_text("XY", report)


def test_linear_warning_hides_eta_and_reports_distinct_reason(tmp_path, monkeypatch):
    monitor = w.RetryMonitor()
    p, upper = case(tmp_path)
    error = {"pending": True, "linear_error": "Check tangent.", "events": []}
    monkeypatch.setattr(monitor, "events", lambda *_: error)
    report, _ = monitor.inspect(
        tmp_path, "XY", p, upper, (tmp_path / "Progress.json").stat().st_mtime, False
    )
    assert upper[1] == "Check linear solve" and upper[-1] == "—"
    assert w.interval_text("XY", report) == "XY · Check tangent."


def test_finish_scenarios_use_same_clocks_and_no_stale_projection(
    tmp_path, monkeypatch
):
    p, row = case(tmp_path)
    p["failed_attempts"] = 6
    (tmp_path / "Progress.json").write_text(json.dumps(p))
    m = w.RetryMonitor()
    m.samples["XY"] = [(3800, 2.45), (4050, 2.46)]
    monkeypatch.setattr(m, "events", lambda *_: events())
    now = (tmp_path / "Progress.json").stat().st_mtime
    report, _ = m.inspect(tmp_path, "XY", p, row, now, False)
    pace = report["pace"]
    assert pace["mean_s_per_10ms"] == pytest.approx(44 / 2.48)
    assert pace["recent_s_per_10ms"] == pytest.approx(200)
    assert pace["remaining_hours_recent"] == pytest.approx(200 * (40.94 - 2.48) / 36)
    assert pace["remaining_hours"] == pytest.approx(
        w.remaining(p, 0, m.samples["XY"]) / 3600
    )
    assert "60%" in w.pace_table({"rejections": {"XY": report}})
    assert "200.0" in w.pace_line("XY", report)
    report, _ = m.inspect(tmp_path, "XY", p, row, now, True)
    assert not report.get("pace")
    assert not w.pace_table({"rejections": {"XY": report}})


def test_cost_focus_separates_trial_corrections_and_failed_steps():
    report = events()
    for e in report["events"]:
        e.update(exhausted=True, iterations=24, algorithm="Newton", code=-3, dt_s=0.01)
    report["events"][-1]["dt_s"] = 0.005
    section = w.retry_focus({"rejections": {"XY": report}})
    assert "24055 RY" in section
    assert "28" in section
    report["pending"] = True
    assert w.retry_focus({"rejections": {"XY": report}}) == ""


def test_study_window_does_not_hide_later_failures():
    report = events()
    e = dict(
        report["events"][-1],
        failure_index=7,
        start_s=3.45,
        target_s=3.46,
        node=19514,
        dof="UX",
    )
    report["events"].append(e)
    assert w.retry_row("XY", report, 3.45, "Reached")[1] == "3"
    assert "Latest retry #7" in w.latest_text("XY", report)
    assert "19514 UX" in w.latest_text("XY", report)
    section = w.retry_focus({"rejections": {"XY": report}})
    assert section.count("19514 UX") == 1 and "From 3.45 s" in section
    report["pending"] = True
    assert "19514" not in w.latest_text("XY", report)
