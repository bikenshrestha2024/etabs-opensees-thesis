"""The provisional solver never supplies reported response samples."""

import csv
import json
import os
from pathlib import Path

import pytest

from tools.kobe_recovery import m6_joint_recovery as rec


def test_failed_parent_is_replaced_by_exact_children():
    attempted = []

    def attempt(method, h):
        attempted.append((method, h))
        return not (h > 0.25 or (h == 0.25 and method == "N"))

    plan, stop = rec.discover(attempt, 1, 1, 2)
    assert stop is None
    assert plan == [("LS", 0.25)] * 4
    assert sum(h for _, h in plan) == 1
    assert attempted[0] == ("K3", 1)


def test_budget_cannot_skip_an_open_interval():
    def attempt(method, h):
        return False

    plan, stop = rec.discover(attempt, 3, 1, 2)
    assert not plan
    assert stop == ("N", 0.25)


def test_path_interpolates_input_without_retiming():
    at = rec.path(0.235, 0.0025, 0.001)
    after = rec.path(0.2375, 0.0025, 0.001)
    assert rec.path(0.23625, 0.0025, 0.001) == pytest.approx((at + after) / 2)
    assert at == pytest.approx(1000 * rec.joint.motion(0.235, 0.001)[0])


def test_measured_schedules_end_at_known_times():
    plan, stop, _ = rec.measured("higher2p5", 0.0025)
    assert stop is None
    assert plan[94:96] == [("N", 0.00125), ("K2", 0.00125)]
    assert len(plan) == 641
    assert sum(h for _, h in plan) == pytest.approx(1.6)
    for key, dt, end in (
        ("stress10", 0.01, 0.2309375),
        ("stress2p5", 0.0025, 0.231015625),
    ):
        plan, stop, _ = rec.measured(key, dt)
        assert stop == ("N", dt / 64)
        assert sum(h for _, h in plan) == pytest.approx(end)


def test_common_grid_preserves_sign_and_rejects_missing_station():
    coarse = [{"t": 0.0, "v": 1.0}, {"t": 0.01, "v": 2.0}]
    fine = [coarse[0], {"t": 0.005, "v": 10}, {"t": 0.01, "v": -1.0}]
    assert rec.compare(coarse, fine, ["v"])["v"] == pytest.approx(150)
    with pytest.raises(ValueError):
        rec.compare(coarse, fine[:2], ["v"])


@pytest.mark.skipif(not os.getenv("M6_RECOVERY"), reason="Private local histories")
def test_local_recovery_evidence():
    folder = Path(os.environ["M6_RECOVERY"])
    record = json.loads((folder / "Report.json").read_bytes())
    assert rec.eq.digest(Path(rec.__file__)) == record["driver_sha256"]
    for key, case in record["cases"].items():
        f = folder / (key + ".csv")
        assert rec.eq.digest(f) == case["sha256"]
        with f.open() as stream:
            rows = list(csv.DictReader(stream))
        assert float(rows[-1]["t"]) == case["accepted_s"]
        assert case["balanced"]
        assert len(rows) == len(case["plan"]) + 1
        for row in rows[1:]:
            assert float(row["norm"]) <= rec.eq.DX
            assert float(row["mixed_rhs"]) <= rec.eq.MIXED
    assert record["cases"]["higher2p5"]["complete"]
    assert record["cases"]["higher2p5"]["accepted_s"] == pytest.approx(1.6)
    errors = record["cases"]["higher2p5"]["relative_difference_percent"]
    assert all(v == 0 for v in errors["higher2p5"].values())
    assert errors["higher10"]["shear_kN"] == pytest.approx(0.63434, abs=0.0001)
    for key in ("stress10", "stress2p5"):
        assert not record["cases"][key]["complete"]
        assert record["cases"][key]["failure"]["code"] != 0
