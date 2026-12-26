"""P28 cage envelopes at real design dimensions, in mm."""

import math

import pytest

from components.ui import p28_anchorage as p


def roof():
    return {
        "beam": "X12_Z93.5_gap14-16",
        "opening_m": [14.0, 16.0],
        "wall_line": "X12",
        "span_m": 2.0,
        "thickness_m": 0.6,
        "depth_m": 1.5,
        "z_m": 93.5,
        "wall_plate_mm": 28.0,
        "diagonal_angle_deg": 31.0,
        "diagonal_cage_mm": [142.0, 187.0],
        "diagonal_bars": [12, 20.0],
        "diagonal_columns": 3,
        "diagonal_hoops_mm": [16.0, 50, 1],
        "wall_bar_face_mm": 80.0,
        "anchorage_mm": 1080.0,
        "use": 0.8872,
    }


def test_both_diagonals_and_upward_anchorage():
    left, right = p.envelopes(roof())
    assert left["a"][1] > 12000 > right["a"][1]
    assert left["a"][2] == pytest.approx(right["b"][2])
    assert left["b"][2] > 95000
    assert math.dist(left["a"], left["b"]) == pytest.approx(
        2160 + 2000 / math.cos(math.radians(31))
    )
    assert all(c["plate_gap_mm"] >= 25 for c in (left, right))


def test_reject_wrong_inputs():
    with pytest.raises(ValueError):
        list(p.envelopes(roof() | {"wall_plate_mm": 25.0}))
    with pytest.raises(ValueError):
        list(p.envelopes(roof() | {"diagonal_cage_mm": [142.0, 190.0]}))


def test_revised_roof_cages_meet_geometry_and_saved_peak_screen(tmp_path):
    source = roof() | {
        "fck_MPa": 45.0,
        "design_shear_kN": 1443.807271,
        "M_kNm": 1423.045886,
        "N_kN": 220.769395,
    }
    candidate = p.roof_trial(source)
    a, b = p.envelopes(candidate)
    assert source["diagonal_bars"] == [12, 20.0]
    assert a["n"] == 24
    assert a["across"] == 3
    assert a["use"] == pytest.approx(0.96067949)
    compare, _ = p.geometry(next(p.envelopes(source)))
    assert compare["top_mm"] == pytest.approx(-516.18196)
    revised, _ = p.geometry(a)
    assert revised["top_mm"] == pytest.approx(59.68691)
    assert revised["geometry_flags"] == 0
    assert revised["longitudinal_to_wall_mm"] == 48
    assert a["plate_gap_mm"] == a["wall_bar_gap_mm"] == 32
    bars = [bar for c in (a, b) for bar in p.bar_paths(c)]
    assert len(bars) == 48
    for r in bars:
        assert math.dist(r["a"], r["b"]) == pytest.approx(
            2160 + 2000 / math.cos(math.radians(13.75))
        )
    file = tmp_path / "P28_Cages.ifc"
    p.export_ifc(file, bars)
    text = file.read_text("ascii")
    assert len({r["global_id"] for r in bars}) == 48
    assert all(r["global_id"] in text for r in bars)
    assert "P25.ifc" not in text


def test_early_plate_end_or_hoop_mismatch_rejected():
    for changes in (
        {"anchorage_mm": 1079.0},
        {"diagonal_hoops_mm": [16.0, 101.0, 1]},
        {"opening_m": [7.9, 10.0]},
    ):
        with pytest.raises(ValueError):
            list(p.envelopes(roof() | changes))
