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


def test_w42_optimized_rejection_requires_matching_clock_tag_and_reversal():
    from tools.kobe_recovery.m6_hinge_replay import direct_unload_event

    event = {
        "start_s": 2.54,
        "next_s": 2.545,
        "target_s": 2.55,
        "recovered": True,
        "exhausted": True,
        "algorithm": "Newton",
        "code": -3,
        "header": {"object": "722", "element": 90},
    }
    values = [(2.535, -1, -3), (2.54, -2, -3), (2.545, -1, -2), (2.55, 0, -1)]
    assert direct_unload_event([event], 90, values) is event
    for changes in (
        {"next_s": None},
        {"next_s": 2.546},
        {"recovered": False},
        {"exhausted": False},
    ):
        with pytest.raises(ValueError):
            direct_unload_event([{**event, **changes}], 90, values)
    with pytest.raises(ValueError):
        direct_unload_event([event], 91, values)
    with pytest.raises(ValueError):
        direct_unload_event([event, event], 90, values)
    with pytest.raises(ValueError):
        direct_unload_event([event], 90, [(2.535, -3, -3), *values[1:]])


def test_force_match_does_not_hide_unbalanced_plateau_or_wrong_slip():
    from tools.kobe_recovery.m6_hinge_replay import series_errors

    class Springs:
        elastic = -2000

        def eleForce(self, tag):
            return [0, -2000 if tag == 1 else self.elastic]

        def nodeDisp(self, *args):
            return -0.00022

    op = Springs()
    assert series_errors(op, -0.00022, -2000) == (0, 0, 0)
    with pytest.raises(ValueError, match="slip"):
        series_errors(op, -0.00023, -2000)
    op.elastic += 3
    with pytest.raises(ValueError, match="unbalanced"):
        series_errors(op, -0.00022, -2000)


def test_opening_462_stiffness_sweep_preserves_strength_and_plastic_slips():
    from tools.kobe_recovery.m6_hinge_replay import scaled_points

    points = [(0.05, 10.0), (0.1, 10.0), (0.2, 3.0)]
    assert scaled_points(points, 1, 200) == points
    for factor in (50, 100):
        shifted = scaled_points(points, 1, factor)
        assert shifted[0][0] == pytest.approx(10 / factor)
        assert [v for _, v in shifted] == [10.0, 10.0, 3.0]
        assert [s - shifted[0][0] for s, _ in shifted] == pytest.approx(
            [0.0, 0.05, 0.15]
        )
    with pytest.raises(ValueError, match="reference"):
        scaled_points(points, 2, 100)
