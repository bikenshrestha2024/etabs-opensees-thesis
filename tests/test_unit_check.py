"""The separate check in N, m and Pa. [REF docs/validation/20270102_UNIT_CHECK/README.md]"""
import csv
import importlib.util
import math
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1] / "docs/validation/20270102_UNIT_CHECK"


@pytest.fixture(scope="module")
def unit_check():
    spec = importlib.util.spec_from_file_location("unit_check", HERE / "unit_check.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_root_of_aci_keeps_its_units(unit_check):
    assert unit_check.root(36e6, 1) / 1e6 == pytest.approx(.083036 * 6, rel=1e-4)        # 1 psi unit is 0.083 in MPa


def test_strengths_of_a_beam_in_metres_and_pascal(unit_check):
    bars = "[[-280, 480, 1000], [280, 480, 1000], [-280, -460, 800], [0, 0, 300]]"
    section = dict(fibres_y_z_mm_area_mm2=bars, legs_y="4", link_mm="12", pitch_mm="150")
    assert unit_check.steel_depth(section, 1.05) == pytest.approx(.985)                       # the smaller one, side bars left out
    assert unit_check.hoops(section) == pytest.approx(4 * math.pi * 36e-6 / .15)


def test_compare_finds_a_factor_of_a_thousand(unit_check):
    published = [dict(run="A", check="drift", use="0.4", place="S3 X"), dict(run="B", check="drift", use="0.5", place="S4 X"), dict(run="B", check="tiny", use="0.01", place="1")]
    row, = unit_check.compare([("A", {"drift": (.4, "S3 X")}, 1.), ("B", {"drift": (500., "S4 X"), "tiny": (9., "1")}, 1.)], published)
    assert (row["runs"], row["lowest"], row["highest"], row["largest_gap_run"]) == (2, 1, 1000, "B")


def test_the_published_checks_hold_in_base_units():
    rows = list(csv.DictReader((HERE / "Units.csv").open(encoding="utf-8", newline="")))
    assert len(rows) == 15 and max(int(r["runs"]) for r in rows) >= 49
    assert all(abs(float(r[k]) - 1) < .01 for r in rows for k in ("lowest", "highest"))
