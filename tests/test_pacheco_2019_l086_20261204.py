"""Pacheco, de Brito, Chastre and Evangelista 2019, J. Adv. Concr. Technol. 17(3), 102-125 (L086): hand-derivable checks of Table 1 relations, Tables 2-5 and Eq. 10.
[REF docs/source/components/sections/verified_source_values.py.md]
[REF L086 doi:10.3151/jact.17.3.102 Table 1 Eqs. 2-8, Tables 2-5, Eqs. 9-11]
Reference values only: the model layer keeps its own EN 1992-1-1:2023 and fib 2010 relations; no NLTHA or native acceptance is implied."""
import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from components.sections import verified_source_values as vsv  # noqa: E402

P = "pacheco2019."
CLASSES = ("CODE_SPECIFIED: ", "DIRECT_PUBLISHED: ", "DERIVED_FROM_PUBLISHED: ", "DOCUMENTED_DISCREPANCY: ")


def v(key, unit=None):
    return vsv.value(P + key, unit)


class RegistryBlock(unittest.TestCase):
    def test_every_key_has_source_class_and_locator(self):
        ks = vsv.keys(P)
        self.assertEqual(len(ks), 95)
        for k in ks:
            e = vsv.get(k)
            self.assertEqual(e.source, "L086", k)
            self.assertTrue(e.meaning.startswith(CLASSES), k)
            self.assertTrue(e.locator, k)

    def test_class_groups(self):
        for pre, cls in (("derived.", "DERIVED_FROM_PUBLISHED: "), ("discrepancy.", "DOCUMENTED_DISCREPANCY: ")):
            for k in vsv.keys(P + pre):
                self.assertTrue(vsv.get(k).meaning.startswith(cls), k)
        self.assertEqual((len(vsv.keys(P + "derived.")), len(vsv.keys(P + "discrepancy."))), (4, 2))
        for k in vsv.keys(P + "table"):
            self.assertTrue(vsv.get(k).meaning.startswith("DIRECT_PUBLISHED: "), k)
        for k in vsv.keys(P + "Ecm.") + vsv.keys(P + "fctm.ec2008") + vsv.keys(P + "fctm.draft2017"):
            self.assertTrue(vsv.get(k).meaning.startswith("CODE_SPECIFIED: "), k)

    def test_table_sizes(self):
        self.assertEqual((len(vsv.keys(P + "table2.theta_E")), len(vsv.keys(P + "table2.ratio")), len(vsv.keys(P + "table3."))), (15, 3, 15))
        self.assertEqual((len(vsv.keys(P + "table4.theta_fct")), len(vsv.keys(P + "table4.ratio")), len(vsv.keys(P + "table5."))), (4, 4, 8))

    def test_no_collision_with_other_sources(self):
        self.assertTrue(all(vsv.get(k).source == "L068" for k in vsv.keys("en2023.")))
        self.assertTrue(all(vsv.get(k).source == "L066" for k in vsv.keys("fib2010.")))


