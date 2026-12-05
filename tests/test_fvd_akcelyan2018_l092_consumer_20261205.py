"""L092 Akcelyan et al. 2018: FVD stiffness comparison function reading the register.
[REF docs/source/components/sections/devices.py.md]
[REF L092 doi:10.1016/j.soildyn.2018.06.021 Table 1]
Expected numbers are the printed limits and ranges. Comparison only; no device default or model changes."""
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from components.sections import devices  # noqa: E402
from components.sections import verified_source_values as vsv  # noqa: E402


class Akcelyan2018(unittest.TestCase):
    def test_tested_envelope(self):
        r = devices.fvd_stiffness_vs_akcelyan2018(300000.0, 100000.0, 0.38)      # 300 kN/mm, 100 kN/mm
        self.assertEqual((r["kd_in_tested_range"], r["ks_in_tested_range"], r["alpha_matches_tested"]), (True, True, True))
        r = devices.fvd_stiffness_vs_akcelyan2018(100000.0, 200000.0, 0.3)
        self.assertEqual((r["kd_in_tested_range"], r["ks_in_tested_range"], r["alpha_matches_tested"]), (False, False, False))

    def test_range_ends_inclusive_and_optionals(self):
        self.assertTrue(devices.fvd_stiffness_vs_akcelyan2018(119000.0)["kd_in_tested_range"])
        self.assertTrue(devices.fvd_stiffness_vs_akcelyan2018(438000.0)["kd_in_tested_range"])
        r = devices.fvd_stiffness_vs_akcelyan2018(200000.0)
        self.assertIsNone(r["ks_in_tested_range"])
        self.assertIsNone(r["alpha_matches_tested"])
        with self.assertRaises(ValueError):
            devices.fvd_stiffness_vs_akcelyan2018(-1.0)

    def test_register_values_in_kn_per_m(self):
        self.assertEqual((vsv.value("akcelyan.tested.Kd_min"), vsv.value("akcelyan.tested.Kd_max")), (119000.0, 438000.0))
        self.assertEqual((vsv.value("akcelyan.tested.Ks_min"), vsv.value("akcelyan.tested.Ks_max")), (60000.0, 179000.0))

    def test_keys_are_read(self):
        seen = []
        real = vsv.get
        with mock.patch.object(vsv, "get", lambda k: (seen.append(k), real(k))[1]):
            devices.fvd_stiffness_vs_akcelyan2018(200000.0, 100000.0, 0.38)
        for key in vsv.keys("akcelyan."):
            self.assertIn(key, seen)

if __name__ == "__main__":
    unittest.main()
