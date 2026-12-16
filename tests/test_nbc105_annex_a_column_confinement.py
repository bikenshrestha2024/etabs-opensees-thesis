"""Hand-computed checks for Annex A column minima (printed pp.65-69).

1100 x 1100 column, cover 40 to hoop face, 16 x 25 mm bars, 12 mm hoops at 100 mm,
legs <= 300 mm, fck 30 (cube), fy 500, clear length 3000:
 l_o = max(1100, 3000/6=500, 450) = 1100;  spacing limit = min(275, 200, 100) = 100;
 Ag = 1,210,000, Acc = 1020^2 = 1,040,400, Ag/Acc - 1 = 0.163014;
 Ash,min = max(0.18*100*300*0.06*0.163014 = 52.82, 0.05*100*300*0.06 = 90) = 90 mm2;
 Ash,provided = pi*12^2/4 = 113.097; rho = 16*490.874/1,210,000 = 0.006491 (< 0.01).
"""
import math
import unittest
from components.nbc105.annex_a_rc_detailing import rc_column_confinement_requirement

BASE=dict(width_mm=1100,depth_mm=1100,clear_length_mm=3000,cover_mm=40,
          longitudinal_bar_diameter_mm=25,longitudinal_bar_count=16,
          hoop_diameter_mm=12,hoop_spacing_mm=100,leg_spacing_mm=250,
          fck_mpa=30,fy_hoop_mpa=500)

class ColumnConfinementTests(unittest.TestCase):
    def test_hand_values(self):
        r=rc_column_confinement_requirement(**BASE)
        self.assertEqual(r["lo_mm"],1100)
        self.assertEqual(r["special_spacing_limit_mm"],100)
        self.assertAlmostEqual(r["ash_required_mm2"],90.0,places=9)
        self.assertAlmostEqual(r["ash_provided_mm2"],113.0973355,places=6)
        self.assertAlmostEqual(r["longitudinal_ratio"],0.006491,places=6)
        self.assertAlmostEqual(r["core_area_outer_mm2"],1040400.0,places=6)

    def test_low_longitudinal_ratio_is_flagged_but_transverse_passes(self):
        r=rc_column_confinement_requirement(**BASE)
        self.assertFalse(r["checks"]["rho_between_0.01_and_0.04"])
        self.assertTrue(r["checks"]["ash_provided_ge_required"])
        self.assertTrue(r["checks"]["spacing_le_special_confinement_limit"])
        self.assertFalse(r["all_printed_minima_pass"])

    def test_adequate_ratio_passes_everything(self):
        kw=dict(BASE,longitudinal_bar_count=28,longitudinal_bar_diameter_mm=28)
        r=rc_column_confinement_requirement(**kw)
        self.assertGreaterEqual(r["longitudinal_ratio"],0.01)
        self.assertTrue(r["all_printed_minima_pass"])

    def test_wide_spacing_and_leg_spacing_fail(self):
        r=rc_column_confinement_requirement(**dict(BASE,hoop_spacing_mm=150,leg_spacing_mm=350))
        self.assertFalse(r["checks"]["spacing_le_special_confinement_limit"])
        self.assertFalse(r["checks"]["leg_spacing_le_300"])

    def test_small_column_short_length_uses_450_floor(self):
        r=rc_column_confinement_requirement(**dict(BASE,width_mm=300,depth_mm=300,clear_length_mm=1500,cover_mm=30,
                longitudinal_bar_diameter_mm=16,longitudinal_bar_count=8))
        self.assertEqual(r["lo_mm"],450)
        self.assertEqual(r["special_spacing_limit_mm"],75)

    def test_invalid_inputs_fail_closed(self):
        with self.assertRaises(ValueError):
            rc_column_confinement_requirement(**dict(BASE,cover_mm=600))
        with self.assertRaises(ValueError):
            rc_column_confinement_requirement(**dict(BASE,fck_mpa=float("nan")))

if __name__=="__main__":
    unittest.main()


def test_closed_link_checks_the_actual_cell_not_a_capped_dimension():
    from components.nbc105.annex_a_rc_detailing import rc_closed_link

    inputs = dict(gross_area_mm2=85_000, core_area_mm2=72_000, short_side_mm=240,
                  spacing_mm=60, longitudinal_diameter_mm=25, link_diameter_mm=12,
                  fck_mpa=45, fy_hoop_mpa=415)
    good = rc_closed_link(long_side_mm=300, **inputs)
    assert good["pass"]
    assert math.isclose(good["ash_required_mm2"], 97.5903614458, rel_tol=1e-8)
    assert not rc_closed_link(long_side_mm=301, **(inputs | {"core_area_mm2": 72_240}))["pass"]
    assert not rc_closed_link(long_side_mm=300, **(inputs | {"spacing_mm": 61}))["pass"]


def test_closed_link_uses_gross_section_dimension_for_pitch():
    from components.nbc105.annex_a_rc_detailing import rc_closed_link

    result = rc_closed_link(gross_area_mm2=60_000, core_area_mm2=147.5*247.5,
                            long_side_mm=247.5, short_side_mm=147.5,
                            section_least_dimension_mm=400, spacing_mm=50,
                            longitudinal_diameter_mm=20, link_diameter_mm=16,
                            fck_mpa=45, fy_hoop_mpa=415)
    assert result["max_spacing_mm"] == 100
    assert result["pass"]
