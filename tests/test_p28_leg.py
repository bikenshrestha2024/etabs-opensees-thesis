"""Regression checks for fixed-mass alternative legs and end transfer studies."""

from math import pi

import pytest

from components.nbc105 import p28_leg as leg


def test_matched_area_and_independent_parallel_axis():
    assert all(leg.detail(n)["area_mm2"] == 26416 for n in leg.OPTIONS)
    shape = leg.detail("Twin")
    tube = (350**4 - 318**4) / 12
    vertical = 4 * 45 * 14 * (45**2 / 12 + 197.5**2)
    horizontal = 4 * 45 * 14 * (14**2 / 12 + 80**2)
    assert shape["inertia_mm4"] == pytest.approx(tube + vertical + horizontal)
    assert shape["largest_flat_if_restrained_mm"] == 146
    assert shape["flat_use"] > 1


def test_compression_reproduces_original_and_bounds_joint_effect():
    x = leg.deformation("R90", 3567.411749826, 34.9527, 0)
    assert x["shortening_restrained"] == pytest.approx(1.87173346)
    assert x["shortening_unrestrained"] == pytest.approx(2.5364388)
    for n in leg.OPTIONS:
        y = leg.deformation(n, 3567.411749826, 34.9527, 0)
        assert y["shortening_unrestrained"] > y["shortening_restrained"] > 1


def test_analytical_unstiffened_plate():
    stress, m = leg.face(None)
    q = (m * 318 / leg.L_MM + leg.L_MM / (m * 318)) ** 2
    expected = q * pi**2 * 200000 / (12 * (1 - 0.3**2)) * (16 / 318) ** 2
    assert stress == pytest.approx(expected)
    assert m == 15
    assert leg.panel("Twin")["convergence_pct"] < 0.005


def test_series_compliance_and_open_weld():
    data = list(leg.connections("R84"))
    assert len(data) == 12
    assert {r["brace_factor"] for r in data} == {0.75, 0.9}
    for r in data:
        k = leg.MODEL_E * leg.AREA / leg.L_MM / 1000
        assert 1 / (1 / k + 2 / r["stiffness_end_kN_mm"]) == pytest.approx(
            k * r["brace_factor"]
        )
        assert r["fillet_use"] > 10
        assert r["unbalanced_apex_zero_kN"] > r["unbalanced_apex_30pct_kN"] > 0
    assert data[2]["compression_use"] > data[0]["compression_use"]


def test_zone_match_rejects_duplicate_segments():
    b = {
        "beam": 1,
        "top": [],
        "bottom": [],
        "hoops": [],
        "zone": "END",
        "segments": [0, 1],
    }
    initial = {"beams": [b]}
    other = {
        "beams": [dict(b, segments=[0]), dict(b, segments=[1], bottom=[12, 32, 2])]
    }
    assert [v["index"] for v in leg.changed_zones(initial, other)] == [1]
    other["beams"][1]["segments"].append(0)
    with pytest.raises(ValueError, match="duplicated"):
        list(leg.changed_zones(initial, other))


def test_development_reduces_long_weld_and_saturates():
    assert leg.weld_effective(1000, 10) == 1000
    assert leg.weld_effective(2000, 10) == pytest.approx(1600)
    assert leg.weld_effective(3500, 10) == 1800
    with pytest.raises(ValueError):
        leg.weld_effective(25, 10)
    rows = list(leg.development(3567.41175, 12531.09, 296))
    assert len(rows) == 24
    for r in rows:
        if r["leg_mm"] == 14 and r["envelope"] == "reserve middle quarter":
            assert r["tube_shear_yield_use"] < 1
            if r["criterion"] == "F2 expected":
                assert r["lower_bound_each_end_mm"] == pytest.approx(1148.14625)
                assert r["length_screen"] == "LENGTH ONLY"
            else:
                assert r["lower_bound_each_end_mm"] == pytest.approx(1444.32943)
                assert r["length_screen"] == "SHORT"
        if r["leg_mm"] == 8:
            assert r["length_screen"] == "SATURATED"
            assert r["lower_bound_each_end_mm"] is None
