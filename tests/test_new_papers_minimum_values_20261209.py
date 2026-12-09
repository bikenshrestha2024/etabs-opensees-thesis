"""Values printed in L140 (Odabasi 2021) and L145 (Donaire-Avila 2026) that bear on the minimum NLTHA inputs.

Reference only; no model default is changed. The L140 live-load share is a documented discrepancy with the thesis gravity case.
"""
import unittest

from components.nonlinear_time_history import damping_regions as dr
from components.sections import verified_source_values as v


class Odabasi2021(unittest.TestCase):
    def test_damping_pair(self):
        self.assertEqual(v.value("odabasi2021.damping.modal"), 0.025)
        self.assertEqual(v.value("odabasi2021.damping.rayleigh"), 0.0025)
        self.assertEqual(v.value("odabasi2021.damping.modal"), dr.DEFAULT_INHERENT_DAMPING_RATIO)

    def test_force_based_five_points(self):
        self.assertEqual(v.value("odabasi2021.ip.count"), 5.0)
        self.assertEqual(v.value("odabasi2021.ip.beam_nonlinear"), 2.0)

    def test_live_load_discrepancy_flagged(self):
        e = v.get("odabasi2021.mass.live_share")
        self.assertEqual(e.value, 0.25)
        self.assertTrue(e.meaning.startswith("DOCUMENTED_DISCREPANCY"))


class Donaire2026(unittest.TestCase):
    def test_damping_and_solver(self):
        self.assertEqual(v.value("donaire2026.damping.total"), 0.05)
        self.assertEqual(v.value("donaire2026.damping.inherent"), 0.02)
        self.assertEqual(v.value("donaire2026.solver.tol"), 1e-5)

    def test_materials(self):
        self.assertEqual(v.value("donaire2026.fck"), 25.0)
        self.assertEqual(v.value("donaire2026.fyk"), 500.0)
        self.assertEqual(v.value("donaire2026.fym_factor"), 1.15)

    def test_cracked_stiffness_ratio_derived(self):
        e = v.get("donaire2026.stiffness.cracked_ratio")
        self.assertAlmostEqual(e.value, (1.25 / 1.53) ** 2, places=6)
        self.assertTrue(e.meaning.startswith("DERIVED_FROM_PUBLISHED"))


if __name__ == "__main__":
    unittest.main()
