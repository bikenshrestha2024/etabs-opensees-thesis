"""BRB values and the core-strain relation from L166 (Catalan 2025), L167 (Lin and Takeuchi 2019) and L165 (Ghowsi and Sahoo 2019).

Reference only. L166 used IDARC with a Bouc-Wen model and L165 used ABAQUS; the numbers are comparison data, not thesis defaults.
"""
import math
import unittest

from components.sections import modelling_validation_literature as ml
from components.sections import verified_source_values as v


class Values(unittest.TestCase):
    def test_lin_takeuchi_opensees_model(self):
        self.assertEqual(v.value("lin2019.brb.post_yield_ratio"), 0.01)
        self.assertEqual(v.value("lin2019.damping.rayleigh"), 0.02)
        self.assertEqual(v.value("lin2019.brb.yield_deformation_over_length"), 0.001)
        self.assertEqual(v.value("lin2019.records.count"), 8.0)

    def test_catalan_limits(self):
        self.assertEqual(v.value("catalan2025.brb.core_strain_min"), 0.02)
        self.assertEqual(v.value("catalan2025.brb.core_strain_max"), 0.03)
        self.assertEqual(v.value("catalan2025.brb.force_ratio_cp"), 1.4)
        self.assertEqual(v.value("catalan2025.brb.kcp_over_kop_min"), 0.05)

    def test_ghowsi(self):
        self.assertEqual(v.value("ghowsi2019.friction.optimum"), 0.15)

    def test_lin_catalan_damping_differ_from_repo(self):
        e = v.get("lin2019.damping.vs_repo")
        self.assertTrue(e.meaning.startswith("DOCUMENTED_DISCREPANCY"))


class CoreStrain(unittest.TestCase):
    def test_eq1_value(self):
        # 45 deg brace: sin 2phi = 1, so strain = drift * Lw / (2 Lc)
        self.assertAlmostEqual(ml.brb_core_strain(drift=0.015, phi_deg=45.0, lw=5.0, lc=2.5), 0.015 * 5.0 / (2 * 2.5))

    def test_shorter_core_raises_strain(self):
        a = ml.brb_core_strain(drift=0.01, phi_deg=35.0, lw=6.0, lc=4.0)
        b = ml.brb_core_strain(drift=0.01, phi_deg=35.0, lw=6.0, lc=2.0)
        self.assertAlmostEqual(b / a, 2.0)

    def test_min_yield_length_ratio_inverts_eq1(self):
        ratio = ml.brb_min_yield_length_ratio(drift=0.02, phi_deg=40.0, eps_max=0.025)
        self.assertAlmostEqual(ml.brb_core_strain(drift=0.02, phi_deg=40.0, lw=1.0, lc=ratio), 0.025)
        self.assertAlmostEqual(ratio, 0.02 * math.sin(math.radians(80.0)) / (2 * 0.025))

    def test_series_stiffness(self):
        # L166 worked example: Kc 370.96, Ke 866.96 kN/mm -> about 260 kN/mm
        self.assertAlmostEqual(ml.brb_series_stiffness(kc=370.96, ke=866.96), 259.9, delta=0.5)

    def test_bad_inputs(self):
        with self.assertRaises(ValueError):
            ml.brb_core_strain(drift=0.01, phi_deg=0.0, lw=5.0, lc=2.0)
        with self.assertRaises(ValueError):
            ml.brb_min_yield_length_ratio(drift=0.01, phi_deg=45.0, eps_max=0.0)


if __name__ == "__main__":
    unittest.main()
