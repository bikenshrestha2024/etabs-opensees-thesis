"""Regression checks for native end-force conventions and incomplete snapshots."""

import pytest

from tools.kobe_recovery.m6_end_transfer import (
    axis,
    check_projection,
    projected,
    verify_steps,
)


def test_geometry_uses_full_length_and_i_j_signs():
    direction = axis([0.0, 0.0, 6.0], [0.0, -3.0, 10.0])
    assert projected(direction, -10.0, 0) == pytest.approx([0.0, -6.0, 8.0, 0.0, 0.0, 0.0])
    assert projected(direction, -10.0, 1) == pytest.approx([0.0, 6.0, -8.0, 0.0, 0.0, 0.0])
    with pytest.raises(ValueError):
        axis([0.0, 0.0, 0.0], [0.0, 0.0, 0.0])


@pytest.mark.parametrize(
    "recorded", [[0, 6, -8, 0, 0, 0], [0, -6, 8, 0, 1, 0], [0, -6, float("nan"), 0, 0, 0]]
)
def test_reject_mis_signed_moment_or_nonfinite_action(recorded):
    with pytest.raises(ValueError):
        check_projection([0.0, -6.0, 8.0, 0.0, 0.0, 0.0], recorded)


def test_accepted_substeps_in_order_only():
    verify_steps([(0.01, 0.01), (0.015, 0.005), (0.02, 0.005)])
    with pytest.raises(ValueError):
        verify_steps([(0.01, 0.01), (0.02, 0.005)])
