"""Exact drift-summary equivalence for the finite LTHA history contract."""
import json
import random

import pytest

from components.linear_time_history.runner_and_gui import _linear_drift_extrema


def _reference(lines, stories):
    """Independent pre-optimization row-major scans."""
    return {
        "peak_story_drift_X": max(abs(r[f"{s['story_name']}_drift_X"]) for r in lines for s in stories),
        "peak_story_drift_Y": max(abs(r[f"{s['story_name']}_drift_Y"]) for r in lines for s in stories),
        "minimum_story_drift_X": min(r[f"{s['story_name']}_drift_X"] for r in lines for s in stories),
        "maximum_story_drift_X": max(r[f"{s['story_name']}_drift_X"] for r in lines for s in stories),
        "minimum_story_drift_Y": min(r[f"{s['story_name']}_drift_Y"] for r in lines for s in stories),
        "maximum_story_drift_Y": max(r[f"{s['story_name']}_drift_Y"] for r in lines for s in stories),
    }


def test_linear_drift_extrema_matches_reference():
    rng = random.Random(1928)
    for _ in range(120):
        stories = [{"story_name": f"S{i}"} for i in range(rng.randint(1, 25))]
        rows = [
            {f"{s['story_name']}_drift_{axis}": rng.choice(
                [-0.0, 0.0, -0.02, 0.02, rng.uniform(-0.03, 0.03)])
             for s in stories for axis in "XY"}
            for _ in range(rng.randint(1, 30))
        ]
        actual = _linear_drift_extrema(rows, stories)
        expected = _reference(rows, stories)
        # JSON comparison distinguishes negative and positive zero and key order.
        assert json.dumps(actual) == json.dumps(expected)
        for limit in (0.0, 0.02, 0.025, 0.03):
            for axis in "XY":
                key = f"peak_story_drift_{axis}"
                assert (actual[key] <= limit) == (expected[key] <= limit)


def test_linear_drift_extrema_signed_zero_tie():
    stories = [{"story_name": "S1"}]
    rows = [{"S1_drift_X": -0.0, "S1_drift_Y": 0.0},
            {"S1_drift_X": 0.0, "S1_drift_Y": -0.0}]
    assert json.dumps(_linear_drift_extrema(rows, stories)) == json.dumps(
        _reference(rows, stories))


def test_linear_drift_extrema_empty_is_not_valid():
    with pytest.raises(ValueError, match="empty sequence"):
        _linear_drift_extrema([], [{"story_name": "S1"}])
    with pytest.raises(ValueError, match="empty sequence"):
        _linear_drift_extrema([{}], [])
