"""Maxwell force and clock controls. [REF force_replay.py.md]"""

import math
import os
from pathlib import Path

import pytest

from tools.kobe_recovery import force_replay as fr


def test_signed_linear_maxwell_ramp_irregular_steps():
    # F' + 2F = 6t, for a unit ramp in m/s.
    times = [0.0, 0.05, 0.075, 0.09, 0.15]
    steps = [0.0, 0.05, 0.025, 0.015, 0.06]
    for sign in (1, -1):
        expected = [3 * sign * (t + math.expm1(-2 * t) / 2) for t in times]
        rate = [sign * t for t in times]
        got = fr.integrate(steps, rate, {"Cd": 3.0, "K": 6.0, "alpha": 1}, 16)
        assert got == pytest.approx(expected, abs=1e-10)


def test_gap_uses_gravity_offset_and_can_accumulate():
    rows = [
        {
            "t": t,
            "step_s": 0.001 if t else 0,
            "link105009_mm": u,
            "link105009_kN": f,
            "link105009_mps": v,
        }
        for t, u, f, v in [(0, 3.2, 0, 0), (0.001, 3.4, 2, 0.2), (0.002, 3.7, 1, 0.2)]
    ]
    r = fr.summary(rows, 105009, {"K": 6, "Cd": 3.0, "alpha": 1.0})
    assert r["gap_mm"] == pytest.approx(0.2)
    assert r["jump_kN"] == 2
    assert r["jump_mps"] == 0.2
    assert r["work_kJ"] == pytest.approx(0.00065)
    assert r["power_work_kJ"] == pytest.approx(0.0005)


@pytest.mark.parametrize(
    "active", [[105009], [105010], [105009, 905009], [105010, 905010], [105009, 105010]]
)
def test_optional_parallel_endpoint_and_partial_channels(active):
    fields = [f"link{tag}_{kind}" for tag in active for kind in ("mm", "mps", "kN")]
    assert fr.tags(fields, active) == active
    with pytest.raises(ValueError):
        fr.tags(fields[:-1], active)
    with pytest.raises(ValueError):
        fr.tags(fields[3:], active)
    with pytest.raises(ValueError):
        fr.tags([*fields, "link905011_mm"], active)


def test_wrong_parallel_companion_is_detected():
    active = [105009, 905010]
    fields = [f"link{tag}_{kind}" for tag in active for kind in ("mm", "mps", "kN")]
    with pytest.raises(ValueError):
        fr.tags(fields, active)


def test_integrated_rate_range_includes_internal_extremum():
    # v2 − v1 = 1 − 2t, with a zero crossing between the two histories' knots.
    left = {0: {"v": 0}, 1000000000: {"v": 0}}
    right = {0: {"v": 1}, 250000000: {"v": 0.5}, 1000000000: {"v": -1}}
    assert fr.rate_range(left, right, "v") == pytest.approx(0.25)
    assert fr.rate_range(right, left, "v") == pytest.approx(0.25)


@pytest.mark.skipif(
    not os.getenv("M6_NODAL_ROOT"), reason="Private M6 device histories"
)
def test_private_force_replay():
    folder = Path(os.environ["M6_NODAL_ROOT"]) / "KobeReversal"
    for group in ("TowerRegions", "TowerSeries", "TowerSelected"):
        path = folder / group
        for axis in ("XY", "YX"):
            coarse = path / f"{axis}_{2 if group == 'TowerSelected' else 4}"
            fine = path / f"{axis}_{4 if group == 'TowerSelected' else 8}"
            devices = fr.analyze(fine)
            assert all(
                r["error_kN"] < 1e-4 and r["refinement_kN"] < 1e-6
                for r in devices.values()
            )
            assert all(
                r["gap_mm"] < 0.001 and r["zero_rate_stops"] == 0
                for r in devices.values()
            )
            comparisons = fr.compare(coarse, fine)
            assert devices.keys() == comparisons.keys()
            for r in comparisons.values():
                assert 0 < r["high"] < r["common"]
                assert r["high_kN"] <= r["kN"] <= r["continuous_bound_kN"] + 1e-4
