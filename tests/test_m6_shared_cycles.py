"""Checks for native cyclic protocol generation and immutable replay."""

import math

import pytest

from tools.kobe_recovery.m6_shared_cycles import cycle_spec, validate_cycle


def example():
    return {"vn_kN": 10.0, "backbone": {"points": [(0.01, 10.0), (0.1, 10.0), (0.2, 3.0)]}}


def test_protocol_uses_two_half_yield_targets_and_both_plateau_ends():
    card, targets, slip_unit, force_unit, _ = cycle_spec(example())
    assert targets == [0.0, 0.005, -0.005, 0.1, -0.1, 0.0]
    assert card[2:8] == (10.0, 0.01, 10.0, 0.1, 3.0, 0.2)
    assert card[8:14] == tuple(-v for v in card[2:8])
    assert (slip_unit, force_unit) == ("m", "kN")


@pytest.mark.parametrize("bad", [(0.001, 10.0), (0.2, 10.0), (0.1, 11.0), (0.1, math.nan)])
def test_rejects_nonphysical_plateau(bad):
    h = example()
    h["backbone"]["points"][1] = bad
    with pytest.raises(ValueError):
        cycle_spec(h)


def test_rejects_missing_reversal_history():
    with pytest.raises(ValueError):
        validate_cycle("A", example(), [])
