import pytest
from components.nbc105 import frame_quarter as q


def test_reference_is_the_scaled_whole_building_shear():
    assert q.target(120, [70, 140, 125]) == 35
    assert q.target(120, [90, 85, 80]) == 30
    for bad in [[], [90, 85], [1, float("nan"), 2]]:
        with pytest.raises(ValueError):
            q.target(120, bad)


def test_equilibrium_is_not_member_acceptance():
    assert q.verdict([dict(ratio=1.01)]) == "EXCEEDS"
    assert q.verdict([dict(ratio=.95)]) == "WITHIN SCREEN"
    for bad in [[], [dict(ratio=float("nan"))]]:
        with pytest.raises(ValueError):
            q.verdict(bad)


def test_spans_require_columns_at_both_ends():
    d = dict(frames=[dict(nodes=[1, 2], category="COLUMN"), dict(nodes=[3, 4], category="COLUMN"),
                     dict(nodes=[2, 5], category="BEAM"), dict(nodes=[5, 4], category="BEAM"),
                     dict(nodes=[2, 6], category="BEAM")])
    assert q.retained(d, [dict(segments=[2, 3]), dict(segments=[4])]) == {0, 1, 2, 3}


def test_two_studios_and_window_use_one_isolated_solver(tmp_path):
    import sys
    from components.ui.opensees_studio_run_all import frame_quarter_command
    parent = tmp_path / "Study 480"
    assert frame_quarter_command(parent) == [
        sys.executable, "-u", "-X", "utf8", "-m", q.__name__, str(parent), "--open"]


def test_signed_concurrency_without_annex_b():
    # A pair stays signed even if the intact design has a neighbouring brace.
    import numpy as np
    actions = q.design.Actions.__new__(q.design.Actions)
    actions.frame_g = np.full((1, 1, 2, 6), 10.)
    actions.frame_e = np.array([[[[1., -2., 3., 4., 5., 6.]] * 2]])
    actions.names = ["ESM_ULS_E_X_PM_PARALLEL_XEplus"]
    actions.signed = [True]
    actions.adjacent = {}
    values, _ = actions.bending_sets(0, [0, 4, 3], at=.5)
    assert sorted(map(tuple, values)) == [(9., 5., 6.), (11., 15., 14.)]


def test_table_distinguishes_count_and_ratio():
    summary = dict(layout="M0", beams_over=12, columns_over=0, X_peak=1.2, Y_peak=1.4,
                   family="Beam", member="27", check="P-M-T", status="EXCEEDS")
    table = q.page([summary], [dict(layout="M0", axis=a, target_kN=220.) for a in "XY"])
    assert "EXCEEDS" in table and "1.400" in table and "Beam 27" in table
    assert "Members.csv" in table and "Balance.csv" in table
