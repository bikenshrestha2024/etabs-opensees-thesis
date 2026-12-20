import json
import csv
import pytest

from tools.kobe_recovery.m6_opening_history import OpeningHistory, screen_equilibrium


class Fake:
    slip = 0.0
    error = 0.0

    def eleType(self, tag):
        return "ZeroLength"

    def eleNodes(self, tag):
        return tag * 2, tag * 2 + 1

    def nodeCoord(self, n):
        return [15.0, 12.0, 72.2]

    def nodeDisp(self, n, j):
        return self.slip if n % 2 else 0.0

    def eleForce(self, tag):
        f = [0.0] * 12
        f[8] = self.slip * 1000
        f[2] = self.error - f[8]
        return f


def test_signed_work_with_reversal_and_gravity(tmp_path):
    api = Fake()
    rows = [dict(object=str(829 + i), story="Story19", bay="W42") for i in range(100)]
    (tmp_path / "M6_Coupling_Research_Demand.json").write_text(
        json.dumps(dict(lintels=rows))
    )
    api.slip = 0.001
    x = OpeningHistory(
        api,
        tmp_path,
        {"AREA:" + r["object"]: [9000084 + i] for i, r in enumerate(rows)},
    )
    api.slip = 0.002
    x.record(0.01)
    api.slip = -0.001
    x.record(0.02)
    with x.path.open() as f:
        data = list(csv.DictReader(f))
    assert len(data) == 300
    assert [r["slip_reversal"] for r in data[::100]] == ["0", "0", "1"]
    assert [float(r["signed_work_kJ"]) for r in data[::100]] == pytest.approx(
        [0.0, 0.0015, 0.0]
    )
    with pytest.raises(ValueError, match="clock"):
        x.record(0.02)
    api.error = 0.01
    with pytest.raises(ValueError, match="spring force"):
        x.record(0.03)


def test_preserve_first_extreme_equation(tmp_path):
    path = tmp_path / "Residual_Review.json"
    screen_equilibrium(tmp_path, 0.01, {"max_force_kN": 100.0}, 290018.0)
    assert not path.exists()
    for t in (1.99, 2.0):
        screen_equilibrium(tmp_path, t, {"max_force_kN": 1.5317e146}, 290018.0)
    assert json.loads(path.read_bytes())["time_s"] == 1.99
