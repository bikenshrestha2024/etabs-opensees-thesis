"""Checks for the L072 full read (Niroomandi, Pampanin, Dhakal, Soleymani Ashtiani, 2016 NZSEE Conference O-48) of 2026-12-05. [REF L072]

Expected values are hand-worked from the printed eqs. 1-3 or are printed table values; each test names the wrong implementation it
catches. Reference only; a passing test is not engineering acceptance.
"""
import math
import unittest
from unittest.mock import patch

from components.sections import column_confinement_option as cco
from components.sections import niroomandi2016_wall_fe as N
from components.sections import verified_source_values as V


class Equations(unittest.TestCase):
    def test_registered_base_is_read_before_the_flexure_factor(self):
        value = V.value
        with patch.object(V, "value", side_effect=lambda key: 0.008 if key == "niroomandi2016.ecu.base" else value(key)):
            self.assertAlmostEqual(N.ultimate_strain(0.02, 380.0, 40.0), 0.03594)

    def test_eq1_ec_for_table2_specimens(self):
        # Eq. 1 with Table 2 f'c: WC1D 29.1 -> 5000 sqrt(29.1) = 26,972 MPa; WD2D 32.1 -> 28,328 MPa. Wrong: 4700 (ACI) gives 25,354.
        self.assertAlmostEqual(N.elastic_modulus(V.value("niroomandi2016.table2.WC1D.fc")), 26972.2, delta=0.1)
        self.assertAlmostEqual(N.elastic_modulus(V.value("niroomandi2016.table2.WD2D.fc")), 28328.4, delta=0.1)
        self.assertEqual(V.value("niroomandi2016.Ec_coeff"), V.value("mander1988.Ec_coeff"))

    def test_eq2_with_flexure_factor(self):
        # rho_s 0.02, fyh 380 (D4, Table 3), f'cc 40, eps_su 0.06: eq. 2 = 0.004 + 1.4 x 0.02 x 380 x 0.06 / 40 = 0.01996;
        # x 1.5 = 0.02994. Wrong: the 1.5 applied to the 0.004 only, or eps_su 0.10 (gives 0.0306 unfactored).
        self.assertAlmostEqual(N.ultimate_strain(0.02, 380.0, 40.0, flexure=False), 0.01996, places=12)
        self.assertAlmostEqual(N.ultimate_strain(0.02, 380.0, 40.0), 0.02994, places=12)
        self.assertEqual(V.value("niroomandi2016.ecu.base"), 0.004)
        self.assertAlmostEqual(N.ultimate_strain(1e-15, 380.0, 40.0, flexure=False), V.value("niroomandi2016.ecu.base"), places=12)

    def test_volumetric_ratio_definition(self):
        # rho_x = Avx/(dc s), rho_y = Avy/(bc s): Avx 2 x 12.7, Avy 4 x 12.7 mm2, bc 100, dc 250, s 33 mm:
        # 25.4/8250 + 50.8/3300 = 0.0030788 + 0.0153939 = 0.0184727. Wrong: bc and dc swapped gives 0.0139.
        self.assertAlmostEqual(N.volumetric_ratio(25.4, 50.8, 100.0, 250.0, 33.0), 25.4 / 8250.0 + 50.8 / 3300.0, places=12)
        self.assertAlmostEqual(N.volumetric_ratio(25.4, 50.8, 100.0, 250.0, 33.0), 0.0184727, places=6)

    def test_eq3_fracture_energy(self):
        # Gf = 0.065 ln(1 + 29.1/10) = 0.065 ln 3.91 = 0.08863. Wrong: log10 gives 0.0385.
        self.assertAlmostEqual(N.fracture_energy(29.1), 0.065 * math.log(3.91), places=12)
        self.assertAlmostEqual(N.fracture_energy(29.1), 0.08863, places=5)


class RegisteredAndConsumer(unittest.TestCase):
    def test_eps_su_consumer(self):
        # The repository default hoop strain (column_confinement_option) is the L072 ULS value. Wrong: default left at 0.10.
        self.assertEqual(cco.ASSUMPTIONS["hoop_ultimate_strain"], V.value("niroomandi2016.eps_su_uls"))

    def test_tables(self):
        # Tables 1-3 (p. 5) as printed; WC and WD both 1750 mm long (2 x 300 + 1150; 2 x 450 + 850).
        self.assertEqual(2 * V.value("niroomandi2016.WC.be_length", "mm") + V.value("niroomandi2016.WC.web_length", "mm"), 1750.0)
        self.assertEqual(2 * V.value("niroomandi2016.WD.be_length", "mm") + V.value("niroomandi2016.WD.web_length", "mm"), 1750.0)
        self.assertEqual(V.value("niroomandi2016.table3.D4.Es"), 167000.0)
        self.assertEqual(V.value("niroomandi2016.table2.WD2D.ft"), 1.78)
        self.assertAlmostEqual(V.value("niroomandi2016.drift_ip_8"), 1 / 37.5, places=15)
        self.assertAlmostEqual(V.value("niroomandi2016.drift_oop_8"), 1 / 25.0, places=15)

    def test_discrepancies_recorded(self):
        for k in ("ecu_factor_eq_ref", "figure9_caption_twice", "table1_shear_span_label", "kabeyasawa_ratio_direction", "draft_reference_years"):
            self.assertTrue(V.get("niroomandi2016.discrepancy." + k).meaning.startswith("DOCUMENTED_DISCREPANCY"), k)


if __name__ == "__main__":
    unittest.main()
