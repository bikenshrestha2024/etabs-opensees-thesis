"""Grade assignment and section invariants. [REF docs/validation/CHS457_RECHECK.md]"""

from math import sqrt

import pytest

from components.nbc105 import chs457_net as net


def test_equivalent_section_has_two_leaf_stiffness_and_no_replacement_mass():
    card = net.wall_card()
    h, E = card["h_equiv_m"], card["E_equiv_kPa"]
    assert h > 0.6
    assert E * h == pytest.approx(5e6 * sqrt(60) * 0.572)
    assert E * h**3 == pytest.approx(5e6 * sqrt(60) * (0.6**3 - 0.028**3))


def _profile(factor):
    lines = [
        f"    ops.section('ElasticMembranePlateSection', 500000, {33541020 * factor}, 0.2, 0.6, 0.0)"
    ]
    for i in range(1, 3601):
        nodes = f"{i}, {i + 1}, {i + 2}, {i + 3}"
        lines.append(f"    ops.element('ShellMITC4', {i}, {nodes}, 500000)")
        if i <= 3400:
            lines.append(f"    ops.element('ShellMITC4', {i + 3600}, {nodes}, 8001280)")
    return "\n".join(lines) + "\n"


def test_converter_preserves_unplated_rc_in_both_profiles():
    text = _profile(0.5) + _profile(0.7)
    spec = {"wall_trial": net.wall_card()}
    result = net.convert(text, spec)
    assert result.count(", 500060)") == 6800
    assert result.count(", 500000)") == 400
    assert result.count(", 8001280)") == 6800
    for factor in (0.5, 0.7):
        assert f"500060, {spec['wall_trial']['E_equiv_kPa'] * factor}," in result
    with pytest.raises(ValueError, match="wall trial"):
        net.convert(text, {"wall_trial": {}})
    with pytest.raises(ValueError, match="plate pair"):
        net.convert(text.replace("1, 2, 3, 4, 500000)", "2, 3, 4, 5, 500000)", 1), spec)
    with pytest.raises(ValueError, match="shell counts"):
        net.convert(text.replace("8001280)", "8001281)", 1), spec)
