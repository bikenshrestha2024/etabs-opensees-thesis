"""Force, stroke, speed and energy of the dampers of one run. [REF docs/source/components/nonlinear_time_history/damper_response.py.md]"""
import csv
import json
import os

import numpy as np
import pytest

from components.nonlinear_time_history import damper_response as response
from components.sections import damper_sizing as sizing

CARD = dict(Cd=5200., K=362478., alpha=.4)
PEAKS = {700: (1500., .012, .05, 60.), 701: (1400., .015, .06, 70.), 702: (1800., .010, .08, 50.), 703: (1700., .009, .07, 40.)}


def saved_run(folder, layout="M6"):
    """Two dampers in storey 13 and two in storey 25, all along Y, with a loop of 21 steps."""
    legs = [dict(tag=tag, axis="Y", storey=storey, source_frame=str(tag - 699), kind="FVD", parameters=CARD) for tag, storey in zip(PEAKS, (13, 13, 25, 25))]
    place = folder / "NONLINEAR_RC/XY"
    place.mkdir(parents=True)
    (folder / "Inputs.json").write_text(json.dumps(dict(layout=layout, devices=legs, plan=dict(event="Kobe", orientation="XY", limit_state="ULS", peak_part=2))), encoding="utf-8")
    with (place / "Device_Demand_Summary.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(("element_tag", "source_frame", "device_kind", "samples", "peak_force_kN", "peak_velocity_m_s", "peak_displacement_m", "signed_force_displacement_work_kNm"))
        w.writerows((tag, tag - 699, "FVD", 21, p[0], p[2], p[1], p[3]) for tag, p in PEAKS.items())
    (place / "Energy_Balance.csv").write_text("time_s,input_kJ,device_kJ\n0,0,0\n1,4000,210\n2,4400,220\n", encoding="utf-8-sig")
    time = np.linspace(0, 1, 21)
    with (place / "Device_Accepted_Step_History.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(("time_s", "element_tag", "source_frame", "device_kind", "relative_displacement_m", "relative_velocity_m_s", "signed_force_kN"))
        for t in time:
            w.writerows((t, tag, tag - 699, "FVD", p[1] * np.sin(6.28 * t), p[2] * np.cos(6.28 * t), p[0] * np.cos(6.28 * t)) for tag, p in PEAKS.items())
    return folder


def test_one_row_for_each_storey_and_direction_with_both_limits(tmp_path):
    low, high = response.rows(saved_run(tmp_path))
    assert (low["layout"], low["event"], low["direction"], low["part"], low["storey"], low["along"], low["dampers"]) == ("M6", "Kobe", "XY", 2, 13, "Y", 2)
    assert low["force_kN"] == 1500 and low["design_force_kN"] == pytest.approx(sizing.design_force(1500., CARD), abs=.1) and low["force_use"] == pytest.approx(low["design_force_kN"] / 3000, abs=1e-4)
    assert low["stroke_mm"] == 15 and low["design_stroke_mm"] == pytest.approx(1.3 * 15 + 10) and low["stroke_use"] == pytest.approx(29.5 / 125)
    assert (low["force_damper"], low["stroke_damper"]) == ("1", "2")                       # the two limits can belong to different dampers
    assert low["speed_m_s"] == .06 and low["energy_kJ"] == 130 and low["energy_share_percent"] == pytest.approx(100 * 130 / 4400, abs=.01)
    assert high["storey"] == 25 and high["force_kN"] == 1800


def test_a_layout_without_dampers_has_no_row(tmp_path):
    (tmp_path / "Inputs.json").write_text(json.dumps(dict(layout="M1", devices=[], plan={})), encoding="utf-8")
    assert response.rows(tmp_path) == []


def test_the_loops_keep_time_movement_speed_and_force(tmp_path):
    loops = response.loops(saved_run(tmp_path))
    assert sorted(loops) == ["1", "2", "3", "4"]
    one = loops["3"]
    assert len(one["time_s"]) == 21 and one["force_kN"].max() == pytest.approx(1800) and abs(one["stroke_mm"]).max() == pytest.approx(10, abs=.1) and one["speed_m_s"][0] == .08
    work = response.work_kJ(one)
    assert work[0] == 0 and work[-1] == pytest.approx(np.pi * 1800 * .010, rel=.02)        # area of an ellipse


def test_wrong_run_data_stop_the_table(tmp_path):
    saved_run(tmp_path)
    table = tmp_path / "NONLINEAR_RC/XY/Device_Demand_Summary.csv"
    table.write_text("\n".join(table.read_text(encoding="utf-8-sig").splitlines()[:-1]), encoding="utf-8")
    with pytest.raises(ValueError, match="703"):
        response.rows(tmp_path)
