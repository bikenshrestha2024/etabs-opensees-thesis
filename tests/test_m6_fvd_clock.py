"""Native Maxwell clock comparisons and optional signed recorder verification."""

import csv
import hashlib
import json
import os
from pathlib import Path

import numpy as np
import pytest

from tools.kobe_recovery.m6_fvd_clock import compare, inputs, work


def test_signed_power_includes_reversal_and_variable_spacing():
    time = np.array([0, 0.2, 1.0])
    v = np.array([[0, 0], [2, -2], [-1, 1]])
    force = np.array([[0, 0], [3, -3], [1, -1]])
    np.testing.assert_allclose(work(time, v, force), [2.6, 2.6])


def test_common_time_resampling_is_separate_from_all_step_work():
    links = [{"solver_tag": 1, "level": 25, "axis": "X"}]
    t = np.array([0.0, 0.25, 0.5, 1.0])
    v = np.ones((4, 1))
    force = np.array([[0], [8], [2], [4]])
    sample = [0, 2, 3]
    trial = np.array([[0], [1], [4]])
    rows, result = compare(links, t, v, force, t[sample], v[sample], trial)
    assert result["common_points"] == 3
    assert rows[0]["peak_ref_common_kN"] == 4
    assert rows[0]["peak_ref_all_kN"] == 8
    assert result["max_delta_over_ref_peak_pct"] == 25
    assert result["work_ref_common_kJ"] == 2
    assert result["work_trial_common_kJ"] == 1.5
    assert result["work_ref_all_kJ"] == 3.75
    with pytest.raises(ValueError, match="clock"):
        compare(links, t, v, force, t[:-1], v[:-1], trial)
    with pytest.raises(ValueError, match="Repeated"):
        compare(links, t, v, force, np.array([0, 0, 1]), v[:-1], trial)


def test_native_receipts_when_available():
    root = os.environ.get("M6_OPENING_ROOT")
    if not root:
        pytest.skip("Private M6 records unavailable")
    folder = Path(root) / "Load_Path"
    links, _, time, _, v, f, hashes = inputs(folder / "SharedPair/XY")
    expected = sum(work(time, v, f))
    for variant, steps, matched in (
        ("accepted", 315, 316),
        ("5", 560, 307),
        ("10", 280, 281),
        ("20", 140, 141),
    ):
        base = folder / "Step_Trials/FVD" / variant
        result = json.loads(base.with_suffix(".json").read_bytes())
        history = base.with_suffix(".csv")
        assert result["csv_sha256"] == hashlib.sha256(history.read_bytes()).hexdigest()
        assert result["input_sha256"] == hashes
        assert result["steps"] == steps and result["common_points"] == matched
        with history.open() as file:
            rows = list(csv.DictReader(file))
        assert [int(r["tag"]) for r in rows] == [l["solver_tag"] for l in links]
        assert result["work_ref_all_kJ"] == pytest.approx(expected)
        assert sum(float(x["work_trial_common_kJ"]) for x in rows) == pytest.approx(
            result["work_trial_common_kJ"]
        )
        if variant == "accepted":
            assert result["max_abs_delta_kN"] < 1e-8
