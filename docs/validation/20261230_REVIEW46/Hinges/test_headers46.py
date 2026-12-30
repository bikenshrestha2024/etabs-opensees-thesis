"""Small independent checks for the completed M5 header postprocessor."""
import math
import unittest

from headers46 import candidate, diagonals, np


class HeaderTests(unittest.TestCase):
    def test_faces_and_reversals(self):
        v = np.array([-80, 80, 80, -80], float)
        m = np.array([30, -30, 30, -30], float)
        n = np.array([20, -20, 20, -20], float)
        nominal, equivalent, ratio = diagonals(v, n, m, 12, 36, 30, length=3)
        area = 12 * math.pi * 18**2
        self.assertAlmostEqual(nominal, .55 * area)
        np.testing.assert_allclose(equivalent, 100.)
        np.testing.assert_allclose(ratio, (200 + 40 / math.sqrt(3)) / (.87 * 1.1 * area))

    def test_bound_is_not_a_sample(self):
        v = np.array([1500, 0, 0])
        m = np.array([0, -750, 0])
        n = np.array([0, 0, -950])
        sampled = diagonals(v, n, m, 12, 36, 26)[2]
        conservative = diagonals(1500, 950, 750, 12, 36, 26)[2]
        self.assertGreater(conservative, sampled.max())

    def test_nominal_and_design_are_separate(self):
        vn = diagonals(0., 0., 0., 14, 36, 31)[0]
        self.assertAlmostEqual(diagonals(vn, 0., 0., 14, 36, 31)[2], 1 / .87)
        self.assertAlmostEqual(diagonals(vn * .87, 0., 0., 14, 36, 31)[2], 1.)

    def test_candidate_bands_and_openings(self):
        for floor in range(1, 26):
            w, h, bars, db, angle, clearance = candidate(floor)
            self.assertEqual(w, 700 if floor <= 13 else 650)
            self.assertEqual(h + clearance, 3800 if floor in (13, 25) else 4000)
            self.assertGreaterEqual(clearance, 2100)
            self.assertEqual((bars, db, angle), (14, 36, 31) if floor <= 12 else (12, 36, 26))


if __name__ == "__main__":
    unittest.main()
