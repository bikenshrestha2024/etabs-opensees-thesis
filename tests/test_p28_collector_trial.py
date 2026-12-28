import numpy as np
import pytest

from components.nbc105 import p28_collector_trial as p


def test_cap_bearing_and_eccentricity_are_separate():
    k = p.Key(140, 28, 75, 16, 200)
    row = k.response(100, 35, 0)
    assert row["bearing_kN"] == pytest.approx(
        0.75 * 0.65 * 0.85 * 35 * (140 - 28) * 56 / 1000
    )
    assert row["pull_kN"] == pytest.approx(200 * 75 / 140)
    assert row["cap_bearing_kN"] == pytest.approx(
        0.75 * 0.65 * 0.85 * 35 * (140 - 28) ** 2 / 1000
    )
    assert k.response(100, 35, 2)["pull_kN"] > row["pull_kN"]
    with pytest.raises(ValueError):
        k.response(np.nan, 35, 2)


def test_one_cage_misses_opposite_leaf():
    k = p.Key(140, 28, 75, 16, 200)
    panel = ("x", 0, 2000, 6000, 6000, 0)
    x, z, mask = k.grid(
        panel,
        [
            {
                "a": np.array([6000, 6050, 120]),
                "b": np.array([8000, 6050, 120]),
                "height": 40,
                "width": 40,
            }
        ],
    )
    assert mask[0].all() and not mask[1, 0].any() and mask[1, 1:].all()
    assert x.min() - 70 - 14 >= 25 and z.min() - 70 >= 25
    _, _, y = k.grid(("y", 1, 6000, 6000, 6000, 0), [])
    assert y.all()


def test_missing_key_clash_blocks_transfer():
    k = p.Key(140, 28, 75, 16, 200)
    with pytest.raises(ValueError):
        k.grid(
            ("x", 0, 2000, 6000, 6000, 0),
            [
                {
                    "a": np.array([6000, 6050, 1000]),
                    "b": np.array([8000, 6050, 1000]),
                    "height": 9000,
                    "width": 40,
                }
            ],
        )


def test_revised_anchorage_clears_both_jambs_and_preserves_opening():
    row = {
        "beam": "X6_Z6.1_gap8-10",
        "wall_line": "X6",
        "z_m": 6.1,
        "opening_m": [8, 10],
        "wall_plate_mm": 28,
        "wall_bar_face_mm": 92,
        "thickness_m": 0.6,
        "depth_m": 1.5,
        "fck_MPa": 45,
        "design_shear_kN": 3678,
        "span_m": 2,
        "N_kN": 2422,
        "M_kNm": 1510,
        "diagonal_bars": [21, 25],
    }
    _, (positive, negative), checks = p.alternatives(row)
    assert (
        positive["n"] == 14 and positive["db"] == 36 and positive["anchor_mm"] == 1944
    )
    assert positive["wall_bar_gap_mm"] == 26 and positive["plate_gap_mm"] == 36
    assert checks["return_clear_mm"] > 107 and checks["half_z_mm"] <= 1875
    assert positive["use"] == pytest.approx(0.9500436704461449)
    assert positive["a"][1] + negative["a"][1] == 12000
    with pytest.raises(ValueError, match="no candidate"):
        p.alternatives(row | {"N_kN": 1e6})


def test_perimeter_and_free_end_forces_not_interchangeable():
    key = p.TRIALS[-1]
    x, z, m = key.grid(("x", 0, 2000, 6000, 6000, 0), [])
    mesh, item = p._analyse(2000, x, z, m)
    free = p._free_path("fixture", key, 2000, x, z, m, 400.0)
    assert len(mesh) >= 5 and max(r["balance"] for r in mesh) < 1.0e-7
    assert free["release"] == "OPEN" and item["upper_kN"] == free["upper_kN"]
    assert free["shear_kN"] > item["upper_stud_use"] * p.c.V


def test_single_key_ifc_has_no_crossing_volume(tmp_path):
    location = {
        "trial": "K220",
        "panel": "P28-test",
        "pattern": "fixture",
        "axis": "Y",
        "origin_mm": 6000,
        "normal_mm": 12000,
        "base_mm": 26600,
        "width_mm": 2000,
        "side_mm": 220,
        "blade_mm": 40,
        "projection_mm": 80,
        "cap_mm": 25,
        "x0_mm": 149,
        "z0_mm": 160,
        "dx_mm": 350,
        "dz_mm": 340,
        "nx": 1,
        "nz": 1,
        "active_bits": "01",
        "retained": 1,
    }
    free = [{"key": "K220", "pattern": "fixture", "shear_kN": 400}]
    tags = p.export_sample(tmp_path, [location], free)
    assert len(tags) == 5
    assert tags[1]["x_mm"] == 12000 + 14 + 80 + 25 / 2
    assert tags[1]["y_mm"] == 6000 + 149
    assert tags[1]["z_mm"] == 26600 + 160
    assert (
        sum(r["dx_mm"] * r["dy_mm"] * r["dz_mm"] for r in tags[1:])
        == 220**2 * 25 + (2 * 220 * 40 - 40**2) * 80
    )
    assert (tmp_path / "K220_research_sample.ifc").read_text().count("=IFCPLATE(") == 5
    with pytest.raises(ValueError, match="key count"):
        p.export_sample(tmp_path, [location | {"retained": 2}], free)
