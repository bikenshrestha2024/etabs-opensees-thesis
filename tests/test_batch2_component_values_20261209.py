"""Frame, damper-brace and wall-mesh values printed in L158 (Mahdavi/Hajirasouliha-type NVD frames, OpenSees) and L155 (MVLEM walls).

Reference only. L158 uses a steel frame and an EC8 spectrum, so its numbers are comparison data, not thesis defaults.
"""
import unittest

from components.sections import verified_source_values as v


class L158(unittest.TestCase):
    def test_frame_modelling(self):
        self.assertEqual(v.value("l158.frame.gauss_lobatto_points"), 5.0)
        self.assertEqual(v.value("l158.frame.fibres_beam"), 40.0)
        self.assertEqual(v.value("l158.frame.fibres_column"), 52.0)
        self.assertEqual(v.value("l158.steel.fy"), 275.0)
        self.assertEqual(v.value("l158.steel.hardening_ratio"), 0.01)

    def test_damping_and_integration(self):
        self.assertEqual(v.value("l158.damping.rayleigh"), 0.05)
        self.assertEqual(v.value("l158.damping.mass_participation_mode"), 0.95)
        self.assertEqual(v.value("l158.newmark.beta"), 0.25)
        self.assertEqual(v.value("l158.newmark.gamma"), 0.5)

    def test_damper_series_stiffness_rule(self):
        e = v.get("l158.damper.k_rule")
        self.assertTrue(e.meaning.startswith("DIRECT_PUBLISHED"))
        self.assertIn("rho", e.meaning)


class L155(unittest.TestCase):
    def test_mesh(self):
        self.assertEqual(v.value("l155.fibres.boundary"), 36.0)
        self.assertEqual(v.value("l155.fibres.web"), 30.0)
        self.assertEqual(v.value("l155.fibres.pugh_converged"), 32.0)
        self.assertAlmostEqual(v.value("l155.base_element_size"), 0.2032, places=6)


if __name__ == "__main__":
    unittest.main()
