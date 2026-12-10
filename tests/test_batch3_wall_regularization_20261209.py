"""Values and regularization equations read from L154 (tall RC walls, OpenSees), L152 (MVLEM-3D walls) and L157 (damping models).

Reference only. L154 and L152 are fibre or MVLEM wall models; the thesis wall is SFI_MVLEM_3D, so nothing here changes a default.
"""
import unittest

from components.sections import modelling_validation_literature as ml
from components.sections import verified_source_values as v


class Values(unittest.TestCase):
    def test_l154(self):
        self.assertEqual(v.value("l154.integration.gauss_legendre_points"), 5.0)
        self.assertEqual(v.value("l154.shear_spring.area_factor"), 0.8)
        self.assertEqual(v.value("l154.shear_share_of_drift"), 0.10)
        self.assertEqual(v.value("l154.concrete.ft_coeff"), 0.3)

    def test_l152(self):
        self.assertEqual(v.value("l152.rebar.fracture_strain"), 0.05)
        self.assertEqual(v.value("l152.concrete.crush_strain_unconfined"), 0.004)
        self.assertEqual(v.value("l152.concrete.crush_strain_confined"), 0.015)
        self.assertEqual(v.value("l152.concrete.Ec_coeff"), 5000.0)
        self.assertEqual(v.value("l152.steel.E_default"), 200000.0)

    def test_l157(self):
        self.assertEqual(v.value("l157.damping.ratio"), 0.05)
        self.assertEqual(v.value("l157.overdamp.eight_storey_mode7"), 0.125)


class Regularization(unittest.TestCase):
    def test_tensile_softening_scales_with_length(self):
        a = ml.l154_tensile_softening_stiffness(fcr=2.5, l_ele=100.0, gf=0.1)
        b = ml.l154_tensile_softening_stiffness(fcr=2.5, l_ele=200.0, gf=0.1)
        self.assertAlmostEqual(b / a, 2.0)
        self.assertAlmostEqual(a, 2.5 ** 2 * 100.0 / (2 * 0.1))

    def test_eps20_longer_element_reaches_less_strain(self):
        kw = dict(gcf=20.0, fc=30.0, ec=27000.0, eps0=0.002)
        self.assertGreater(ml.l154_eps20(l_ele=100.0, **kw), ml.l154_eps20(l_ele=500.0, **kw))
        self.assertAlmostEqual(ml.l154_eps20(l_ele=1e12, **kw), 0.002 - 0.6 * 30.0 / 27000.0, places=9)

    def test_ultimate_strain_at_gauge_length_is_experimental(self):
        self.assertAlmostEqual(ml.l154_eps_u_regularized(eps_y=0.0025, eps_u_exp=0.12, l_gauge=203.2, l_ele=203.2), 0.12)
        self.assertLess(ml.l154_eps_u_regularized(eps_y=0.0025, eps_u_exp=0.12, l_gauge=203.2, l_ele=406.4), 0.12)

    def test_hardening_ratio_geometry(self):
        self.assertAlmostEqual(ml.l154_b_geometric(b_exp=0.02, eps_u=0.06, eps_y=0.0025, eps_u_exp=0.12), 0.02 * (0.06 - 0.0025) / (0.12 - 0.0025))

    def test_shear_spring(self):
        self.assertAlmostEqual(ml.l154_shear_spring_k(g=10000.0, ag=2.0e5, l_trib=3000.0), 10000.0 * 0.8 * 2.0e5 / 3000.0)

    def test_bad_inputs(self):
        with self.assertRaises(ValueError):
            ml.l154_tensile_softening_stiffness(fcr=2.5, l_ele=0.0, gf=0.1)


if __name__ == "__main__":
    unittest.main()
