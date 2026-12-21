"""Regression checks for inverted V beam demand screening. [REF tools/kobe_recovery/apex_capacity.py.md]"""

import math
import os
from pathlib import Path

import pytest

from tools.kobe_recovery import apex_capacity as ac


def fixture():
    pair = [{"axis": "Y", "tag": i, "storey": 13, "bay": "D-23"} for i in (1, 2)]
    rows = []
    for event, axis, factor, controlling in ac.CASES:
        h, z, t = (-300, 4, 1) if controlling == "horizontal" else (8, -80, 2)
        rows.append(
            {
                "event": event,
                "axis": axis,
                "factor": factor,
                "cd": 5000 * factor,
                "controlling": controlling,
                "t_s": t,
                "fx_kN": 0.0,
                "fy_kN": h,
                "fz_kN": z,
                "leg_a": 1,
                "leg_b": 2,
            }
        )
    return pair, rows


def test_units_and_signs_remain_concurrent():
    pair, rows = fixture()
    result = ac.demand(pair, rows, 5000, 200, 500)
    assert result["horizontal_kN"] == 300
    assert result["signed_horizontal_kN"] == -300
    assert result["concurrent_z_kN"] == 4
    assert result["vertical_kN"] == -80
    assert result["concurrent_h_kN"] == 8
    assert result["pin_model_moment_kNm"] == 120
    assert result["required_tie_mm2"] == 600
    assert result["one_face_ratio"] == 1.5
    assert result["both_faces_ratio"] == 0.75


@pytest.mark.parametrize(
    "key,bad",
    [
        ("event", "New"),
        ("fx_kN", 1),
        ("fz_kN", float("nan")),
        ("leg_b", 1),
        ("cd", 2),
        ("t_s", -1),
    ],
)
def test_reject_bad_record(key, bad):
    pair, rows = fixture()
    rows[0][key] = bad
    with pytest.raises(ValueError):
        ac.demand(pair, rows, 5000, 200, 500)


def test_reject_duplicate_missing_or_mislabelled_peak():
    pair, rows = fixture()
    for changed in (
        rows[:-1],
        rows + [rows[0]],
        [dict(r, fz_kN=81) if r["controlling"] == "horizontal" else r for r in rows],
    ):
        with pytest.raises(ValueError):
            ac.demand(pair, changed, 5000, 200, 500)


@pytest.mark.skipif(
    not os.getenv("M6_INVERTED_HOME"),
    reason="needs private model cards and signed records",
)
@pytest.mark.parametrize(
    "layout,count",
    [("M2", 10), ("M4", 10), ("M6", 20)],
)
def test_private_study(layout, count):
    home = Path(os.environ["M6_INVERTED_HOME"])
    result = ac.screen(home, layout, home / "Layouts_Study/Common")
    assert result["status"] == "UNVERIFIED" and result["missing"]
    assert len(result["nodes"]) == count
    assert result["face_yield_kN"] == pytest.approx(
        math.pi * 32**2 / 4 * 6 * 500 / 1000
    )
    assert result["peak_horizontal_kN"] > 0
    assert result["peak_vertical_kN"] > 0
    assert result["nominal"] == 5200


def test_broken_or_released_beam_cannot_receive_tie_credit():
    beam = {
        "basis": [[0, 1, 0]],
        "release_i": False,
        "release_j": False,
        "physical_width_m": 0.6,
        "physical_depth_m": 0.8,
        "properties": {"section": "Beam 600*800"},
    }
    left = {**beam, "start": 0.0, "end": 3.0, "nodes": [1, 2]}
    right = {**beam, "start": 3.0, "end": 6.0, "nodes": [2, 3]}
    assert ac.source_beam({"A": [right, left]}, 2, "Y") == "A"
    for override in (
        {"release_i": True},
        {"nodes": [4, 3]},
        {"physical_depth_m": 0.6},
        {"end": 6.1},
    ):
        with pytest.raises(ValueError, match="continuity"):
            ac.source_beam({"A": [left, {**right, **override}]}, 2, "Y")
