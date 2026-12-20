"""Clock intervals must match the native committed and rejected journals."""

import pytest

from tools.kobe_recovery.m6_retry_timing import measure


def fixture():
    return (
        [
            {"t": 1.00, "elapsed_s": 100, "failed": 2},
            {"t": 1.00, "elapsed_s": 100, "failed": 2, "attempts": 3},
            {"t": 1.01, "elapsed_s": 160, "failed": 3},
        ],
        [
            {"time_s": "1", "failed_attempts": "2", "iterations": "3"},
            {"time_s": "1.005", "failed_attempts": "3", "iterations": "4"},
            {"time_s": "1.01", "failed_attempts": "3", "iterations": "2"},
        ],
        [{"start_s": 1.00, "iterations": 24}, {"start_s": 1.01, "iterations": 24}],
    )


def test_failed_step_and_overlapping_observations():
    sleep = [
        {
            "source": "Windows Power-Troubleshooter, event 1",
            "sleep_utc_s": 201,
            "wake_utc_s": 211,
            "previous": {"wall": 200, "elapsed_s": 100, "t": 1},
            "following": {"wall": 230, "elapsed_s": 120, "t": 1.005},
        }
    ]
    data = measure(*fixture(), sleep, 1, 1.01)
    assert data["seconds_per_10ms"] == pytest.approx(50)
    assert data["seconds_per_iteration"] == pytest.approx(50 / 30)
    assert data["rejected_pct"] == pytest.approx(80)
    assert data["accepted_steps"] == 2 and data["retries"] == 1


@pytest.mark.parametrize("issue", ["gap", "changed", "missing", "rollback", "nan"])
def test_invalid_or_incomplete_timing(issue):
    obs, rows, events = fixture()
    if issue == "gap":
        obs.pop()
    if issue == "changed":
        obs[1]["elapsed_s"] += 3
    if issue == "missing":
        events.clear()
    if issue == "rollback":
        obs[-1]["elapsed_s"] = 10
    if issue == "nan":
        obs[-1]["elapsed_s"] = float("nan")
    with pytest.raises(ValueError):
        measure(obs, rows, events, [], 1, 1.01)
