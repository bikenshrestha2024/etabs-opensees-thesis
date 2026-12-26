"""Regression checks for the matched NET60 wall schedules.
[REF docs/validation/CHS457_VERTICAL.md]
"""

import csv
from pathlib import Path

import numpy as np
import pytest

from components.nbc105 import chs457_vertical as vertical
from components.nbc105.annex_a_rc_detailing import rc_wall_construction_joint
from components.nbc105.rc_section_design import bar_area


def test_tension_increases_joint_steel_and_compression_controls_boundary():
    data = np.array([[-200.0, 100.0, 1000.0, 900.0, 60.0]])
    joint, push, gross = vertical._demand(2000, data)
    expected = rc_wall_construction_joint(
        gross_area_mm2=600 * 2000,
        shear_stress_mpa=1000e3 / (0.8 * 2000 * 600),
        axial_force_kn=-200,
        fy_mpa=500,
    )
    assert joint[0] == pytest.approx(expected["minimum_vertical_mm2"])
    assert push[0] == pytest.approx(0.2 * 100 + 900e3 / 1600)
    assert gross[0] == pytest.approx(
        100e3 / (600 * 2000) + 6e6 * (900 / (600 * 2000**2) + 60 / (2000 * 600**2))
    )


def test_axial_bound_outside_curve_cannot_appear_as_zero_bending():
    data = np.array([[-1e6, 100, 0, 0, 0]])
    item = vertical._menu(2000)[0]
    assert np.isinf(vertical._resistance(2000, item, data)[0])
    with pytest.raises(ValueError, match="no vertical cage"):
        vertical._select(2000, data, None, 0)


@pytest.mark.parametrize("length", [2000, 4000, 6000])
def test_area_and_spacing(length):
    assert vertical._menu(length)
    for choice in vertical._menu(length):
        practical, area, rho, db, s, cage = choice
        edge, count, bar, pitch, offset, sv, tie, h, ash = cage
        assert edge == pytest.approx(4 * count * bar_area(bar))
        assert area == pytest.approx(2 * edge + 2 * bar_area(db) * (0.6 * length) / s)
        assert rho >= 0.0025
        assert (0.2 * length * 600 * 0.008) <= edge <= (0.2 * length * 600 * 0.06)
        assert practical == (edge > 0.2 * length * 600 * 0.04)
        assert h <= 300 and sv <= min(286 / 4, 8 * bar, 100)
        assert ash <= bar_area(tie)
        assert pitch - bar >= max(25, bar)
        assert offset + s / 2 - (db + bar) / 2 >= max(25, db, bar)


def test_published_bands():
    folder = Path(__file__).resolve().parents[1] / "REPORTS/STUDIES/CHS457/Recheck"

    def read(name):
        with (folder / f"Vertical_{name}.csv").open(encoding="utf-8-sig") as f:
            return list(csv.DictReader(f))

    schedules = read("Schedule")
    assert len({r["pier"] for r in schedules}) == len(schedules) == 225
    assert sum(r["over_practical_4pct"] == "True" for r in schedules) == 20
    assert sum(r["boundary_trigger"] == "True" for r in schedules) == 129
    bands = read("Bands")
    assert len(bands) == 15
    for r in schedules:
        assert float(r["joint_required_mm2"]) <= float(r["provided_mm2"])
        assert any(all(r[k] == v for k, v in b.items()) for b in bands)
    checks = read("Checks")
    assert (
        len(checks)
        == len({(r["pier"], r["layout"], r["action"]) for r in checks})
        == 11025
    )
    assert max(
        float(r["peak"]) for r in checks if r["action"] != "IS_INITIAL"
    ) == pytest.approx(0.9789644251571605)
    assert any(
        r["action"] == "IS_INITIAL" and r["peak"] == "OUTSIDE_CURVE" for r in checks
    )
    assert sum(int(r["over"]) for r in read("Summary")) == 347
