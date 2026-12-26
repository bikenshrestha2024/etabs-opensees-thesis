"""Regression tests for the P28 signed-action and CQC-bound member review."""

import numpy as np
import pytest

from components.nbc105 import p28_move_members as mm


def test_turn_either_end_to_same_positive_section_face():
    basis = np.array([[[0, 1, 0], [-1, 0, 0], [0, 0, 1]]])
    f = np.array([[1.0, 2, 3, 4, 5, 6, -1, -2, -3, -4, -5, -6]])
    section = mm._section(f, basis, False)
    np.testing.assert_allclose(section[0], [[-2, 1, -3, -5, 4, -6]] * 2)
    with pytest.raises(ValueError):
        mm._section(f, basis, True)


def test_spectral_bound_uses_absolute_transform_no_cancellation():
    c = 2**-0.5
    basis = np.array([[[c, 0, -c], [0, 1, 0], [c, 0, c]]])
    raw = np.array([[3.0, 0, 3, 0, 0, 0] * 2])
    bound = mm._section(raw, basis, True)
    np.testing.assert_allclose(bound[0, :, 0], 6 * c)
    np.testing.assert_allclose(bound[0, :, 2], 6 * c)


def test_interpolated_axial_capacity_uses_interior_knots_and_limits():
    curve = ([-5.0, 0, 20], [100.0, 74.0, 94.0])
    n = np.array([2.0, 2.0, 2.0])
    result = mm._capacity(curve, n, np.array([0.0, 3.0, 8.0]))
    np.testing.assert_allclose(result, [76.0, 74.0, np.nan], equal_nan=True)


def test_brace_uses_both_ends_signs_and_same_profile_gravity_bound():
    f = np.zeros((3, 2, 6))
    f[:, :, 0] = [[1, 2], [-1, -4], [2, 3]]
    extra = np.zeros_like(f)
    extra[-1, :, 0] = 8
    t, c = mm._axial(f, extra)
    np.testing.assert_array_equal(t, [2, 0, 11])
    np.testing.assert_array_equal(c, [0, 4, 6])


def test_upgrade_never_loses_longitudinal_area_or_tie_steel():
    row = {
        "width_mm": 480,
        "depth_mm": 1000,
        "fck_MPa": 45,
        "zone": "MIDDLE",
        "top": [3, 25.0, 1],
        "bottom": [3, 25.0, 1],
        "hoops": {"hoop_mm": 12.0, "legs": 4.0, "spacing_mm": 75.0},
    }
    result = mm._upgrade(row, 1200, {"db_mm": "10", "pitch_mm": "100", "legs": "6"})
    assert result["hoops"] == {"hoop_mm": 12.0, "legs": 6.0, "spacing_mm": 75.0}
    assert result["depth_mm"] == 1200
    for face in ("top", "bottom"):
        assert mm.rc.Face(*result[face]).area >= mm.rc.Face(*row[face]).area
    assert result["added_bars"] > 0
    assert row["top"] == [3, 25.0, 1] and row["depth_mm"] == 1000


def test_reject_partial_schedule_even_if_count_matches():
    inputs = {"schedule": {"uls": [], "sls": []}}
    with pytest.raises(ValueError):
        mm._cases(inputs)


@pytest.mark.parametrize(
    ("zone", "z", "faces", "expected"),
    [
        ("END", 49.4, [0.625, 0], [10, 32.0, 2]),
        ("START", 49.4, [0.625, 0], [8, 32.0, 2]),
        ("MIDDLE", 49.4, [0.625, 0], [6, 25.0, 1]),
        ("END", 95.0, [0, 0.625], [6, 25.0, 1]),
        ("START", 95.0, [0, 0.625], [7, 25.0, 1]),
        ("MIDDLE", 95.0, [0, 0.625], [4, 25.0, 1]),
    ],
)
def test_alternative_symmetric_steel_by_support_and_storey(zone, z, faces, expected):
    r = {
        "zone": zone,
        "depth_mm": 1200,
        "z_m": z,
        "width_mm": 480,
        "fck_MPa": 45,
        "hoops": {"hoop_mm": 10, "spacing_mm": 100, "legs": 4},
        "top": [3, 20.0, 1],
        "bottom": [4, 20.0, 1],
    }
    alt = mm._alternative(r, {"half_width_m": faces})
    assert alt["top"] == alt["bottom"] == expected
    assert alt["hoops"] == {"hoop_mm": 12, "spacing_mm": 75, "legs": 6}
    assert r["top"] == [3, 20.0, 1]


