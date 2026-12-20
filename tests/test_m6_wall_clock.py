"""Exercise local clock receipts without loading a native solver."""

import csv
import json

import pytest

from tools.kobe_recovery import m6_wall_clock as wall


@pytest.fixture
def study(tmp_path, monkeypatch):
    for axis, case in wall.CUTS.items():
        monkeypatch.setitem(wall.CUTS, axis, case._replace(end=0.025))
        for trial in (wall.STRICT, wall.DIRECT, wall.HALF):
            table, receipt = wall.paths(tmp_path, axis, trial)
            table.parent.mkdir(exist_ok=True)
            times = wall.dyn.trial_targets(0.025, *trial)
            factor = 2 if trial == wall.HALF else 1
            with table.open("w", newline="") as stream:
                writer = csv.writer(stream)
                writer.writerow(wall.FIELDS)
                last = 0
                for t in times:
                    x = 100 if t == 0.005 else factor
                    writer.writerow([t, t - last, 0, 4, 2, 3, 2, -x, x, 1, 2, -x])
                    last = t
            meta = {
                "source": case.case,
                "model": "model",
                "version": "3.8.0",
                "motion": axis,
                "trial": trial,
                "steps": len(times),
                "target": 0.025,
                "accepted": last,
                "elapsed_s": 3.7052,
                "peak_force_kN": 3,
                "rejects": 0,
                "rejected": [],
            }
            receipt.write_text(json.dumps(meta))
    return tmp_path


def test_exact_cuts_and_names():
    assert wall.CUTS["XY"][:6] == (
        324,
        3,
        "centre",
        0,
        3.191875,
        "Load_Path/SharedPair/XY",
    )
    assert wall.CUTS["YX"][:6] == (12684, 1, False, 1, 3.445, "YX")
    assert (
        wall.paths(wall.Path("."), "YX", wall.DIRECT)[0].as_posix()
        == "Wall_12684_YX/0.01_1e-07_24.csv"
    )


def test_common_times_use_displayed_trial_peak_and_keep_fractional_end(study):
    rows = wall.aggregate(study)
    assert len(rows) == 7 and rows[0] == wall.HEADER
    assert rows[2][4:] == [10, 1e-7, 24, 3.705, 0, 3, 3, 0, 0, 0]
    assert rows[3][4:] == [5, 1e-7, 24, 3.705, 0, 3, 3, 50, 1, 50]
    assert rows[6][1] == "XY" and rows[6][10:] == rows[3][10:]


@pytest.mark.parametrize(
    "change",
    [
        {"accepted": 0.02},
        {"motion": "changed"},
        {"source": "YX"},
        {"steps": 10},
        {"rejects": 2},
        {"peak_force_kN": 4},
        {"elapsed_s": -1},
        {"trial": wall.HALF},
    ],
)
def test_inconsistent_receipts_refused(study, change):
    _, receipt = wall.paths(study, "XY", wall.STRICT)
    receipt.write_text(json.dumps(json.loads(receipt.read_bytes()) | change))
    with pytest.raises(ValueError):
        wall.aggregate(study)


@pytest.mark.parametrize(
    "old,new", [("0.01,0.01,", "0.011,0.01,"), (",-1,1,", ",nan,1,")]
)
def test_invalid_trace_refused(study, old, new):
    table, _ = wall.paths(study, "YX", wall.STRICT)
    assert old in table.read_text()
    table.write_text(table.read_text().replace(old, new))
    with pytest.raises(ValueError):
        wall.aggregate(study)
