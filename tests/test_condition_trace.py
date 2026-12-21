"""Check static M6 diaphragm elimination. [REF condition_trace.py.md]"""

import numpy as np
import pytest
from scipy.sparse import csc_matrix, eye

from tools.kobe_recovery import condition_trace as ct


def test_mixed_master_and_internal_loads():
    # Deliberately unsymmetric to catch code silently replacing C by B.T.
    k = csc_matrix([[1200, -2, 5, 10], [4, 250, 6, 0], [-5, 5, 0.9, 2], [3, 2, -1, 10]])
    info, solve = ct.diaphragm_split(k, [3, 1])
    assert info["interior_count"] == info["retained_count"] == 2
    for rhs in np.eye(4):
        x = solve(rhs)
        np.testing.assert_allclose(k @ x, rhs, atol=1e-12)
        np.testing.assert_allclose(x, np.linalg.solve(k.toarray(), rhs), atol=1e-12)
    with pytest.raises(ValueError, match="right hand"):
        solve(np.ones(3))


def test_master_motion_with_stiff_internal_links():
    # Moving three floor coordinates together costs only the support spring.
    k = np.array([[2.0, -1, -1], [-1, 1, 0], [-1, 0, 1]]) * 1e6
    k[0, 0] += 1
    info, solve = ct.diaphragm_split(csc_matrix(k), [0])
    assert info["retained_condition_1"] == pytest.approx(1)
    assert info["interior_condition_1_lower"] == pytest.approx(1)
    assert np.linalg.cond(k, 1) > 1e6
    np.testing.assert_allclose(solve(np.array([1.0, 0, 0])), np.ones(3), atol=1e-8)


def test_bad_master_or_singular_block():
    for invalid in ([], [0, 0], [-1], [3], [0, 1, 2]):
        with pytest.raises(ValueError, match="retained"):
            ct.diaphragm_split(eye(3), invalid)
    for k, retained in [
        ([[1, 1], [1, 1]], [1]),
        ([[1, 0, 0], [0, 1, 1], [0, 1, 1]], [1, 2]),
    ]:
        with pytest.raises(ValueError, match="Schur"):
            ct.diaphragm_split(csc_matrix(k), retained)


def test_unit_tension_acts_at_eccentric_nodes_and_loads_uz_locally():
    master = {"x_m": 0, "y_m": 0, "role": "MASTER"}
    foot = {
        "role": "FLOOR_SLAVE",
        "x_m": 0,
        "y_m": 2,
        "FVD": "43",
        "retained": 3,
        "z_m": 0,
        "eq_UZ": 6,
    }
    nodes = {
        1: foot,
        2: dict(foot, x_m=3, z_m=4, retained=4, eq_UZ=7),
        3: dict(master, eq_UX=0, eq_UY=1, eq_RZ=2),
        4: dict(master, eq_UX=3, eq_UY=4, eq_RZ=5),
    }
    link = {"nodes": [1, 2], "tag": 43, "length_m": 5}
    f = ct.leg_load(nodes, link, 8)
    np.testing.assert_allclose(f, [0.6, 0, -1.2, -0.6, 0, 1.2, 0.8, -0.8])
    with pytest.raises(ValueError, match="geometry"):
        ct.leg_load(nodes, dict(link, length_m=3), 8)
    with pytest.raises(ValueError, match="attachment"):
        ct.leg_load(nodes, dict(link, tag=4), 8)


def test_balanced_relative_compliance():
    omega = np.array([2.0, 4.0])
    # Rigid translation followed by differential vertical movement.
    q = {
        4860: np.array([2.0, 1.0]),
        1204: np.array([2.0, -1.0]),
        1208: np.array([2.0, 1.0]),
    }
    np.testing.assert_allclose(ct.flexibility(q, omega), [0, 62.5])
    with pytest.raises(ValueError, match="Frequency"):
        ct.flexibility(q, np.array([0, 4]))


def test_recheck_cached_modes_and_reject_asymmetry():
    k = csc_matrix(np.diag([4.0, 9.0, 16.0, 25.0]))
    m = eye(4, format="csc")
    modes = ct.preload_modes(k, m, 2)
    np.testing.assert_allclose(modes["omega"], [2, 3])
    assert ct.preload_modes(k, m, 2, saved=modes)["relative_residual"] < 1e-10
    with pytest.raises(ValueError, match="Eigenpairs"):
        ct.preload_modes(k, m, 2, saved=dict(modes, phi=modes["phi"] * 2))
    with pytest.raises(ValueError, match="Asymmetric"):
        ct.preload_modes(csc_matrix([[1.0, 0.1], [0.0, 2.0]]), eye(2), 1)
