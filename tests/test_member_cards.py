"""The check that follows every member down to its material cards."""
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("verify_cards", ROOT / "docs/validation/20261231_MEMBER_DETAILS/verify_cards.py")
cards = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cards)


def script(core="-62600.0", wall="962000", bar="550000.0"):
    return f"""
ops.uniaxialMaterial('Concrete01', 1, -36000.0, -0.002, 0.0, -0.006)
ops.uniaxialMaterial('Concrete04', 2, {core}, -0.009, -0.0103, 30000000.0)
ops.uniaxialMaterial('Steel02', 3, {bar}, 199948000.0, 0.02)
ops.uniaxialMaterial('Concrete04', 9, -67089.6, -0.0048, -0.0071, 47050684.5)
ops.uniaxialMaterial('SteelMPF', 11, 550000.0, 550000.0, 199948000.0)
ops.uniaxialMaterial('ConcreteCM', 12, -36000.0, -0.002)
ops.uniaxialMaterial('ConcreteCM', 13, -62100.0, -0.009)
ops.uniaxialMaterial('SteelMPF', 14, 402724.8, 402724.8, 199948000.0)
ops.nDMaterial('FSAM', 330000, 0.0, 11, 11, 12, 0.01)
ops.nDMaterial('FSAM', 330001, 0.0, 11, 11, 13, 0.01)
ops.nDMaterial('FSAM', 962000, 0.0, 14, 14, 12, 0.01)
ops.section('Fiber', 50, '-GJ', 1.0)
ops.patch('rect', 1, 4, 4, 0.0, 0.0, 1.0, 1.0)
ops.patch('rect', 2, 4, 4, 0.0, 0.0, 1.0, 1.0)
ops.layer('straight', 3, 4, 0.001, 0.0, 0.0, 1.0, 1.0)
ops.section('Fiber', 611, '-GJ', 1.0)
ops.patch('rect', 9, 4, 4, 0.0, 0.0, 1.0, 1.0)
ops.beamIntegration('Lobatto', 70, 50, 5)
ops.element('forceBeamColumn', 1, 1, 2, 1, 70)
ops.element('E_SFI_MVLEM_3D', 2, 1, 2, 3, 4, 2, '-thick', 0.6, 0.6, '-width', 1.0, 1.0, '-mat', 330000, {wall})
""".splitlines()


def test_a_card_without_a_member_is_listed_and_does_not_count():
    reached, idle = cards.check(cards.read(script(wall="330001")))
    assert reached[cards.FRAMES] == ({36.0, 62.6}, {550.0}) and reached[cards.WALLS] == ({36.0, 62.1}, {550.0})
    assert idle == {"9": ("Concrete04", 67.1), "14": ("SteelMPF", 402.7)}


@pytest.mark.parametrize("change", [dict(core="-67089.6"), dict(bar="379500.0"), dict(wall="962000")])
def test_a_member_with_an_old_card_stops_the_check(change):
    with pytest.raises(ValueError):
        cards.check(cards.read(script(**dict(wall="330001") | change)))
