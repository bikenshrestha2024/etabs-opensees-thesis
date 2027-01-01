"""Length of the boundary elements of the shear walls against the codes. [REF NBC105-2025 Annex A §5.3, printed p. 78; ACI 318-25 §18.10.6.4(a), p. 358]"""
from __future__ import annotations

import csv
import importlib.util
from pathlib import Path

import pytest

FOLDER = Path(__file__).resolve().parents[1] / "docs/validation/20261231_MEMBER_DETAILS"


@pytest.fixture(scope="module")
def check():
    spec = importlib.util.spec_from_file_location("wall_length", FOLDER / "wall_length.py")
    made = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(made)
    return made


def pier(**more):
    return dict(length_mm=2000., thickness_mm=600., plate_mm=0., end_zone_mm=400., end_ratio=0., web_ratio=0., N_max_kN=5000., **more)


def test_the_neutral_axis_of_plain_concrete_follows_from_the_force(check):
    """Without steel: 0.85 f'c × thickness × β1 × c = force."""
    assert check.neutral_axis(pier(), plate=False) == pytest.approx(5e6 / (.85 * 36 * 600 * check.BETA1), rel=2e-3)


def test_the_plate_moves_the_neutral_axis_towards_the_middle(check):
    wall = dict(pier(), plate_mm=55.)
    assert check.neutral_axis(pier(), False) < check.neutral_axis(wall, True) < 1000


def test_the_length_of_aci_is_the_larger_of_both_expressions(check):
    assert check.aci_length(300., 2000.) == 150 and check.aci_length(1000., 2000.) == 800


def test_every_wall_has_the_length_of_nbc(check):
    """0.2 times the wall length at each end, so the central part is three times as long as one boundary element."""
    with (FOLDER / "Tables/Wall_Length.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    assert [float(r["length_mm"]) for r in rows] == [2000, 4000, 6000] and sum(int(r["walls"]) for r in rows) == 225
    for r in rows:
        assert float(r["boundary_mm"]) == pytest.approx(.2 * float(r["length_mm"])) and float(r["central_mm"]) == pytest.approx(3 * float(r["boundary_mm"]))
