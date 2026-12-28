"""R90 centre plate, fixed openings and reference reinforcement envelopes."""

import math

import pytest

from components.nbc105 import r90_plate_detail as detail


def test_plate_halves_both_have_to_fit():
    assert detail.side_margin(80, 187) == -37.5
    assert detail.side_margin(80, 142) == 7.5
    assert detail.side_margin(92, 140) == 5.5


def test_full_projection_controls_roof():
    regular = detail.cage(False)
    roof = detail.cage(True)
    assert regular["roof_reserve_mm"] < 0 < roof["roof_reserve_mm"]
    assert regular["seat_reserve_mm"] > 0
    assert roof["hoop_mm"] == 16
    assert roof["ash_required_mm2"] < math.pi * 16**2 / 4
    assert roof["anchor_mm"] == 1080
    assert regular["anchor_mm"] == 1944
    assert regular["crosses_trim_zone"] and not roof["crosses_trim_zone"]


def test_keep_short_cell_and_line_independent():
    row = {
        "length_mm": 2000,
        "thickness_mm": 600,
        "wall_length_mm": 12000,
        "end_zone_mm": 400,
        "end_bars": [12, 32],
        "web_bars": [20, 100],
        "horizontal_bars": [20, 100],
        "end_zone_required": True,
        "fck_MPa": 45,
        "pier": "X6_Z0-2.3_X6-8",
    }
    v = detail.boundary(row)
    assert v["local_screen"] == "SHORT"
    assert v["line_screen"] == "WITHIN"
    assert v["split_ash_required_mm2"] == pytest.approx(185.2875)
    assert v["saved_pct"] > 4
    assert v["mixed_gross_pct"] < 4 < v["mixed_net_pct"]
    with pytest.raises(ValueError):
        detail.boundary(dict(row, thickness_mm=575))


def test_reject_changed_geometry():
    with pytest.raises(ValueError):
        detail.opening(
            {"thickness_m": 0.5, "depth_m": 1.5, "span_m": 2, "fck_MPa": 45},
            {},
            [],
            None,
        )


def test_split_roof():
    c = detail.roof_split()
    assert c["roof_reserve_mm"] == pytest.approx(9.705724, abs=1.0e-5)
    assert detail.side_margin(80, c["width_mm"]) == 0.5
    assert detail.side_margin(80, 3 * 36) == 41.5
    assert detail.side_margin(92, 140 + 40) < 0
    assert c["ash_required_mm2"] < math.pi * 12**2 / 4
    assert not c["crosses_trim_zone"]


def test_offset_is_only_a_nonroof_geometry_study():
    header = dict(**detail.cage(False), member="a", roof=False, trim_need_mm2=7226)
    result = detail.offset_trim(header, 92)
    assert result["vertical_reserve_mm"] == pytest.approx(11.004335)
    assert result["side_margin_mm"] == 37.5
    assert result["review"].startswith("OPEN")
    angle = math.radians(result["angle_deg"])
    assert 900 * (1 - math.cos(angle)) + result["tangent_mm"] * math.sin(
        angle
    ) == pytest.approx(183)
    with pytest.raises(ValueError):
        detail.offset_trim(dict(header, roof=True), 92)


def test_plated_demand_is_paired_by_member_and_cage():
    header = dict(
        **detail.roof_split(), member="R1", roof=True, unplated_reference_use=0.5
    )
    trial = {
        "member": "R1",
        "roof": "True",
        "count": "24",
        "db_mm": "25",
        "angle": "8.25",
        "use": "1.01",
    }
    match = detail.paired_header(header, trial)
    assert "unplated_reference_use" not in match
    assert match["plated_pair_use"] == 1.01
    assert not match["plated_force_only"]
    for wrong in (
        {"member": "R2"},
        {"roof": "False"},
        {"count": "30"},
        {"angle": "10"},
        {"use": "nan"},
    ):
        with pytest.raises(ValueError):
            detail.paired_header(header, {**trial, **wrong})


def test_capacity_shear_keeps_the_rejected_trial_separate():
    trial = {
        "member": "1",
        "trial_MPa": "4.4",
        "limit_MPa": "4",
        "retained_hoop_use": "0.88",
        "decision": "REJECT",
    }
    hoops = {"reason": "", "use": 0.88, "stress_MPa": 3.52, "stress_limit_MPa": 4}
    m = {"beams": [{"beam": "1", "hoops": hoops}]}
    v = detail.beam_flag(trial, m)
    assert v["retained_shear_screen"] and v["trial_MPa"] > v["limit_MPa"]
    hoops["reason"] = "concrete limit"
    assert not detail.beam_flag(trial, m)["retained_shear_screen"]
    with pytest.raises(ValueError):
        detail.beam_flag(dict(trial, retained_hoop_use=0.9), m)
