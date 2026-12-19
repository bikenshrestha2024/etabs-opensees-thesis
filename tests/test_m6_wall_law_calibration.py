"""Monotonic peak fit checks independent of native OpenSees."""

import math
import unittest

from tools.kobe_recovery.m6_wall_law_calibration import fit, verify_curve


class WallLawCalibrationTests(unittest.TestCase):
    def test_monotonic_fit_keeps_elastic_and_tensile_inputs(self):
        common = [33000000.0, 0.2, 2300.0]
        fc, ecc = 60.0, 0.009
        card = fit(common, fc, ecc)
        self.assertEqual(card[:3], common)
        f0, beta, ap, an, bn = card[3:]
        self.assertEqual((beta, ap, an), (0.6, 0.5, 2.0))
        self.assertLess(f0, 1000 * fc)
        y = math.sqrt(1 + (common[0] * ecc / f0 - 1) * (1 - beta))
        exponent = math.exp(bn * (1 - y))
        self.assertAlmostEqual(f0 * ((1 - an) * y + an * y * y * exponent), fc * 1000)
        self.assertAlmostEqual((1 - an) + an * y * (2 - bn * y) * exponent, 0.0)

    def test_unreachable_target_is_rejected(self):
        with self.assertRaises(ValueError):
            fit([33000000.0, 0.2, 2300.0], 60.0, 0.0001)

    def test_postpeak_rebound_is_rejected(self):
        points = [
            (0.002, 30.0),
            (0.004, 40.0),
            (0.006, 35.0),
            (0.008, 25.0),
            (0.010, 26.0),
        ]
        with self.assertRaises(ValueError):
            verify_curve(points, 2, 40.0, 0.004, 15000000.0)
