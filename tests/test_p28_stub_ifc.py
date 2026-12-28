"""Trial stub geometry follows the beam direction at the far column face."""

import numpy as np
import pytest

from components.ui import p28_stub_ifc as s


def frame(category, obj, i, j, dim):
    return {
        "category": category,
        "object": obj,
        "nodes": [i, j],
        "physical_width_m": dim[0],
        "physical_depth_m": dim[1],
    }


def model():
    return {
        "nodes": {
            "1": [2, 3, 3.8],
            "2": [2, 9, 3.8],
            "3": [2, 3, 0],
            "4": [2, 9, 0],
            "5": [2, -3, 3.8],
        },
        "frames": [
            frame("COLUMN", 1, 3, 1, (1.1, 1.1)),
            frame("COLUMN", 2, 4, 2, (1.25, 1.25)),
            frame("BEAM", 251, 1, 2, (0.48, 1.0)),
        ],
    }


def row(zone):
    return {
        "beam": "251",
        "zone": zone,
        "top": "[8,25,1]",
        "bottom": "[4,32,1]",
        "stub_mm": "275",
        "projection_mm": "175",
        "z_m": "3.8",
        "status": "STUB STUDY ONLY",
    }


def test_placement_both_ends_and_different_column_sizes():
    ends = s.ends(model())
    start = s.stub(ends, row("START"))
    finish = s.stub(ends, row("END"))
    np.testing.assert_allclose(start["bounds"], [[1.76, 2.175, 2.8], [2.24, 2.45, 3.8]])
    np.testing.assert_allclose(finish["bounds"], [[1.76, 9.625, 2.8], [2.24, 9.9, 3.8]])
    assert start["direction"] == "-Y"
    assert finish["direction"] == "+Y"
    assert start["gross_kN"] == pytest.approx(3.3)


def test_through_beam_cannot_create_a_stub():
    m = model()
    m["frames"].append(frame("BEAM", 252, 5, 1, (0.48, 1.0)))
    assert set(s.ends(m)) == {("251", "END")}


@pytest.mark.parametrize(
    ("field", "value"), [("stub_mm", "350"), ("projection_mm", "125"), ("z_m", "7.6")]
)
def test_stale_reserve_rejected(field, value):
    with pytest.raises(ValueError):
        s.stub(s.ends(model()), {**row("END"), field: value})


def test_negative_grid_orientation():
    m = model()
    m["nodes"]["2"] = [-4, 3, 3.8]
    m["nodes"]["4"] = [-4, 3, 0]
    start = s.stub(s.ends(m), row("START"))
    np.testing.assert_allclose(start["bounds"], [[2.55, 2.76, 2.8], [2.825, 3.24, 3.8]])
    assert start["direction"] == "+X"


def test_duplicate_direction_is_ambiguous():
    m = model()
    m["frames"].append(frame("BEAM", 252, 1, 2, (0.48, 1.0)))
    with pytest.raises(ValueError, match="ambiguous joint"):
        s.ends(m)


def test_dated_run_uses_sibling_schedule(tmp_path):
    study = tmp_path / "P28_detail_20990101"
    (study / "Beam").mkdir(parents=True)
    (study / "Beam" / "Reserve_Beams.csv").write_text(
        "beam,zone,stub_mm,status\n", encoding="utf8"
    )
    with pytest.raises(ValueError, match="beam schedule"):
        s.build(tmp_path, study / "Stubs")
