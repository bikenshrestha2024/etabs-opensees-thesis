"""L065 Popovics 1973, Cement and Concrete Research 3(5) 583-599: strength-only stress-strain curve reading the register.
[REF docs/source/components/sections/mander_confinement.py.md]
[REF L065 doi:10.1016/0008-8846(73)90096-3 Eqs. 2, 3, 6, 9]
Expected numbers are hand arithmetic from the printed equations (f0 = 4000 psi = 27.579 MPa)."""
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from components.sections import mander_confinement as mc  # noqa: E402
from components.sections import verified_source_values as vsv  # noqa: E402

PSI = 0.006894757293168361  # MPa per psi
FC = 4000.0 * PSI


class PopovicsCurve(unittest.TestCase):
    def test_peak_is_f0_at_e0(self):
        e0 = 2.7e-4 * 4000.0 ** 0.25
        self.assertAlmostEqual(mc.popovics1973_stress(e0, FC), FC, delta=1e-3)

    def test_hand_value_at_twice_the_peak_strain(self):
        n = 0.4e-3 * 4000.0 + 1.0          # 2.6
        e0 = 2.7e-4 * 4000.0 ** 0.25       # 0.0021474
        expected = FC * 2.0 * n / (n - 1.0 + 2.0 ** n)
        self.assertAlmostEqual(mc.popovics1973_stress(2.0 * e0, FC), expected, delta=1e-3)
        self.assertAlmostEqual(expected / FC, 2.0 * 2.6 / (1.6 + 2.0 ** 2.6), places=12)  # 0.4585, descending branch
        self.assertEqual(mc.popovics1973_stress(0.0, FC), 0.0)

    def test_initial_modulus_ratio_is_n_over_n_minus_1(self):
        n = 0.4e-3 * 4000.0 + 1.0
        self.assertAlmostEqual(mc.popovics1973_initial_modulus_ratio(FC), n / (n - 1.0), places=9)
        self.assertAlmostEqual(mc.popovics1973_initial_modulus_ratio(FC), 1.0 + 2500.0 / 4000.0, places=9)

    def test_agrees_with_the_generic_popovics_function(self):
        e0 = vsv.popovics1973_eps0(30.0)
        eo = (30.0 / e0) * mc.popovics1973_initial_modulus_ratio(30.0)
        for x in (0.2, 0.7, 1.0, 1.6, 3.0):
            self.assertAlmostEqual(mc.popovics_confined_stress(x * e0, 30.0, e0, eo), mc.popovics1973_stress(x * e0, 30.0), places=9)

    def test_reads_register_keys_and_validates(self):
        seen = []
        real = vsv.get
        with mock.patch.object(vsv, "get", lambda k: (seen.append(k), real(k))[1]):
            mc.popovics1973_stress(0.002, 30.0)
            mc.popovics1973_initial_modulus_ratio(30.0)
        for key in ("popovics1973.n_slope_per_psi", "popovics1973.eps0_coeff_psi", "popovics1973.E_over_Eo_numerator_psi"):
            self.assertIn(key, seen)
        with self.assertRaises(ValueError):
            mc.popovics1973_stress(-0.001, 30.0)


if __name__ == "__main__":
    unittest.main()
