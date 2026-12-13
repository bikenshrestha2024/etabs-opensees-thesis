"""Lintel diagonal rule: trigger, IS 13920 Cl. 10.5.2(a) area, nominal Vn, hinge link.

[REF docs/source/components/sections/lintel_diagonal_design.py.md]
"""
import math, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from components.sections import lintel_diagonal_design as L

GEOM = dict(fck_mpa=55.8, ln_m=2.0, depth_m=1.5, tw_m=0.6)


class T(unittest.TestCase):
    def test_trigger_value(self):
        v, tau = L.trigger_shear_kN(**GEOM)
        self.assertAlmostEqual(tau, 0.1 * math.sqrt(55.8) * 2.0 / 1.5, places=9)
        self.assertAlmostEqual(v, tau * 1000 * 0.9, places=6)

    def test_below_and_above_trigger(self):
        v, _ = L.trigger_shear_kN(**GEOM)
        lo = L.diagonal_design(vu_kN=0.9 * v, fy_mpa=500, alpha_deg=35, **GEOM)
        hi = L.diagonal_design(vu_kN=1.1 * v, fy_mpa=500, alpha_deg=35, **GEOM)
        self.assertFalse(lo["diagonals_required"])
        self.assertTrue(hi["diagonals_required"])

    def test_area_and_nominal_strength(self):
        d = L.diagonal_design(vu_kN=2000, fy_mpa=500, alpha_deg=30, **GEOM)
        self.assertAlmostEqual(d["asd_mm2"], 2000e3 / (1.74 * 500 * math.sin(math.radians(30))), places=6)
        self.assertAlmostEqual(d["vn_over_vu"], 1 / 0.87, places=6)

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            L.diagonal_design(vu_kN=0, fy_mpa=500, alpha_deg=30, **GEOM)
        with self.assertRaises(ValueError):
            L.diagonal_design(vu_kN=100, fy_mpa=500, alpha_deg=95, **GEOM)

    def test_hinge_link_rows(self):
        lo = L.hinge_for_demand(vu_kN=1500, fy_mpa=500, alpha_deg=35, fck_mpa=55.8)
        hi = L.hinge_for_demand(vu_kN=4500, fy_mpa=500, alpha_deg=35, fck_mpa=55.8)
        self.assertEqual(lo["backbone"]["table5"]["a"], 0.045)
        self.assertEqual(hi["backbone"]["table5"]["a"], 0.035)


if __name__ == "__main__":
    unittest.main()
