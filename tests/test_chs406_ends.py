"""Geometric anchorage checks. [REF docs/validation/CHS406_ENDS.md]"""

from itertools import pairwise

import pytest

from components.nbc105 import chs406_ends as v


def test_large_exterior_path_and_changed_planes():
    """Reject a nominal 350 projection that loses end reserve. [REF docs/validation/CHS406_ENDS.md]"""
    faces = (v.rc.Face(6, 32, 2), v.rc.Face(4, 36, 1))
    e = {
        "width_mm": 1100,
        "hook_ldh_mm": 1060,
        "trial_stub_mm": 400,
        "tangent_margin_mm": 66,
        "trial_return_planes_mm": "234 / 170 / 304",
        "longest_tail_mm": 432,
    }
    result = v._hooks(e, faces)
    assert result["stub_mm"] == 400 and result["margin_at_350_mm"] == -28
    assert result["radius_top_mm"] == 144 and result["tail_bottom_mm"] == 432
    with pytest.raises(ValueError, match="hook path"):
        v._hooks(e | {"trial_return_planes_mm": "234 / 170 / 254"}, faces)


def test_roof_and_base_straight_proposals():
    """Keep end cover and transverse confinement distinct from development. [REF docs/validation/CHS406_ENDS.md]"""
    c = {
        "column": 1180,
        "mark": "trial",
        "x_m": 0,
        "y_m": 6,
        "lower_node": 1,
        "upper_node": 2501,
        "roof_straight_available_mm": 960,
        "base_straight_required_mm": 1152,
        "bars": 40,
    }
    d = {
        "bars": 40,
        "fy_MPa": 500,
        "fck_MPa": 45,
        "footing_confine_min_mm": 300,
        "pitch_mm": 100,
        "hoop_mm": 16,
        "legs": 6,
        "cover_mm": 43.5,
    }
    roof = v._column(
        c | {"storey": "25", "bar_mm": 25}, d | {"bar_mm": 25, "straight_Ld_mm": 900}
    )
    assert roof["roof_available_at_cage_cover_mm"] == 956.5
    assert roof["Ld_margin_mm"] == 25 and roof["roof_tip_below_top_mm"] == 75
    base = v._column(
        c | {"storey": "1", "bar_mm": 32}, d | {"bar_mm": 32, "straight_Ld_mm": 1152}
    )
    assert (
        base["base_trial_depth_before_mat_bars_mm"] == 1275
        and base["Ld_margin_mm"] == 48
    )
    assert base["release"].startswith("OPEN")
    with pytest.raises(ValueError, match="changed column"):
        v._column(
            c | {"storey": "25", "bar_mm": 32},
            d | {"bar_mm": 32, "straight_Ld_mm": 1152},
        )


def test_hoop_routing():
    """Respect tip, pitch and longitudinal obstacles. [REF docs/validation/CHS406_ENDS.md]"""
    layers = ((61, 40), (939, 40))
    path = v._tie_route(layers, True)
    assert len(path) == 10
    assert 91 <= path[0] <= 100 and path[-1] >= 900
    assert all(60 <= b - a <= 100 for a, b in pairwise(path))
    assert all(abs(z - x) >= 33 for z in path for x, _ in layers)
    assert not v._tie_route(layers + ((100, 40),), True)


def test_joint_crossing():
    """Distinguish local elevation offsets from approval. [REF docs/validation/CHS406_ENDS.md]"""
    faces = (v.rc.Face(4, 36, 1), v.rc.Face(3, 40, 1))
    joint = v._joint(
        "1103",
        {k: [({}, faces)] for k in "XY"},
        {
            "storey": "11",
            "column": 1000,
            "mark": "trial",
            "top_joint_extra_X_positions": "",
            "top_joint_extra_Y_positions": "",
        },
    )
    assert joint["nominal_crossing_gap_mm"] == -40
    assert joint["Y_top_drop_trial_mm"] == 76 and joint["Y_bottom_raise_trial_mm"] == 80
    assert joint["trial_crossing_gap_mm"] > 0
    assert joint["release"].startswith("OPEN")
