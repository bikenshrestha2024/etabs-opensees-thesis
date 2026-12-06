"""Checks for the L071 full read (Bosco, Ghersi and Leanza 2008, 14WCEE paper 14_08-02-0067) of 2026-12-05. [REF L071]

Expected values are hand-worked from the printed equations or are the printed constants; each test names the wrong implementation it
catches. Reference only; a passing test is not engineering acceptance.
"""
import math
import unittest
from unittest.mock import patch

from components.sections import bosco2008_rc_member_stiffness as B
from components.sections import column_confinement_option as cco
from components.sections import verified_source_values as V
from components.sections import wall_deformation_capacity as W


class Eq31UltimateStrain(unittest.TestCase):
    def test_base_is_read_from_the_bosco_row(self):
        value = V.value
        with patch.object(V, "value", side_effect=lambda key: 0.008 if key == "bosco2008.ecu.base" else value(key)):
            self.assertAlmostEqual(B.confined_ultimate_strain(0.01, 450.0, 40.0), 0.02375)

    def test_hand_value_and_default_hoop_strain(self):
        # Eq. 3.1: rho_v 0.01, fyh 450, f'cc 40, eps_shu 0.10 (default): 0.004 + 1.4 x 0.01 x 450 x 0.10 / 40 = 0.01975.
        # Wrong: the longitudinal-bar limit 0.04 used as eps_shu gives 0.0103; coefficient 0.6 gives 0.01075.
        self.assertAlmostEqual(B.confined_ultimate_strain(0.01, 450.0, 40.0), 0.01975, places=12)
        self.assertAlmostEqual(B.confined_ultimate_strain(0.01, 450.0, 40.0, eps_shu=0.06), 0.004 + 1.4 * 0.01 * 450 * 0.06 / 40, places=12)
        self.assertEqual(V.value("bosco2008.hoop.eps_shu"), 0.10)
        self.assertEqual(V.value("bosco2008.steel.eps_su_limit"), 0.04)

    def test_base_term_matches_delegated_function(self):
        # The delegated mander_confinement function hard-codes 0.004; the printed eq. 3.1 base must equal it (zero hoops -> 0.004 limit).
        self.assertEqual(V.value("bosco2008.ecu.base"), 0.004)
        self.assertAlmostEqual(B.confined_ultimate_strain(1e-15, 450.0, 40.0), V.value("bosco2008.ecu.base"), places=12)

    def test_repo_high_sensitivity_matches_l071(self):
        # Consumer check: column_confinement_option keeps 0.10 as the high hoop-strain sensitivity, citing L071, and 1.4 as a coefficient.
        self.assertIn(V.value("bosco2008.hoop.eps_shu"), cco.ASSUMPTIONS["hoop_ultimate_strain_sensitivity"])
        self.assertIn(V.value("bosco2008.ecu.coeff"), cco.ASSUMPTIONS["ecu_coefficients"])


class HingeAndShift(unittest.TestCase):
    def test_strain_penetration_and_plastic_hinge(self):
        # L_SP = 0.022 x 450 x 20 mm = 198 mm; eq. 5.1 with l = 1500 mm: 75 + 198 = 273 mm. Wrong: 0.05 applied to the member depth or
        # L_SP omitted (75 mm).
        self.assertAlmostEqual(B.strain_penetration_length(450.0, 20.0), 198.0, places=9)
        self.assertAlmostEqual(B.plastic_hinge_width(1500.0, 450.0, 20.0), 273.0, places=9)

    def test_lsp_coefficient_same_as_l073(self):
        # Same printed 0.022 as the NZ Assessment Guideline value of Shegay et al. 2019 (key shegay2019.nz.Lp.sp_coeff) used by wall_deformation_capacity.nz_lsp.
        self.assertEqual(V.value("bosco2008.Lsp.coeff"), V.value("shegay2019.nz.Lp.sp_coeff"))
        self.assertAlmostEqual(B.strain_penetration_length(500.0, 25.0), W.nz_lsp(25.0, 500.0), places=12)

    def test_tension_shift(self):
        # dz = 0.5 z cot(theta): z 450 mm, theta 45 deg -> 225 mm; theta 30 deg -> 389.7 mm. Wrong: tan instead of cot (129.9 mm at 30 deg).
        self.assertAlmostEqual(B.tension_shift(450.0, math.radians(45.0)), 225.0, places=9)
        self.assertAlmostEqual(B.tension_shift(450.0, math.radians(30.0)), 389.711, places=3)
        with self.assertRaises(ValueError):
            B.tension_shift(450.0, 0.0)


class MemberStiffness(unittest.TestCase):
    def test_eq6_1_reproduces_kg_for_elastic_beam(self):
        # Elastic cantilever of length L/2 (delta = F (L/2)^3 / 3EI) through eq. 6.1 gives M/phi = 6 EI/L, the paper's Kg.
        # Wrong: cantilever of length L (gives 1.5 EI/L) or phi = delta/L.
        ei, span, f = 2.0e4, 5.5, 10.0
        delta = f * (span / 2) ** 3 / (3 * ei)
        m, phi = B.beam_moment_rotation(f, delta, span)
        self.assertAlmostEqual(m / phi, B.conventional_beam_stiffness(1.0, ei, span), places=6)

    def test_eq7_1_reproduces_kg_for_elastic_column(self):
        # Cantilever of length h/2 through eq. 7.1 gives F/Delta = 12 EI/h^3. Wrong: Delta = delta (gives 24 EI/h^3).
        ei, h, f = 3.0e4, 3.0, 7.0
        delta = f * (h / 2) ** 3 / (3 * ei)
        self.assertAlmostEqual(f / B.column_drift(delta), B.conventional_column_stiffness(1.0, ei, h), places=6)

    def test_examples_registered(self):
        # Sec. 6 beam (5.50 m, 30 x 50 cm, 6 cm2) and Sec. 7 column (3.00 m, 30 x 40 cm, 8 cm2, N = -560 kN); cm2 converted to m2.
        self.assertAlmostEqual(V.value("bosco2008.beam_example.As"), 6e-4, places=15)
        self.assertAlmostEqual(V.value("bosco2008.column_example.As", "cm2"), 8.0, places=12)
        self.assertEqual(V.value("bosco2008.column_example.N"), -560.0)
        self.assertEqual(V.value("bosco2008.beam_example.K_over_Kg"), 0.20)


if __name__ == "__main__":
    unittest.main()
