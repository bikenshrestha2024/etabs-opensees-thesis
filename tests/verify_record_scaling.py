"""The eight earthquakes act in the right direction with scale factor 1.00. [REF docs/validation/20270102_RECORD_SCALING/README.md]"""
import csv
from pathlib import Path

import pytest

from components.nonlinear_time_history.soil_c_nltha_suite import register_rows
from components.ui import response_curves

HERE = Path(__file__).resolve().parents[1] / "docs/validation/20270102_RECORD_SCALING"


def _rows(name):
    with (HERE / name).open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def test_all_sixteen_components_fit_the_target_without_another_factor():
    """NBC 105:2025 main code §9.3.2.2(c) allows 0.33 to 3."""
    rows = {(r["event"], r["component"]): r for r in _rows("Records.csv")}
    assert rows.keys() == register_rows().keys()
    for key, r in rows.items():
        assert .96 < float(r["factor_still_needed"]) < 1.01 and .99 < float(r["mean_record_over_target"]) < 1.04, key
        assert float(r["peak_g"]) == pytest.approx(float(register_rows()[key]["matched_pga_g"]), abs=1e-3)


def test_every_run_has_the_record_in_the_named_direction():
    rows = _rows("Applied.csv")
    assert len(rows) >= 35
    for r in rows:
        assert (r["component_in_X"], r["component_in_Y"]) == response_curves.components(r["direction"]), r["run"]
        assert float(r["scale"]) == 1 and float(r["difference_X_percent"]) < .01 and float(r["difference_Y_percent"]) < .01
        assert float(r["difference_if_swapped_X_percent"]) > 50 and float(r["difference_if_swapped_Y_percent"]) > 50
