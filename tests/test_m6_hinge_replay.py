import pytest

from tools.kobe_recovery.m6_hinge_replay import control, trace


class Native:
    def wipe(self):
        pass

    def model(self, *a):
        pass

    def testUniaxialMaterial(self, tag):
        assert tag == 1

    def uniaxialMaterial(self, *a):
        assert a[2:8] == (1, 0.1, 2, 0.2, 1, 0.3)
        assert a[8:14] == (-1, -0.1, -2, -0.2, -1, -0.3)

    def setStrain(self, u):
        self.u = u

    def getStress(self):
        return self.u * 10


POINTS = [(0.1, 1), (0.2, 2), (0.3, 1)]


def test_sample_order_reversals_and_partial_work():
    rows = trace(
        Native(), POINTS, [(1, 0.1, 1), (2, 0.2, 2), (3, 0.2, 2), (4, 0.1, 1.0)]
    )
    assert [r[-1] for r in rows] == [0, 0, 0, 1]
    assert rows[1][-2] == pytest.approx(0.15)
    assert rows[-1][-2] == pytest.approx(0.0)
    assert all(x[4] == 0 for x in rows)


def test_report_force_difference_and_bad_data():
    assert trace(Native(), POINTS, [(1, 0.1, 0.5)])[0][4] == 0.5
    for rows in ([], [(1, 0.1, 1), (1, 0.2, 2)], [(1, float("nan"), 0)]):
        with pytest.raises(ValueError):
            trace(Native(), POINTS, rows)
    with pytest.raises(ValueError, match="series stiffness"):
        control(Native(), POINTS, [], 0.0, ("Newton",), "half")


def test_direct_prefix_requires_shared_profile_and_axis(tmp_path):
    from tools.kobe_recovery.m6_direct_trial import PROFILE
    from tools.kobe_recovery.m6_hinge_replay import check_attachment

    folder = tmp_path / "Direct" / "XY"
    data = {
        "orientation": "XY",
        "step_trial": PROFILE,
        "scope": {"header_attachment": "SHARED_NODES"},
    }
    check_attachment(folder, data)
    for changes in ({"orientation": "YX"}, {"step_trial": {}}, {"scope": {}}):
        with pytest.raises(ValueError):
            check_attachment(folder, {**data, **changes})
