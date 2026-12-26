"""Elastic buckling of a ribbed tube: closed plate results first, then what they mean for the ribs of the outrigger braces."""
import math

import pytest

from components.nonlinear_time_history import buckling_braces as braces
from components.sections import strip_buckling as strip

E, NU = 2e5, .3


def _plate_stress(width, thick):
    return math.pi ** 2 * E / 12 / (1 - NU ** 2) * (thick / width) ** 2


def test_a_plate_held_at_both_edges_has_the_factor_four():
    nodes, strips = [(30. * i, 0.) for i in range(11)], [(i, i + 1, 10.) for i in range(10)]
    fixed = {4 * i + q for i in range(11) for q in (0, 1)} | {2, 42}
    assert strip.critical_stress(nodes, strips, 300., fixed) == pytest.approx(4 * _plate_stress(300, 10), rel=2e-3)


def test_a_long_flange_with_one_free_edge_has_the_factor_0_425():
    nodes, strips = [(30. * i, 0.) for i in range(11)], [(i, i + 1, 10.) for i in range(10)]
    fixed = {4 * i + q for i in range(11) for q in (0, 1)} | {2}
    assert strip.critical_stress(nodes, strips, 6000., fixed) == pytest.approx((.425 + (300 / 6000) ** 2) * _plate_stress(300, 10), rel=1e-2)


def test_a_plain_square_tube_buckles_like_four_plates():
    stress, wave = strip.square_tube(.35, .016)
    assert stress == pytest.approx(4 * _plate_stress(334, 16), rel=1e-2) and wave == pytest.approx(.334, rel=.08)


def test_a_short_thick_rib_does_not_hold_the_wall_better_than_the_old_one():
    """All three have the same steel. The table widths alone would prefer 70 x 18, but then the whole face buckles together with the rib."""
    old, thick, chosen = (strip.square_tube(.35, .016, ribs) for ribs in ((.09, .014), (.07, .018), (.084, .015)))
    assert old[1] < .25 and thick[1] > .6                       # local wave of the rib, then a long wave of the whole face
    assert thick[0] == pytest.approx(old[0], rel=.02) and chosen[0] > 1.12 * old[0]


def test_the_brace_limit_uses_the_buckling_of_the_whole_section():
    def limit(ribs):
        area = .35 ** 2 - .318 ** 2 + 4 * ribs[0] * ribs[1]
        return braces.deformation_limits(dict(width_m=.35, wall_m=.016, ribs_m=ribs, length_m=4.841, yield_kN=345000 * area), 3.567)

    old, thick, chosen = (limit(ribs) for ribs in ((.09, .014), (.07, .018), (.084, .015)))
    assert old["width_use"] == pytest.approx(.933, abs=2e-3) and old["whole_section_use"] == pytest.approx(.923, abs=5e-3)
    assert thick["width_use"] == thick["whole_section_use"] == pytest.approx(.919, abs=5e-3)
    assert chosen["width_use"] == pytest.approx(.858, abs=5e-3) and chosen["shortening_mm"] == pytest.approx(16.6, abs=.2)
