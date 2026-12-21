"""Numerical checks for reduced Kobe refinement. [REF tools/kobe_recovery/modal_sensitivity.py.md]"""

import os
from pathlib import Path

import numpy as np
import pytest

from tools.kobe_recovery import modal_sensitivity as ms


def test_signed_difference_at_the_same_instant():
    rows = ms.changes(
        np.array([[1.0, 2.0], [-6.0, 1.0]]),
        np.array([[-1.0, 3.0], [6.0, -4.0]]),
        [462, 710],
    )
    assert rows[0]["signed_peak"] == 6
    assert rows[0]["delta"] == 12
    assert rows[0]["reference"] == -6
    assert rows[0]["target"] == 6
    assert rows[0]["delta_s"] == 0.01
    assert rows[0]["relative_pct"] == 200
    assert rows[1]["channel"] == 710 and rows[1]["delta"] == -5


def test_zero_reference_and_shape_errors():
    a = np.zeros((4, 1))
    assert ms.changes(a, a, [1])[0]["relative_pct"] is None
    with pytest.raises(ValueError):
        ms.changes(a, a[:-1], [1])
    with pytest.raises(ValueError):
        ms.changes(a, a, [1, 2])
    with pytest.raises(ValueError):
        ms.changes(a, a + np.nan, [1])


def test_saved_envelopes_must_match():
    channels = {
        "roof_mm": np.array([[2.0, -3.0], [1.0, 0.0]]),
        "base_kN": np.array([[-5.0, 1.0], [0.0, 0.0]]),
        "drift_pct": np.array([[0.5, 0.2], [0.1, -0.3]]),
    }
    row = {"roof": 3, "base": 5, "drift": 0.5, "force": 10}
    ms.match(row, channels, np.array([7.0, 10.0]))
    with pytest.raises(ValueError):
        ms.match(row, channels, np.array([7.0, 10.1]))


def test_only_jointly_high_drift_counts_and_uses_original_clock():
    a = np.zeros((3, 50))
    b = a.copy()
    a[1:, 24] = [0.4, 0.32]
    b[1:, 25] = [0.1, 0.41]
    old = ({"drift_pct": a, "force_kN": np.array([[0.0], [300.0], [10.0]])}, [350.0])
    new = ({"drift_pct": b, "force_kN": np.array([[0.0], [-200.0], [9.0]])}, [240.0])
    rows = []
    ms.compare(rows, "XY", 5200, 0.000625, old, new, {"force_kN": [105009]}, "step")
    r = rows[0]
    assert (r["delta"], r["higher_count"], r["higher_delta"], r["higher_s"]) == (
        -500,
        1,
        -1,
        0.02,
    )
    assert r["reference_internal_kN"] == 350 and r["target_internal_kN"] == 240
    a[:] = 0
    with pytest.raises(ValueError, match="No common higher"):
        ms.compare([], "XY", 5200, 0.000625, old, new, {"force_kN": [105009]}, "step")


@pytest.mark.skipif(not os.getenv("M6_MODAL_HOME"), reason="needs private M6 study")
def test_saved_modal_outputs():
    home = Path(os.environ["M6_MODAL_HOME"])
    folder = home / "Joint_Review/Consistency/NodePhases/Sensitivity"
    report = ms.s.read(folder / "Report.json")
    assert report["driver_sha256"] == ms.s.sha(Path(ms.__file__))
    assert len(report["peaks"]) == 18
    assert {r["cd"] for r in report["peaks"]} == {
        ms.design.COMMON * f for f in ms.s.SCALES
    }
    assert len(report["artifacts"]) == 20
    assert all(
        ms.s.sha(folder / f) == digest for f, digest in report["artifacts"].items()
    )
    assert all(ms.s.sha(home / f) == digest for f, digest in report["inputs"].items())
    for case in report["peaks"]:
        with np.load(folder / case["file"]) as arrays:
            assert arrays["force_kN"].shape == (4095, 40)
            assert arrays["opening_kN"].shape == (4095, 100)
            assert arrays["time_s"][-1] == pytest.approx(40.94)