class Table1ByHand(unittest.TestCase):
    def test_draft_tensile_strength_branches(self):
        # fcm 48 -> fck 40 (C40): 0.30 x 40^(2/3) ; fcm 68 -> fck 60: 1.10 x 60^(1/3)
        self.assertAlmostEqual(vsv.pacheco2019_fctm_draft2017(48.0), 0.30 * 40.0 ** (2.0 / 3.0), places=12)
        self.assertAlmostEqual(vsv.pacheco2019_fctm_draft2017(48.0), 3.50882, places=4)
        self.assertAlmostEqual(vsv.pacheco2019_fctm_draft2017(68.0), 1.10 * 60.0 ** (1.0 / 3.0), places=12)
        self.assertAlmostEqual(vsv.pacheco2019_fctm_draft2017(68.0), 4.30635, places=4)
        # at the class limit C50 (fcm 58) the first branch applies
        self.assertAlmostEqual(vsv.pacheco2019_fctm_draft2017(58.0), 0.30 * 50.0 ** (2.0 / 3.0), places=12)
        with self.assertRaises(ValueError):
            vsv.pacheco2019_fctm_draft2017(8.0)

    def test_draft_modulus(self):
        # fcm 64 gives the exact cube root 4
        self.assertAlmostEqual(vsv.pacheco2019_ecm_draft2017(64.0), 40000.0, places=7)
        self.assertAlmostEqual(vsv.pacheco2019_ecm_draft2017(64.0, "basalt"), 48000.0, places=7)
        self.assertAlmostEqual(vsv.pacheco2019_ecm_draft2017(64.0, "sandstone"), 28000.0, places=7)
        self.assertAlmostEqual(vsv.pacheco2019_ecm_draft2017(64.0, "limestone"), 36000.0, places=7)
        self.assertAlmostEqual(vsv.pacheco2019_ecm_draft2017(64.0, "recycled"), 28000.0, places=7)
        with self.assertRaises(ValueError):
            vsv.pacheco2019_ecm_draft2017(64.0, "granite")      # the text gives no alpha for granite
        with self.assertRaises(ValueError):
            vsv.pacheco2019_ecm_draft2017(0.0)

    def test_the_other_code_relations_by_hand(self):
        fcm = 40.0
        self.assertAlmostEqual(v("Ecm.ec2008.coeff") * (fcm / 10.0) ** v("Ecm.ec2008.exp"), 22000.0 * 4.0 ** 0.3, places=7)
        self.assertAlmostEqual(v("Ecm.mc2010.coeff") * (fcm / 10.0) ** v("Ecm.mc2010.exp"), 21500.0 * 4.0 ** (1.0 / 3.0), places=7)
        self.assertAlmostEqual(v("Ecm.aci.coeff") * 36.0 ** v("Ecm.aci.exp"), 4700.0 * 6.0, places=9)            # fcm 36: sqrt = 6
        self.assertAlmostEqual(v("fctm.aci.splitting_coeff") * 25.0 ** v("fctm.aci.splitting_exp"), 0.56 * 5.0, places=12)
        self.assertAlmostEqual(v("fctm.ec2008.ln_coeff_gt_C50") * math.log(1.0 + 68.0 / v("fctm.ec2008.ln_divisor_gt_C50")), 2.12 * math.log(7.8), places=12)

    def test_alpha_values_and_conversion_constants(self):
        self.assertEqual([vsv.pacheco2019_alpha(a) for a in ("quartzite", "basalt", "sandstone", "limestone", "recycled")], [1.0, 1.2, 0.7, 0.9, 0.7])
        self.assertEqual((v("fcm_offset"), v("fctm.class_limit"), v("fctm.fractile_005_factor"), v("fctm.fractile_095_factor")), (8.0, 50.0, 0.7, 1.3))
        self.assertEqual(v("fctm.splitting_to_uniaxial"), 1.0)
        self.assertEqual((v("cylinder.standard_diameter", "mm"), v("cylinder.small_diameter", "mm")), (150.0, 100.0))


