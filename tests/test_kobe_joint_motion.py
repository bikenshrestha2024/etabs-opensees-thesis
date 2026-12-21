import json
import os
from pathlib import Path

import pytest

from tools.kobe_recovery import kobe_joint_motion as motion


def test_original_knots_and_midpoints_share_one_path():
    u, v, a = motion.channels([0.0, 0.0001, 0.0004, 0.0009])
    assert v[0] == a[0] == 0
    assert v[1] == pytest.approx(0.02)
    assert a[2] == pytest.approx(2.0)
    assert motion.interpolate(u, 0.015) == pytest.approx(0.00025)
    assert motion.interpolate(u, 0.01) == pytest.approx(0.0001)


@pytest.mark.skipif(not os.getenv("M6_POINT_ROOT"), reason="local screening receipts")
@pytest.mark.parametrize("axis", ["XY", "YX"])
def test_verified_biaxial_prefix(axis):
    x, y, _ = motion.source(Path(os.environ["M6_POINT_ROOT"]), axis)
    assert len(x) == len(y) == 4095
    assert (
        max((a * a + b * b) ** 0.5 for a, b in zip(x[:361], y[:361], strict=True))
        > 3.8 * 0.003
    )


def test_replay_schedule_honours_knots_and_bisected_increments():
    assert motion.schedule([0.01, 0.005, 0.0025, 0.0025], 0.02, 1) == [
        (0.01, 0),
        (0.005, 1),
        (0.0025, 2),
        (0.0025, 2),
    ]
    for steps in (
        [0.01, 0.01],
        [0.0025, 0.005, 0.0025],
        [0.004, 0.001, 0.005],
        [0.005],
        [0.005, float("nan")],
    ):
        with pytest.raises(ValueError):
            motion.schedule(steps, 0.01, 2)


def test_replay_validates_history_identity_and_clock(tmp_path):
    trace = tmp_path / "History.csv"
    report = tmp_path / "Report.json"
    inputs = {
        "scope": "cut",
        "axis": "XY",
        "input": {"response_sha256": "test"},
        "research_runtime": {"version": "test"},
        "through_s": 0.01,
        "divisions": 1,
        "dt_s": 0.01,
        "test": "dual",
        "tol": 1e-8,
        "mixed_rhs": 1e-5,
    }

    def seal():
        report.write_text(
            json.dumps(
                dict(
                    inputs,
                    complete=True,
                    balanced=True,
                    states=3,
                    sha256=motion.digest(trace),
                )
            )
        )

    trace.write_text("t,step_s\n0,0\n0.005,0.005\n0.01,0.005\n")
    seal()
    assert motion.replay_plan(tmp_path, dict(inputs)) == [(0.005, 1)] * 2
    with pytest.raises(ValueError, match="Invalid replay"):
        motion.replay_plan(tmp_path, dict(inputs, axis="YX"))
    with pytest.raises(ValueError, match="Invalid replay"):
        motion.replay_plan(tmp_path, dict(inputs, smooth=True))
    trace.write_text("t,step_s\n0,0\n0.006,0.005\n0.01,0.005\n")
    with pytest.raises(ValueError, match="Invalid replay"):
        motion.replay_plan(tmp_path, dict(inputs))
    seal()
    with pytest.raises(ValueError, match="Invalid source clocks"):
        motion.replay_plan(tmp_path, dict(inputs))


@pytest.mark.parametrize(
    "divisions,through", [(3, 0.01), (True, 0.01), (1, 0.015), (2, 40.93)]
)
def test_invalid_grid_rejected_before_model_creation(divisions, through, tmp_path):
    with pytest.raises(ValueError):
        motion.run(None, None, tmp_path, tmp_path / "out", "XY", divisions, through)
    assert not (tmp_path / "out").exists()


def test_quintic_keeps_every_knot_with_exact_intermediate_derivatives():
    # u=t**2, except that t=0 has prescribed rest acceleration. Test beyond the first interval.
    u = [(k * motion.DT) ** 2 for k in range(8)]
    v0, a0 = motion.channels(u)[1:]
    x, v, a = motion.quintic(u)
    assert x[::128] == u[:-1]
    assert v[::128] == v0
    assert a[::128] == a0
    assert len(x) == len(v) == len(a) == 6 * 128 + 1
    for j in range(128, len(x)):
        t = j * motion.DT / 128
        assert motion.interpolate(x, t, motion.DT / 128) == pytest.approx(
            t**2, abs=1e-13
        )
        assert v[j] == pytest.approx(2 * t, abs=1e-12)
        assert a[j] == pytest.approx(2, abs=1e-10)


def test_quintic_rest_interval_uses_high_order_terms():
    # The first interval has one unit of displacement, unit final slope and zero endpoint curvature.
    x, v, a = motion.quintic([0.0, 1.0, 2.0])
    for j in (1, 32, 64, 95, 127):
        z = j / 128
        assert x[j] == pytest.approx(6 * z**3 - 8 * z**4 + 3 * z**5)
        assert v[j] * motion.DT == pytest.approx(18 * z**2 - 32 * z**3 + 15 * z**4)
        assert a[j] * motion.DT**2 == pytest.approx(36 * z - 96 * z**2 + 60 * z**3)
