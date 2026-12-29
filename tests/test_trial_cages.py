"""Offline geometric guards for Trial F. No analysis, force or control files."""

import math

import pytest

from tools.preview50_sizing import cages


def test_cover_and_clearance_distinguish_overlap():
    area = math.pi * 20**2
    bars = [(0, 0, area), (100, 0, area)]
    points, gap = cages._bars(("BEAM", 600, 1050, 45, bars, 25, 16))
    assert gap == pytest.approx(60) and points[0][2] == pytest.approx(40)
    with pytest.raises(ValueError, match="clearance"):
        cages._bars(("BEAM", 600, 1050, 45, [bars[0], (50, 0, area)], 25, 16))
    with pytest.raises(ValueError, match="cover"):
        cages._bars(("BEAM", 600, 1050, 45, [bars[0], (240, 0, area)], 25, 16))


def test_preview_walls_are_never_inherited():
    old = {
        "walls": ["old"],
        "coupling_beams": ["old"],
        "model_sha256": "old",
        "config_sha256": "old",
        "beams": [1],
        "columns": [2],
        "steel_fy_MPa": 550,
        "cover_mm": {"BEAM": 25, "COLUMN": 40, "WALL": 40},
    }
    result = cages._frames(old)
    assert set(result) == {"beams", "columns", "steel_fy_MPa", "cover_mm"}
    assert result["cover_mm"] == {"BEAM": 25, "COLUMN": 40}


def test_published_trial_rows_and_critical_reinforcement():
    rows = cages._schedule()
    assert len(rows) == 184
    assert rows["287", "END"]["top_n"] == "9"
    assert rows["287", "MIDDLE"]["bottom_n"] == "13"
    assert rows["298", "END"]["top_mm"] == "32"


def test_joint_projection_distinguishes_sides():
    # 40 mm bar to vertical 36 mm bar, offset by 20 mm. Ray stops at the joint axis.
    segments = [(100, 0, 40)]
    assert cages._cross(segments, [(200, 120, 36)], 0, 1, None) == pytest.approx(-18)
    assert cages._cross(segments, [(-200, 120, 36)], 0, 1, None) > 0
    assert cages._cross(segments, [(120, 0, 40)], 0, 1, 1) == pytest.approx(-40)
    assert cages._cross(segments, [(120, 0, 40)], 0, 1, -1) > 0


def test_midpoint_must_match_both_station_and_connectivity():
    frames = [
        {"start": i, "end": i + 1, "nodes": [i, i + 1], "length": 1.0} for i in range(4)
    ]
    rows = [
        {"beam": "r", "zone": "START", "segments": [0], "span_m": 4},
        {
            "beam": "r",
            "zone": "MIDDLE",
            "segments": [1, 2],
            "span_m": 4,
            "apex_node": 2,
        },
        {"beam": "r", "zone": "END", "segments": [3], "span_m": 4},
    ]
    cages._paths({"frames": frames}, rows, {("r", "START")})
    frames[1]["end"] = 1.99
    with pytest.raises(ValueError, match="Receiver midpoint"):
        cages._paths({"frames": frames}, rows, {("r", "START")})
    frames[1]["end"] = 2
    frames[0]["nodes"][-1] = 12
    with pytest.raises(ValueError, match="Segment continuity"):
        cages._paths({"frames": frames}, rows, {("r", "START")})
