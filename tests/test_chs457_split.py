"""Relocated steel and signed torsion. [REF docs/validation/CHS457_SPLIT.md]"""

import numpy as np
import pytest

from components.nbc105 import chs457_split as s


def test_exact_counts_and_area():
    f = s.rc.Face(5, 32, 1)
    trial = s._face(f, "3/2", 57)
    np.testing.assert_allclose(
        trial.positions(41),
        [(114.0, 3 * s.rc.bar_area(32)), (178.0, 2 * s.rc.bar_area(32))],
    )
    assert trial.depth_loss(f) == pytest.approx(82.6)
    with pytest.raises(ValueError, match="counts"):
        s._face(f, "3/3", 57)


def test_torque_and_unequal_sign():
    f = s.rc.Face(4, 25, 1)
    g = s._face(f, "2/2", 50)
    load = np.array(
        [[0.0, 300.0, 0.0], [0.0, 300.0, 60.0], [0.0, -300.0, 0.0], [0.0, 300.0, -60.0]]
    )
    orig = s._evaluate((f, f), load)
    split = s._evaluate((g, f), load)
    assert orig[0, 0] == pytest.approx(orig[2, 1])
    assert orig[1, 0] == pytest.approx(orig[3, 0])
    assert split[1, 0] > split[0, 0] > orig[0, 0]


def test_missing_receipt(tmp_path):
    folder = tmp_path / "Hooks"
    folder.mkdir()
    (folder / "Ends.csv").write_text("a,b\n1,2\n")
    with pytest.raises(ValueError, match="receipt"):
        s._check(tmp_path, "Hooks/Ends")


def test_published_split_failure():
    path = s.Path(__file__).resolve().parents[1] / "REPORTS/STUDIES/CHS457/Recheck"
    data = s.rows(path / "Split_Ends.csv")
    summary = s.rows(path / "Split_Summary.csv")
    assert len({s._key(r) for r in data}) == len(data) == 550
    assert len({(r["layout"], r["action"]) for r in summary}) == len(summary) == 42
    assert all(float(r["baseline_peak"]) <= 1 for r in data)
    assert sum(float(r["trial_peak"]) > 1 for r in data) == 164
    for action, expected in zip(s.frame.ACTIONS, (0, 0, 112, 0, 68, 20), strict=True):
        assert sum(float(r[action]) > 1 for r in data) == expected
        assert max(float(r[action]) for r in data) == max(
            float(r["trial_peak"]) for r in summary if r["action"] == action
        )
    worst = max(data, key=lambda r: float(r["trial_peak"]))
    assert worst["beam"] == "908" and worst["face"] == "bottom"
    assert float(worst["trial_peak"]) == pytest.approx(1.1241124868)
