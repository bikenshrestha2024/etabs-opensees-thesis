"""M45 coupling bar and P28 interface regressions.
[REF docs/validation/CHS406_ANCHORS.md]
"""

import math

import pytest

from components.nbc105 import chs406_anchors as anchors


def _source(level):
    return {
        "beam": f"X6_Z{3.8 * level - 1.5:.1f}_gap8-10",
        "wall_line": "X6",
        "opening_m": [8.0, 10.0],
        "wall_plate_mm": 28,
        "span_m": 2.0,
        "thickness_m": 0.6,
        "depth_m": 1.5,
        "z_m": level * 3.8 - 1.5,
        "diagonal_angle_deg": 25,
        "diagonal_provided_mm2": 3000,
    }


@pytest.mark.parametrize(
    "level,mark,n,d,width",
    [
        (1, "CB1", 18, 32, 378),
        (10, "CB1", 18, 32, 378),
        (11, "CB2", 20, 25, 372),
        (24, "CB2", 20, 25, 372),
        (25, "CBR", 24, 25, 372),
    ],
)
def test_straight_anchors_continue_past_both_faces(level, mark, n, d, width):
    r = _source(level)
    detail = anchors._detail(r)
    assert detail["mark"] == mark
    assert detail["width_mm"] == width and detail["fig_5_1_width_ok"]
    assert detail["gross_envelope_ok"]
    assert detail["provided_mm2"] == pytest.approx(n * math.pi * d**2 / 4)
    assert detail["crossover_exclusion_mm"] > detail["spacing_mm"]
    assert not detail["straight_hoop_path_ok"]
    paths = list(anchors._paths(r, detail))
    assert len(paths) == 2 * n
    for row in paths:
        assert abs(row["y_mm"] - 6000) >= 14 + d / 2 + 40
        assert (
            40
            < min(row["z1_mm"], row["z2_mm"])
            < max(row["z1_mm"], row["z2_mm"])
            < 95000 - 40
        )
        for j, x in ((1, 8000), (2, 10000)):
            assert abs(row[f"x{j}_mm"] - x) / math.cos(
                math.radians(detail["angle_deg"])
            ) == pytest.approx(54 * d)
    assert r == _source(level)


def test_lower_boundaries_positive_gaps_are_short_of_placement_target():
    wall = {
        "pier": "X6_Z0-2.3_X6-8",
        "storey": "1",
        "zone_mm": "400",
        "end_offset_mm": "72",
        "extra_mm": "16",
        "end_mm": "32",
        "web_mm": "20",
        "spacing_mm": "100",
        "hoop_mm": "16",
        "length_mm": "2000",
        "extra_each_end": "4",
        "horizontal_mm": "20",
    }
    r = _source(1)
    edge = anchors._interface(anchors._detail(r), wall, "LEFT", 11, 70)
    assert edge["existing_vertical_gap_mm"] < 0
    assert edge["trial_vertical_gap_mm"] == 7
    assert edge["target_mm"] == 32
    assert not edge["target_ok"]
    assert edge["plate_hoop_gap_mm"] < 0
    assert edge["minimum_two_lane_deficit_mm"] == 50
    assert edge["release"] == "OPEN"
    changed = anchors._interface(
        anchors._detail(r), dict(wall, web_mm="40"), "LEFT", 11, 70
    )
    assert changed["trial_vertical_gap_mm"] < 0


def test_roof_and_invalid_inputs():
    roof = anchors._detail(_source(25))
    assert roof["roof_clear_mm"] == pytest.approx(47.9142844)
    assert roof["crossover_exclusion_mm"] > 100
    with pytest.raises(ValueError, match="geometry"):
        anchors._detail(dict(_source(25), wall_plate_mm=25))
    with pytest.raises(ValueError, match="projected"):
        anchors._detail(dict(_source(1), diagonal_provided_mm2=20000))
    with pytest.raises(ValueError, match="common"):
        anchors._evaluate(None, [([], [], {}, [], [], "test")] * 6)


def test_missing_beam_inputs_never_write_artifacts(tmp_path):
    with pytest.raises(ValueError, match="missing input Forces/Coupling.csv"):
        anchors.build(tmp_path)
    assert not (tmp_path / "Anchors").exists()


def test_next_storey_and_upper_wall_gap():
    wall = {
        "pier": "X6_Z38-40.3_X6-8",
        "zone_mm": "400",
        "storey": "11",
        "end_mm": "16",
        "extra_mm": "0",
        "extra_each_end": "0",
        "horizontal_mm": "20",
        "end_offset_mm": "64",
        "web_mm": "20",
        "spacing_mm": "120",
        "hoop_mm": "16",
        "length_mm": "2000",
    }
    trial = anchors._interface(anchors._detail(_source(11)), wall, "LEFT", 11, 70)
    assert trial["target_ok"] and trial["trial_vertical_gap_mm"] == 25
    assert trial["existing_vertical_gap_mm"] == -6.5
    assert trial["minimum_two_lane_deficit_mm"] < 0
    assert trial["release"] == "OPEN"
