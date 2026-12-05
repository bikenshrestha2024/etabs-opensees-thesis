"""L031 Mander, Priestley and Park 1988: the confined-strength and peak-strain functions read their coefficients from the register.
[REF docs/source/components/sections/mander_confinement.py.md]
[REF L031 doi:10.1061/(ASCE)0733-9445(1988)114:8(1804) Eq. 5 and Eq. 29]
The old hard-coded formulas are repeated here as plain literals and compared with == over a grid, so any output change fails the test.
No model default is changed."""
import math
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from components.sections import mander_confinement as mc  # noqa: E402
from components.sections import verified_source_values as vsv  # noqa: E402


def _old_fcc(fco, fl):
    r = fl / fco
    return fco * (-1.254 + 2.254 * math.sqrt(1.0 + 7.94 * r) - 2.0 * r)


def _old_ecc(eco, fco, fcc):
    return eco * (1.0 + 5.0 * (fcc / fco - 1.0))


class RegisterConsumer(unittest.TestCase):
    def test_output_identical_to_the_old_literals(self):
        for fco in (20.0, 25.0, 30.0, 41.3, 55.0):
            for fl in (0.0, 0.5, 1.7, 3.3, 6.0, 12.0):
                self.assertEqual(mc.confined_peak_strength(fco, fl), _old_fcc(fco, fl))
                fcc = mc.confined_peak_strength(fco, fl)
                self.assertEqual(mc.confined_peak_strain(0.002, fco, fcc), _old_ecc(0.002, fco, fcc))

    def test_hand_value(self):
        # f'l/f'co = 0.1: K = -1.254 + 2.254 sqrt(1.794) - 0.2 = 1.5651 (hand arithmetic)
        self.assertAlmostEqual(mc.confined_peak_strength(30.0, 3.0) / 30.0, 1.5651, places=3)
        # Eq. 5 with K = 1.5: eps_cc = 0.002 (1 + 5 x 0.5) = 0.007
        self.assertAlmostEqual(mc.confined_peak_strain(0.002, 30.0, 45.0), 0.007, places=12)

    def test_the_functions_read_the_register_keys(self):
        seen = []
        real = vsv.get

        def spy(key):
            seen.append(key)
            return real(key)

        with mock.patch.object(vsv, "get", spy):
            fcc = mc.confined_peak_strength(30.0, 3.0)
            mc.confined_peak_strain(0.002, 30.0, fcc)
        for key in ("mander1988.fcc_c1", "mander1988.fcc_c2", "mander1988.fcc_c3", "mander1988.peak_strain_factor"):
            self.assertIn(key, seen)

    def test_register_values_are_the_printed_ones(self):
        self.assertEqual([vsv.value(k) for k in ("mander1988.fcc_c1", "mander1988.fcc_c2", "mander1988.fcc_c3", "mander1988.peak_strain_factor")],
                         [1.254, 2.254, 7.94, 5.0])


if __name__ == "__main__":
    unittest.main()
