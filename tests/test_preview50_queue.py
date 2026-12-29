"""Held Preview50 plans must never act as Studio submissions."""

import json
import sys
from copy import deepcopy

import pytest

from tools.preview50_queue import stage as q


@pytest.mark.parametrize(
    "key,value",
    [
        ("beam_axial", 1.0),
        ("tolerance", 1e-5),
        ("dt_s", 0.005),
        ("modes", 96),
        ("orientation", "YX"),
        ("duration_s", 40),
        ("peak_window", False),
        ("braces", "YIELD_ONLY"),
        ("host_policy", "RETAIN"),
        ("cd_factor", 1.15),
    ],
)
def test_plan_must_match_original(key, value):
    plan = dict(q.SETTINGS, event="Gorkha", start_s=41.785, duration_s=7.5)
    q._check_plan(plan, "Gorkha", 41.785, 7.5)
    with pytest.raises(ValueError):
        q._check_plan(dict(plan, **{key: value}), "Gorkha", 41.785, 7.5)


def test_order_no_repeated_jobs_or_p36_replays():
    assert q.ORDER[0] == ("M5", "Gorkha")
    assert len(q.ORDER) == 14
    assert set(q.ORDER) == {
        (f"M{i}", e) for i in range(7) for e in ("Loma Prieta", "Gorkha")
    }


def test_immutable_and_no_release_on_mutation(tmp_path):
    file = tmp_path / "plan.json"
    expected = {"jobs": [{"state": "HELD", "id": "M5"}]}
    q._publish(file, expected)
    q._verify(file, expected)
    with pytest.raises(FileExistsError):
        q._publish(file, {})
    for edit in ("add", "release"):
        data = deepcopy(expected)
        if edit == "add":
            data["jobs"].append(data["jobs"][0])
        else:
            data["jobs"][0]["state"] = "RUNNING"
        file.write_text(json.dumps(data), encoding="utf8")
        with pytest.raises(ValueError):
            q._verify(file, expected)


def test_missing_or_cross_model_elastic_evidence_is_blocking(tmp_path):
    job = {"layout": "M5", "model_sha256": "m", "config_sha256": "c"}
    receipt = tmp_path / "SolvedM5.json"
    assert not q._solved(receipt, job)
    data = {
        "model_sha256": "m",
        "config_sha256": "c",
        "status": "FINISHED",
        "jobs": [{"key": k, "status": "DONE"} for k in sorted(q.STAGES)],
    }
    receipt.write_text(json.dumps(data))
    assert q._solved(receipt, job)
    for change in (
        {"config_sha256": "wrong"},
        {"model_sha256": "other"},
        {"jobs": data["jobs"][:-1]},
        {"jobs": data["jobs"][:1] * 13},
    ):
        receipt.write_text(json.dumps(dict(data, **change)))
        assert not q._solved(receipt, job)


def test_attempt_including_interrupted_attempt_blocks_repeat(tmp_path):
    job = {"id": "M5_Gorkha_XY_ULS_1", "layout": "M5", "plan": {"event": "Gorkha"}}
    assert not q._attempted(tmp_path, tmp_path, job)
    path = tmp_path / "Attempts" / job["id"]
    path.mkdir(parents=True)
    assert q._attempted(tmp_path, tmp_path, job)
    other = (
        tmp_path / "07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER/M5_Gorkha_XY_ULS_123_456"
    )
    other.mkdir(parents=True)
    assert q._attempted(tmp_path, tmp_path / "alternate", job)


def test_workers_and_insufficient_memory_hold():
    assert q._resource_holds(7, 8, 64)
    assert q._resource_holds(0, 4, 64)
    assert q._resource_holds(0, 5, 17)
    assert not q._resource_holds(0, 5, 20)


def test_elastic_engine_or_modified_binary_cannot_release_a_job(tmp_path, monkeypatch):
    paths = [
        tmp_path / folder / "components/nonlinear_time_history/damped_outrigger.py"
        for folder in ("Engine", "OpenSees_Runtime_V118")
    ]
    args = (tmp_path / "Engine", tmp_path)
    assert "missing" in q._runtime_hold(*args)
    for path in paths:
        path.parent.mkdir(parents=True)
        path.write_bytes(b"old")
    monkeypatch.setattr(q, "P36_RUNNER", q._sha(paths[0]))
    assert "P36" in q._runtime_hold(*args)
    for path in paths:
        path.write_bytes(b"new")
    assert "unreviewed" in q._runtime_hold(*args)


def test_snapshot_commands_expose_no_run_mode(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["stage.py", "run"])
    with pytest.raises(SystemExit) as exc:
        q._main()
    assert exc.value.code != 0
