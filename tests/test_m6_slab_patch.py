"""Kinematic consistency and signed static transfer for the local M6 slab check."""

import os
from pathlib import Path

import pytest

from tools.kobe_recovery import m6_slab_patch as patch


@pytest.mark.parametrize("direction,variable,sign", [(0, 5, -1), (1, 4, 1)])
def test_regular_boundary_reproduces_rigid_tilt(direction, variable, sign):
    controls = {(1, 3): 0.003, (2, 3): 0.005, (1, variable): sign * 0.002, (2, variable): sign * 0.002}
    result = patch.midpoint(controls, 1, 2, direction)
    assert result[3] == pytest.approx(0.004)
    assert result[variable] == pytest.approx(sign * 0.002)


def test_unit_corner_stroke_matches_cubic_edge():
    assert patch.midpoint({(1, 3): 0.001}, 1, 2, 0) == pytest.approx({3: 0.0005, 4: 0, 5: 0.0015})
    assert patch.midpoint({(1, 3): 0.001}, 1, 2, 1) == pytest.approx({3: 0.0005, 4: -0.0015, 5: 0})


def test_mid_edge_vertical_force_to_generalized_end_reactions():
    reactions = {1: [0.0] * 6, 2: [0.0] * 6, 3: [0, 0, 8, 0, 0, 0]}
    eq = patch.equivalent(reactions, {3: (1, 2, 0)})
    assert eq[1] == pytest.approx([0, 0, 4, 0, -1, 0])
    assert eq[2] == pytest.approx([0, 0, 4, 0, 1, 0])


def test_wrench_preserves_lever_arm():
    values = patch.resultant(
        {1: [0, 0, 1], 2: [1, 0, 1]}, {1: [0, 0, -1, 0, 0, 0], 2: [0, 0, 1, 0, 0, 0]}, [0, 0, 1]
    )
    assert values == [0, 0, 0, 0, -1, 0]


@pytest.mark.skipif(not os.environ.get("M6_OPENING_ROOT"), reason="Private run unavailable")
def test_native_signed_reactions_and_reflection():
    data = patch.run(Path(os.environ["M6_OPENING_ROOT"]))
    results = data["cases"]
    tests = [r for r in results if r["load"] == "positive" and r["boundary"] == "corners"]

    def get(center, topology):
        return next(r for r in tests if r["center"] == center and r["mesh"] == topology)

    for mesh in ("actual", "regular"):
        a = get(23446, mesh)
        b = get(23465, mesh)
        assert a["center_RX_rad"] == pytest.approx(-b["center_RX_rad"])
        assert a["center_RY_rad"] == pytest.approx(b["center_RY_rad"])
    assert get(23446, "actual")["center_RY_rad"] > get(23446, "regular")["center_RY_rad"] > 0
    assert len(data["comparisons"]) == 6
    assert max(r["equilibrium_error"] for r in results) < patch.TOL
