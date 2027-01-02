"""Read-only numerical checks for the NBC 105 period and weight tables."""
import math

import pytest

from components.ui import nbc_periods as calc


def test_category_factors_do_not_change_full_gravity():
    full, seismic = calc._loads(200, 50, 40, 30)
    assert full == 320 and seismic == 200 + .3 * 50 + .6 * 40
    assert calc._loads(200, 0, 0, 30) == (230, 200)


def test_wall_lines_include_openings_in_length_only():
    trial = dict(widths_m=[.6] * 4, wall_line_lengths_m={"X": [12, 12], "Y": [6, 6, 6]})
    area, rows = calc._areas(trial, 99.6)
    assert len(rows) == 5
    assert area["X"] == pytest.approx(2 * .6 * 8 * (.2 + (12 / 99.6) ** 2))
    assert area["Y"] == pytest.approx(3 * .6 * 6 * (.2 + (6 / 99.6) ** 2))
    trial["wall_line_lengths_m"]["X"] = [6] * 4
    with pytest.raises(ValueError):
        calc._areas(trial, 99.6)


def test_saved_records_must_be_unique_and_layout_scoped(tmp_path):
    with pytest.raises(ValueError):
        calc.build("../M0", tmp_path)
    with pytest.raises(ValueError):
        calc._one(tmp_path, "*.csv")
    for name in ("one.csv", "two.csv"):
        (tmp_path / name).touch()
    with pytest.raises(ValueError):
        calc._one(tmp_path, "*.csv")


@pytest.mark.skipif(not calc.CASES.is_dir(), reason="Private Trial 3 records required")
@pytest.mark.parametrize("layout", [f"M{i}" for i in range(7)])
def test_saved_periods_have_all_floor_products_and_match_design(layout):
    data = calc.build(layout)
    assert all(tab and all(list(r) == list(tab[0]) for r in tab) for tab in data.values())
    assert len(data["Seismic weights"]) == 25
    assert len(data["Load breakdown"]) == 26
    assert len(data["Periods"]) == 4
    assert len(data["Rayleigh steps"]) == 100
    totals = {r["Item"]: r["Weight (kN)"] for r in data["Weight totals"]}
    assert totals["Active W"] == pytest.approx(totals["Before support exclusion"] - totals["Excluded at fixed supports"])
    for r in data["Periods"]:
        series = [x for x in data["Rayleigh steps"] if (x["Axis"], x["State"]) == (r["Axis"], r["State"])]
        assert [x["Storey"] for x in series] == list(range(1, 26))
        num = sum(x["W (kN)"] * (x["d (mm)"] / 1000)**2 for x in series)
        den = sum(x["F (kN)"] * x["d (mm)"] / 1000 for x in series)
        t = 2 * math.pi * math.sqrt(num / (9.81 * den))
        assert r["Rayleigh (s)"] == pytest.approx(t)
        assert r["Adopted (s)"] == pytest.approx(min(t, 1.25 * r["Empirical (s)"]))
    if layout == "M0":
        assert sum(x["W (kN)"] for x in data["Seismic weights"]) == pytest.approx(317873.896343)
        assert totals["Full D + L"] == pytest.approx(353123.989172)
