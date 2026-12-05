"""L057 Yang et al. 2021: FVD coefficient comparison function reading the register.
[REF docs/source/components/sections/devices.py.md]
[REF L057 doi:10.1155/2021/6673682 constraint (7)]
Expected numbers are the printed limits and ranges. Comparison only; no device default or model changes."""
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from components.sections import devices  # noqa: E402
from components.sections import verified_source_values as vsv  # noqa: E402


class Yang2021(unittest.TestCase):
    def test_limit_and_optimised_values(self):
        r = devices.fvd_coefficient_vs_yang2021(635.0, 0.3)
        self.assertTrue(r["comparable"] and r["below_limit"])
        self.assertEqual((r["limit"], r["optimised_values"]), (700.0, (635.0, 665.0)))
        self.assertFalse(devices.fvd_coefficient_vs_yang2021(700.0, 0.3)["below_limit"])   # strict '<' as printed
        self.assertFalse(devices.fvd_coefficient_vs_yang2021(800.0, 0.3)["below_limit"])

    def test_other_exponent_gives_no_verdict(self):
        r = devices.fvd_coefficient_vs_yang2021(100.0, 0.4)
        self.assertFalse(r["comparable"])
        self.assertIsNone(r["below_limit"])
        self.assertIn("NOT A SEISMIC", r["status"])

    def test_input_validation(self):
        for bad in ((0.0, 0.3), (-1.0, 0.3), (10.0, 0.0), (10.0, 1.5), (float("nan"), 0.3)):
            with self.assertRaises(ValueError):
                devices.fvd_coefficient_vs_yang2021(*bad)

    def test_unit_conversion_matches_existing_helper(self):
        # 635 kN/(mm/s)^0.3 is 635 x 1000^0.3 kN/(m/s)^0.3 with the existing converter
        self.assertAlmostEqual(devices.convert_fvd_cd_mm_to_m(635.0, 0.3), vsv.damping_coefficient(635.0, "kN/(mm/s)^a", "kN/(m/s)^a", 0.3), places=9)

if __name__ == "__main__":
    unittest.main()
