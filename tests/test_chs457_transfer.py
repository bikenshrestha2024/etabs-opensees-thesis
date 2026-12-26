"""P28 demand, restraint and concrete sensitivities. [REF docs/validation/CHS457_TRANSFER.md]"""

from math import sqrt

import pytest

from components.nbc105 import chs457_transfer as t


def test_projected_area_and_group():
    group = t._concrete(13, 16, 125, 5000)
    assert group["projected_mm2"] == 1950 * 2325
    assert group["phi_pryout_kN"] == pytest.approx(3456, abs=1)
    assert group["phi_pryout_kN"] < 2 * 13 * 16 * group["Nb_kN"]
    assert t._concrete(13, 16, 125, 4000)["phi_pryout_kN"] == pytest.approx(
        group["phi_pryout_kN"] * sqrt(0.8)
    )
    with pytest.raises(ValueError):
        t._concrete(13, 16, 480, 5000)


def test_control_cut_reversal_and_force_loss():
    a = t._share(13138.577, 4456.0, 6000)
    assert a == t._share(-13138.577, -4456.0, 6000)
    assert a["need_kN"] == pytest.approx(1719.389, abs=0.01)
    assert a["fraction_needed"] == pytest.approx(1719.389 / 4456, abs=0.00001)
    with pytest.raises(ValueError):
        t._share(13138.0, -2000.0, 6000)


def test_logical_site_grid_and_buckling():
    assert len(t._sites(6000)) == 37 * 23
    assert min(abs(x - 2000) for x, _ in t._sites(4000)) >= 75
    bare = t._mode(6000, 14, 0)
    tied = t._mode(6000, 14, 0.01)
    assert bare["elastic_lba_over_Vn"] < 1 < tied["elastic_lba_over_Vn"]
    assert tied["release"] == "OPEN"


def test_incomplete_input(tmp_path):
    t.save(tmp_path / "Walls/Index.csv", [{"layout": "M0"}])
    with pytest.raises(ValueError, match="layout"):
        t.build(tmp_path, tmp_path / "Transfer")


def test_plate_coupon_force_and_upper_target_are_separate():
    records = {
        (100, 2): {
            "use": 2.0,
            "steel_limit_kN": 10000,
            "upper_target_kN": 20000,
            "peak_slip_mm": 2.0,
        }
    }
    r = t._distribution(records, 3000.0)
    assert r["k100_mesh2_plate_index"] == pytest.approx(0.3)
    assert r["k100_mesh2_slip_mm"] == pytest.approx(0.3)
    assert r["k100_mesh2_upper_index"] == 2
    assert r["plate_pryout_index"] < 1 < r["upper_pryout_index"]


def test_base_uses_in_plane_resultant_and_full_group():
    import numpy as np

    c = np.array(
        [[-6000.0, 8000.0, 0.0, 0.0, 0.0, 0.0], [0.0, 100.0, 0.0, 0.0, 0.0, 0.0]]
    )
    keys = ["3-4-5", "small"]
    key = {"layout": "M0", "action": "gravity", "pier": "X6_Z0-2.3_X6-8"}
    r = t._base(key, keys, 2000, c, np.zeros_like(c), 2400)
    assert r["face_resultant_kN"] == 5000
    assert r["face_case"] == "3-4-5"
    assert r["pryout_index"] > 1
    assert r["release"] == "OPEN"
    assert t._base(key, keys, 2000, c, np.zeros_like(c), 5000)["pryout_index"] < 1
    radius = np.zeros_like(c)
    radius[0, :2] = [600, 800]
    assert t._base(key, keys, 2000, c, radius, 2400)["face_resultant_kN"] == 5500
