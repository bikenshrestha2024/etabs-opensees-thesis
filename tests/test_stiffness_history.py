"""Stiffness change during a time history: turning points, half-cycle secant, file discovery, report, launcher 42."""
import csv
import json
import math
import subprocess
import sys
from pathlib import Path

import pytest

from components.validation import stiffness_history as sh

ROOT = Path(__file__).resolve().parents[1]


def _signal(k_before=1000.0, k_after=500.0, change_at=10.0, c=50.0, drift=0.0, n=2001, dt=0.01):
    t = [i * dt for i in range(n)]
    u = [0.05 * math.sin(2 * math.pi * x) + drift * x for x in t]
    v = [0.05 * 2 * math.pi * math.cos(2 * math.pi * x) + drift for x in t]
    f = [(k_before if x < change_at else k_after) * uu + c * vv for x, uu, vv in zip(t, u, v)]
    return t, u, f


def test_turning_points_ignore_ripples_below_threshold():
    u = [0, 1, 0.95, 1.2, 0, -1, -0.97, -1.1, 0.1]
    assert sh.turning_points(u, 0.5) == [3, 7]
    with pytest.raises(ValueError):
        sh.turning_points(u, 0)


def test_half_cycle_secant_recovers_stiffness_and_ignores_viscous_force():
    t, u, f = _signal()
    rows, h = sh.half_cycles(t, u, f)
    assert h == pytest.approx(0.1 * 0.1, rel=1e-3)
    early = [r for r in rows if r["t_end"] < 10]
    late = [r for r in rows if r["t_start"] > 10]
    assert all(r["secant_stiffness"] == pytest.approx(1000, rel=1e-3) for r in early)
    assert all(r["secant_stiffness"] == pytest.approx(500, rel=1e-3) for r in late)
    # The last segment ends at the record end, not at a reversal, so it is not a half cycle.
    assert rows[-1]["t_end"] < t[-1] - 0.2


def test_drift_offset_does_not_hide_cycles():
    t, u, f = _signal(change_at=1e9, c=0.0, drift=0.02)
    rows, _ = sh.half_cycles(t, u, f)
    assert len(rows) >= 35 and rows[-1]["offset"] > 0.3
    assert all(r["secant_stiffness"] == pytest.approx(1000, rel=1e-6) for r in rows)


def test_signed_work_of_a_dashpot_is_positive():
    t, u, f = _signal(k_before=0.0, k_after=0.0, c=50.0)
    rows, _ = sh.half_cycles(t, u, f)
    assert all(r["work"] > 0 for r in rows)


def test_bad_histories_raise():
    with pytest.raises(ValueError, match="increase"):
        sh.half_cycles([0, 0, 1], [0, 1, 0], [0, 1, 0])
    with pytest.raises(ValueError, match="Nonfinite"):
        sh.half_cycles([0, 1, 2], [0, float("nan"), 0], [0, 1, 0])
    with pytest.raises(ValueError, match="same length"):
        sh.half_cycles([0, 1], [0], [0])
    assert sh.half_cycles([0, 1, 2], [0, 0, 0], [0, 0, 0])[0] == []


def test_summary_reference_ratios_and_flags():
    t, u, f = _signal()
    rows, _ = sh.half_cycles(t, u, f)
    s = sh.summarise(rows, reference=2000.0, period_indicator=True)
    assert s["reference_basis"] == "given" and s["min_ratio"] == pytest.approx(0.25, rel=1e-3)
    assert s["period_ratio_indicator_max"] == pytest.approx(2.0, rel=1e-3)
    first = sh.summarise([dict(r) for r in rows])
    assert first["reference_basis"] == "first half cycle" and first["last_ratio"] == pytest.approx(0.5, rel=1e-3)
    zero = sh.summarise([dict(r, secant_stiffness=0.0) for r in rows])
    assert zero["min_ratio"] is None and "NEAR ZERO" in zero["status"] and "NON-POSITIVE" in zero["status"]
    assert sh.summarise([])["status"] == "NO CYCLES ABOVE THRESHOLD"


