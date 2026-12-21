"""Suite force checks. [REF tools/kobe_recovery/suite_devices.py.md]"""

import csv
import math
import os
from pathlib import Path

import numpy as np
import pytest

from tools.kobe_recovery import suite_devices as sd
from tools.kobe_recovery.force_replay import integrate


def test_replay_signed_against_scalar_form():
    v = np.array([0.0, 0.02, 0.08, -0.01, -0.12, -0.05])
    dt = 0.01
    ref = integrate(
        [0] + [dt] * (len(v) - 1), v, {"Cd": 5200.0, "alpha": 0.4, "K": sd.s.K}, 16
    )
    observed = sd.replay(v, np.zeros_like(v), dt, 5200.0, sd.s.K, 16, False)
    assert observed == pytest.approx(ref, abs=1e-9)
    assert observed[3] > 0 and v[3] < 0
    assert sd.replay(
        -v, np.zeros_like(v), dt, 5200.0, sd.s.K, 16, False
    ) == pytest.approx(-observed)


def test_hermite_interpolation_respects_travel_and_zero():
    v = np.zeros(3)
    u = np.array([0.0, 1.0e-9, 0.0])
    linear = sd.replay(v, u, 0.01, 5200.0, sd.s.K, 16, False)
    hermite = sd.replay(v, u, 0.01, 5200.0, sd.s.K, 16, True)
    assert not linear.any()
    assert hermite[1] == pytest.approx(sd.s.K * u[1], rel=1e-7)
    assert math.isclose(hermite[-1], 0, abs_tol=1e-11)


def test_invalid_grid():
    v = np.zeros(3)
    for dt, sub in ((0.0, 8), (0.01, 0)):
        with pytest.raises(ValueError):
            sd.replay(v, v, dt, 5200.0, sd.s.K, sub, True)
    with pytest.raises(ValueError):
        sd.replay(v, v[:1], 0.01, 5200.0, sd.s.K, 8, True)


@pytest.mark.skipif(not os.getenv("M6_MODAL_HOME"), reason="private suite")
def test_private_device_check():
    home = Path(os.environ["M6_MODAL_HOME"])
    folder = home / "Joint_Review/Consistency/NodePhases"
    path = folder / "Device_check.csv"
    data = sd.s.read(path.with_suffix(".json"))
    assert data["driver_sha256"] == sd.s.sha(Path(sd.__file__))
    assert data["csv_sha256"] == sd.s.sha(path)
    with path.open(newline="") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 1280
    assert len({(r["layout"], r["tag"], r["event"], r["axis"]) for r in rows}) == 1280
    assert all(math.isfinite(float(r["error_kN"])) for r in rows)
