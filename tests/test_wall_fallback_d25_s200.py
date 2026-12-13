"""[REF components/sections/definitions.py WALL_FALLBACK_D25_S200_LAYOUT (user instruction 2026-12-11)]"""
import math, unittest
from components.sections import definitions as d


class Fallback(unittest.TestCase):
    def test_rho_600mm_wall(self):
        r = d.wall_reinforcement_ratios(600.0, d.WALL_FALLBACK_D25_S200_LAYOUT)
        expected = 2 * math.pi * 25**2 / 4 / (200 * 600)
        self.assertAlmostEqual(r["rho_vertical"], expected)
        self.assertAlmostEqual(r["rho_horizontal"], expected)
        self.assertAlmostEqual(expected, 0.00818123, places=8)

    def test_default_layout_unchanged(self):
        r = d.wall_reinforcement_ratios(600.0)
        self.assertAlmostEqual(r["rho_vertical"], 0.005235987755982989)


if __name__ == "__main__":
    unittest.main()
