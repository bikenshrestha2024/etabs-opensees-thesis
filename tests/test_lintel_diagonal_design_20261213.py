"""Lintel diagonal rule: trigger, NBC 105 Annex A §5.5.2(b) area, nominal Vn, hinge link.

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

    def test_eq_stress_and_factored_shear_are_independent(self):
        _, tau = L.trigger_shear_kN(**GEOM)
        def check(vu, stress=None):
            return L.diagonal_design(vu_kN=vu, tau_ve_mpa=stress, fy_mpa=500, alpha_deg=35, **GEOM)
        self.assertIsNone(check(2000)["diagonals_required"])
        self.assertIs(check(2000, 0)["diagonals_required"], False)
        self.assertIs(check(2000, tau)["diagonals_required"], False)
        self.assertIs(check(400, tau * 1.01)["diagonals_required"], True)
        self.assertEqual(check(2000, 0)["asd_mm2"], check(2000, tau * 1.01)["asd_mm2"])

    def test_per_diagonal_check(self):
        details = dict(asd_mm2=201., bar_count=4, diameter_mm=8., confinement_spacing_mm=100.,
                       development_length_mm=400., anchorage_mm=600.)
        result = L.diagonal_detailing(**details)
        self.assertEqual(result["violations"], [])
        self.assertFalse(result["code_accepted"])
        self.assertIn("special_confinement_4_3", result["missing_evidence"])
        for key, bad in (("bar_count", 3), ("diameter_mm", 7.99), ("confinement_spacing_mm", 100.1),
                         ("anchorage_mm", 599.99), ("asd_mm2", 202.)):
            with self.subTest(key=key):
                self.assertTrue(L.diagonal_detailing(**{**details, key: bad})["violations"])
        self.assertIn("anchorage_mm", L.diagonal_detailing()["missing_evidence"])
        for key, bad in (("bar_count", True), ("bar_count", 4.5), ("diameter_mm", math.nan),
                         ("confinement_spacing_mm", 0), ("anchorage_mm", math.inf)):
            with self.assertRaises(ValueError):
                L.diagonal_detailing(**{**details, key: bad})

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


def test_diagonal_end_projection_detects_roof_breakout():
    import pytest

    from components.nbc105.annex_a_rc_detailing import rc_straight_diagonal_ends

    result = rc_straight_diagonal_ends(span_mm=2000, depth_mm=1500, axis_offset_mm=100,
                                      tension_development_mm=960)
    assert result["length_mm"] == pytest.approx(1440)
    assert result["rise_mm"] == pytest.approx(784.783224857)
    assert result["upper_end_z_mm"] > 1500
    lowered = rc_straight_diagonal_ends(span_mm=2000, depth_mm=1500, axis_offset_mm=455,
                                       tension_development_mm=960)
    assert lowered["upper_end_z_mm"] < 1460
    assert lowered["lower_end_z_mm"] > 40
