"""Window checks use simultaneous samples and distinct component bounds."""

import numpy as np
import pytest

from components.nbc105 import p28_window_check as window
from components.nbc105.p28_joint_bars import _hoops


def test_hoop_equations_match_project_and_separate_peaks():
    row = {
        "beam": "331",
        "zone": "START",
        "top": [8, 32, 2],
        "bottom": [8, 32, 2],
        "width_mm": 480,
        "depth_mm": 1000,
        "fck_MPa": 45,
        "hoops": {"legs": 4, "hoop_mm": 10, "spacing_mm": 100},
    }
    concurrent = window.utilization(row, np.array([1000, 0]), np.array([0, 80]))
    upper = window.utilization(row, 1000, 80)
    assert max(concurrent) < upper
    assert upper == pytest.approx(
        _hoops(row, 0, {"V_analysis_kN": 1000, "T_kNm": 80})["use"]
    )


def test_steel_area_and_total_are_different():
    item = window.steel(4000, 28, 16388.91958, 2351.7588)
    assert item["conditional_phi_kN"] == pytest.approx(20865.6)
    assert item["whole_use"] == pytest.approx(1.0210871)
    assert item["plate_use"] < 0.15
    with pytest.raises(ValueError):
        window.steel(4000, 25, 16000, 2300)


def test_larger_ties_do_not_override_stress_limit():
    row = {
        "top": [8, 32, 2],
        "bottom": [8, 32, 2],
        "width_mm": 480,
        "depth_mm": 1000,
        "fck_MPa": 45,
        "hoops": {"legs": 4, "hoop_mm": 10, "spacing_mm": 100},
    }
    sample = {
        "beam": "331",
        "zone": "END",
        "tag": 1,
        "upper_use": 1.3,
        "upper_V_kN": 2100,
        "upper_T_kNm": 10,
    }
    trial = next(window.ties([sample], {1: row}))
    assert trial["status"] == "STRESS LIMIT"
    assert trial["upper_after"] > 1