def test_sway_proxy_separates_gravity_and_segment_axes():
    span = {
        "segments": [0, 1, 2, 3],
        "start_m": 0.0,
        "end_m": 6.0,
        "half_width_m": [0.625, 0],
    }
    zones = {
        key: {
            "width_mm": 480,
            "depth_mm": 1200,
            "fck_MPa": 45,
            "top": [6, 25.0, 1],
            "segments": segments,
        }
        for key, segments in (("START", [0, 1]), ("MIDDLE", [2]), ("END", [3]))
    }
    places = {mm.BASE + i: i for i in range(4)}
    groups = {
        name: slice(i, i + 1)
        for i, name in enumerate(("gravity", "ULS_gravity", "MRSM_ULS_bound"))
    }
    center = np.zeros((3, 4, 2, 6))
    center[1, 1, 0, 2] = -100
    center[2, 2, 1, 2] = 25
    v = mm._trial_sway(zones, span, places, groups, center)
    assert v["START"] - v["END"] == pytest.approx(100)
    assert v["MIDDLE"] - v["END"] == pytest.approx(25)


def test_spectral_cases_reject_wrong_signed_coefficients():
    inputs = {"strengthGravity": [1.2, 1.5], "schedule": {"uls": [], "sls": []}}
    for axis in "XY":
        for d, sign in ((1, "POS"), (-1, "NEG")):
            for e, suffix in ((1, "Eplus"), (-1, "Eminus")):
                end = f"{axis}_{sign}_PARALLEL_{axis}{suffix}"
                for state in ("uls", "sls"):
                    inputs["schedule"][state].append(
                        [f"ESM_{state.upper()}_E_{end}", axis, d, e, 1.0, 0.3]
                    )
                inputs["schedule"]["uls"] += [
                    [f"ESM_ULS_STABILITY_{end}", axis, d, e, 0.9, 0.0],
                    [f"IS_INITIAL_{axis}_{sign}_{suffix}", axis, 1.5 * d, e, 1.2, 0.5],
                ]
    assert sum(map(len, mm._cases(inputs).values())) == 46
    inputs["schedule"]["uls"][2][-1] = 0.3
    with pytest.raises(ValueError):
        mm._cases(inputs)


def test_chs_frozen_options_are_isolated_and_keep_the_35_mm_demand():
    data = [{"brace": "1", "ESM_ULS_T_kN": 100.0, "ESM_ULS_C_kN": 7800.0}]
    records = mm._options("M1", data, ["ESM_ULS"], 76.972865)
    assert [r["t_mm"] for r in records] == [35, 38, 40]
    base, mid, thick = records
    assert base["added_kN"] == 0 and 0 < mid["added_kN"] < thick["added_kN"]
    assert base["I_change_pct"] == 0 and 0 < mid["I_change_pct"] < thick["I_change_pct"]
    assert base["IS_flags"] == 1
    assert mid["IS_peak"] == pytest.approx(
        7800 / mm.section("CHS38")["IS_compression_kN"]
    )
    assert all(r["release"] == "OPEN" for r in records)
    assert not mm._options("M0", [], ["ESM_ULS"], None)


def test_existing_stub_and_extra_weight_stay_separate():
    base = {"stub_mm": 300}
    alternative = {"top": [8, 32, 2], "bottom": [8, 32, 2]}
    old, new, extra = mm._stub(base, alternative)
    assert (old, new) == (300, 450)
    assert extra == pytest.approx(0.15 * 0.48 * 1.2 * 25)
    assert mm._stub({"stub_mm": None}, alternative) == ("", "", 0.0)
