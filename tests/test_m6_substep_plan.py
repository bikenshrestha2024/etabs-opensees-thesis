"""Check fresh, matched M6 trials reuse clocks only and never accept a failed leaf."""

from types import SimpleNamespace

import pytest

from tools.kobe_recovery import m6_substep_plan as plan


def records():
    return [
        {
            "time_s": t,
            "dt_s": dt,
            "tolerance": 1e-7,
            "iterations": 4,
            "failed_attempts": n,
            "bisections": n,
        }
        for t, dt, n in [
            (0.01, 0.01, 0),
            (0.015, 0.005, 1),
            (0.0175, 0.0025, 2),
            (0.020, 0.0025, 2),
            (0.0225, 0.0025, 4),
            (0.025, 0.0025, 4),
            (0.030, 0.005, 4),
        ]
    ]


def test_only_closed_dyadic_intervals():
    assert plan.parse_grid(records(), 0.03) == {2: (1, 2, 2), 3: (2, 2, 1)}
    assert plan.parse_grid(records(), 0.02) == {2: (1, 2, 2)}
    assert not plan.parse_grid(records(), 0.01)


@pytest.mark.parametrize("end", [0, -0.01, 0.025, 0.04, 41, float("nan")])
def test_incomplete_clock(end):
    with pytest.raises(ValueError):
        plan.parse_grid(records(), end)


@pytest.mark.parametrize(
    "field,bad",
    [
        ("dt_s", 0.003),
        ("time_s", 0.026),
        ("iterations", 25),
        ("tolerance", 1e-6),
        ("failed_attempts", 1),
        ("bisections", 3),
    ],
)
def test_refuse_changed_reference(field, bad):
    rows = records()
    rows[3][field] = bad
    with pytest.raises(ValueError):
        plan.parse_grid(rows, 0.02)


def test_every_leaf_uses_correct_depth_and_native_callbacks():
    ops = SimpleNamespace(t=2.76)
    ops.getTime = lambda: ops.t
    calls = []

    def native(api, dt, depth, on_accept, on_reject):
        assert api is ops
        calls.append((dt, depth))
        api.t += dt
        on_accept()
        return 1

    stamps = []
    kwargs = {"on_accept": lambda: stamps.append(ops.t), "on_reject": pytest.fail}
    assert plan.advance(native, ops, 0.01, kwargs, (1, 2, 2)) == 3
    assert stamps == pytest.approx([2.765, 2.7675, 2.77])
    assert calls == [(0.005, 1), (0.0025, 2), (0.0025, 2)]
    assert "depth" not in kwargs


def test_wrong_clock_or_native_failure_stops_immediately():
    ops = SimpleNamespace(getTime=lambda: 0)
    with pytest.raises(RuntimeError, match="Clock"):
        plan.advance(lambda *a, **kw: 1, ops, 0.01, {}, (1, 1))

    def fail(*a, **kw):
        raise RuntimeError("Nonfinite")

    with pytest.raises(RuntimeError, match="Nonfinite"):
        plan.advance(fail, ops, 0.01, {}, (1, 1))
