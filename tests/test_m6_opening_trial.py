"""Static force and moment balance for the Story 1 W22 opening trial."""

import os
from pathlib import Path

import pytest

from tools.kobe_recovery.m6_opening_trial import check_balance, run_trials, wrench


def test_transport_includes_free_couples_and_signed_levers():
    got = wrench([2, -1, 3], [4, -5, -6, 7, 8, 9], [1, -3, 3])
    assert got == [4, -5, -6, -5, 14, -4]


@pytest.mark.parametrize("value", [0.1, float("nan"), float("inf")])
def test_rejects_local_moment_error_even_with_vertical_balance(value):
    with pytest.raises(ValueError):
        check_balance([0, 0, 0, 0, value, 0])


def test_native_story1_w22_m6_opening():
    source = os.environ.get("M6_OPENING_ROOT")
    if not source:
        pytest.skip("Set M6_OPENING_ROOT to use the private staged pair")
    pytest.importorskip("openseespy.opensees")
    report = run_trials(Path(source))
    assert report["source_hinge"] == 9000686
    assert report["empty_list_replays"] == 16
    topology = report["inventory"]
    assert topology["empty_equals_omitted"] is True
    assert topology["two_halves"]["missing_mass_or_load_nodes"] == []
    assert topology["two_halves"]["element_counts"] == {
        "LINTEL_BEAM": 200,
        "LINTEL_RIGID_LINK": 600,
        "LINTEL_SHEAR_HINGE": 100,
    }
    assert topology["two_halves"]["source_nodes"] == 900
    assert topology["two_halves"]["generated_nodes"] == 100
    assert topology["two_halves"]["unattached"] == []
    assert topology["distributed"]["generated_nodes"] == 900
    assert topology["two_halves"]["tags_474"]["LINTEL_SHEAR_HINGE"] == [9000294]
    assert topology["distributed"]["tags_474"]["LINTEL_SHEAR_HINGE"] == [9000686]
    rows = {(r["variant"], r["load"], r["sign"]): r for r in report["cases"]}
    assert len(rows) == 40
    for case in rows.values():
        assert case["max_abs_residual"] < 1.0e-5
        assert case["max_free_dof_error"] < 1.0e-5
        assert abs(case["right_cut_error_kN"]) < 1.0e-5
        assert case["max_interpolation_error_kN"] < 1.0e-5
    for sign in (-1, 1):
        bare = rows["bare", "guided_5mm", sign]
        tied = rows["distributed", "guided_5mm", sign]
        assert bare["right_Fz_kN"] == pytest.approx(bare["hinge_kN"], abs=1e-5)
        assert abs(tied["right_Fz_kN"] - tied["hinge_kN"]) > 0.01
        assert tied["hinge_kN"] == pytest.approx(sign * report["vn_kN"], abs=1e-5)
        assert tied["transfer_peak_abs_kN"] > 0.01
        only = rows["links_only", "guided_5mm", sign]
        assert only["right_slab_end_kN"] == 0.0
        assert abs(only["right_minus_hinge_kN"]) > 0.01
        elastic = rows["bare", "guided_1mm", sign]
        assert elastic["right_Fz_kN"] == pytest.approx(sign * report["effective_kN_per_m"] * 0.001)
