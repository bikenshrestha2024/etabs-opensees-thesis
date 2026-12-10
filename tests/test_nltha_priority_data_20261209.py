"""NLTHA minimum-data survey (2026-12-09): damping, anchor modes, record count, slab stiffness and integration values the deeper read of L150, L152-L155 and L139 supports.

Reference only; ties literature values to the repo's existing default and changes no model default.
"""
import unittest

from components.nonlinear_time_history import damping_regions as dr
from components.sections import modelling_validation_literature as ml
from components.sections import verified_source_values as v


class DampingSurvey(unittest.TestCase):
    def test_repo_default_matches_three_tall_building_papers(self):
        d = dr.DEFAULT_INHERENT_DAMPING_RATIO
        for k in ("budak2022.damping.target", "sun2023.damping.target", "zapata2025.damping.target"):
            self.assertEqual(v.value(k), d, k)

    def test_deng_is_higher_and_tsai_post_simulation_lower(self):
        self.assertGreater(v.value("deng2026.damping.target"), dr.DEFAULT_INHERENT_DAMPING_RATIO)
        self.assertLess(v.value("tsai2025.damping.post_sim"), v.value("tsai2025.damping.pre_sim"))
        self.assertLessEqual(v.value("deng2026.damping.target"), 0.05)

    def test_survey_structure(self):
        rows = ml.damping_survey()
        self.assertEqual({r["source"] for r in rows}, {"L150", "L139", "L153", "L154", "L152"})
        for r in rows:
            self.assertTrue(0.0 < r["ratio"] <= 0.05)
        by = {r["source"]: r for r in rows}
        self.assertEqual(by["L150"]["modes"], (1, 9))
        self.assertEqual(by["L139"]["modes"], (1, 5))
        self.assertEqual(by["L153"]["modes"], (1, 3))
        self.assertEqual(by["L150"]["stiffness_basis"], "tangent")
        self.assertEqual(by["L153"]["stiffness_basis"], "initial")

    def test_survey_basis_conflict_flagged(self):
        self.assertTrue(v.get("zapata2025.damping.basis_vs_sun").meaning.startswith("DOCUMENTED_DISCREPANCY"))
        self.assertTrue(ml.damping_basis_conflict())

    def test_repo_uses_committed_stiffness_form(self):
        import inspect
        src = inspect.getsource(dr.apply_structural_rayleigh)
        self.assertIn("betaKcomm", src)


class IntegrationAndRecords(unittest.TestCase):
    def test_newmark_average_acceleration(self):
        b, g = v.value("zapata2025.newmark.beta"), v.value("zapata2025.newmark.gamma")
        self.assertEqual((b, g), (0.25, 0.5))
        self.assertAlmostEqual(b, (g + 0.5) ** 2 / 4.0, places=12)  # unconditionally stable pair

    def test_budak_record_set(self):
        self.assertEqual(v.value("budak2022.records.pairs"), 18.0)
        self.assertGreater(v.value("budak2022.records.pairs"), v.value("pant2016.records.min"))

    def test_gravity_basis_difference_documented(self):
        self.assertEqual(v.value("zapata2025.gravity.live_factor"), 0.25)
        self.assertTrue(v.get("zapata2025.gravity.vs_thesis").meaning.startswith("DOCUMENTED_DISCREPANCY"))


class SlabStiffness(unittest.TestCase):
    def test_slab_cracked_fractions_ordered(self):
        f = ml.zapata2025_slab_inertia_fractions()
        self.assertEqual(sorted(f), f)
        self.assertEqual(f[0], 0.10)
        self.assertEqual(f[-1], 1.0)
        self.assertIn(0.5, f)


class BarFractureOptional(unittest.TestCase):
    def test_psi_range_and_gauge_length(self):
        self.assertEqual(v.value("navarro2024.psi.min"), 0.17)
        self.assertEqual(v.value("navarro2024.psi.max"), 1.79)
        self.assertAlmostEqual(v.value("navarro2024.gauge_length"), 0.2032, places=9)
        self.assertEqual(v.get("navarro2024.gauge_length").unit, "m")

    def test_spread_means_no_single_default(self):
        self.assertGreater(v.value("navarro2024.psi.max") / v.value("navarro2024.psi.min"), 5.0)


if __name__ == "__main__":
    unittest.main()
