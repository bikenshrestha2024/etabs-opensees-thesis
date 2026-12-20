"""Offline wall constitutive checks. No native solver or model files required."""

import math
import os
from pathlib import Path

import pytest

from tools.kobe_recovery import wall_point as wp


@pytest.fixture
def law():
    # Dimensioned test values in kPa. A modest modulus makes the arithmetic simple.
    return wp.Coupon(20000.0, 0.2, 2.0, 20.0, 0.6, 0.5, 2.0, 1.25)


def test_return_cancelled_at_compression_threshold(law):
    # Unscaled elastic magnitude 24, proposed returned magnitude 9.6 < 20.
    strain = (-0.0012, 0.00024, 0.0)
    old, first, event = law.advance(law.initial, strain, restore=False)
    assert first == pytest.approx((-24, 0, 0))
    assert event["candidate_scale"] == pytest.approx(0.4)
    assert (
        event["scaled_compression_kPa"]
        < old.compression
        < event["trial_compression_kPa"]
    )
    _, held, _ = law.advance(old, strain, restore=False)
    assert held[0] > first[0]
    repaired, actual, _ = law.advance(law.initial, strain, restore=True)
    assert repaired.plastic == old.plastic == wp.ZERO
    assert actual == pytest.approx(held)
    assert law.advance(repaired, strain, restore=True)[1] == actual


def test_active_flow_unchanged(law):
    strain = (-0.003, 0.0006, 0)
    history = law.advance(law.initial, strain, restore=False)
    assert law.advance(law.initial, strain, restore=True) == history
    state, stress, event = history
    assert event is None and state.plastic[0] == pytest.approx(-0.0018)
    assert law.advance(state, strain, restore=True)[1] == pytest.approx(stress)


def test_tension_and_pure_shear(law):
    for restore in (True, False):
        _, tension, _ = law.advance(law.initial, (0.0002, -0.00004, 0), restore=restore)
        assert tension == pytest.approx((2 * math.exp(-0.5), 0, 0))
        _, shear, _ = law.advance(law.initial, (0, 0, -0.00012), restore=restore)
        assert shear == pytest.approx((0, 0, -1))
        _, zero, _ = law.advance(law.initial, wp.ZERO, restore=restore)
        assert zero == wp.ZERO


@pytest.mark.parametrize("bad", [(0, 0), (math.nan, 0, 0), (0, 0, math.inf)])
def test_wrong_components(law, bad):
    with pytest.raises(ValueError):
        law.advance(law.initial, bad, restore=True)


@pytest.mark.skipif(not os.getenv("M6_POINT_ROOT"), reason="Private storey 13 trace")
def test_recorded_3967_wall_point():
    report = wp.check(Path(os.environ["M6_POINT_ROOT"]))
    assert report["rows"] == 437
    assert report["original"]["max_difference_from_recorded_kPa"] < 1e-7
    assert report["original"]["max_held_change_kPa"] == pytest.approx(
        1791.8007523258, rel=0, abs=1e-7
    )
    assert report["restored"]["max_held_change_kPa"] < 1e-7
    assert report["restored"]["last_stress_kPa"] == pytest.approx(
        report["original"]["last_held_kPa"], rel=0, abs=1e-7
    )
