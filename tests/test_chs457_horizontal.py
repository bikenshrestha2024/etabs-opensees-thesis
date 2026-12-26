"""Wall bar demand and geometry guards. [REF docs/validation/CHS457_RECHECK.md]"""

from math import pi, sqrt
from pathlib import Path

import pytest

from components.nbc105 import chs457_horizontal as h
from components.nbc105.p28_linear import rows
from components.ui.chs457_material_ifc import _schedule

DATA = Path(__file__).resolve().parents[1] / "REPORTS/STUDIES/CHS457/Recheck"


def test_web_section_limit_and_pitch():
    assert h._required(2000, 0, 572) == 1500
    v = 0.62 * sqrt(60) * 572 * 4800 / 1000
    assert h._required(6000, v + 0.001, 572) is None
    assert h._required(6000, v + 0.001, 600) < 2 * pi * 100 * 10
    assert h._bar(3500, 20)[0] == 175
    assert h._diameter(5838) == 20
    with pytest.raises(ValueError):
        h._diameter(12000)


def test_bar_replacement_across_opening():
    n, need, count = h._trim(2000, 32, 150)
    assert n == 14
    assert need == pytest.approx(7 * pi * 32**2 / 4)
    assert count == 12
    assert h._trim(2300, 20, 100)[0] == 24


def test_published_common_schedule_by_level_and_reactions():
    schedule = _schedule(DATA.parent)
    assert len(schedule) == 225
    assert schedule["W13-Y6-6"]["net_status"] == "TRANSFER REQUIRED"
    bands = rows(DATA / "Horizontal_Bands.csv")
    assert len(bands) == 15
    assert [int(r["pitch_mm"]) for r in bands] == [
        150,
        175,
        200,
        300,
        275,
        125,
        175,
        150,
        275,
        225,
        150,
        200,
        100,
        300,
        150,
    ]
    openings = rows(DATA / "Horizontal_Openings.csv")
    assert len({(r["line"], r["storey"], r["opening_m"]) for r in openings}) == 100
    actions = rows(DATA / "Horizontal_Actions.csv")
    assert len(actions) == 11025
    need = [r for r in actions if r["action"] != "IS_INITIAL"]
    assert len(need) == 9450
    assert sum(r["net_index"] == "SECTION" for r in need) == 3
    assert all(float(r["net_index"]) <= 1 for r in need if r["net_index"] != "SECTION")
    assert all(float(r["gross_index"]) <= 1 for r in need)
    assert all(int(r["pitch_mm"]) <= int(r["design_pitch_mm"]) for r in bands)
