"""P28 history replay never treats a short run or a new capacity as a solved building."""

import pytest

from components.nbc105 import p28_history as h


def test_gate_separates_trials_from_full_records():
    gate = {
        "accepted_channels_finite": True,
        "time_monotonic": True,
        "full_record_completed": False,
        "requested_duration_s": 3.5,
        "achieved_time_s": 3.5,
        "full_record_duration_s": 30,
    }
    assert h.duration_class(gate, 2.125, "COMPLETED_TRUNCATED_TRIAL") == "WINDOW"
    with pytest.raises(ValueError):
        h.duration_class(
            dict(gate, full_record_completed=True), 0, "COMPLETED_FULL_RECORD"
        )
    with pytest.raises(ValueError):
        h.duration_class(
            dict(gate, achieved_time_s=2), 2.125, "COMPLETED_TRUNCATED_TRIAL"
        )
    full = dict(
        gate, full_record_completed=True, requested_duration_s=30, achieved_time_s=30
    )
    assert h.duration_class(full, 0, "COMPLETED_FULL_RECORD") == "FULL"
    with pytest.raises(ValueError):
        h.duration_class(full, 1, "COMPLETED_FULL_RECORD")


def test_same_area_ribs_use_actual_projection_and_clear_length():
    brace = {
        "width_m": 0.35,
        "wall_m": 0.016,
        "length_m": 4.841487,
        "ribs_m": [0.09, 0.014],
        "yield_kN": 9113.52,
    }
    a, b = [
        h.rib_check(brace, 3.56741175, 34.9527, 10, x, y)
        for x, y in [(90, 14), (70, 18)]
    ]
    assert a["area_mm2"] == pytest.approx(b["area_mm2"])
    assert a["shortening_use"] == pytest.approx(1.871733, rel=1e-5)
    # The whole face of the tube buckles before the rib of 70 x 18 mm helps, see strip_buckling.
    assert b["shortening_use"] == pytest.approx(1.824776, rel=1e-5)
    assert b["shortening_no_restraint"] > b["shortening_use"]
    assert b["shortening_full_length_side"] == pytest.approx(0.966484, rel=1e-5)
    assert a["inertia_mm4"] > b["inertia_mm4"]


def test_replay_keeps_all_overloads_and_separates_side_checks():
    rows = [
        {"check": key, "member": i, "storey": 1, "demand": u, "limit": 1, "use": u}
        for key in ("brace_compression", "brace_shortening")
        for i, u in enumerate((1.2, 1.1, 0.7))
    ]
    peaks, flags = h.envelope(rows)
    assert len(flags) == 4
    assert [r["over"] for r in peaks] == [2, 2]
    assert {p["check"]: p["side"] for p in peaks} == {
        "brace_compression": True,
        "brace_shortening": False,
    }
    with pytest.raises(ValueError):
        h.envelope([dict(rows[0], use=float("nan"))])
