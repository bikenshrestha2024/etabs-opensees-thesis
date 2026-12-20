"""Historical whole-height diaphragm comparisons. No native inputs needed."""

import pytest

from tools.kobe_recovery.tower_diaphragm_review import SLABS, matched_load, peak_table


def load(**kwargs):
    return dict(
        {"total_kN": 1.0, "ferr_kN": 0.0, "merr_kNm": 0.0, "u": {"1": 0.1, "2": -0.1}},
        **kwargs,
    )


def test_consistent_peak_and_strict_threshold():
    pair = matched_load(load(), load(u={"2": -0.12, "1": 0.11}), ["1", "2"])
    assert pair["nodes_checked"] == 2
    assert pair["nodes_over_10pct"] == 1
    assert pair["node"] == "2"
    assert pair["excess_percent"] == pytest.approx(20)


@pytest.mark.parametrize(
    "delta",
    [
        {"total_kN": 2.0},
        {"ferr_kN": 0.001},
        {"merr_kNm": 0.01},
        {"merr_kNm": -1.0},
        {"u": {"1": 0.11}},
        {"u": {"1": -0.1, "2": -0.1}},
        {"u": {"1": float("inf"), "2": -0.1}},
    ],
)
def test_reject_incompatible_inputs(delta):
    with pytest.raises(ValueError):
        matched_load(load(), load(**delta), ["1", "2"])


def test_offsets_by_axis_and_slab():
    rows = {
        ("M" + str(i), slab, axis, offset): {
            "excess_percent": 10 * j + int(axis == "Y") + offset
        }
        for i in range(7)
        for j, slab in enumerate(SLABS)
        for axis in "XY"
        for offset in (0, 5, -5)
    }
    assert list(peak_table(rows)) == [["M" + str(i), 5, 6, 15, 16] for i in range(7)]