def _write_case(folder, case, *, status="completed"):
    folder.mkdir(parents=True, exist_ok=True)
    t, ux, vx = _signal()
    _, uy, vy = _signal(k_before=800.0, k_after=800.0)
    with (folder / f"NBC105_NLTHA_{case}_Base_Shear_Roof.csv").open("w", encoding="utf-8-sig", newline="") as s:
        w = csv.writer(s)
        w.writerow(("time_s", "roof_UX_m", "roof_UY_m", "base_shear_X_kN", "base_shear_Y_kN"))
        w.writerows(zip(t, ux, uy, vx, vy))
    td, ud, fd = _signal(k_before=200.0, k_after=200.0, c=30.0, n=1001)
    with (folder / f"NBC105_NLTHA_{case}_Device_Force_Stroke.csv").open("w", encoding="utf-8-sig", newline="") as s:
        w = csv.DictWriter(s, fieldnames=("time_s", "element_tag", "device_kind", "relative_displacement_m",
                                          "signed_force_kN", "sign_convention"))
        w.writeheader()
        for tag in (900001, 900002):
            for a, b, c in zip(td, ud, fd):
                w.writerow(dict(time_s=a, element_tag=tag, device_kind="FVD", relative_displacement_m=b,
                                signed_force_kN=c, sign_convention="UNVERIFIED"))
    (folder / f"NBC105_NLTHA_{case}_history.csv.metadata.json").write_text(json.dumps(dict(status=status)))


def test_run_discovers_cases_recursively_with_status(tmp_path):
    _write_case(tmp_path / "M0", "PAIR01")
    _write_case(tmp_path / "M6" / "soil_c", "PAIR02", status="incomplete / inspect failure log")
    result = sh.run(tmp_path, references={"X": 1000.0})
    cases = {c["case"]: c for c in result["cases"]}
    assert set(cases) == {"M0/PAIR01", "M6/soil_c/PAIR02"}
    assert cases["M6/soil_c/PAIR02"]["run_status"].startswith("incomplete")
    ch = {(x["channel"], x["item"]): x["summary"] for x in cases["M0/PAIR01"]["channels"]}
    assert ch["BASE_SHEAR_ROOF", "X"]["min_ratio"] == pytest.approx(0.5, rel=1e-3)
    assert ch["BASE_SHEAR_ROOF", "Y"]["reference_basis"] == "first half cycle"
    assert ch["DEVICE_FVD", "900002"]["min_stiffness"] == pytest.approx(200, rel=1e-3)
    assert len(sh.run(tmp_path, devices=False)["cases"][0]["channels"]) == 2
    (tmp_path / "empty").mkdir()
    with pytest.raises(FileNotFoundError):
        sh.run(tmp_path / "empty")
    with pytest.raises(ValueError):
        sh.run(tmp_path, reversal_fraction=1.5)


def _launcher(*args):
    return subprocess.run([sys.executable, str(ROOT / "42_STIFFNESS_CHANGE.py"), *args], cwd=ROOT,
                          capture_output=True, text=True, timeout=300)


def test_launcher_end_to_end(tmp_path):
    pytest.importorskip("matplotlib")
    _write_case(tmp_path / "results", "PAIR01")
    out = tmp_path / "out"
    done = _launcher("--results", str(tmp_path / "results"), "--out", str(out), "--reference-x", "1000")
    assert done.returncode == 0, done.stderr
    assert "[42] 1 cases, 4 channels analysed" in done.stdout
    for name in ("Stiffness_Change.json", "Stiffness_Change_Summary.csv", "Half_Cycles.csv", "Stiffness_Change.png"):
        assert (out / name).is_file()
    with (out / "Stiffness_Change_Summary.csv").open(encoding="utf-8") as f:
        rows = {(r["channel"], r["item"]): r for r in csv.DictReader(f)}
    assert float(rows["BASE_SHEAR_ROOF", "X"]["min_ratio"]) == pytest.approx(0.5, rel=1e-3)


def test_launcher_refuses_output_inside_results_and_bad_reference(tmp_path):
    done = _launcher("--results", str(tmp_path), "--out", str(tmp_path / "inside"))
    assert done.returncode != 0 and "--out must be outside --results" in done.stderr
    done = _launcher("--results", str(tmp_path), "--out", str(tmp_path.parent / "x"), "--reference-x", "-1")
    assert done.returncode != 0 and "positive" in done.stderr


def test_direct_existing_model_file_names_are_found(tmp_path):
    _write_case(tmp_path / "tmp", "X")
    case = tmp_path / "direct" / "case_X"
    case.mkdir(parents=True)
    (tmp_path / "tmp" / "NBC105_NLTHA_X_Base_Shear_Roof.csv").rename(case / "BaseShear_RoofDisplacement_X.csv")
    (tmp_path / "tmp" / "NBC105_NLTHA_X_Device_Force_Stroke.csv").rename(case / "Device_Accepted_Step_History.csv")
    result = sh.run(tmp_path / "direct")
    (only,) = result["cases"]
    assert only["case"] == "case_X/X" and only["run_status"].startswith("UNKNOWN")
    assert {c["channel"] for c in only["channels"]} == {"BASE_SHEAR_ROOF", "DEVICE_FVD"}
