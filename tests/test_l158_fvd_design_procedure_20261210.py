"""L158 De Domenico and Hajirasouliha 2021: the printed FVD design-procedure values and the Eq. 16 damping update. Reference only.

L158 uses 3-, 7- and 12-storey steel frames and an EC8 spectrum, so none of this is a thesis default.
"""
import math
import unittest

from components.sections import modelling_validation_literature as ml
from components.sections import verified_source_values as v


class PrintedDesignValues(unittest.TestCase):
    def test_values(self):
        self.assertEqual(v.value("l158.design.alpha"), 0.3)
        self.assertAlmostEqual(v.value("l158.design.drift_target.DBE"), 0.015)
        self.assertAlmostEqual(v.value("l158.design.drift_target.MCE"), 0.020)
        self.assertEqual(v.value("l158.update.gamma"), 2.0)
        self.assertEqual(v.value("l158.update.gamma_range_min"), 1.0)
        self.assertEqual(v.value("l158.update.gamma_not_above"), 4.0)
        self.assertEqual(v.value("l158.update.iterations_min"), 10.0)
        self.assertEqual(v.value("l158.update.iterations_max"), 15.0)
        self.assertAlmostEqual(v.value("l158.brace.u_tot", "mm"), 10.8)
        self.assertAlmostEqual(v.value("l158.market.stroke_max", "mm"), 900.0)
        self.assertAlmostEqual(v.value("l158.result.added_damping_ratio"), 0.15)

    def test_source_and_page(self):
        for k in ("l158.design.alpha", "l158.update.gamma", "l158.brace.u_tot"):
            self.assertEqual(v.get(k).source, "L158")
            self.assertIn("5", v.get(k).locator)

    def test_alpha_matches_altieri_bracket_in_this_repo(self):
        self.assertTrue(ml.alpha_in_fvd_bracket(v.value("l158.design.alpha")))


class Eq16Update(unittest.TestCase):
    def test_on_target_storeys_keep_cd(self):
        r = ml.l158_cd_update([100.0, 200.0], [0.015, 0.015], 0.015)
        self.assertEqual(r["cd"], [100.0, 200.0])

    def test_gamma_two_squares_the_drift_ratio(self):
        r = ml.l158_cd_update([100.0], [0.0165], 0.015)
        self.assertAlmostEqual(r["cd"][0], 100.0 * 1.1 ** 2, places=9)

    def test_low_drift_storey_loses_damping(self):
        r = ml.l158_cd_update([100.0], [0.0075], 0.015)
        self.assertAlmostEqual(r["cd"][0], 25.0, places=9)

    def test_default_gamma_is_registered_value(self):
        self.assertEqual(ml.l158_cd_update([1.0], [0.015], 0.015)["gamma"], 2.0)

    def test_large_gamma_is_flagged_not_blocked(self):
        r = ml.l158_cd_update([1.0], [0.016], 0.015, gamma=5.0)
        self.assertTrue(any("not recommended" in n for n in r["notes"]))

    def test_cov_of_uniform_drifts_is_zero(self):
        self.assertEqual(ml.l158_drift_cov([0.01, 0.01, 0.01]), 0.0)

    def test_cov_value(self):
        self.assertAlmostEqual(ml.l158_drift_cov([1.0, 3.0]), 0.5, places=12)  # population std 1, mean 2

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            ml.l158_cd_update([1.0, 2.0], [0.01], 0.015)
        with self.assertRaises(ValueError):
            ml.l158_cd_update([-1.0], [0.01], 0.015)
        with self.assertRaises(ValueError):
            ml.l158_cd_update([1.0], [0.01], 0.0)
        with self.assertRaises(ValueError):
            ml.l158_cd_update([1.0], [0.01], 0.015, gamma=0.0)


if __name__ == "__main__":
    unittest.main()
