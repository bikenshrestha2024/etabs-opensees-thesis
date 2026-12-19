"""Check web-coupon sign conversion, compression fit and source card guards."""

import unittest
from unittest.mock import Mock

from tools.kobe_recovery.m6_web_law import Tension, fit_web


class WebLawTests(unittest.TestCase):
    def test_tension_reverses_displacements_and_signed_result_channels(self):
        api = Mock()
        api.nodeDisp.return_value = -0.000012
        api.eleForce.return_value = [-1.0, 2.0]
        api.eleResponse.return_value = [3.0, -4.0, 5.0]
        face = Tension(api)
        face.sp(2, 1, -1.0)
        api.sp.assert_called_once_with(2, 1, 1.0)
        self.assertAlmostEqual(face.nodeDisp(3, 2), 0.000012)
        self.assertEqual(face.eleForce(1), [1.0, -2.0])
        self.assertEqual(face.eleResponse(1, "stresses"), [-3.0, 4.0, -5.0])
        self.assertIs(face.nDMaterial, api.nDMaterial)

    def test_fit_keeps_initial_properties(self):
        original = [37253871.19627273, 0.2, 2315.2457095313493, 55778.58650173204]
        fitted = fit_web(original, 0.002371)
        self.assertEqual(fitted[:3], original[:3])
        self.assertAlmostEqual(fitted[3], 52319.86215051827)
        self.assertAlmostEqual(fitted[4], 0.28445471764314545)
        self.assertEqual(fitted[5:], [0.5, 2.0, 1.2])

    def test_invalid_peak_and_plasticity_are_rejected(self):
        for strain in (0.0001, 0.00145):
            with self.assertRaises(ValueError):
                fit_web([37253871.0, 0.2, 2315.0, 55778.0], strain)
