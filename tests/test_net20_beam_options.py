"""[REF docs/source/tests/test_net20_beam_options.py.md]"""
import pytest

from components.nbc105 import net20_beam_options as options


def test_apex_reaction_retains_the_point_load():
    p, g = 3024.11780938312, 68.5167324791
    q = options._reaction(p, 2.375, 2.7, g)
    assert q == pytest.approx(1677.406995599)
    assert options._reaction(p, 2.7, 2.375, 0) == pytest.approx(q - g)
    assert options._reaction(p, 2.375, 3, g) > q
    with pytest.raises(ValueError):
        options._reaction(p, 0, 3, g)


def test_reversing_tension_faces():
    row = {"top": "7 20 1", "bottom": "16 20 2"}
    assert options._old_depth(row, False) == 949
    assert options._old_depth(row, True) == 926.5


def test_net_321_torsion_and_width():
    row = dict(beam="321", zone="START", width_mm=480, depth_mm=1000, fck_MPa=45,
               top_d_mm=911, bottom_d_mm=911, stress_MPa=4.248509376062922,
               V_pull_floor_kN=1756.22495126579, V_analysis_kN=548, V_capacity_kN=1369,
               T_kNm=30.468968609701)
    assert options._screen([row])["peak"] == pytest.approx(1.06212734)
    assert options._screen([row], width=500)["flags"] == 1
    assert options._screen([row], width=525)["peak"] == pytest.approx(.96653743)
    assert options._screen([row], depth=1100)["flags"] == 0
    with pytest.raises(ValueError):
        options._screen([dict(row, stress_MPa=3.999)])


def test_saved_mechanism_is_never_reduced():
    row = dict(beam="1", zone="END", width_mm=480, depth_mm=1000, fck_MPa=45,
               top_d_mm=920, bottom_d_mm=910, V_pull_floor_kN=1900, V_analysis_kN=900,
               V_capacity_kN=1800, T_kNm=0)
    assert options._screen([row], reactions={"1": 1200})["peak"] == pytest.approx(1800 / (.48 * 910 * 4))
