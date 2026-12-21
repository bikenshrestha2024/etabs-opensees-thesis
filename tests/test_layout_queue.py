"""Queue tests. No OpenSees extension or Windows process required."""

import json
import os
from pathlib import Path

import pytest

from tools.kobe_recovery import layout_queue as q


def batch():
    return [
        {"layout": m, "orientation": a, "status": "waiting", "reason": ""}
        for m in q.ORDER
        for a in q.AXES
    ]


def next_job(rows, paused=False, ram=14, commit=15, disk=100):
    return q.eligible(rows, paused, ram, commit, disk)[0]


def test_all_layouts_are_dispatched_once_per_direction():
    rows = batch()
    assert len(rows) == 14
    assert rows[0]["layout"] == rows[1]["layout"] == "M6"
    rows[0].update(status="running", reason="GRAVITY")
    assert next_job(rows) is None
    rows[0].update(reason="DYNAMIC")
    assert next_job(rows) == rows[1]
    rows[1].update(status="running", reason="DYNAMIC")
    assert next_job(rows) is None
    rows[0]["status"] = "complete"
    assert next_job(rows) == rows[2] and rows[2]["layout"] == "M0"
    rows[1]["status"] = "complete"
    ordered = []
    while job := next_job(rows):
        ordered.append(job["layout"] + job["orientation"])
        job["status"] = "complete"
    assert ordered == [f"M{i}{a}" for i in range(6) for a in ("XY", "YX")]


@pytest.mark.parametrize(
    "kw", [{"paused": True}, {"ram": 7.99}, {"disk": 23.9}, {"commit": 10.4}]
)
def test_do_not_start_on_limits(kw):
    assert next_job(batch(), **kw) is None


def test_protect_partial_and_wrong_layout(tmp_path):
    folder = q.location(tmp_path, "M6", "XY")
    assert q.observe(tmp_path, "M6", "XY", {})["status"] == "waiting"
    folder.mkdir(parents=True)
    assert q.observe(tmp_path, "M6", "XY", {})["status"] == "held"
    state = {
        "layout": "M5",
        "orientation": "XY",
        "accepted_s": 0.0,
        "status": "ASSEMBLY",
        "target_s": 40.94,
        "worker_pid": 31,
    }
    path = folder / "Progress.json"
    path.write_text(json.dumps(state))
    assert "Wrong case" in q.observe(tmp_path, "M6", "XY", {})["reason"]
    state.update(status="FAILED", layout="M6", failure="cutback limit")
    path.write_text(json.dumps(state))
    held = q.observe(tmp_path, "M6", "XY", {})
    assert held["reason"] == "cutback limit"
    assert next_job([held, *batch()[1:]]) is None
    with pytest.raises(ValueError):
        q.launch(tmp_path, held, {})


def test_dead_pid_is_not_resumed(tmp_path, monkeypatch):
    f = q.location(tmp_path, "M0", "YX")
    f.mkdir(parents=True)
    (f / "Progress.json").write_text(
        json.dumps(
            {
                "layout": "M0",
                "orientation": "YX",
                "accepted_s": 0.0,
                "status": "ASSEMBLY",
                "target_s": 40.94,
                "worker_pid": 31,
            }
        )
    )
    monkeypatch.setattr(q, "active", lambda *args: False)
    row = q.observe(tmp_path, "M0", "YX", {})
    assert row["status"] == "held" and "Lost worker" in row["reason"]


def test_endpoint_needs_verified_energy_and_gauges(tmp_path, monkeypatch):
    p = {
        "status": "FULL SOLVER COMPLETE",
        "full_record": True,
        "accepted_states": 4095,
        "accepted_s": 40.94,
        "energy": {"status": "PASS"},
        "path_end_policy": "PRESERVE_LAST_AT_ENDPOINT",
    }
    gauge = {
        "ASSEMBLED_EQUILIBRIUM/0/" + key: 0
        for key in (
            "l2_force_kN",
            "l2_moment_kNm",
            "unclassified_equation_count",
            "ambiguous_equation_count",
            "node_equation_query_failures",
        )
    }
    checks = {
        str(t): {
            "time_s": t,
            "motion_checked": True,
            "gauge": gauge,
            "energy": {"status": "PASS"},
        }
        for t in (3.31, 5.0, 40.94)
    }
    f = tmp_path / "Kobe_Checkpoints.json"
    f.write_text(json.dumps(checks))
    with pytest.raises((ValueError, OSError, KeyError)):
        q.completed(tmp_path, p)
    monkeypatch.setattr(q.native, "verify_wall_balance", lambda *args: None)
    assert q.completed(tmp_path, p)
    for key, value in (
        ("accepted_s", 3.31),
        ("full_record", False),
        ("accepted_states", 4094),
        ("energy", {"status": "FAIL"}),
    ):
        with pytest.raises(ValueError):
            q.completed(tmp_path, {**p, key: value})
    checks["5.0"]["motion_checked"] = False
    f.write_text(json.dumps(checks))
    with pytest.raises(ValueError):
        q.completed(tmp_path, p)


def test_verify_live_basis():
    if "KOBE_NATIVE_BATCH" not in os.environ:
        pytest.skip("Private dual test ledgers")
    root = Path(os.environ["KOBE_NATIVE_BATCH"])
    items = q.direct.read(root / "Prepared.json")
    for a in q.AXES:
        p = q.location(root, "M6", a)
        now = q.direct.read(p / "Progress.json")
        item = items["M6" + a]
        q.verify_basis(p, now, item)
        with pytest.raises(ValueError):
            q.verify_basis(p, now, {**item, "links": 40, "demand_sha256": "0" * 64})


def test_studio_batch_location(tmp_path):
    from tools.kobe_recovery import m6_direct_view as app

    path = tmp_path / "M6_Edge_Kobe" / "Load_Path" / "Step_Trials" / "Direct"
    assert app.batch_file(path) is None
    html = tmp_path / "Fitted_Kobe" / "Batch.html"
    html.parent.mkdir()
    html.touch()
    assert app.batch_file(path) is None
    html.write_text("batch")
    assert app.batch_file(path) == html and app.batch_file(path.parent) is None


def test_stop_holds_dispatch_and_binds_to_exact_clock(tmp_path, monkeypatch):
    folder = q.location(tmp_path, "M6", "XY")
    folder.mkdir(parents=True)
    path = folder / "Progress.json"
    path.write_text(
        json.dumps(
            {
                "layout": "M6",
                "orientation": "XY",
                "status": "DYNAMIC",
                "worker_pid": 55,
                "accepted_s": 2.58,
                "target_s": 40.94,
            }
        )
    )
    (folder / "Stopped.json").write_text(
        json.dumps({"progress_sha256": q.direct.digest(path)})
    )
    monkeypatch.setattr(q, "verify_basis", lambda *args: None)
    monkeypatch.setattr(
        q, "active", lambda *args: pytest.fail("Consulted a potentially recycled PID")
    )
    row = q.observe(tmp_path, "M6", "XY", {})
    assert row["stopped"] and row["status"] == "held" and row["accepted_s"] == 2.58
    assert next_job([row, *batch()[1:]]) is None
    path.write_text(path.read_text() + " ")
    assert "Stop notice differs" in q.observe(tmp_path, "M6", "XY", {})["reason"]
