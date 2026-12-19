"""Clock and mass tests for the standalone Newmark pier diagnostic."""

import unittest

from tools.kobe_recovery.m6_pier_dynamic import grid, wall_masses


class TestPierDynamic(unittest.TestCase):
    def test_regular_clock_discards_extra_state_without_moving_grid(self):
        samples = [[0, 0, 0, 0], [0.005, 9, 8, 7], [0.01, 1, 2, 3], [0.02, 4, 5, 6]]
        values = grid(samples, 0.02)
        self.assertEqual(values[:, 1].tolist(), [0, 1, 4])
        for broken in (samples[:2] + samples[3:], samples[:-1], samples[::-1]):
            with self.assertRaises(ValueError):
                grid(broken, 0.02)

    def test_wall_only_mass_ignores_other_panel(self):
        panels = [{"object": "15", "area": 2, "properties": {"thickness": 0.5, "weight": 24}}]
        ledger = [
            {"source": "AREA:15", "node": i, "pattern": "Self Weight", "downward_kN": 6.0} for i in range(4)
        ]
        extra = {**ledger[0], "source": "AREA:25"}
        masses = wall_masses(panels, [*ledger, extra])
        self.assertAlmostEqual(sum(masses.values()) * 9.81, 24)
        with self.assertRaises(ValueError):
            wall_masses(panels, ledger[1:])
