"""Do not release a nominal stud count as a qualified plate assembly."""

import math

import pytest

from components.nbc105 import p25_h6 as h


def test_square_plate_converges_to_classical_simply_supported_shear():
    a = 3800
    d = h.flexure(25)
    coarse = h.mode(a, 25, 10, restraint=0)
    fine = h.mode(a, 25, 20, restraint=0)
    k = fine["tau_cr_MPa"] * a**2 * 25 / (math.pi**2 * d)
    assert 9.29 < k < 9.40
    assert coarse["tau_cr_MPa"] > fine["tau_cr_MPa"]
    assert fine["elastic_lba_over_Vn"] < 1


def test_point_restraints_raise_critical_load():
    free = h.mode(2000, 25, 24, restraint=0)
    finite = h.mode(2000, 25, 24, restraint=0.1)
    fixed = h.mode(2000, 25, 24, restraint=math.inf)
    assert free["tau_cr_MPa"] < finite["tau_cr_MPa"] < fixed["tau_cr_MPa"]
    assert finite["residual"] < 1e-6


def test_d28_upper_limit_and_cyclic_reduction():
    with pytest.raises(ValueError):
        h.steel_limits(22)
    v, t = h.steel_limits(19)
    assert v == pytest.approx(0.75 * 0.65 * 450 * math.pi * 19**2 / 4000)
    assert t == pytest.approx(v * 0.75 / 0.65)
    s = h.transfer(2000, 25)
    assert s["Vn_kN"] == 10350
    assert s["expected_plate_kN"] == pytest.approx(11385)
    assert s["sum_stud_shear_steel_kN"] > 11385
    assert s["isolated_stud"] is False and s["release"] == "OPEN"
    assert s["total_studs"] == 256


def test_connector_reaction_is_sensitive_to_assumed_bow():
    inputs = {
        "panel": "regular",
        "face": "both",
        "terms_z": 64,
        "t_mm": 25,
        "width_mm": 4000,
        "restraint": 1.0,
        "reaction_kN_per_mm": 19.47,
    }
    rows = list(h.interaction([inputs]))
    assert rows[0]["elastic_threshold_mm"] == pytest.approx(2.216, abs=0.001)
    assert rows[1]["steel_interaction"] < 1 < rows[2]["steel_interaction"]
    assert all(r["inelastic_tension"] == "OPEN" for r in rows)
    inputs["face"] = "bridge"
    inputs["panel"] = "P25-X12-10"
    assert next(h.interaction([inputs]))["total_studs"] == 520
