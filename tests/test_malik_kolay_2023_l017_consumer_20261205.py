"""L017 Malik and Kolay 2023, Struct. Design Tall Spec. Build. 32(7) doi:10.1002/tal.2003: optimum ranges and the series ratio read the register.
[REF docs/source/components/sections/damped_outrigger_literature.py.md]
[REF L017 Section 2.2, Section 6, conclusion 3]
Expected numbers are the printed ranges and hand arithmetic. Nothing here is applied to the project model."""
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from components.sections import damped_outrigger_literature as dol  # noqa: E402
from components.sections import verified_source_values as vsv  # noqa: E402


class MalikRanges(unittest.TestCase):
    def test_printed_ranges(self):
        r = dol.malik2023_optimal_ranges()
        self.assertEqual(r, {"eta": (0.6, 0.9), "p": (0.1, 0.4), "chi1": (0.2, 0.5)})
        c = dol.malik2023_optimal_ranges(conventional=True)
        self.assertEqual(c, {"eta": (0.65, 1.0), "p": (0.1, 0.4)})

    def test_check_flags(self):
        ok = dol.malik2023_check_parameters(0.11, 0.8, 0.4)
        self.assertTrue(ok["all_within"])
        bad = dol.malik2023_check_parameters(0.5, 0.95, 0.1)
        self.assertEqual((bad["p"], bad["eta"], bad["chi1"], bad["all_within"]), (False, False, False, False))
        # range ends are inclusive
        self.assertTrue(dol.malik2023_check_parameters(0.1, 0.6, 0.5)["all_within"])
        # conventional: eta 0.95 is allowed, chi1 not needed
        self.assertTrue(dol.malik2023_check_parameters(0.2, 0.95, conventional=True)["all_within"])
        with self.assertRaises(ValueError):
            dol.malik2023_check_parameters(0.2, 0.8)

    def test_p_from_eq1_feeds_the_check(self):
        p = dol.malik2023_p(30000.0, 100.0, 0.5, 10.0)   # I/(2 Ac r^2) = 100/(2*0.5*100) = 1.0
        self.assertAlmostEqual(p, 1.0, places=12)
        self.assertFalse(dol.malik2023_check_parameters(p, 0.8, 0.3)["p"])

    def test_series_delta(self):
        self.assertAlmostEqual(dol.malik2023_series_delta(), 10.0 / 11.0, places=15)
        self.assertAlmostEqual(dol.malik2023_series_delta(), vsv.value("malik2023.delta_for_Kd_10Kc"), delta=0.001)  # printed 0.91
        self.assertAlmostEqual(dol.malik2023_series_delta(1.0), 0.5, places=15)

    def test_keys_are_read(self):
        seen = []
        real = vsv.get
        with mock.patch.object(vsv, "get", lambda k: (seen.append(k), real(k))[1]):
            dol.malik2023_optimal_ranges()
            dol.malik2023_optimal_ranges(True)
            dol.malik2023_series_delta()
        for key in vsv.keys("malik2023."):
            if key not in ("malik2023.delta_for_Kd_10Kc", "malik2023.inherent_damping"):
                self.assertIn(key, seen)


if __name__ == "__main__":
    unittest.main()
