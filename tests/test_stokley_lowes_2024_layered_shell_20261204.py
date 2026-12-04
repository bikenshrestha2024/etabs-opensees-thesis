"""Layered-shell wall parameters of Stokley and Lowes (PEER 2024, L009). [REF docs/source/components/sections/layered_shell_wall_stokley_lowes_2024.py.md]"""
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from components.sections import verified_source_values as vsv  # noqa: E402
from components.sections import layered_shell_wall_stokley_lowes_2024 as ls  # noqa: E402


class RegistryTests(unittest.TestCase):
    def test_calibrated_values_are_registered_from_L009(self):
        want = {"shear_retention": 0.056, "steel_rupture_strain_ratio": 0.29,
                "confined_crushing_energy_ratio": 2.64,
                "confined_residual_ratio": 0.2, "unconfined_residual_ratio": 0.01,
                "poisson_ratio": 0.2}
        for name, val in want.items():
            v = vsv.get(f"stokley_lowes2024.{name}")
            self.assertEqual(v.source, "L009")
            self.assertAlmostEqual(v.value, val, places=12, msg=name)

    def test_unconfined_crushing_energy_coefficient_is_2_N_per_mm_per_MPa(self):
        v = vsv.get("stokley_lowes2024.unconfined_crushing_energy_coeff")
        self.assertAlmostEqual(v.value, 0.002, places=12)  # 2 mm expressed in metres
        self.assertEqual(v.unit, "m")

    def test_chapter6_summary_value_kept_separately(self):
        self.assertAlmostEqual(vsv.get("stokley_lowes2024.confined_crushing_energy_ratio_ch6").value, 2.56)


class EquationTests(unittest.TestCase):
    def test_crushing_energy_eq_3_9b_and_3_12(self):
        self.assertAlmostEqual(ls.unconfined_crushing_energy_n_per_mm(30.0), 60.0)
        self.assertAlmostEqual(ls.confined_crushing_energy_n_per_mm(30.0), 60.0*2.64)
        self.assertAlmostEqual(ls.confined_crushing_energy_n_per_mm(30.0, rev=2.2), 132.0)

    def test_printed_us_form_is_inconsistent_with_si_form_and_documented(self):
        # Eq. 3.9a as printed, read literally, is ~170x Eq. 3.9b: guard that the SI form is used.
        fc_psi = 5000.0
        us_n_per_mm = ls.printed_us_form_k_per_in(fc_psi)*4448.2216152605/25.4
        si = ls.unconfined_crushing_energy_n_per_mm(fc_psi*vsv.PSI_TO_MPA)
        self.assertGreater(us_n_per_mm/si, 100.0)
        self.assertAlmostEqual(si, 2.0*fc_psi*vsv.PSI_TO_MPA)

    def test_cracked_shear_modulus_eq_3_13_3_14(self):
        Ec = 30000.0
        self.assertAlmostEqual(ls.cracked_shear_modulus_mpa(Ec), Ec/(2*1.2)*0.056)
        self.assertAlmostEqual(ls.cracked_shear_modulus_mpa(Ec, stc=1.0), Ec/2.4)

    def test_steel_rupture_strain_eq_3_16(self):
        self.assertAlmostEqual(ls.cyclic_rupture_strain(0.12), 0.12*0.29)
        with self.assertRaises(ValueError):
            ls.cyclic_rupture_strain(-0.1)

    def test_mesh_aspect_rule(self):
        self.assertTrue(ls.mesh_aspect_ok(h=1.0, l=0.5, element="DKGQ"))   # h/l = 2
        self.assertTrue(ls.mesh_aspect_ok(h=3.0, l=1.0, element="DKGQ"))   # h/l = 3
        self.assertFalse(ls.mesh_aspect_ok(h=0.5, l=1.0, element="DKGQ"))  # h/l < 1
        self.assertFalse(ls.mesh_aspect_ok(h=3.0, l=1.0, element="MITC4"))  # MITC4 needs 1..2
        self.assertTrue(ls.mesh_aspect_ok(h=2.0, l=1.0, element="MITC4"))
        with self.assertRaises(ValueError):
            ls.mesh_aspect_ok(h=1.0, l=1.0, element="OTHER")

    def test_steel02_R0_recommended_band(self):
        self.assertTrue(ls.steel02_R0_in_recommended_band(15.0))
        self.assertFalse(ls.steel02_R0_in_recommended_band(25.0))


if __name__ == "__main__":
    unittest.main()
