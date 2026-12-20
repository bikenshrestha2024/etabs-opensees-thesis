import csv
import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from tools.kobe_recovery import (
    assembly_scan,
    core_probe,
    layout_native,
    stress_tab,
    wall_runtime,
)


def series(folder, file, data):
    with (folder / file).open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=tuple(data[0]))
        writer.writeheader()
        writer.writerows(data)


def test_complete_scan_includes_gravity_and_each_subdivision(tmp_path):
    clocks = [0.0, 0.005, 0.010]
    series(
        tmp_path,
        "Scan_Nodes.csv",
        [
            {
                "node": i,
                "wall_elements": "1" if i < 4662 else "",
                "opening_ids": "462" if i >= 4062 else "",
            }
            for i in range(5062)
        ],
    )
    series(tmp_path, "Committed_Iterations.csv", [{"time_s": t} for t in clocks[1:]])
    walls = [
        {
            "time_s": t,
            "wall_panels": 4250,
            "wall_nodes": 4662,
            "vectors": 119000,
            "max_strain_change": 0,
            "max_stress_change_kPa": 0,
            "passed": True,
        }
        for t in clocks
    ]
    beams = [
        {
            "time_s": t,
            "nodes": 1000,
            "elements": 900,
            "openings": 100,
            "balanced": True,
            "changed": 0,
            "events": 0,
            "max_force_change_kN": 0,
            "max_moment_change_kNm": 0,
            "max_displacement_change": 0,
            "max_slip_change_m": 0,
            "max_rotation_change_rad": 0,
        }
        for t in clocks
    ]
    series(tmp_path, "Wall_Scan.csv", walls)
    series(tmp_path, "Coupling_Scan.csv", beams)
    assembly_scan.verify_history(tmp_path)
    for override in (
        {"elements": 899},
        {"max_force_change_kN": "nan"},
        {"time_s": 0.004},
        {"events": 1},
    ):
        series(
            tmp_path,
            "Coupling_Scan.csv",
            [beams[0], {**beams[1], **override}, beams[2]],
        )
        with pytest.raises(ValueError):
            assembly_scan.verify_history(tmp_path)
    series(tmp_path, "Coupling_Scan.csv", beams)
    for variant in (
        walls[1:],
        walls[:2],
        [walls[0], dict(walls[1], max_stress_change_kPa=1791.8), walls[2]],
    ):
        series(tmp_path, "Wall_Scan.csv", variant)
        with pytest.raises(ValueError):
            assembly_scan.verify_history(tmp_path)


def test_peak_selection_is_vector_based():
    a = SimpleNamespace(steps=6, x_g=[0, 0, 0, 4, 0, 5, 0], y_g=[0, 0, 0, -4, 0, 0, 0])
    assert core_probe.bounds(a) == (1, 3, 5)
    a.x_g[-1] = 8
    assert core_probe.bounds(a) == (2, 6, 6)


def test_conflicting_runtime_stays_stopped(tmp_path):
    p = tmp_path / "Adaptive_2/Cube/XY"
    p.mkdir(parents=True)
    (p / "Progress.json").write_text(
        json.dumps({"status": "GRAVITY", "orientation": "XY", "accepted_s": 0})
    )
    (p / "Trial.json").write_text(json.dumps({"bounded_intervals": 2}))
    (p / "Runtime_Stop.json").write_text(json.dumps({"status": "Stopped"}))
    assert stress_tab.pilot(p)[2] == "Stopped"


def test_no_openmp_override(monkeypatch, tmp_path):
    import sys

    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(sys, "version_info", (3, 12))
    for k in (wall_runtime.KEY, "openseespy.opensees", "opensees", "openseespywin"):
        monkeypatch.delitem(sys.modules, k, raising=False)
    monkeypatch.setenv("KMP_DUPLICATE_LIB_OK", "TRUE")
    with pytest.raises(RuntimeError, match="OpenMP"):
        wall_runtime.activate(tmp_path, "", "")


@pytest.mark.skipif(not os.getenv("M6_TOWER_CHECK"), reason="Private bounded pilots")
def test_private_coverage_and_desktop():
    fitted = Path(os.environ["M6_TOWER_CHECK"])
    trials, cases = stress_tab.snapshot(fitted)
    assert len(cases) == 16 and all(row[2] == "Checked" for row, _ in cases)
    verified = set()
    for row, p in trials:
        if row[1] == "Adaptive 3":
            assert row[2] == "Pilot complete" and row[4:] == (4, "0", 0)
            layout_native.verify_wall_balance(p, stress_tab.read(p / "Progress.json"))
            verified.add(row[0])
    assert verified == {"XY", "YX"}
