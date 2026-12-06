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



def test_prepared_story_sampling_preserves_order_and_binary_values():
    """[REF docs/source/components/linear_time_history/runner_and_gui.py.md]"""
    import struct
    from components.linear_time_history.runner_and_gui import (
        _prepare_story_channels, _sample_story_channels,
    )

    class Ops:
        def __init__(self, t):
            self.t = t
            self.calls = []

        def nodeDisp(self, node):
            self.calls.append(("disp", node))
            values = [node*self.t*.0001, -node*self.t*.00023, 0., 0., 0.,
                      node*self.t*.000001]
            return values if node % 2 else values[:3]

        def nodeAccel(self, node):
            self.calls.append(("accel", node))
            return [node*self.t*.003, -node*self.t*.002, 0.]

    def reference(ops, stories, offsets, factor, committed):
        row = {"time_s": committed["end_time_s"]}
        for story in stories:
            disp = ops.nodeDisp(story["node"])
            acceleration = ops.nodeAccel(story["node"])
            row[f"{story['story_name']}_UX_m"] = (float(disp[0])-offsets[story["node"]][0])*factor
            row[f"{story['story_name']}_UY_m"] = (float(disp[1])-offsets[story["node"]][1])*factor
            row[f"{story['story_name']}_RZ_rad"] = float(disp[5])-offsets[story["node"]][5] if len(disp)>5 else 0.
            row[f"{story['story_name']}_UX_relative_accel_m_s2"] = float(acceleration[0])*factor
            row[f"{story['story_name']}_UY_relative_accel_m_s2"] = float(acceleration[1])*factor
        for i, story in enumerate(stories):
            for axis, col in (("X", "UX"), ("Y", "UY")):
                current = row[f"{story['story_name']}_{col}_m"]
                below = row[f"{stories[i-1]['story_name']}_{col}_m"] if i else 0.0
                row[f"{story['story_name']}_drift_{axis}"] = (current-below)/story["height"]
        return row

    for count in (1, 25):
        stories = [{"story_name": f"S{i+1}", "node": i+1, "height": 3.8}
                   for i in range(count)]
        offsets = {i: [i*.0001, -i*.0002, 0., 0., 0., .00001]
                   for i in range(1, count+1)}
        for height in (3.8, 4.2):
            stories[0]["height"] = height
            prepared = _prepare_story_channels(stories)
            for t in (0., .005, .125, 25.):
                for factor in (1., .001):
                    a, b = Ops(t), Ops(t)
                    committed = {"end_time_s": t}
                    expected = reference(a, stories, offsets, factor, committed)
                    actual = _sample_story_channels(b, prepared, offsets, factor, committed)
                    assert list(actual) == list(expected)
                    assert struct.pack(f"!{len(actual)}d", *actual.values()) == struct.pack(
                        f"!{len(expected)}d", *expected.values())
                    assert a.calls == b.calls

@pytest.mark.parametrize("flags,preliminary,expected", [
    ([True], False, "TRUNCATED DIAGNOSTIC"),
    ([False, True], True, "TRUNCATED DIAGNOSTIC"),
    ([False], True, "PRELIMINARY SETUP CHECK"),
    ([False], False, "Selected suite; review record-set adequacy independently"),
])
def test_linear_report_scope_preserves_truncated_diagnostic_identity(flags, preliminary, expected):
    from components.linear_time_history.runner_and_gui import _linear_report_scope
    records = [{"is_truncated_trial": flag} for flag in flags]
    assert _linear_report_scope(records, preliminary).startswith(expected)


def test_linear_report_scope_reaches_all_suite_outputs():
    from pathlib import Path
    from components.linear_time_history import runner_and_gui
    source = Path(runner_and_gui.__file__).read_text(encoding="utf-8")
    assert 'method = "DIAGNOSTIC ONLY | " + method' in source
    assert '"assessment_scope": assessment_scope' in source
    assert 'group["assessment_scope"]' in source
    assert '("Assessment scope", assessment_scope)' in source
    assert 'scope = ("TRUNCATED DIAGNOSTIC" if truncated_batch else' in source
    assert 'scope+" | X-direction screening:' in source
    assert "summary['assessment_scope']=assessment_scope" in source
