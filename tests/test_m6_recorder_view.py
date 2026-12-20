"""Recorder publication tests independent of any running OpenSees domain."""

import json
from copy import deepcopy

import pytest

from tools.kobe_recovery import m6_recorder_view as view

CLOCK = [0.0, 0.005, 0.01, 0.0125]


def building(end):
    count = CLOCK.index(end) + 1
    values = {
        "base_Fx_kN": [0, -80, 40, 5],
        "roof_X_m": [0, 0.003, -0.01, 0.006],
        "max_drift_X": [0, 0.001, 0.002, 0.005],
        "base_Fy_kN": [0, 15, -40, 70],
        "roof_Y_m": [0, -0.021, 0.004, -0.005],
        "max_drift_Y": [0, 0.003, 0.007, 0.001],
    }
    levels = {
        3: {"drift_X": [0, -0.001, 0, 0.005], "drift_Y": [0, 0, -0.007, -0.001]},
        15: {"drift_X": [0, 0, -0.002, 0], "drift_Y": [0, -0.003, 0, 0]},
    }
    return {
        "time_s": CLOCK[:count],
        "building": {k: v[:count] for k, v in values.items()},
        "levels": {i: {k: v[:count] for k, v in r.items()} for i, r in levels.items()},
    }


def test_peaks_pair_signed_simultaneous_values_at_adaptive_times():
    result = view.response_summary(building(0.0125))
    # Rows are endpoint, maximum absolute base force, roof motion and drift.
    assert result["X"] == [
        [0.0125, 5, 6, 0.5, 3],
        [0.005, -80, 3, 0.1, 3],
        [0.01, 40, -10, 0.2, 15],
        [0.0125, 5, 6, 0.5, 3],
    ]
    assert result["Y"] == [
        [0.0125, 70, -5, 0.1, 3],
        [0.0125, 70, -5, 0.1, 3],
        [0.005, 15, -21, 0.3, 15],
        [0.01, -40, 4, pytest.approx(0.7), 3],
    ]


def test_exact_prefix_excludes_later_peaks():
    full = building(0.0125)
    assert view.response_summary(full, 0.01) == view.response_summary(building(0.01))
    assert view.response_summary(full, 0.005) == view.response_summary(building(0.005))
    with pytest.raises(ValueError):
        view.response_summary(full, 0.009)


def progress(axis="XY", end=0.01, **changes):
    return {
        "layout": "M6",
        "orientation": axis,
        "accepted_s": end,
        "target_s": 40.94,
        "status": "DYNAMIC",
        "scope": {"header_attachment": "SHARED_NODES"},
        **changes,
    }


@pytest.fixture
def monitor(tmp_path, monkeypatch):
    dest = tmp_path / "Step_Trials/Direct"
    monkeypatch.setattr(view, "DEST", dest)
    monkeypatch.setattr(
        view, "runs", lambda: [(a, "Trial " + a, dest / a) for a in ("XY", "YX")]
    )
    for axis in ("XY", "YX"):
        (dest / axis).mkdir(parents=True)
        (dest / axis / "Progress.json").write_text(json.dumps(progress(axis)))
    monkeypatch.setattr(view, "read_building", lambda folder, end: building(end))
    monkeypatch.setattr(
        view,
        "read_devices",
        lambda folder, end: {
            "time_s": building(end)["time_s"],
            "end_s": end,
            "orientation": folder.name,
            "devices": [],
        },
    )
    for name in ("read_gauges", "read_headers", "read_iterations"):
        monkeypatch.setattr(view, name, lambda folder, times: {"clock": times})
    return dest


def payload(path, callback):
    text = path.read_text(encoding="utf-8").strip()
    assert text.startswith(callback + "(") and text.endswith(")")
    return json.loads(text[len(callback) + 1 : -1])


def test_snapshot_uses_requested_clock_and_relative_sources(monitor, monkeypatch):
    folder = monitor / "XY"
    (folder / "Building_History.csv").touch()
    data = view.snapshot(folder, progress(end=0.005))
    assert data["end_s"] == 0.005
    assert data["time_s"] == CLOCK[:2]
    for group in ("iterations", "gauges", "headers"):
        assert data[group]["clock"] == CLOCK[:2]
    assert data["sources"]["Building_History.csv"] == "XY/Building_History.csv"
    assert "Opening_Shears.csv" not in data["sources"]
    assert data["members"] == []
    (folder / "Member_History.csv").touch()
    with pytest.raises(ValueError):
        view.snapshot(folder, progress())
    member = progress(step_trial={"member_history_file": "Member_History.csv"})
    monkeypatch.setattr(
        view,
        "read_members",
        lambda folder, end: {"time_s": CLOCK[:3], "members": [123]},
    )
    assert view.snapshot(folder, member)["members"] == [123]
    monkeypatch.setattr(
        view, "read_members", lambda folder, end: {"time_s": CLOCK, "members": [123]}
    )
    with pytest.raises(ValueError):
        view.snapshot(folder, member)


