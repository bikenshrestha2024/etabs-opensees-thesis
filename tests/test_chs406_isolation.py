"""Brace demand isolation. [REF docs/validation/CHS406_ISOLATION.md]"""

import pytest

from components.nbc105 import chs406_isolation as iso


def test_cross_term_is_not_counted_twice():
    force = {
        (False, False): 100,
        (True, False): 105,
        (False, True): 108,
        (True, True): 114,
    }
    for net, second, wall, geometry, interaction in iso._contributions(force):
        assert wall == (5 if net else 0)
        assert geometry == (8 if second else 0)
        assert interaction == int(net and second)
        assert 100 + wall + geometry + interaction == force[net, second]


def test_different_period_or_sign_rejected():
    source = {"base_shear_kN": 1200, "adopted_s": 2.0, "seismic_weight_kN": 9200}
    case = [iso.CASE, "Y", -1, -1, 1.0, 0.3]
    ref = {"esm_kN": 1200, "period_s": 2.0}
    current = {
        "uls": {"reference": {"Y": ref}},
        "inputs": {"weights": [9200], "schedule": {"uls": [case]}},
    }
    assert iso._check_axis(current, source) is ref
    with pytest.raises(ValueError, match="different Y"):
        iso._check_axis(current, dict(source, adopted_s=2.1))
    case[3] = 1
    with pytest.raises(ValueError, match="combination"):
        iso._check_axis(current, source)
