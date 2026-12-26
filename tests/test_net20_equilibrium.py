"""Signed force checks. [REF docs/validation/NET20_EQUILIBRIUM.md]"""

import numpy as np

from components.nbc105 import net20_equilibrium as eq


def test_diaphragm_offset_only_condenses_in_plane():
    residual = np.array(
        [[2.0, -3.0, 0.0, 0.0, 0.0, 14.0], [-2.0, 3.0, 7.0, 8.0, 9.0, -22.0]]
    )
    xyz = np.array([[1.0, 2.0, 5.0], [3.0, 3.0, 5.0]])
    eq._condense(residual, xyz, [(0, np.array([1]))])
    np.testing.assert_allclose(residual, [[0.0] * 6, [0.0, 0.0, 7.0, 8.0, 9.0, 0.0]])


def test_pdelta_increment_balances_origin_change():
    # Axial +100 kN, length 2 m, 20 mm Y translation, +1 kN shear.
    end = np.array(
        [[[-100.0, -1.0, 0.0, 0.0, 0.0, 0.0], [100.0, 1.0, 0.0, 0.0, 0.0, 0.0]]]
    )
    x = np.array([[[0.0, 0.0, 0.0], [2.0, 0.0, 0.0]]])
    u = np.array([[[0.0, 0.0, 0.0], [0.0, 0.02, 0.0]]])
    assert eq._intrinsic(end, x)[0, 5] == 2.0
    np.testing.assert_allclose(eq._intrinsic(end, x, u), 0.0)


def test_shared_node_includes_every_branch_and_load():
    mapped = eq._sum(
        np.array([1, 1, 1, 2]),
        np.array(
            [
                [0, 0, 168, -202, 0, 0],
                [0, 0, 132, 202, 0, 0],
                [0, 0, -351, 0, 0, 0],
                [0, 0, 351, 0, 0, 0],
            ]
        ),
        3,
    )
    assert mapped[1].tolist() == [0, 0, -51, 0, 0, 0]
    assert mapped[2, 2] == 351


def test_negative_y_with_negative_eccentricity():
    inputs = {
        "weights": [3.0, 2.0],
        "z": [1.0, 2.0],
        "width": [18.0, 36.0],
        "masters": [1, 2],
    }
    applied = np.zeros((3, 6))
    eq._lateral(applied, inputs, {"esm_kN": 100.0, "period_s": 0.5}, "Y", -1.5, -1)
    np.testing.assert_allclose(applied[:, 1].sum(), -150.0)
    np.testing.assert_allclose(applied[:, 5].sum(), 270.0)


def test_mitc4_edge_terms_distinguish_bending_and_shear():
    shear, bending = eq._panel(1.5, 1.5, 67_082_040.0, 0.2, 0.07)
    u = np.zeros((4, 3))
    # Rigid tilt about X. Both energy gradients must vanish.
    u[2:, 0] = 1.5
    u[:, 1] = 1.0
    for matrix in (shear, bending):
        np.testing.assert_allclose(matrix @ u.ravel(), 0.0, atol=1.0e-9)
    # Independent transverse deflection gradient, with zero rotations.
    u[:, 1] = 0.0
    np.testing.assert_allclose(bending @ u.ravel(), 0.0)
    upward = (shear @ u.ravel()).reshape(4, 3)[2:, 0].sum()
    expected = (5.0 / 6.0) * 67_082_040.0 * 0.07 / 2.4 * 1.5
    np.testing.assert_allclose(upward, expected)


def test_mitc4_pure_quadratic_bending_has_no_edge_shear():
    ks, kb = eq._panel(0.5, 1.5, 67_082_040.0, 0.2, 0.07)
    y = np.array([0.0, 0.0, 1.5, 1.5])
    u = np.column_stack([0.5 * y**2, y, np.zeros(4)]).ravel()
    np.testing.assert_allclose(ks @ u, 0.0, atol=1.0e-9)
    assert u @ kb @ u > 0.0


def test_edge_terms_recover_assembled_shear_moments_in_both_panels():
    # Two panel strips, each spanning the four Y segments of each target beam.
    rows, beams = [], {"287": [], "331": []}
    xyz = np.zeros((30, 3))
    for n in range(30):
        xyz[n] = [1.5 * (n % 3), 1.5 * ((n // 3) % 5), 4.0 * (n // 15)]
    for k, beam in enumerate(beams):
        for station in range(4):
            n = 15 * k + 3 * station + 1
            beams[beam].append((1.5 * station, n, n + 3))
            rows.extend([[n - 1, n, n + 2, n + 3], [n, n + 1, n + 3, n + 4]])
    conn = np.arange(30)
    ks, kb = eq._panel(1.5, 1.5, 67_082_040.0, 0.2, 0.07)
    panels = [("gravity", np.array(rows), (ks, kb))]
    disp = np.random.default_rng(1).normal(size=(30, 6)) / 1000.0
    end = np.zeros_like(disp)
    coeffs = list(eq._edge_terms(panels, beams, xyz, conn))
    edges = list(eq._edges("M1", "gravity", coeffs, end, disp, conn))
    paths = list(eq._paths(edges))
    expected, _, _ = eq._resolve_panels(panels, "gravity", conn, disp, end)
    moments = np.zeros(30)
    for path in paths:
        assert path["adjacent_panels"] == 2
        assert path["slab_fraction"] == ""
        for label in ("i", "j"):
            moments[path[label]] -= 0.75 * path["aligned_slab_j_kN"]
    np.testing.assert_allclose(moments[1::3], expected[1::3, 1])
