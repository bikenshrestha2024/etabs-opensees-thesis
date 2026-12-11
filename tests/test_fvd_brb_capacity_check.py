"""[REF LITERATURE/DEVICES_BRB_OUTRIGGER_CATALOG_20261202.md L010 Table 4, L012, L054]"""
import unittest
from tools import fvd_brb_capacity_check as c


class Capacity(unittest.TestCase):
    def test_envelope_linear(self):
        r = c.fvd_envelope(1000.0, (0.1,))[0]
        self.assertAlmostEqual(r["force_kN"], 100.0)
        self.assertEqual(r["catalogue_750kN_devices_in_parallel"], 1)
        self.assertEqual(c.fvd_envelope(734889.0, (0.1,))[0]["catalogue_750kN_devices_in_parallel"], 98)

    def test_bad_cd(self):
        with self.assertRaises(ValueError):
            c.fvd_envelope(0.0)

    def test_stroke(self):
        self.assertEqual(c.stroke_check(None), "UNKNOWN_NEEDS_NLTHA_DEMAND")
        self.assertEqual(c.stroke_check(0.02), "WITHIN_CATALOGUE_STROKE")
        self.assertEqual(c.stroke_check(0.06), "EXCEEDS_CATALOGUE_STROKE")

    def test_brb(self):
        m = c.brb_metrics([0, 0.002, -0.002, 0.002], 0.001)
        self.assertAlmostEqual(m["mu_max"], 2.0)
        self.assertAlmostEqual(m["cumulative_travel_over_dby"], 10.0)
        with self.assertRaises(ValueError):
            c.brb_metrics([0], 0)


if __name__ == "__main__":
    unittest.main()
