"""Small independent checks of local stress integration and strain-path accounting."""

import unittest

from tools.kobe_recovery.m6_layer_replay import geometry, integrate, loops, work


class ReplayTests(unittest.TestCase):
    def test_panel_orientation_and_constant_stress_projection(self):
        coords = [(18, 11, 5), (18, 13, 5), (18, 13, 6), (18, 11, 6)]
        panel = geometry([1, 2, 3, 4], coords, 0.4)
        forces = integrate(panel, [(10, 20, 30)] * 4)
        # Node 3, global Y = (10 × 1 + 30 × 2) × 0.4/2. Z swaps normal and shear.
        self.assertAlmostEqual(forces[2][0], 14)
        self.assertAlmostEqual(forces[2][1], 14)
        self.assertAlmostEqual(forces[0][1], -14)
        with self.assertRaises(ValueError):
            geometry([1, 2, 3, 4], coords[::-1], 0.4)

    def test_fourth_point_and_engineering_shear_sign(self):
        panel = geometry([1, 2, 3, 4], [(0, 0, 0), (0, 1, 0), (0, 1, 1), (0, 0, 1)], 1)
        out = integrate(panel, [(0, 0, 0)] * 3 + [(0, 0, 8)])
        self.assertAlmostEqual(out[2][0], 1 - 1 / 3**0.5)
        self.assertAlmostEqual(out[0][1], -(1 - 1 / 3**0.5))
        self.assertAlmostEqual(sum(p[0] for p in out), 0)
        self.assertEqual(work([(0, 0, 0), (0, 0, 0.25)], [(0, 0, 2), (0, 0, 6)]), 1)

    def test_complete_shear_loop_only(self):
        # Crossing down, then up, then down. Vertical closure at gamma zero has no work.
        t = [0, 1, 2, 3, 4, 5]
        result = loops(t, [1, -1, -1, 1, 1, -1], [-1, -1, 1, 1, -1, -1])
        self.assertEqual(result, [(0.5, 4.5, 4.0)])

    def test_local_y_normal_stress_has_only_a_global_z_component(self):
        panel = geometry(
            [1, 2, 3, 4], [(18, 1, 0), (18, 3, 0), (18, 3, 1), (18, 1, 1)], 0.4
        )
        forces = integrate(panel, [(0, -50, 0)] * 4)
        self.assertEqual([f[0] for f in forces], [0.0] * 4)
        for force, expected in zip(forces, (20, 20, -20, -20), strict=True):
            self.assertAlmostEqual(force[1], expected)
