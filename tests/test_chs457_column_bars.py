"""Regression tests for the shared CHS457 column schedule. [REF docs/validation/CHS457_COLUMN_BARS.md]"""

import math
from collections import Counter
from pathlib import Path

import numpy as np
import pytest

from components.nbc105 import chs457_column_bars as col


def test_hoop_is_checked_per_single_link_and_overall_core():
    r = col._detail(1100, col.rc.Cage(10, 32))
    assert r["core_mm"] == 1020
    assert r["Ash_required_mm2"] == pytest.approx(
        max(0.18 * (1100**2 / 1020**2 - 1), 0.05) * r["h_mm"] * r["pitch_mm"] * 45 / 500
    )
    assert r["Ash_provided_mm2"] == pytest.approx(math.pi * r["hoop_mm"] ** 2 / 4)
    assert r["h_mm"] <= 300
    assert r["pitch_mm"] <= 100
    assert r["straight_Ld_mm"] == 36 * 32
    assert r["lap_window_mm"] == 0
    assert r["hook_tail_mm"] >= max(6 * r["hoop_mm"], 65)


def test_no_bundles_and_no_oversized_cages():
    with pytest.raises(ValueError):
        col._detail(1100, col.rc.Cage(10, 32, bundle=2))
    with pytest.raises(ValueError):
        col._detail(1100, col.rc.Cage(11, 40))


def test_mrsm_axial_limits_and_moments_stay_on_same_end():
    cage = col.rc.Cage(11, 25)
    detail = col._detail(1100, cage)
    g = np.array([[[-300, 10, 20, 30, -40, 50], [900, 30, 5, 10, -15, 80]]])
    e = np.array([[[100, 0, 3, 10, 60, 40], [200, 2, 3, 0, 5, 5]]])
    n, my, mz, bounds, pm, trial, _ = col._interaction(detail, cage, g, e)
    assert n.shape == (1, 2, 8)
    assert set(zip(n[0, 0], my[0, 0], mz[0, 0], strict=True)) == {
        (x, y, z) for x in (200, 400) for y in (20, 100) for z in (10, 90)
    }
    assert set(n[0, 1]) == {-1100, -700}
    assert bounds[0, :, 4:].tolist() == [[100, 90], [20, 85]]
    assert np.all(trial >= pm)


def test_joint_sway_directions_keep_opposing_moment_pairs():
    def side(bars, hog, sag):
        return {
            "top": [bars, 25, 1],
            "bottom": [3, 25, 1],
            "width_mm": 480,
            "depth_mm": 1000,
            "Mr_hogging_kNm": hog,
            "Mr_sagging_kNm": sag,
        }

    j = col._joint_demand({1: side(6, 900, 800), -1: side(7, 600, 850)}, 1100)
    assert j["Vcol_kN"] == pytest.approx(1.4 * (900 + 850) / 3.8)
    assert j["joint_shear_kN"] == pytest.approx(
        1.25 * 500 * 10 * col.rc.bar_area(25) / 1000 - 1.4 * (600 + 800) / 3.8
    )
    assert j["joint_strength_kN"] == pytest.approx(480 * 1100 * math.sqrt(45) / 1000)


def _published(name):
    study = Path(__file__).resolve().parents[1] / "REPORTS/STUDIES/CHS457/ColumnBars"
    return col.rows(study / f"{name}.csv")


def test_common_schedule_and_matched_joint_directions():
    schedule = _published("Schedule")
    types = _published("Types")
    assert len(types) == len({(t["size_mm"], t["bar_mm"]) for t in types}) == 4
    detail = {r["mark"]: r for r in types}
    assert len(schedule) == len({r["column"] for r in schedule}) == 450
    assert Counter(int(r["storey"]) for r in schedule) == {k: 18 for k in range(1, 26)}
    for r in schedule:
        assert r["size_mm"] == detail[r["mark"]]["size_mm"]
        assert int(r["bar_mm"]) == (32 if int(r["storey"]) <= 13 else 25)
        assert bool(r["transition"]) == (int(r["storey"]) == 14)
        assert float(r["use"]) <= 1
    for r in types:
        assert 1 <= float(r["rho_pct"]) <= 4
        assert int(r["bars"]) == 4 * (int(r["per_side"]) - 1)
        assert float(r["centre_from_face_mm"]) == 72
        assert float(r["h_mm"]) <= 300
        assert float(r["lap_window_mm"]) == 0
        assert float(r["Ash_required_mm2"]) <= float(r["Ash_provided_mm2"])
    summary = _published("Summary")
    assert len(summary) == 42
    assert {(r["layout"], r["action"]) for r in summary} == {
        (m, a) for m in col.frame.NAMES for a in col.frame.ACTIONS
    }
    assert all(int(r["checked"]) == 450 and int(r["over"]) == 0 for r in summary)
    joints = _published("Joints")
    assert len(joints) == len({(r["node"], r["direction"]) for r in joints}) == 900
    assert sum(r["strong_column"] == "ROOF WAIVER" for r in joints) == 36
    assert all(r["strong_column"] in ("OK", "ROOF WAIVER") for r in joints)
    assert all(r["joint_steel"] == "OK" for r in joints)
    assert all(float(r["ratio"]) > 1.2 for r in joints if int(r["storey"]) < 25)
    assert all(
        float(r["zero_credit_required_mm2"]) <= float(r["joint_provided_mm2"])
        for r in joints
    )
    assert all(
        float(r["joint_required_mm2"]) <= float(r["strip_mm2"])
        and float(r["zero_credit_required_mm2"]) <= float(r["strip_mm2"])
        for r in joints
    )
    assert {
        (int(r["node"]), r["direction"], r["additional_tie_positions"])
        for r in joints
        if r["additional_tie_positions"]
    } == {
        (node, axis, bars)
        for node in (1204, 1205, 1237, 1238)
        for axis, bars in (("X", "6"), ("Y", "4 6 8"))
    }
    checks = _published("Checks")
    assert (
        len(checks)
        == len({(r["layout"], r["action"], r["column"]) for r in checks})
        == 18_900
    )
    assert max(float(r["use"]) for r in checks) == pytest.approx(
        max(float(r["peak"]) for r in summary)
    )
    for r in checks:
        assert float(r["V_design_kN"]) == pytest.approx(
            max(float(r["V_analysis_kN"]), float(r["V_capacity_kN"]))
        )
        assert float(r["N_min_kN"]) <= float(r["N_at_pm_kN"]) <= float(r["N_max_kN"])
        assert all(
            r[k] for k in ("pm_case", "v_case", "T_case", "N_min_case", "N_max_case")
        )
