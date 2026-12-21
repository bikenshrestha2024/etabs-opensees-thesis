"""Verify signed clocks, static recovery and missing boundary evidence."""

import csv
import json
import os
from pathlib import Path

import numpy as np
import pytest

from tools.kobe_recovery import interface_review as review
from tools.kobe_recovery import (
    interface_ritz,
    interface_shapes,
    m6_wall_audit,
    stress_tab,
)


def test_shapes_allow_mode_signs_only():
    phi = np.array([[0.2, -0.5], [1, 0.0]])
    assert list(interface_shapes.sign_match(phi, -phi)) == [-1, -1]
    with pytest.raises(ValueError):
        interface_shapes.sign_match(phi, phi * 1.1)


def test_frozen_release_cannot_hide_bad_energy_or_missing_compliance():
    item = {
        "roof_X_mm_per_kN": 0.007,
        "balanced_4860_mm_per_kN": 0.002,
        "scaled": {"condition_1_lower": 1e8},
        "energy": {"status": "positive"},
    }
    assert "Frozen matrix" in review.release_table({"control": item, "released": item})
    for change in (
        {"energy": {"status": "inconclusive"}},
        {"roof_X_mm_per_kN": float("nan")},
    ):
        with pytest.raises(ValueError):
            review.release_table({"control": item, "released": {**item, **change}})


def test_gravity_source_match_is_narrow():
    same = m6_wall_audit.same_card_source
    assert same("abc", b"a\r\nb", b"a\nb")
    assert not same("components/nbc105/constants.py", b"other", b"new")
    assert not same("components/sections/verified_source_values.py", b"n", b"o")


def test_residual_vectors_restore_local_compliance():
    k = np.diag([1.0, 3.0, 18.0, 42.0])
    m = np.eye(4)
    p = np.array([[0.0], [0.3], [-1.0], [1.0]])
    old = m[:, :1]
    v, w, _ = interface_ritz.augment(k, m, old, p, lambda f: np.linalg.solve(k, f))
    assert np.allclose(v.T @ m @ v, np.eye(2))
    assert np.allclose(v.T @ k @ v, np.diag(w * w))
    assert np.allclose(v @ ((v.T @ p) / w[:, None] ** 2), np.linalg.solve(k, p))
    with pytest.raises(ValueError):
        interface_ritz.augment(k, m, old, old, lambda f: f)


def test_grid_keeps_signed_concurrent_legs_and_checks_subdivision(tmp_path):
    path = tmp_path / "History.csv"

    def write(times, peak):
        with path.open("w", newline="") as f:
            rows = csv.writer(f)
            rows.writerow(("t", *review.COLUMNS))
            for t in times:
                rows.writerow([t, peak if t == 0.5 else 0, 77, -77, 0.3, 100, -100])

    write([0, 0.5, *range(1, 8)], 0)
    v, t = review.grid(path, 1, review.sha(path))
    assert len(v) == 8 and len(t) == 9
    for times, peak in (
        ([0, 0.5, *range(1, 8)], 1),
        ([0, 1, 2, 4, 5, 6, 7], 0),
        ([0, 1, 1, *range(2, 8)], 0),
    ):
        write(times, peak)
        with pytest.raises(ValueError):
            review.grid(path, 1, review.sha(path))


def test_live_apex_uses_only_committed_common_times(tmp_path):
    p = tmp_path / "XY"
    p.mkdir()
    trial = {
        "scope": "M6",
        "device_layout": "Inverted",
        "selection_sha256": "s",
        "model_sha256": "m",
    }
    (p / "Trial.json").write_text(json.dumps(trial))
    (p / "Progress.json").write_text(
        json.dumps({"accepted_s": 0.0125, "orientation": "XY"})
    )
    report = {
        "schedule": "s",
        "model": "m",
        "cases": {"XY": {"signed_kN": [[0] * 3, [7, 5, -4]]}},
    }
    history = p / "Apex4860.csv"
    header = "time_s,105009_F_kN,105010_F_kN,apex_Fz_kN\n"
    history.write_text(header + "0.01,32,-32,0\n0.0125,400,-400,0\n0.02,99,99,8\n")
    assert stress_tab.apex_line(p, report) == "XY 0.01 s   +0.00 / -4.00"
    history.write_text(header + "0.01,32,32,0\n")
    with pytest.raises(ValueError, match="vertical action"):
        stress_tab.apex_line(p, report)
    with pytest.raises(ValueError, match="Different pilot"):
        stress_tab.apex_line(p, dict(report, schedule="other"))


def test_4860_requires_all_phase_receipts(tmp_path):
    with pytest.raises(FileNotFoundError):
        review.phase_evidence(tmp_path, {}, {})


def test_tower_checks_bind_kobe_orientation():
    motion = {"event": "Kobe", "source_sha256_A": "a", "source_sha256_B": "b"}
    identity = {"x_sha256": "b", "y_sha256": "a"}
    review.check_motion("YX", motion, identity)
    with pytest.raises(ValueError):
        review.check_motion("XY", motion, identity)


def test_monitor_keeps_moving_boundary_case(tmp_path):
    (tmp_path / "KobeReversal/Corrected").mkdir(parents=True)
    folder = tmp_path / "KobeReversal/MotionBoth/XY_8"
    folder.mkdir(parents=True)
    (folder / "Report.json").write_text(
        json.dumps(
            {
                "axis": "XY",
                "divisions": 8,
                "complete": True,
                "balanced": True,
                "accepted_s": 7.0,
                "through_s": 7,
                "elapsed_s": 100,
                "retries": 1,
                "peak_drift_pct": 0.6,
            }
        )
    )
    assert stress_tab.reversal_rows(tmp_path)[0][0][:3] == (
        "MotionBoth",
        "XY · 1.25",
        "Local complete",
    )


@pytest.mark.skipif(not os.getenv("M6_INTERFACE_HOME"), reason="Private history bundle")
def test_independent_cut_checks():
    values = review.build(Path(os.environ["M6_INTERFACE_HOME"]))
    for case in values[0]["cases"].values():
        assert len(case["signed_kN"]) == 701
        assert (
            0 < case["rig_gap_kN"] < 0.05 < case["moving_gap_kN"] < case["fixed_gap_kN"]
        )
        assert case["fine"]["residual_kN"] < 1e-4
        assert case["refinement_kN"]["apex_Fz_kN"] < 0.10
    html = review.render(*values)
    assert "4860" in html and "<!--" not in html
    checks = values[0]["checks"]
    assert {"Condition.json", "InvertedCommon/Report.json"} <= checks.keys()
    for phase in ("1_Openings", "2_Walls", "3_Building"):
        assert f"InvertedCommon/{phase}.csv" in html
    for axis in ("XY", "YX"):
        assert f"InvertedCommonDynamic1/{axis}/Report.json" in checks
        assert f"InvertedCommonDynamic1/{axis}/Nodes.csv" in html
    assert "20,730" in html and "0.030 s" in html and "Scaled solve error" in html
