"""Offline checks for the pinned P36 M5 window. No solver dependencies."""

import math
from pathlib import Path

import pytest

from tools.preview50_wall.gorkha import RUN, _audit, _bounds, _ratios


def _example():
    return {
        "shear_kN": [-22249.25704943708, 32558.54144705252],
        "plate_shear_kN": [-9113.639611521015, 16933.270788830847],
        "plate_moment_kNm": [-99678.6071478821, 57896.376806017724],
        "plate_vertical_kN": [-10649.409657216547, 8571.367316409469],
        "link_shear_kN": [0.0, 0.0],
    }


def test_peak_is_bounded_and_not_the_later_signed_sample():
    result = _bounds(_example(), 17191.2336)
    assert result["plate_fraction"] == pytest.approx([0.4719900574, 0.5200868969])
    assert result["plate_fraction"][1] < 16843.98828125 / 32361.95703125
    assert result["rc_reference"] == pytest.approx([1.387743689, 1.526823212])
    assert result["min_rc_excess_kN"] == pytest.approx(4365.791853)
    assert result["plate_interaction"][0] < 1 < result["plate_interaction"][1]


@pytest.mark.parametrize(
    "key, value",
    [
        ("shear_kN", [-38000, 30000]),
        ("link_shear_kN", [-1, 0]),
        ("plate_shear_kN", [0, 1]),
    ],
)
def test_reject_other_sign_link_or_inconsistent_bounds(key, value):
    with pytest.raises(ValueError):
        _bounds({**_example(), key: value}, 17191.2336)


def test_signed_subtraction_before_absolute_value_and_amplification():
    ratios = _ratios(10000, -2000, 0, 0)
    assert ratios["whole_screen"] == pytest.approx(13000 / 40240.8)
    assert ratios["rc_reference"] == pytest.approx(12000 / 11259.478805)
    assert ratios["plate_shear"] == pytest.approx(2000 / 40240.8)
    assert _ratios(-10000, 2000, 0, 0) == ratios
    with pytest.raises(ValueError):
        _ratios(0, 0, math.nan, 0)


def test_signed_sample_uses_concurrent_plate_forces():
    result = _ratios(32271.765625, 16818.48046875, -10493.9453125, -99606.1953125)
    assert result["plate_shear"] == pytest.approx(0.417945977)
    assert result["plate_interaction"] == pytest.approx(1.129373856)


def test_archived_clocks_and_brackets_if_native_window_available():
    root = Path(__file__).resolve().parents[2] / "outputs"
    case = root / "Depth650_4000/Cases/M5/07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER"
    if not (case / RUN).is_dir():
        pytest.skip("Archived P36 native outputs are external to the repository")
    report, samples = _audit(root)
    assert report["accepted_states"] == 3129 and len(samples) == 376
    assert report["governing_step"] == 2282 and report["record_s"] == 47.4575
    assert all(r["step"] != 2282 for r in samples)
    assert [r["step"] for r in report["bracketing_samples"]] == [2277, 2285]
    assert report["whole_screen"] == pytest.approx(1.051820637)
    assert report["simultaneous_whole_rc_interaction_over_one_s"] == [47.445, 47.465]
    assert {k: r["over_one"] for k, r in report["sampled"].items()} == {
        "whole_screen": 2,
        "plate_shear": 0,
        "rc_reference": 20,
        "plate_interaction": 6,
    }
