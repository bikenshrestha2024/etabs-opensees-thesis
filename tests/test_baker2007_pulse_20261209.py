"""Baker 2007 (L164) pulse classification: printed coefficients and criteria; classifier helpers.
SOURCE_CHECKED only. The wavelet extraction itself is NOT implemented here (no wavelet library, no records to validate against)."""
import math
import unittest

from components.sections import verified_source_values as v
from components.sections import modelling_validation_literature as ml


class PrintedValues(unittest.TestCase):
    def test_logistic_coefficients_eq3(self):
        self.assertEqual((v.value("baker2007.logit.c0"), v.value("baker2007.logit.c_pgv"), v.value("baker2007.logit.c_energy")), (-23.3, 14.6, 20.5))

    def test_thresholds_and_screens(self):
        self.assertEqual(v.value("baker2007.pulse_threshold"), 0.85)
        self.assertEqual(v.value("baker2007.nonpulse_threshold"), 0.15)
        self.assertAlmostEqual(v.value("baker2007.pgv_min"), 0.30)            # 30 cm/s in m/s
        self.assertEqual(v.value("baker2007.early.t_orig_pct"), 0.20)
        self.assertEqual(v.value("baker2007.early.t_pulse_pct"), 0.10)

    def test_training_and_result_counts(self):
        self.assertEqual(v.value("baker2007.training.records"), 398)
        self.assertEqual(v.value("baker2007.training.pulse") + v.value("baker2007.training.nonpulse") + v.value("baker2007.training.ambiguous"), 398)
        self.assertEqual(v.value("baker2007.nga.pulses_found"), 91)
        self.assertAlmostEqual(v.value("baker2007.agreement") + v.value("baker2007.ambiguous_share") + v.value("baker2007.misclassified"), 1.0)

    def test_period_regression_eq5(self):
        self.assertEqual((v.value("baker2007.tp.c0"), v.value("baker2007.tp.c_mw"), v.value("baker2007.tp.sigma_ln")), (-5.78, 1.02, 0.55))


class Classifier(unittest.TestCase):
    def test_indicator_limits(self):
        self.assertGreater(ml.baker2007_pulse_indicator(0.3, 0.2), 0.999)   # most of the record is the pulse
        self.assertLess(ml.baker2007_pulse_indicator(1.0, 1.0), 0.001)      # pulse is a minor feature
        mid = ml.baker2007_pulse_indicator(0.7, 0.5)
        self.assertTrue(0.0 < mid < 1.0)
        self.assertAlmostEqual(ml.baker2007_pulse_indicator(1.0, (23.3 - 14.6) / 20.5), 0.5)   # exponent zero

    def test_indicator_rejects_bad_ratios(self):
        for bad in ((-0.1, 0.5), (0.5, 1.2), (float("nan"), 0.5)):
            with self.assertRaises(ValueError):
                ml.baker2007_pulse_indicator(*bad)

    def test_class_bands(self):
        self.assertEqual(ml.baker2007_pulse_class(0.9), "pulse-like")
        self.assertEqual(ml.baker2007_pulse_class(0.85), "ambiguous")   # strictly above 0.85 is a pulse
        self.assertEqual(ml.baker2007_pulse_class(0.5), "ambiguous")
        self.assertEqual(ml.baker2007_pulse_class(0.15), "ambiguous")   # strictly below 0.15 is non-pulse
        self.assertEqual(ml.baker2007_pulse_class(0.1), "non-pulse-like")

    def test_directivity_pulse_needs_all_three_criteria(self):
        ok = dict(indicator=0.95, t20_orig_s=4.0, t10_pulse_s=3.0, pgv_m_s=0.5)
        self.assertTrue(ml.baker2007_directivity_pulse(**ok))
        self.assertFalse(ml.baker2007_directivity_pulse(**{**ok, "indicator": 0.8}))
        self.assertFalse(ml.baker2007_directivity_pulse(**{**ok, "t20_orig_s": 2.0}))      # late-arriving pulse
        self.assertFalse(ml.baker2007_directivity_pulse(**{**ok, "pgv_m_s": 0.2}))          # below 30 cm/s

    def test_expected_pulse_period(self):
        self.assertAlmostEqual(ml.baker2007_expected_pulse_period_s(7.0), math.exp(-5.78 + 1.02 * 7.0))
        self.assertAlmostEqual(ml.baker2007_expected_pulse_period_s(7.8, n_sigma=1), math.exp(-5.78 + 1.02 * 7.8 + 0.55))
        self.assertLess(ml.baker2007_expected_pulse_period_s(6.0), ml.baker2007_expected_pulse_period_s(7.0))


if __name__ == "__main__":
    unittest.main()
