"""Check diagonal area, nominal envelope and conflicting jamb projections.
[REF docs/validation/CHS457_COUPLING_BARS.md]
"""

import math

import numpy as np
import pytest

from components.nbc105 import chs457_coupling_bars as bars


def _source(storey):
    return {
        "beam": "X6",
        "wall_line": "X6",
        "opening_m": [8.0, 10.0],
        "z_m": storey * 3.8 - 1.5,
        "wall_plate_mm": 28,
        "span_m": 2,
        "thickness_m": 0.6,
        "depth_m": 1.5,
        "diagonal_angle_deg": 25.75,
        "diagonal_provided_mm2": 24 * bars.rc.bar_area(25),
        "use": 0,
    }


@pytest.mark.parametrize(
    "level, mark, n, db, sets",
    [(1, "CB1", 18, 32, 3), (24, "CB2", 12, 32, 2), (25, "CBR", 27, 20, 2)],
)
def test_marks_have_cover_but_fail_jamb_and_figure_width(level, mark, n, db, sets):
    detail = bars._detail(_source(level), mark)
    assert detail["provided_mm2"] == pytest.approx(n * math.pi * db**2 / 4)
    assert detail["anchor_each_end_mm"] == 54 * db
    assert detail["sets"] == sets and detail["ash_mm2"] <= detail["hoop_area_mm2"]
    assert detail["gross_envelope_ok"] and detail["skin_tie_clear_mm"] >= max(25, db)
    assert not detail["fig_5_1_width_ok"] and detail["fig_5_1_half_width_mm"] == 300
    jamb = bars._jamb(detail)
    assert not jamb["jamb_clear"]
    assert (
        jamb["best_jamb_bar_gap_mm"]
        <= jamb["best_ignoring_trim_mm"]
        < jamb["target_bar_gap_mm"]
    )


def test_roof_anchorage_requires_an_exception_and_keeps_geometry():
    row = _source(25)
    common, roof = (bars._detail(row, mark) for mark in ("CB1", "CBR"))
    assert not common["gross_envelope_ok"]
    assert common["roof_clear_mm"] < -560
    assert roof["roof_clear_mm"] == pytest.approx(45.946718)
    assert row == _source(25)
    with pytest.raises(ValueError, match="Geometry"):
        bars._detail(dict(row, wall_plate_mm=25), "CBR")


def test_signed_m5_face_and_cqc_bound_exclude_initial_from_sizing():
    source = _source(4)
    detail = bars._detail(source, "CB1")
    g = np.zeros((3, 2, 6))
    g[0, 0] = [-1037.838487462, 3712.97867721, -14.59, -0.136, -3635.786703, 0]
    g[1, 0] = 2 * g[0, 0]
    g[2, 1, 0] = -500
    e = np.zeros_like(g)
    e[2, 1, 4] = 2200
    groups = {
        "ESM_ULS": slice(0, 1),
        "IS_INITIAL": slice(1, 2),
        "MRSM_ULS": slice(2, 3),
    }
    labels = ["X", "initial", "Y"]
    reference = (
        bars.cb._area(abs(g) + e, source["diagonal_angle_deg"])
        / source["diagonal_provided_mm2"]
    )
    base = {key: max(reference[j]) for j, key in enumerate(groups)}
    base.update({key + "_case": labels[j] for j, key in enumerate(groups)})
    record = bars._check("M5", "trial", source, detail, labels, groups, g, e, base)
    assert record["peak"] == pytest.approx(0.9109101596)
    assert record["IS_INITIAL"] == pytest.approx(2 * record["peak"])
    assert record["maximum_abs_V_kN"] == g[0, 0, 1]
    assert record["P_kN"] == g[0, 0, 0]
    assert record["MRSM_ULS_face"] == "RIGHT" and record["face"] == "LEFT"
    theta = math.radians(21)
    assert record["MRSM_ULS"] == pytest.approx(
        (500 / math.cos(theta) + 2200 / math.sin(theta))
        * 1000
        / (870 * detail["provided_mm2"])
    )
    with pytest.raises(ValueError, match="reconciliation"):
        bars._check(
            "M5", "trial", source, detail, labels, groups, g, e, dict(base, ESM_ULS=0)
        )


@pytest.mark.parametrize(
    "level, outer, centre, trim",
    [(5, 72, 62, 6), (6, 64, 62, 5), (13, 64, 62, 5), (14, 64, 60, 4)],
)
def test_jamb_projection_tracks_current_wall_rows(level, outer, centre, trim):
    detail = bars._detail(_source(level), "CB1" if level <= 10 else "CB2")
    jamb = bars._jamb(detail)
    assert jamb["end_offset_mm"] == outer and jamb["centre_offset_mm"] == centre
    assert jamb["trim_horizontal_per_edge_face"] == trim
    assert jamb["trim_vertical_per_jamb_face"] == 7
    assert jamb["trim_bar_gap_mm"] == 0.5
    assert jamb["nearest_tip_mm"] > 850


def test_wall_opening_schedule_change_blocks_reuse(tmp_path):
    openings = [
        {
            "storey": k,
            "line": line,
            "opening_m": span,
            "width_mm": 2000,
            "height_mm": 2300,
            "jamb_full_height_25_each_face": 7,
            "head_sill_25_each_face": 6,
        }
        for k in range(1, 26)
        for line in ("X6", "X12")
        for span in ("8-10", "14-16")
    ]
    bars.save(tmp_path / "WallBars" / "Schedule.csv", [{"pier": "X"}])
    bars.save(tmp_path / "WallBars" / "Openings.csv", openings)
    changed = {
        "member": "X6_Z2.3_gap8-10",
        "storey": 1,
        "trim_vertical_per_jamb_face": 7,
        "trim_horizontal_per_edge_face": 4,
    }
    with pytest.raises(ValueError, match="trim schedule"):
        bars._check_walls(tmp_path, [changed])


def test_missing_layout_fails_before_writing():
    with pytest.raises(ValueError, match="common coupling source"):
        bars._evaluate(None, [([], [], {}, [], [], "a")] * 6)
