"""Connection-equilibrium fixtures. [REF docs/validation/CHS457_CONNECTIONS.md]"""

from math import pi

import pytest

from components.nbc105 import chs457_connections as c


def test_two_sections_and_unequal_pin_sharing():
    chs = c.brace("CHS457")
    assert chs["Ag_mm2"] == pytest.approx(pi * 19.05 * (457.2 - 19.05))
    assert c.brace("R84")["connection_kN"] == pytest.approx(12531.09)
    assert chs["rib_count"] == 0
    assert c.brace("R84")["rib_count"] == 4
    symmetric = c.fork("R84", 12531.09, 0.5)
    unequal = c.fork("R84", 12531.09, 0.6)
    assert unequal["governing_use"] == pytest.approx(1.2 * symmetric["governing_use"])
    assert c.fork("R84", 12531.09, 1.0)["governing_use"] > 1
    with pytest.raises(ValueError):
        c.fork("R84", 12531.09, 0.4)


def test_aisc_pin_eye_and_clearance():
    part = c.eye(180, 181, 80, 350, 125)
    assert part["bearing_kN"] == pytest.approx(0.75 * 1.8 * 345 * 180 * 80 / 1000)
    assert part["tensile_rupture_kN"] == pytest.approx(0.75 * 450 * 160 * 84.5 / 1000)
    assert part["shear_rupture_kN"] == pytest.approx(
        0.75 * 0.6 * 450 * 160 * (125 + 90) / 1000
    )
    with pytest.raises(ValueError):
        c.eye(180, 183, 80, 350, 125)
    with pytest.raises(ValueError):
        c.eye(180, 181, 80, 350, 100)


def test_missing_mixed_and_invalid_demands_rejected():
    r = {"layout": "M1", "brace": "858", "tag": "103751"}
    r.update(
        {f"{method}_{sign}_kN": 100 for method in c.CHS_METHODS for sign in ("C", "T")}
    )
    keys = {("M1", "858"): "103751"}
    assert len(c.chs_demands([r], keys)) == 3
    for cases in (
        [],
        [r, r],
        [r | {"tag": "103752"}],
        [r | {"ESM_ULS_T_kN": float("nan")}],
        [r | {"MRSM_ULS_C_kN": -100}],
    ):
        with pytest.raises(ValueError):
            c.chs_demands(cases, keys)


def test_opensees_reactions_with_reversed_and_unbalanced_forces():
    rows = c.fixtures()
    assert rows and max(r["error_kN"] for r in rows) < 1.0e-6
    assert all(r["release"] == "OPEN" for r in rows)
    pair = [r for r in rows if r["detail"] == "FVD" and r["left_kN"] == -r["right_kN"]]
    assert len(pair) == 2 and pair[0]["apex_X_kN"] == -pair[1]["apex_X_kN"]
    assert pair[0]["apex_Z_kN"] == pytest.approx(0.0)


def test_support_and_angle_paths_credit_no_unqualified_capacity():
    data = c.support_demand("FVD", 3000)
    assert data["vertical_pressure_480x600_MPa"] == pytest.approx(
        3000 * 3.8 / c.L * 1000 / (480 * 600)
    )
    assert data["vertical_length_25MPa_mm"] > data["vertical_length_35MPa_mm"]
    walls = list(c._walls())
    assert [r["web_mm2"] for r in walls] == [56000, 112000, 168000]
    assert all(r["corner_web_credit_kN"] == 0 for r in walls)
