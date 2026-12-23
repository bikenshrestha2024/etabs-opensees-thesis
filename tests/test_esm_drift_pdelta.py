"""Hand-checked storey drift, P-Delta labels and entered site values."""
import numpy as np
import pytest

from components.nbc105 import esm_drift_pdelta as drift
from components.nbc105.linear_combination_schedule import FOUNDATION_STATES
from components.nbc105.linear_foundation_combinations import entered_site

SITE = dict(soil="c", Z="0.35", I=1, rmu=3.5, omegau=1.4, omegas=1.2)
GROUPS = [dict(master_xyz=[0., 0., 3.]), dict(master_xyz=[0., 0., 6.])]
CORNERS = [dict(x=np.array([-5., 5.]), y=np.array([-4., 4.]), x_below=np.array([-5., 5.]), y_below=np.array([-4., 4.]))] * 2


def test_edge_drift_adds_floor_rotation():
    # Storey 2 moves 6 mm in X and twists 0.001 rad more than storey 1.
    result = drift.edge_drifts([[.003, 0, 0], [.009, 0, .001]], CORNERS, [3., 3.])
    assert result[0, 0] == pytest.approx([.001, .001])
    assert result[1, 0] == pytest.approx([(.006 + .004) / 3, (.006 - .004) / 3])
    assert result[1, 1] == pytest.approx([-.005 / 3, .005 / 3])


def test_stability_coefficient_is_p_delta_over_v_h():
    assert drift.stability_coefficient(1000., .01, 100., 4.) == pytest.approx(.025)
    with pytest.raises(ValueError, match="nonzero"):
        drift.stability_coefficient(1000., .01, 0., 4.)


@pytest.mark.parametrize("state,factor", [("ULS", 3.5), ("SLS", 1.0)])
def test_rmu_enters_uls_drift_only(state, factor):
    rows = [dict(case="A", Ex_factor=1, Ey_factor=0)]
    base = dict(shear=np.array([[200., 0.], [100., 0.]]), overturning=dict(X=10., Y=1.))
    solved = {("A", "FIRST_ORDER"): dict(base, u=np.array([[.003, 0, 0], [.006, 0, 0]])),
              ("A", "P_DELTA"): dict(base, u=np.array([[.0033, 0, 0], [.0063, 0, 0]]), overturning=dict(X=11., Y=1.))}
    table, summary, factors = drift.evaluate(rows, solved, groups=GROUPS, corners=CORNERS,
                                             gravity_above={"A": [2000., 1000.]}, base_z=0., r_mu=3.5, limit_state=state)
    assert set(summary) == {"X"} and summary["X"]["storey"] == 1
    assert table[-1]["master_pdelta_mm"] == pytest.approx(6.3)
    assert table[-1]["master_first_mm"] == pytest.approx(6.)
    assert table[-1]["base_overturning_abs_kNm"] == 11.
    assert table[-1]["master_rz_rad"] == 0.
    assert summary["X"]["design_drift"] == pytest.approx(.0011 * factor * factors["kd"])
    assert summary["X"]["pdelta_ratio_at_worst_storey"] == pytest.approx(1.1)
    assert summary["X"]["overturning_ratio_max"] == pytest.approx(1.1)
    assert table[0]["theta"] == pytest.approx(2000 * .0033 / (200 * 3))
    assert summary["X"]["limit"] == (.025 if state == "ULS" else .006)


def test_entered_site_values_are_checked():
    site, areas = entered_site(dict(SITE, aw_x_m2=2, aw_y_m2=""))
    assert site["soil"] == "C" and site["Z"] == .35 and areas == {"X": 2.}
    for bad in (dict(SITE, soil="E"), dict(SITE, I=-1), dict(SITE, city="x"), {"Z": .35}):
        with pytest.raises(ValueError):
            entered_site(bad)


def test_each_limit_state_is_published_apart():
    assert set(FOUNDATION_STATES) == {"ULS", "SLS"} and len(set(FOUNDATION_STATES.values())) == 2
