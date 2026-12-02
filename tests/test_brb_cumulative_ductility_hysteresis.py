"""Guerrero Bobadilla (2025) Eq. (5) cumulative ductility against a hand-integrated loop."""
import unittest

from components.sections.devices import (
    brb_cumulative_ductility_from_hysteresis,
    brb_cumulative_plastic_ductility,
)


class BrbCumulativeDuctilityTests(unittest.TestCase):
    PY = 200.0   # kN
    UY = 0.0029  # m

    def _epp_path(self, d_over_uy):
        """Elastic-perfectly-plastic path 0 -> +d -> (elastic unload, then plastic) -> -d."""
        py, uy, d = self.PY, self.UY, d_over_uy * self.UY
        disp = [0.0, uy, d, d - 2 * uy, -d]
        force = [0.0, py, py, -py, -py]
        return force, disp

    def test_matches_hand_integral(self):
        # work = Py*uy*(0.5 + (d-1) + 0 + (2d-2)) = Py*uy*(3d - 2.5) with d in uy units
        force, disp = self._epp_path(5.0)
        self.assertAlmostEqual(
            brb_cumulative_ductility_from_hysteresis(force, disp, self.PY, self.UY), 12.5, places=9)

    def test_scales_with_amplitude(self):
        f1, d1 = self._epp_path(5.0)
        f2, d2 = self._epp_path(10.0)
        self.assertAlmostEqual(
            brb_cumulative_ductility_from_hysteresis(f2, d2, self.PY, self.UY), 27.5, places=9)
        self.assertGreater(
            brb_cumulative_ductility_from_hysteresis(f2, d2, self.PY, self.UY),
            brb_cumulative_ductility_from_hysteresis(f1, d1, self.PY, self.UY))

    def test_differs_from_plastic_travel_definition(self):
        # Same path, plastic travel is a different measure; they must not be conflated.
        force, disp = self._epp_path(5.0)
        work_based = brb_cumulative_ductility_from_hysteresis(force, disp, self.PY, self.UY)
        plastic = [0.0, 0.0, 4 * self.UY, 4 * self.UY, -4 * self.UY]
        travel = brb_cumulative_plastic_ductility(plastic, self.UY)
        self.assertNotAlmostEqual(work_based, travel, places=3)

    def test_rejects_bad_input(self):
        with self.assertRaises(ValueError):
            brb_cumulative_ductility_from_hysteresis([0, 1], [0], 1.0, 1.0)
        with self.assertRaises(ValueError):
            brb_cumulative_ductility_from_hysteresis([0, 1], [0, 1], 0.0, 1.0)
        with self.assertRaises(ValueError):
            brb_cumulative_ductility_from_hysteresis([0, float("nan")], [0, 1], 1.0, 1.0)


if __name__ == "__main__":
    unittest.main()