class CrossChecksAgainstOtherRegisteredSources(unittest.TestCase):
    def test_draft_tensile_strength_equals_the_published_en2023_relation(self):
        # the 2017 draft written in fcm - 8 is the published relation written in fck
        for fck in (12.0, 25.0, 30.0, 40.0, 50.0, 55.0, 60.0, 80.0):
            self.assertAlmostEqual(vsv.pacheco2019_fctm_draft2017(fck + 8.0), vsv.en2023_fctm(fck), places=12, msg=fck)
        self.assertEqual((v("fctm.draft2017.coeff_le_C50"), v("fctm.draft2017.coeff_gt_C50")), (vsv.value("en2023.fctm_coeff_le_C50"), vsv.value("en2023.fctm_coeff_gt_C50")))
        self.assertEqual(v("fctm.class_limit"), vsv.value("en2023.fctm_class_limit"))
        self.assertEqual(v("fcm_offset"), vsv.value("en2023.fcm_offset"))

    def test_draft_modulus_differs_from_en2023_by_the_documented_five_percent(self):
        self.assertEqual(v("discrepancy.draft2017_kE_vs_en2023_default"), v("Ecm.draft2017.coeff"))
        self.assertEqual(vsv.value("en2023.kE_default"), 9500.0)
        self.assertAlmostEqual(v("derived.draft2017_over_en2023_kE_quartzite"), 10000.0 / 9500.0)
        self.assertAlmostEqual(vsv.pacheco2019_ecm_draft2017(48.0) / vsv.en2023_ecm(40.0), 10000.0 / 9500.0, places=12)
        # the published relation reproduces the draft when kE is set to the draft coefficient
        self.assertAlmostEqual(vsv.en2023_ecm(40.0, kE=10000.0), vsv.pacheco2019_ecm_draft2017(48.0), places=9)

    def test_model_code_and_aci_constants_equal_the_other_registered_copies(self):
        self.assertEqual(v("Ecm.mc2010.coeff"), vsv.value("fib2010.Ec0"))
        self.assertEqual(v("fctm.ec2008.ln_coeff_gt_C50"), vsv.value("fib2010.fctm.coeff_gt_C50"))
        self.assertEqual(v("Ecm.aci.coeff"), vsv.value("ji2023.model.Ec_coeff"))
        self.assertEqual(v("Ecm.aci.coeff"), vsv.value("chang_mander1994.review.Ec.aci_sqrt"))

    def test_table2_theta_ratio_between_codes_follows_the_formula_ratio(self):
        # same Ec,actual: theta_2008 / theta_MC = Ec_MC / Ec_2008 over fcm 20-100 MPa, within the 0.05 rounding of the paper (0.05 / 0.80 = 0.0625)
        ratios = [(21500.0 * (f / 10.0) ** (1.0 / 3.0)) / (22000.0 * (f / 10.0) ** 0.3) for f in range(20, 101, 5)]
        self.assertAlmostEqual(min(ratios), 1.0, delta=0.005)
        self.assertAlmostEqual(max(ratios), 1.055, delta=0.001)
        for agg in ("LS", "QZ", "BS", "GR", "RA"):
            r = v(f"table2.theta_E.{agg}.ec2008") / v(f"table2.theta_E.{agg}.mc2010_draft2017")
            self.assertTrue(min(ratios) - 0.065 <= r <= max(ratios) + 0.065, (agg, r))

    def test_text_trends_hold_in_table2(self):
        # LS and RA are under-estimated by all codes except ACI: theta above 1 for the three code families only
        for agg in ("LS", "RA"):
            self.assertGreater(v(f"table2.theta_E.{agg}.ec2008"), 1.0)
            self.assertGreater(v(f"table2.theta_E.{agg}.mc2010_draft2017"), 1.0)
        self.assertLess(v("table2.theta_E.RA.aci"), 1.0)
        self.assertLess(v("table2.theta_E.GR.ec2008"), 1.0)                    # alpha of granite is too high
        # ACI has no alpha: its theta differs most between aggregates in the opposite direction for basalt
        self.assertGreater(v("table2.theta_E.BS.aci"), v("table2.theta_E.BS.ec2008"))
        # the recycled alpha 0.7 with theta 1.20 acts like alpha 0.84
        self.assertAlmostEqual(v("derived.alpha_effective_recycled_draft2017"), vsv.pacheco2019_alpha("recycled") * v("table2.theta_E.RA.mc2010_draft2017"))
        self.assertAlmostEqual(v("derived.alpha_effective_recycled_draft2017"), 0.84)


