"""Independent plated-wall accounting. [REF docs/validation/SLAB550_WALL_CHECK.md]"""

from math import sqrt

from components.nbc105 import slab550_wall_check as wall


def test_only_one_displaced_volume_is_net():
    assert wall._mass_status(1060.0, 1000.0, 60.0) == "GROSS_PLUS_STEEL"
    assert wall._mass_status(1000.0, 1000.0, 60.0) == "NET_ONCE"
    assert wall._mass_status(940.0, 1000.0, 60.0) == "DOUBLE_DEDUCTION"
    assert wall._mass_status(963.0, 1000.0, 60.0) == "UNRECONCILED"


def test_centred_plate_needs_both_membrane_and_flexure():
    eq = sqrt((0.6**3 - 0.036**3) / 0.564)
    assert wall._section(1.0, 0.6, 1.0) == "GROSS_PLUS_STEEL"
    assert wall._section(1.0, 0.564, 1.0) == "NET_MEMBRANE_ONLY"
    assert wall._section(0.564 / eq, eq, 1.0) == "NET_ONCE"
    assert wall._section(1.0, 0.528, 1.0) == "DOUBLE_DEDUCTION"


def test_design_ratio_uses_steel_over_concrete():
    gross = wall._share(0.6, 0.5)
    net = wall._share(0.564, 0.5)
    assert abs(gross["V"] - 0.66050007) < 1e-8
    assert abs(net["V"] - 0.70265965) < 1e-8
    assert net["N"] > gross["N"]
