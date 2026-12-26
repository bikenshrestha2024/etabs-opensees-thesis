"""P28 frame sensitivity checks. [REF docs/source/components/nbc105/p28_beam_verify.py.md]"""

import numpy as np
import pytest

from components.nbc105 import p28_beam_verify as v


def test_jobs_cover_all_layouts_and_two_mixed_pairs():
    jobs = v._jobs()
    assert len(jobs) == len(set(jobs)) == 25
    for key in ("P28", "B90P90", "B75P75"):
        assert {n for t, n in jobs if key == t} == set(v.NAMES)
    for key in ("B90P75", "B75P90"):
        assert {n for t, n in jobs if key == t} == {"M1", "M6"}


def test_reserve_targets_beam_faces_only_and_retains_mrsm_signs():
    a = v._Combined(1, 1)
    a.signed = [True] * 13 + [False] * 12
    rng = np.random.default_rng(55)
    a.frame_g[:] = rng.standard_normal(a.frame_g.shape)
    a.frame_e[:] = rng.standard_normal(a.frame_e.shape)
    expected, cases = v.rd.Actions.bending_sets(a, 0, [0, 4, 3], at=0.25)
    columns, _ = v.rd.Actions.bending_sets(a, 0, [0, 4, 5])
    a.target = 1.025
    values, where = a.bending_sets(0, [0, 4, 3], at=0.25)
    np.testing.assert_array_equal(expected * 1.025, values)
    np.testing.assert_array_equal(cases, where)
    np.testing.assert_array_equal(columns, a.bending_sets(0, [0, 4, 5])[0])


def test_all_side_bars_and_sign_reversal_count_for_joint():
    j = {"beam_faces": 4, "joint_strength_kN": 2000, "joint_steel_provided_mm2": 3000}
    x = {"top": [5, 25, 1], "bottom": [7, 25, 1], "side": [2, 16]}
    y = {"top": [9, 25, 1], "bottom": [4, 25, 1], "side": [2, 16]}
    check = v._ties(j, {-1: x, 1: y})
    expected = (
        1.25 * (16 * v.rc.bar_area(25) + 8 * v.rc.bar_area(16)) - 2000 * 1000 / 500
    )
    assert check["no_credit_needed_mm2"] == pytest.approx(expected)
    assert check["area_change"] and check["no_credit_use"] > 1
    assert check == v._ties(j, {1: x, -1: y})


def test_mismatched_tags_rejected(tmp_path):
    source = tmp_path / "Bars.csv"
    v.save(source, [{"beam": "7", "zone": "END", "tags": "100025"}])
    with pytest.raises(ValueError, match="misaligned"):
        v._proposal({"beams": [{"beam": "7", "zone": "END", "segments": [25]}]}, source)


def test_projection_lower_bound_and_tail():
    from components.nbc105.size480_cages import source_hook

    hook = source_hook(1100, [6, 25.0, 1], [6, 25.0, 1])
    assert hook["required_b_mm"] == 1060
    assert hook["tail_for_largest_mm"] == 300
    assert hook["projection_ok"]


@pytest.mark.parametrize(
    "size,old,outer",
    [
        (1100, v.rc.Cage(8, 32, 2, 1), 32),
        (1250, v.rc.Cage(8, 36, 2), 40),
        (1250, v.rc.Cage(10, 32, 2), 40),
    ],
)
def test_individual_two_row_option_keeps_area_under_four_percent(size, old, outer):
    c, curve, r = v._single_section(size, old, "Area")
    assert c.count == outer + 8 and c.diameter == 40
    assert r["inner_D36"] == 8 and r["outer_count"] == outer
    assert old.area <= c.area <= size**2 * 0.04
    assert r["fit"] and r["clear_min_mm"] >= 60
    assert v.rc.moment_capacity(curve, 0.0) > 0


@pytest.mark.parametrize(
    "size,old", [(1100, v.rc.Cage(8, 32, 2, 1)), (1250, v.rc.Cage(10, 32, 2))]
)
def test_individual_bars_one_row_are_area_reductions(size, old):
    for key in ("D36", "D40"):
        c, curve, r = v._single_section(size, old, key)
        assert r["fit"] and c.area < old.area and r["inner_D36"] == 0
        ref = v.rc.column_curve(
            size, v.rc.Cage(c.per_side, c.diameter), 56, 45.0, 500.0
        )
        for n in (0.0, 1000.0, 10000.0):
            assert v.rc.moment_capacity(curve, n) == pytest.approx(
                v.rc.moment_capacity(ref, n)
            )


def test_individual_cages_leave_single_perimeter_unchanged():
    old = v.rc.Cage(11, 32.0)
    for key in ("D36", "D40", "Area"):
        c, _, r = v._single_section(1100, old, key)
        assert r["outer_count"] == old.count and c.area == old.area
        assert not r["inner_D36"]


@pytest.mark.parametrize(
    "size,old,inner",
    [
        (1100, v.rc.Cage(8, 32, 2, 1), 16),
        (1250, v.rc.Cage(8, 36, 2), 12),
        (1250, v.rc.Cage(10, 32, 2), 20),
    ],
)
def test_redistribute_preserves_every_bar_and_diameter(size, old, inner):
    cage, _, r = v._single_section(size, old, "Redistribute")
    assert cage.count == old.count and cage.diameter == old.diameter
    assert cage.area == pytest.approx(old.area)
    assert r["fit"] and r["inner_count"] == inner
    assert 0 < r["inner_pitch_mm"] <= 300
    assert r["inner_db_mm"] == old.diameter