class Eq10AndTables(unittest.TestCase):
    def test_design_factors_by_hand(self):
        self.assertAlmostEqual(v("derived.design_factor_E"), 1.0 - 0.8 * 1.5 * 0.12)
        self.assertAlmostEqual(v("derived.design_factor_E"), 0.856)
        self.assertAlmostEqual(v("derived.design_factor_fct"), 0.82)
        self.assertAlmostEqual(vsv.pacheco2019_design_theta(1.0, 0.12), 0.856)
        self.assertAlmostEqual(vsv.pacheco2019_design_theta(1.0, 0.0), 1.0)
        self.assertAlmostEqual(vsv.pacheco2019_design_theta(2.0, 0.1, beta=1.0, alpha_r=0.5), 1.9)
        with self.assertRaises(ValueError):
            vsv.pacheco2019_design_theta(0.0, 0.12)

    def test_table3_reproduces_from_eq10_within_rounding(self):
        for agg in ("LS", "QZ", "BS", "GR", "RA"):
            for code in ("ec2008", "mc2010_draft2017", "aci"):
                calc = vsv.pacheco2019_design_theta(v(f"table2.theta_E.{agg}.{code}"), v("theta.E.cov"))
                self.assertAlmostEqual(calc, v(f"table3.theta_Ed.{agg}.{code}"), delta=0.0061, msg=(agg, code))
        # one of them by hand: LS under EC2:2008, 1.20 x 0.856 = 1.0272 printed as 1.03
        self.assertAlmostEqual(v("table2.theta_E.LS.ec2008") * 0.856, 1.0272)

    def test_table5_design_value_and_fractiles_reproduce(self):
        for morph in ("CNA", "CRA"):
            avg = v(f"table4.theta_fct.{morph}.ec2008_mc2010_draft2017")
            self.assertAlmostEqual(avg * v("derived.design_factor_fct"), v(f"table5.theta_fctd.{morph}.ec2008_mc2010_draft2017"), delta=0.0061)
            aci = v(f"table4.theta_fct.{morph}.aci")
            self.assertAlmostEqual(aci * v("derived.design_factor_fct"), v(f"table5.theta_fctd.{morph}.aci"), delta=0.0061)
            # normal fractiles with z = 1.645 (the standard normal 5 and 95 percent values; z is not printed in the paper)
            self.assertAlmostEqual(avg * (1.0 - 1.645 * v("theta.fct.cov")), v(f"table5.theta_fctk005.{morph}"), delta=0.0061)
            self.assertAlmostEqual(avg * (1.0 + 1.645 * v("theta.fct.cov")), v(f"table5.theta_fctk095.{morph}"), delta=0.0061)

    def test_fractile_theta_exceed_the_code_factors_as_the_paper_states(self):
        # the code takes fctk,0.05 = 0.7 fctm and fctk,0.95 = 1.3 fctm; the data give 0.90-0.94 and 1.50-1.56 of the code fctm
        for morph in ("CNA", "CRA"):
            self.assertGreater(v(f"table5.theta_fctk005.{morph}"), v("fctm.fractile_005_factor"))
            self.assertGreater(v(f"table5.theta_fctk095.{morph}"), v("fctm.fractile_095_factor"))

    def test_cylinder_size_and_cov_statements(self):
        self.assertEqual(v("theta.E.cov"), 0.12)
        self.assertEqual(v("theta.fct.cov"), 0.15)
        self.assertEqual((v("table2.ratio_100_150.LS"), v("table2.ratio_100_150.RA")), (0.90, 0.95))
        self.assertEqual((v("table2.ratio_100_150.GR"), v("discrepancy.GR_ratio_100_150_actual_vs_recommended")), (0.90, 1.05))
        self.assertGreater(v("discrepancy.GR_ratio_100_150_actual_vs_recommended"), 1.0)
        self.assertTrue(all(v(f"table4.ratio_100_150.{m}.{c}") < 1.0 for m in ("CNA", "CRA") for c in ("ec2008_mc2010_draft2017", "aci")))

    def test_mean_theta_accessor(self):
        self.assertEqual(vsv.pacheco2019_mean_theta_E("LS"), 1.15)
        self.assertEqual(vsv.pacheco2019_mean_theta_E("LS", "ec2008"), 1.20)
        self.assertAlmostEqual(vsv.pacheco2019_mean_theta_E("LS", "ec2008", 100), 1.20 * 0.90)
        self.assertAlmostEqual(vsv.pacheco2019_mean_theta_E("RA", "aci", 100), 0.90 * 0.95)
        for bad in (("QZ", "aci", 100), ("BS", "aci", 100), ("XX", "aci", 150), ("LS", "none", 150), ("LS", "aci", 120)):
            with self.assertRaises(ValueError):
                vsv.pacheco2019_mean_theta_E(*bad)

    def test_text_numbers(self):
        self.assertEqual((v("weighting.mid_range_factor"), v("sls.beta"), v("sls.alpha_R_form"), v("sls.service_life_years")), (3.0, 1.5, 0.8, 50.0))
        self.assertEqual((v("aci.fct_rel_error_70_90_pct"), v("fct.test_above_fc"), v("database.age_days"), v("theta.fct.rounding")), (20.0, 70.0, 28.0, 0.05))


class ReferenceOnly(unittest.TestCase):
    def test_no_building_model_module_reads_the_pacheco_keys(self):
        import re
        pat = re.compile(r"pacheco2019")
        readers = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "components").rglob("*.py") if pat.search(p.read_text(encoding="utf-8", errors="ignore")))
        self.assertEqual(readers, ["components/sections/verified_source_values.py"])

    def test_model_layer_still_uses_the_published_en2023_default(self):
        self.assertEqual(vsv.value("en2023.kE_default"), 9500.0)
        self.assertAlmostEqual(vsv.en2023_ecm(40.0), 9500.0 * 48.0 ** (1.0 / 3.0), places=9)


if __name__ == "__main__":
    unittest.main()
