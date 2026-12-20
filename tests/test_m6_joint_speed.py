"""Small arithmetic checks for the fixed-grid storey-13 benchmark."""

import csv
import json
import os
from pathlib import Path

import pytest

from tools.kobe_recovery import m6_joint_speed as trial


def example():
    return [
        {"t": 0.0, "dx_mm": 0.0, "shear_kN": 0.0},
        {"t": 0.8, "dx_mm": 2.0, "shear_kN": 30.0},
        {"t": 1.6, "dx_mm": 0.0, "shear_kN": -2.0},
    ]


def test_signed_work_units():
    assert trial.work(example(), "shear_kN", "dx_mm") == pytest.approx(0.002)


def test_pairs_preserve_clock_and_loading():
    points = example()
    other = [points[0], dict(points[1], shear_kN=-30.0), points[2]]
    assert trial.differences(points, other)["shear_kN"] == 60.0
    with pytest.raises(ValueError):
        trial.differences(points, other[:-1])
    for key in ("dx_mm", "t"):
        with pytest.raises(ValueError):
            trial.differences(
                points, [points[0], dict(points[1], **{key: 0.1}), points[2]]
            )


def test_balanced_requires_all_components():
    checks = dict.fromkeys(trial.BALANCE, 0.0)
    assert trial.balanced(checks)
    for k in checks:
        assert not trial.balanced({**checks, k: 0.003})
        assert not trial.balanced({**checks, k: float("nan")})


@pytest.mark.skipif(not os.getenv("M6_JOINT_SPEED"), reason="Private cut receipts")
@pytest.mark.parametrize("folder", ["Reversal1", "Speed1"])
def test_private_history(folder):
    p = Path(os.environ["M6_JOINT_SPEED"]) / folder
    report = json.loads((p / "Report.json").read_bytes())
    assert trial.digest(p / "History.csv") == report["history_sha256"]
    with (p / "History.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    cases = report["results"]
    assert set(cases) == {r["case"] for r in rows}
    for name, r in cases.items():
        stations = [
            {k: float(v) for k, v in row.items() if k != "case"}
            for row in rows
            if row["case"] == name
        ]
        assert stations[-1]["t"] == r["accepted_s"]
        assert max(x["norm"] for x in stations) <= trial.TOL
        assert sum(x["iterations"] for x in stations) == r["iterations"]
        for channel, (force, disp) in trial.WORK.items():
            assert trial.work(stations, force, disp) == pytest.approx(
                r["signed_work_kNm"][channel]
            )
        peaks = {k: max(abs(x[k]) for x in stations) for k in trial.BALANCE}
        assert trial.balanced(peaks) == r["residual_screen"]
    if folder == "Reversal1":
        assert (
            cases["fit2p5"]["failure"]["step"] == cases["replay2p5"]["dim4_exception"]
        )
        assert all(
            cases[k]["complete"] and cases[k]["residual_screen"]
            for k in ("fit10", "fit5", "replay2p5")
        )
        assert (
            not cases["direct10"]["residual_screen"]
            and not cases["direct5"]["complete"]
        )
    else:
        assert all(len(r["solve_times_s"]) == 3 for r in cases.values())
        assert report["comparison"]["N_to_K"]["both_residual_screens"]
