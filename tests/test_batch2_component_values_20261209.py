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

    def test_placeholder_key_removed(self):
        self.assertNotIn("l158.damper.k_rule", v.keys("l158."))

    def test_rho_satisfies_eq15(self):
        from components.sections import modelling_validation_literature as ml
        cd, alpha, kb, w, d0, ut = 2226.5, 0.3, 4.0e5, 6.28, 0.01, 0.0108
        rho = ml.l158_rho(cd=cd, alpha=alpha, kb=kb, omega=w, delta_d0=d0, u_tot=ut)
        keq = cd * rho
        rhs = (w * d0 / (1.0 + keq / (kb - keq))) ** alpha / ut
        self.assertAlmostEqual(rho, rhs, places=9)
        self.assertLess(keq, kb)

    def test_rigid_brace_limit(self):
        from components.sections import modelling_validation_literature as ml
        rho = ml.l158_rho(cd=1000.0, alpha=0.5, kb=1e15, omega=5.0, delta_d0=0.02, u_tot=0.01)
        self.assertAlmostEqual(rho, (5.0 * 0.02) ** 0.5 / 0.01, places=6)

    def test_softer_brace_lowers_rho(self):
        from components.sections import modelling_validation_literature as ml
        kw = dict(cd=2226.5, alpha=0.3, omega=6.28, delta_d0=0.01, u_tot=0.0108)
        self.assertLess(ml.l158_rho(kb=1.0e4, **kw), ml.l158_rho(kb=1.0e7, **kw))

    def test_brace_stiffness(self):
        from components.sections import modelling_validation_literature as ml
        self.assertAlmostEqual(ml.l158_brace_stiffness(es=200e6, ab=0.002, lb=4.0), 100000.0)


class L155(unittest.TestCase):
    def test_mesh(self):
        self.assertEqual(v.value("l155.fibres.boundary"), 36.0)
        self.assertEqual(v.value("l155.fibres.web"), 30.0)
        self.assertEqual(v.value("l155.fibres.pugh_converged"), 32.0)
        self.assertAlmostEqual(v.value("l155.base_element_size"), 0.2032, places=6)


if __name__ == "__main__":
    unittest.main()