@pytest.mark.parametrize(
    "clock", [[0, 0.01], [0, 0.007, 0.01], [0, float("nan"), 0.01]]
)
def test_clock_disagreements_rejected(monitor, monkeypatch, clock):
    monkeypatch.setattr(
        view, "read_devices", lambda folder, end: {"time_s": clock, "end_s": end}
    )
    with pytest.raises(ValueError):
        view.snapshot(monitor / "XY", progress())


def test_failed_refresh_keeps_last_valid_case_while_other_axis_advances(
    monitor, monkeypatch
):
    cache = {}
    view.publish(cache)
    saved = deepcopy(cache["XY"])
    path = monitor / "Records_XY.js"
    old = path.read_bytes()
    for axis in ("XY", "YX"):
        (monitor / axis / "Progress.json").write_text(
            json.dumps(progress(axis, 0.0125))
        )

    def gauges(folder, times):
        if folder.name == "XY":
            raise ValueError("Incomplete gauge batch")
        return {}

    with monkeypatch.context() as patch:
        patch.setattr(view, "read_gauges", gauges)
        rows = view.publish(cache)
    assert payload(monitor / "Recorder_List.js", "receiveList")["cases"] == rows
    assert (
        "error" in rows[0] and rows[0]["accepted"] == 0.0125 and rows[0]["end"] == 0.01
    )
    assert "error" not in rows[1] and rows[1]["end"] == 0.0125
    assert cache["XY"] == saved and path.read_bytes() == old
    assert payload(monitor / "Records_YX.js", "receiveCase")["time_s"] == CLOCK
    recovered = view.publish(cache)[0]
    assert "error" not in recovered and recovered["end"] == 0.0125
    assert payload(path, "receiveCase")["time_s"] == CLOCK


def test_checkpoints_never_interpolate_or_include_future_peaks(monitor, monkeypatch):
    data = building(0.0125)
    data.update(time_s=[0.0, 2.45, 3.0, 3.109], end_s=3.109)
    monkeypatch.setattr(view, "snapshot", lambda *args: data)
    item = view.export_case("XY", monitor / "XY", {})
    assert set(item["checkpoints"]) == {"2.45", "3.0"}
    assert item["checkpoints"]["3.0"]["X"][3][3] == 0.2
    assert item["summary"]["X"][3][3] == 0.5


def test_late_summary_failure_is_not_published(monitor, monkeypatch):
    cache = {}
    view.publish(cache)
    file = monitor / "Records_XY.js"
    old = file.read_bytes()
    (monitor / "XY/Progress.json").write_text(json.dumps(progress(end=0.0125)))

    def broken(data):
        raise ValueError("Bad peak pair")

    monkeypatch.setattr(view, "response_summary", broken)
    row = view.publish(cache)[0]
    assert "error" in row
    assert cache["XY"]["end"] == 0.01
    assert file.read_bytes() == old


def test_missing_receipt_no_cache_then_recovery_and_closed_status(monitor):
    cache = {}
    receipt = monitor / "XY/Progress.json"
    receipt.write_text("{")
    row = view.publish(cache)[0]
    assert "error" in row and "end" not in row and "XY" not in cache
    assert not (monitor / "Records_XY.js").exists()
    receipt.write_text(json.dumps(progress()))
    row = view.publish(cache)[0]
    assert "error" not in row and not row["closed"]
    receipt.write_text(json.dumps(progress(status="FAILED")))
    updated = view.publish(cache)[0]
    assert updated["closed"] and updated["stamp"] == row["stamp"]
    receipt.write_text("{")
    stale = view.publish(cache)[0]
    assert (
        "error" in stale
        and stale["end"] == row["end"]
        and stale["stamp"] == row["stamp"]
    )


@pytest.mark.parametrize("change", [{"orientation": "YX"}, {"layout": "M5"}])
def test_cached_endpoint_still_checks_case_identity(monitor, change):
    cache = {}
    view.publish(cache)
    saved = deepcopy(cache["XY"])
    path = monitor / "Records_XY.js"
    old = path.read_bytes()
    (monitor / "XY/Progress.json").write_text(json.dumps(progress(**change)))
    row = view.publish(cache)[0]
    assert "error" in row and row["stamp"] == saved["stamp"]
    assert cache["XY"] == saved and path.read_bytes() == old


def test_deleted_snapshot_rebuilt_even_at_unchanged_time(monitor):
    cache = {}
    view.publish(cache)
    path = monitor / "Records_XY.js"
    old = path.read_bytes()
    path.unlink()
    row = view.publish(cache)[0]
    assert "error" not in row and path.read_bytes() == old


def test_nonfinite_data_cannot_replace_valid_case(monitor, monkeypatch):
    cache = {}
    view.publish(cache)
    path = monitor / "Records_XY.js"
    old = path.read_bytes()
    (monitor / "XY/Progress.json").write_text(json.dumps(progress(end=0.0125)))
    monkeypatch.setattr(
        view, "read_headers", lambda folder, times: {"sample": [float("nan")]}
    )
    row = view.publish(cache)[0]
    assert "error" in row and row["end"] == 0.01
    assert cache["XY"]["end"] == 0.01 and path.read_bytes() == old
