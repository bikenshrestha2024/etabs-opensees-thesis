"""Research reserve and saved evidence. [REF inverted_design.py.md]"""

from pathlib import Path

import pytest

from tools.kobe_recovery import inverted_design as d


def trial(c, v, drift, force=2000):
    return {
        "nominal": c,
        "eligible": True,
        "checks": [
            {"factor": f, "speed": v, "drift": drift, "force": force, "stroke": 25}
            for f in (1, 0.85, 1.15)
        ],
        "bound": {"stroke": 35, "force": 2500},
    }


def test_supplemental_speed_check_is_shared_by_all_layouts():
    slow, fast = trial(5200, 0.104, 1.0), trial(6400, 0.104, 0.96)
    assert d.reserve_force(slow) == pytest.approx(1.15 * 5200 * (1.30 * 0.104) ** 0.4)
    assert d.reserve_force(fast) > 3000
    assert d.choose([slow, fast], layout="M4") == slow
    assert d.choose([slow, fast], layout="M6") == slow
    assert d.study(Path("home"), "M4").name == "Common"
    assert d.study(Path("home"), "M6").name == "Common"
    with pytest.raises(ValueError):
        d.choose([fast], layout="M4")


def test_all_property_cases_and_measured_peak_override():
    point = trial(5471, 0.025, 1, 2970)
    assert d.reserve_force(point) == 2970
    point["checks"].pop()
    with pytest.raises(ValueError):
        d.reserve_force(point)


def test_minimax_excludes_whole_coefficient_if_only_one_layout_fails():
    rows = {m: [trial(c, 0.07, 7000 / c) for c in grid] for m, grid in d.GRID.items()}
    assert d.comparison(rows) == 5471
    rows["M2"][-1] = trial(5471, 0.25, 0.1)
    assert d.comparison(rows) == 5200
    rows.pop("M4")
    with pytest.raises(ValueError):
        d.comparison(rows)


@pytest.mark.parametrize("key", ["Cd", "K", "alpha"])
def test_grid_matching_ignores_element_number_but_rejects_property_differences(key):
    def member(i):
        return {
            "storey": 13,
            "axis": "X",
            "bay": "3-BC",
            "node_i": 1204,
            "node_j": 4860,
            "tag": i,
            "parameters": {"Cd": 5200, "K": 362478.46, "alpha": 0.4},
        }

    plans = {m: [member(i)] for i, m in enumerate(d.GRID)}
    assert len(d.match_grids(plans)) == 1
    plans["M4"][0]["parameters"][key] += 1
    with pytest.raises(ValueError, match="Different properties"):
        d.match_grids(plans)


def test_apex_peaks_require_matched_times_and_signed_sum():
    import math

    from tools.kobe_recovery.inverted_review import common_peaks

    z = 3.8 / math.hypot(3.0, 3.8)
    x = [
        {"t": i / 100, "link105009_kN": 2.0, "link105010_kN": -1.0, "apex_Fz_kN": -z}
        for i in range(701)
    ]
    assert common_peaks(x, [z] * 701) == pytest.approx((z, z, 2 * z))
    with pytest.raises(ValueError, match="Missing"):
        common_peaks(x[:-1], [0.0] * 701)
    x[8]["apex_Fz_kN"] = z
    with pytest.raises(ValueError, match="sign"):
        common_peaks(x, [0.0] * 701)
