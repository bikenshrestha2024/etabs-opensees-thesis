"""Independent limits and cage geometry tests for Size480."""
import numpy as np
import pytest
from components.nbc105 import size480_cages as c


def test_half_limit_any_tension():
    assert c.limit(-.1) == 2
    assert c.limit(0) == 4
    assert c.limit(None) == 2


def test_development_and_lap():
    assert c.ld(36) == 1296
    assert c.ld(25, diagonal=True) == 1350
    assert c.splice(2800, 1028, 32, 16, 100, True)["window_mm"] == 0
    assert c.splice(4900, 921.5, 25, 16, 100, False)["one_group"]
    assert not c.splice(4900, 921.5, 25, 16, 100, False)["two_groups"]


def test_bend():
    p = c.hook(525, 53.5, False)
    assert np.allclose(p[-1], [525, 53.5+112.5+300])
    assert np.allclose(c.hook(525, 53.5, True)[:, 1], 1000-p[:, 1])
    assert np.all(np.diff(p[:, 0]) >= 0)
    with pytest.raises(ValueError):
        c.hook(380, 53.5, True)


def test_staggered_paths_include_straight_and_curved_interference():
    a = [np.array([[0,0,0],[100,0,0]])]
    b = [np.array([[40,-100,0],[40,100,0]])]
    assert c.cross_gap(a,b) == pytest.approx(-25)
    assert c.cross_gap(a,[b[0]+[0,0,25]]) == pytest.approx(0)
    assert c.cross_gap(a,[]) is None


def test_column_positions_preserve_count_symmetry_and_routes():
    for size,dia,n,bundle in [(1100,32,8,2),(1250,36,12,1),(1100,36,11,1),(1250,32,10,2)]:
        x = c.centres(size,dia,n,bundle)
        assert len(x)==n and np.allclose(x,-np.array(x)[::-1])
        radius = dia*bundle/2+12.5
        lanes = c.windows(6,tuple((v-radius,v+radius) for v in x))
        assert min(abs(y-v) for y in lanes for v in x) >= radius
        assert min(np.diff(lanes)) >= 50
        assert min(np.diff(x)) >= dia*bundle+40


def test_uls_with_any_tension_still_uses_half():
    from types import SimpleNamespace
    v = np.zeros((5,1,2,6))
    v[1,0,0,1] = 2100
    v[2,0,0,0] = 200
    a = SimpleNamespace(walls=[dict(kind="PIER",member="P")],
                        wall_g=v,wall_e=0*v,
                        names=["ULS_GRAVITY","ESM_ULS_A","ESM_SLS_A","MRSM_ULS_A","MRSM_SLS_A"])
    w = dict(pier="P",thickness_mm=600,length_mm=2000,fck_MPa=45,N_min_kN=-200,V_kN=2100,
             is_shear_use=2100/1920,reference_flags="flag",z_m=0)
    result = c.shear("M1",dict(walls=[w]),a)[0]
    assert result["ULS_exceeds"] and result["ULS_only_trigger_use"] < 1
    w["V_kN"] = 2200
    with pytest.raises(ValueError):
        c.shear("M1",dict(walls=[w]),a)


def test_command_and_starter(tmp_path):
    from components.ui.opensees_studio_run_all import cages480_command
    assert cages480_command(tmp_path)[-4:] == ["-m",c.__name__,str(tmp_path),"--open"]
    f = c.foundation("M3","Column","985",36,1)
    assert f["minimum_depth_mm"] == 1475
    assert f["yielding_sensitivity_mm"] == 1799


def test_a_third_bar_in_each_corner_is_drawn_and_counted():
    from components.nbc105 import rc_section_design as rc
    pairs, triple = rc.Cage(8, 36., 2), rc.Cage(8, 36., 2, 1)
    assert (triple.count, len(c.cage_points(1250., triple))) == (60, len(c.cage_points(1250., pairs)) + 4)
    extra = [q for q in c.cage_points(1250., triple) if q not in c.cage_points(1250., pairs)]
    a = 625 - 56 - 18
    for x, y, radius in extra:
        assert abs(x) == abs(y) < a and radius == 18
        # The third bar touches both bars of the pair, whose centres lie 18 mm on either side of (a, a) across the diagonal.
        assert np.hypot(np.hypot(a - abs(x), a - abs(y)), 18) == pytest.approx(36)
    # Each face row gains two bars, near the outer row.
    extra_area = sum(v for _, v in c.cage_layers(1250., triple)) - sum(v for _, v in c.cage_layers(1250., pairs))
    assert extra_area == pytest.approx(4 * rc.bar_area(36))
