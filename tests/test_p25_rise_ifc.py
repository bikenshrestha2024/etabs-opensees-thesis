"""Geometry and actual boundary conflicts for the separate Rise overlay."""

import math

import pytest

from components.ui import p25_rise_ifc as rise


@pytest.mark.parametrize(
    "level,count,diameter,h,anchor,free",
    [(1, 28, 36, 694, 1944, 5.5), (25, 48, 25, 294, 1350, 0.5)],
)
def test_straight_anchorage_from_each_jamb(level, count, diameter, h, anchor, free):
    bars = list(rise.paths(level, 6000, 8000))
    assert len(bars) == count
    assert len({p["id"] for p in bars}) == count
    for p in bars:
        assert p["diameter"] == diameter
        assert p["strip_margin_mm"] == free
        a, b = p["a"], p["b"]
        assert math.dist(a, b) == pytest.approx(math.hypot(2000, h) + 2 * anchor)
        assert abs((b[2] - a[2]) / (b[0] - a[0])) == pytest.approx(h / 2000)
        assert a[1] == b[1] and 5700 < a[1] < 6300
    with pytest.raises(ValueError):
        list(rise.paths(level, 6000, 8200))


def test_ordinary_and_roof_intersect_actual_steel():
    bars = [next(rise.paths(level, 6000, 8000)) for level in (1, 25)]
    rise.check(bars)
    for bar in bars:
        assert "VBE-" in bar["steel_tags"]
        assert bar["steel_gap_capped_mm"] < 0
        assert bar["stud_contacts"] > 0
