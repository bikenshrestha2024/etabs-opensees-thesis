"""Offline M6 joint incidence and recorded member consistency."""

import math
import os
from pathlib import Path

import pytest

from tools.kobe_recovery import layout_transfer as transfer


def test_rotated_brace_uses_floor_spin_and_preloaded_chord():
    # Gravity leaves the i-to-j chord at (3, 0, 4). The upper floor
    # rotates 0.01 rad about a point 2 m away in Y, reducing X by 0.02.
    top = {"RZ_rad": 0.01, "UX_m": 0, "UY_m": 0, "master_X_m": 3, "master_Y_m": 0}
    point = transfer.floor_shift([3, 2, 4], top)
    assert point == pytest.approx((-0.02, 0))
    expected = transfer.brace_force([3, 0, 4], point, math.hypot(2.98, 4), -10)
    assert expected == pytest.approx(
        [-10 * u / math.hypot(2.98, 4) for u in (2.98, 0, 4)]
    )
    # A reversed member order must keep the orientation of the vertical leg.
    assert transfer.brace_force([-3, 0, -4], (0, 0), 5, 10) == pytest.approx(
        (-6, 0, -8)
    )
    with pytest.raises(ValueError, match="chord"):
        transfer.brace_force([3, 0, 4], (4, 0), 5, 10)


def test_opening_uses_actual_spring_ends_and_recorded_shear_sign():
    plan = {
        "object": "463",
        "story": "Story12",
        "bay": "W21",
        "hinge": 9,
        "i": 41,
        "j": 42,
    }
    row = {
        "object": "463",
        "story": "Story12",
        "bay": "W21",
        "tag": "9",
        "node_i": "41",
        "node_j": "42",
        "slip_m": "0.01",
        "shear_kN": "120",
        "signed_work_kJ": "0",
    }
    actions = {(41, 9): [0, 0, -120, 0, 0, 0]}
    peaks = {}
    transfer.opening(row, plan, actions, {}, peaks, 0.5)
    assert peaks["spring_end_kN"] == 0
    with pytest.raises(ValueError, match="463"):
        transfer.opening(
            {**row, "node_i": "42", "node_j": "41"}, plan, actions, {}, peaks, 0.5
        )
    with pytest.raises(ValueError, match="463"):
        transfer.opening({**row, "shear_kN": "-120"}, plan, actions, {}, peaks, 0.5)
    with pytest.raises(ValueError, match="work"):
        transfer.opening(
            {**row, "signed_work_kJ": "0.001"}, plan, actions, {}, peaks, 0.5
        )


def test_device_two_signs_and_gravity_reference():
    member = {"tag": 17, "source_frame": "12", "node_i": 1, "node_j": 2}
    row = {
        "source_frame": "12",
        "device_kind": "FVD",
        "signed_force_kN": "-50",
        "relative_displacement_m": "0.002",
    }
    peaks = {}
    args = (member, row, [0.6, 0, 0.8], -50, 0.003, (-30, 0, -40), 0.001)
    transfer.device(*args, {(1, 17): [30, 0, 40, 0, 0, 0]}, peaks, 0.3)
    assert peaks["fvd_end_kN"] == 0
    with pytest.raises(ValueError, match="17"):
        transfer.device(*args, {(1, 17): [-30, 0, -40, 0, 0, 0]}, peaks, 0.3)
    with pytest.raises(ValueError, match="17"):
        transfer.device(*args[:-1], 0, {}, peaks, 0.3)


def test_missing_or_duplicate_identity():
    with pytest.raises(ValueError):
        transfer.indexed([{"tag": 1}, {"tag": 1}], "tag", {1, 2}, 0.1)
    with pytest.raises(ValueError):
        transfer.indexed([{"tag": 1}], "tag", {1, 2}, 0.1)
    with pytest.raises(ValueError):
        transfer.track({}, "test", float("nan"), 1e-8, 0.5, 10)


@pytest.mark.skipif("M6_KOBE_TRANSFER" not in os.environ, reason="Private M6 cube pair")
def test_saved_m6_transfers():
    result = transfer.audit(Path(os.environ["M6_KOBE_TRANSFER"]))
    assert result["equilibrium"] == "NOT_VERIFIED"
    assert result["topology"]["structural_nodes"] == 20730
    assert result["node_3967"]["wall_elements"] == [106043, 106044, 106048, 106049]
    assert result["source_counts"]["hanging_nodes"] == 0
    for axis in ("XY", "YX"):
        data = result["cases"][axis]
        assert data["states"] > 1
        assert data["watched_openings"] == ["463", "474"]
        assert data["max_difference"]["brace_end_kN"] < 1e-8
        assert data["max_difference"]["spring_end_kN"] < 1e-8
        assert data["max_difference"]["fvd_end_kN"] < 1e-8
        assert data["max_difference"]["column_axial_kN"] < 1e-8
        assert len(data["csv_prefixes"]) == 6
