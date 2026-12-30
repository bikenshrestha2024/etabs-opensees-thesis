"""Force along the beam above two braces, hand checks. [REF docs/validation/20261230_FINAL_SIZES/README.md]"""
import importlib.util
import math
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "docs/validation/20261230_FINAL_SIZES/brace_axial.py"


@pytest.fixture(scope="module")
def axial():
    spec = importlib.util.spec_from_file_location("brace_axial", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_horizontal_parts_add_and_the_vertical_parts_subtract(axial):
    # 3-4-5 legs: tension 1000 kN, compression 300 kN
    down, along = axial.brace_forces(1000., 300., up=.8, out=.6)
    assert down == pytest.approx(.8 * 700) and along == pytest.approx(.6 * 1300 / 2)
    assert axial.brace_forces(1000., 1000., up=.8, out=.6) == pytest.approx((0., 600.))


def test_a_three_hinge_mechanism_without_axial_force(axial):
    strength = dict(start=lambda n: 100., end=lambda n: 200., apex=lambda n: 400.)
    # apex 2 m from the left face and 3 m from the right face: held = (100 x 3 + 200 x 2) / 5 = 140
    assert axial.mechanism_use(100., 0., 20., 2., 3., strength) == pytest.approx((100 * 2 * 3 / 5 + 20) / (140 + 400))


def test_the_pulled_half_governs_the_apex(axial):
    strength = dict(start=lambda n: 100. + n, end=lambda n: 100. + n, apex=lambda n: 500. + 2 * n)
    use = axial.mechanism_use(100., 50., 0., 2., 2., strength)                    # one half -50, the other +50, both directions tried
    assert use == pytest.approx(100. / ((50. + 150.) / 2 + 400.))


def test_no_strength_left_is_infinite(axial):
    strength = dict(start=lambda n: 100., end=lambda n: 100., apex=lambda n: math.nan if n < 0 else 500.)
    assert axial.mechanism_use(100., 50., 0., 2., 2., strength) == math.inf


def test_the_beam_carries_the_part_that_fits(axial):
    strength = dict(start=lambda n: 0., end=lambda n: 0., apex=lambda n: 200. + n)
    # 100 x 1 = 100 at midspan of 4 m: 100 / (200 - n) = 1 at n = 100, so half of 200 kN fits
    assert axial.part_in_beam(100., 200., 0., 2., 2., strength) == pytest.approx(.5, abs=1e-3)
    assert axial.part_in_beam(100., 50., 0., 2., 2., strength) == 1.
    assert axial.part_in_beam(300., 50., 0., 2., 2., strength) == 0.


def test_the_recorded_forces_push_both_halves_the_same_way(axial):
    import numpy as np

    force = np.array([[0., 0.], [1000., -500.], [-800., 900.], [1000., 1000.]])                    # tension positive, one column for each brace
    assert axial.largest_along(force, {"7": 0, "8": 1}, {55: (51.8, {"7": .8, "8": .8})}) == pytest.approx((.6 * 1700 / 2, 51.8, -800., 900.))
