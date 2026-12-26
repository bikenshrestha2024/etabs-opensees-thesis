"""Signed beam action, common geometry and strength regression tests.
[REF docs/validation/CHS457_COUPLING.md]
"""

import math

import numpy as np
import pytest

from components.nbc105 import chs457_coupling as cb


def _beam(level=5):
    n, db, cols, angle, cage, hoops = (14, 32.0, 2, 24.75, [128, 448], [16.0, 50.0, 2])
    if level == 25:
        n, db, cols, angle, cage, hoops = (
            12,
            20.0,
            3,
            31.0,
            [142, 187],
            [16.0, 50.0, 1],
        )
    return {
        "beam": "test",
        "wall_line": "X6",
        "opening_m": [14.0, 16.0],
        "wall_bar_face_mm": 80 if level == 25 else 92,
        "wall_plate_mm": 28,
        "z_m": 3.8 * level - 1.5,
        "span_m": 2.0,
        "depth_m": 1.5,
        "thickness_m": 0.6,
        "diagonal_bars": [n, db],
        "diagonal_columns": cols,
        "diagonal_angle_deg": angle,
        "diagonal_cage_mm": cage,
        "diagonal_hoops_mm": hoops,
        "anchorage_mm": 54 * db,
        "diagonal_provided_mm2": n * math.pi * db**2 / 4,
        "use": 0.0,
    }


def test_signed_governing_m5_face_and_moment_branch():
    vector = np.array(
        [-984.773553033, -3665.175589154, -15.386, -0.148, -3606.524266, -0.000311]
    )
    original = _beam()
    prior = cb._area(vector, 24.75) / original["diagonal_provided_mm2"]
    assert prior == pytest.approx(1.004408994196, abs=1e-10)
    trial = cb._trial(original, vector)
    assert (trial["count"], trial["db_mm"], trial["sets"]) == (16, 32.0, 3)
    assert trial["peak_excluding_initial"] == pytest.approx(0.925113189)
    assert original["diagonal_bars"] == [14, 32.0]
    theta = math.radians(30.0)
    expected = 1000 * (800 / math.sin(theta) + 200 / math.cos(theta)) / (1.74 * 500)
    assert cb._area([200, 300, 0, 0, -800, 0], 30.0) == pytest.approx(expected)


def test_faces_and_cases_cannot_exchange_force_components():
    a = np.zeros((3, 2, 6))
    a[1, 0, 0] = -800
    a[2, 1, 1] = 750
    values = cb._area(a, 30.0)
    assert cb._peak(values, slice(1, 3)) == (2, 1)
    assert values.max() == pytest.approx(750 * 1000 / (1.74 * 500 * 0.5))
    assert cb._area(a.sum(axis=(0, 1)), 30.0) > values.max()
    row = cb._signed_row("M5", _beam(), "case", a[1, 0], 0, 1.01, 0.97)
    assert row["P_kN"] == -800 and row["face"] == "LEFT"


def test_roof_cover_and_reduced_slope_preserve_both_capacities():
    trial = cb._trial(_beam(25), np.array([0, 1440, 0, 0, 0, 0]))
    assert trial["baseline_top_mm"] < 0
    assert trial["roof_clear_mm"] >= 40
    assert trial["return_clear_mm"] >= 25
    assert trial["anchor_mm"] == 54 * trial["db_mm"]
    assert min(trial["projected_shear_ratio"], trial["projected_axial_ratio"]) >= 1
    assert trial["plate_gap_mm"] >= max(25, trial["db_mm"])
    assert trial["wall_gap_mm"] >= 25


def test_no_credit_for_excessive_demand_or_wrong_wall():
    with pytest.raises(ValueError, match="No feasible"):
        cb._trial(_beam(), np.full(6, 1.0e7))
    with pytest.raises(ValueError, match="Geometry"):
        cb._trial(dict(_beam(), wall_plate_mm=25), np.ones(6))


def test_does_not_write_to_source(tmp_path):
    for output in (tmp_path / "CHS457/Run", tmp_path / cb._ROOT / "M0"):
        with pytest.raises(ValueError, match="separate output"):
            cb.build(tmp_path / "CHS457", output)
        assert not output.exists()
