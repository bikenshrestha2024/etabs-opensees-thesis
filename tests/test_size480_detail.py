"""Tests for the Size480 stability and reinforcement review."""
import numpy as np
import pytest
from components.nbc105 import size480_detail as s


def test_buckling_and_amplification_are_separate():
    k = np.diag([10., 20.])
    g = np.diag([2., 1.])
    assert s.elastic_factor(k, g) == pytest.approx(5.)
    assert s.elastic_factor(k, 5.1*g) < 1
    with pytest.raises(ValueError):
        s.elastic_factor(k, -g)


def test_axial_load_sign_and_eccentricity():
    project = np.array([[[1., 0., -2.], [0., 1., 3.]]])
    g = s.geometric(project, np.array([100.]), np.array([5.]))
    assert g[0, 0] == pytest.approx(20.)
    assert g[2, 2] == pytest.approx(260.)
    assert g[0, 2] == pytest.approx(-40.)
    assert np.allclose(s.geometric(project, np.array([-100.]), np.array([5.])), -g)


def test_discrete_end_cage_and_ratio_limits():
    c = next(r for r in s.cages(400) if r["count"] == 10 and r["db"] == 32)
    assert c["ratio"] == pytest.approx(.03351032164)
    assert c["h_mm"] == 292
    assert c["end_capacity_kN"] > 6600
    assert c["Ash_req_mm2"] <= s.rc.bar_area(16)
    for z in (400, 800, 1200):
        for row in s.cages(z):
            assert .008 <= row["ratio"] <= .06
            assert row["clear_mm"] >= 40
            assert row["h_mm"] <= 300
    # A cage may exceed 4% without exceeding the NBC maximum.
    original = 12*s.rc.bar_area(32)/(400*600)
    assert s.ratio_checks(original) == {"code_ratio_ok": True, "practical": False}
    assert s.ratio_checks(.06)["code_ratio_ok"]
    assert not s.ratio_checks(.0601)["code_ratio_ok"]
    assert not s.ratio_checks(.0079)["code_ratio_ok"]


@pytest.mark.parametrize("db", [20, 25, 32])
def test_wall_route_keeps_link_cover_and_clear_spacing(db):
    for bars in range(4, 9):
        p, gap = s.lanes(bars, db, 3)
        assert max(map(abs, p)) <= 186.5
        assert min(np.diff(p)) >= 50
        assert min(abs(y-v) for y in p for v in s.across(db, 3)) >= gap+(25+db)/2
    if db == 32:
        assert s.lanes(8, db, 3)[1] < 10 < s.lanes(4, db, 3)[1]


def test_recompute_strength_with_layer_change():
    base = s.b.menu(41)
    trial = s.b.menu(41, True)
    for idx, count in ((3, 7), (4, 8)):
        face, mr = trial[idx]
        assert face.count == count and face.layers == 2
        assert mr < base[idx][1]
        assert sum(a for y, a in face.positions(41)) == pytest.approx(face.area)
        assert s.b.bar_depth(face, 41) == pytest.approx(1000-53.5-50*(count-4)/count)


def test_gui_shares_command(tmp_path):
    from components.ui.opensees_studio_run_all import detail480_command
    assert detail480_command(tmp_path)[-4:] == ["-m", s.__name__, str(tmp_path), "--open"]


def test_mesh_points_are_bound_by_identity():
    from components.nbc105.linear_foundation_combinations import check_mesh_exclusions
    for count in (0, 8, 44, 75):
        mesh = set(range(100, 100+count))
        source = {str(n): [] for n in mesh | {1}}
        check_mesh_exclusions(source, [1], list(mesh), mesh, mesh | {1}, [1])
    with pytest.raises(ValueError):
        check_mesh_exclusions(["1", "2"], [1], [3], {2, 3}, [1, 2, 3], [1])
    with pytest.raises(ValueError):
        check_mesh_exclusions(["1", "2"], [1], [2], {2}, [1, 2], [1, 2])
