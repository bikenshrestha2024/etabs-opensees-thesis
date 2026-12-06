"""Ruiz, De La Rosa, Poveda, Zanon, Schafer and Wolf 2023, Hormigon y Acero 74(299-300), 187-198 (L087): hand-derivable checks of the Sargin curve of the prEN 1992-1-1:2022 draft and
of the steel-fibre equations (reference only). Printed Tables 2-4 are transcribed below as expected values for the equation checks.
[REF docs/source/components/sections/verified_source_values.py.md]
[REF L087 doi:10.33586/hya.2022.3092 Eqs. 1-8, 12, 16-23, Tables 1-4, Fig. 6]
No model default is changed and no NLTHA or native acceptance is implied."""
import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from components.sections import verified_source_values as vsv  # noqa: E402

P = "ruiz2023."
CLASSES = ("CODE_SPECIFIED: ", "DIRECT_PUBLISHED: ", "DERIVED_FROM_PUBLISHED: ", "DOCUMENTED_DISCREPANCY: ")
SC = (1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0, 6.0, 7.0, 8.0)
RATIO = {"a": 0.5, "b": 0.7, "c": 0.9, "d": 1.1, "e": 1.3}
T2 = {"a": (0.5, 0.8, 1.0, 1.3, 1.5, 1.8, 2.0, 2.3, 2.5, 3.0, 3.5, 4.0), "b": (0.7, 1.1, 1.4, 1.8, 2.1, 2.5, 2.8, 3.2, 3.5, 4.2, 4.9, 5.6),
      "c": (0.9, 1.4, 1.8, 2.3, 2.7, 3.2, 3.6, 4.1, 4.5, 5.4, 6.3, 7.2), "d": (1.1, 1.7, 2.2, 2.8, 3.3, 3.9, 4.4, 5.0, 5.5, 6.6, 7.7, 8.8),
      "e": (1.3, 2.0, 2.6, 3.3, 3.9, 4.6, 5.2, 5.9, 6.5, 7.8, 9.1, 10.4)}
T3_FCM = {"a": (22, 25, 28, 30, 32, 35, 36, 37, 40, 43, 46, 48), "b": (31, 34, 36, 38, 40, 42, 43, 45, 46, 49, 51, 53), "c": (40, 42, 44, 46, 47, 49, 50, 51, 53, 55, 56, 58),
          "d": (49, 51, 52, 53, 55, 56, 57, 58, 59, 60, 62, 63), "e": (58, 59, 60, 61, 62, 63, 64, 64, 65, 66, 67, 68)}
T4_EF1 = {"a": (2.0, 2.1, 2.3, 2.4, 2.4, 2.5, 2.6, 2.7, 2.8, 2.9, 3.0, 3.2), "b": (2.3, 2.4, 2.5, 2.5, 2.6, 2.7, 2.8, 2.8, 2.9, 3.0, 3.1, 3.3),
          "c": (2.5, 2.5, 2.6, 2.7, 2.8, 2.8, 2.9, 3.0, 3.0, 3.1, 3.2, 3.4), "d": (2.6, 2.7, 2.8, 2.8, 2.9, 3.0, 3.0, 3.1, 3.1, 3.2, 3.3, 3.5),
          "e": (2.8, 2.8, 2.9, 3.0, 3.0, 3.1, 3.1, 3.2, 3.2, 3.3, 3.4, 3.5)}
T4_EFU = {"a": (5.0, 5.3, 5.6, 5.9, 6.1, 6.3, 6.6, 6.8, 7.0, 7.4, 7.7, 8.1), "b": (5.6, 5.9, 6.1, 6.3, 6.5, 6.7, 6.9, 7.1, 7.3, 7.7, 8.0, 8.4),
          "c": (6.1, 6.3, 6.5, 6.7, 6.9, 7.1, 7.3, 7.4, 7.6, 8.0, 8.3, 8.6), "d": (6.5, 6.7, 6.9, 7.1, 7.2, 7.4, 7.6, 7.7, 7.9, 8.2, 8.6, 8.9),
          "e": (6.9, 7.0, 7.2, 7.4, 7.5, 7.7, 7.9, 8.0, 8.2, 8.5, 8.8, 9.1)}
T4_EFU1 = {"a": (6.6, 7.0, 7.4, 7.7, 8.1, 8.4, 8.7, 9.0, 9.3, 9.9, 10.4, 11.0), "b": (7.4, 7.7, 8.0, 8.3, 8.6, 8.9, 9.2, 9.5, 9.8, 10.3, 10.8, 11.4),
           "c": (8.0, 8.3, 8.6, 8.9, 9.1, 9.4, 9.7, 9.9, 10.2, 10.7, 11.2, 11.7), "d": (8.5, 8.8, 9.1, 9.3, 9.6, 9.8, 10.1, 10.3, 10.6, 11.1, 11.6, 12.1),
           "e": (9.0, 9.3, 9.5, 9.7, 10.0, 10.2, 10.4, 10.7, 10.9, 11.4, 11.9, 12.4)}


def v(key, unit=None):
    return vsv.value(P + key, unit)


class RegistryBlock(unittest.TestCase):
    def test_every_key_has_source_class_and_locator(self):
        ks = vsv.keys(P)
        self.assertEqual(len(ks), 59)
        for k in ks:
            e = vsv.get(k)
            self.assertEqual(e.source, "L087", k)
            self.assertTrue(e.meaning.startswith(CLASSES), k)
            self.assertTrue(e.locator, k)

    def test_class_groups(self):
        for pre, cls in (("derived.", "DERIVED_FROM_PUBLISHED: "), ("discrepancy.", "DOCUMENTED_DISCREPANCY: ")):
            for k in vsv.keys(P + pre):
                self.assertTrue(vsv.get(k).meaning.startswith(cls), k)
        self.assertEqual((len(vsv.keys(P + "derived.")), len(vsv.keys(P + "discrepancy."))), (3, 1))
        for k in vsv.keys(P + "plain.") + vsv.keys(P + "sfrc.uls") + vsv.keys(P + "sfrc.k_") + vsv.keys(P + "sfrc.eps_c1"):
            self.assertTrue(vsv.get(k).meaning.startswith("CODE_SPECIFIED: "), k)

    def test_units(self):
        self.assertAlmostEqual(v("plain.eps_cu1_cap"), 0.0035)                     # 3.5 per mille stored as a strain
        self.assertAlmostEqual(v("plain.eps_cu1_cap", "per_mille"), 3.5)
        self.assertEqual(vsv.get(P + "example.M_full_plastic").unit, "kN*m")
        self.assertEqual(v("example.fcd"), 19.8)
        self.assertAlmostEqual(v("example.slab_width", "mm"), 850.0)
        self.assertAlmostEqual(v("example.slab_width"), 0.85)                      # canonical metre


class PlainConcreteCurve(unittest.TestCase):
    def test_sargin_curve_by_hand(self):
        # k = 2: sigma / fcm = 2 eta - eta^2 (a parabola with its peak at eta = 1)
        self.assertAlmostEqual(vsv.ruiz2023_sargin_stress_ratio(0.5, 2.0), 0.75)
        self.assertAlmostEqual(vsv.ruiz2023_sargin_stress_ratio(1.5, 2.0), 0.75)
        for k in (1.5, 2.0, 2.0769, 3.2):
            self.assertAlmostEqual(vsv.ruiz2023_sargin_stress_ratio(0.0, k), 0.0, places=12)
            self.assertAlmostEqual(vsv.ruiz2023_sargin_stress_ratio(1.0, k), 1.0, places=12)   # peak at eta = 1 whatever k
            self.assertAlmostEqual(vsv.ruiz2023_sargin_stress_ratio(k, k), 0.0, places=12)     # axis intercept at eta = k (eta_u)
        # k = 3: (3 eta - eta^2) / (1 + eta); eta = 2 gives 2/3
        self.assertAlmostEqual(vsv.ruiz2023_sargin_stress_ratio(2.0, 3.0), 2.0 / 3.0)
        with self.assertRaises(ValueError):
            vsv.ruiz2023_sargin_stress_ratio(-0.1, 2.0)
        with self.assertRaises(ValueError):
            vsv.ruiz2023_sargin_stress_ratio(1.0, 0.0)

    def test_initial_tangent_is_1_05_ecm(self):
        # d(sigma/fcm)/d(eta) at 0 equals k, so the initial slope is k fcm / eps_c1 = 1.05 Ecm
        for fck in (20.0, 30.0, 50.0, 80.0):
            k = vsv.ruiz2023_sargin_k(fck)
            h = 1e-7
            slope_eta = vsv.ruiz2023_sargin_stress_ratio(h, k) / h
            self.assertAlmostEqual(slope_eta, k, places=5)
            self.assertAlmostEqual(k * vsv.en2023_fcm(fck) / vsv.en2023_eps_c1(fck), 1.05 * vsv.en2023_ecm(fck), places=6)

    def test_k_by_hand_and_with_explicit_modulus(self):
        # C30: fcm 38, eps_c1 = 0.7 x 38^(1/3) per mille, Ecm = 9500 x 38^(1/3)
        c = 38.0 ** (1.0 / 3.0)
        self.assertAlmostEqual(vsv.ruiz2023_sargin_k(30.0), 1.05 * (0.7 * c / 1000.0) * 9500.0 * c / 38.0, places=12)
        self.assertAlmostEqual(vsv.ruiz2023_sargin_k(30.0), v("derived.k_plain_C30"), places=12)
        self.assertAlmostEqual(vsv.ruiz2023_sargin_k(30.0), 2.0769, places=4)
        self.assertAlmostEqual(vsv.ruiz2023_sargin_k(30.0, ecm_mpa=33000.0), 1.05 * (0.7 * c / 1000.0) * 33000.0 / 38.0, places=12)
        with self.assertRaises(ValueError):
            vsv.ruiz2023_sargin_k(30.0, ecm_mpa=0.0)

    def test_secant_modulus_is_close_to_ecm(self):
        # the secant to 0.4 fcm is within 10 percent below Ecm (Sec. 3.1 says k enforces the secant Ecm)
        for fck in (20.0, 30.0, 40.0, 60.0):
            k = vsv.ruiz2023_sargin_k(fck)
            fcm, e1, ecm = vsv.en2023_fcm(fck), vsv.en2023_eps_c1(fck), vsv.en2023_ecm(fck)
            # solve sigma/fcm = 0.4 on the ascending branch by bisection
            lo, hi = 0.0, 1.0
            for _ in range(80):
                mid = 0.5 * (lo + hi)
                lo, hi = (mid, hi) if vsv.ruiz2023_sargin_stress_ratio(mid, k) < 0.4 else (lo, mid)
            secant = 0.4 * fcm / (lo * e1)
            self.assertTrue(0.88 * ecm < secant < 1.0 * ecm, (fck, secant / ecm))

    def test_the_draft_constants_equal_the_published_en2023_values(self):
        pairs = (("plain.eps_c1_coeff", "en2023.eps_c1_coeff"), ("plain.eps_c1_cap", "en2023.eps_c1_cap"), ("plain.eps_cu1_base", "en2023.eps_cu1_base"),
                 ("plain.eps_cu1_coeff", "en2023.eps_cu1_coeff"), ("plain.eps_cu1_fcm_ref", "en2023.eps_cu1_fcm_ref"), ("plain.eps_cu1_cap", "en2023.eps_cu1_cap"))
        for a, b in pairs:
            self.assertEqual(v(a), vsv.value(b), a)
        self.assertEqual(v("plain.uls_eps_cu"), vsv.value("en2023.eps_cu1_cap"))

    def test_cap_of_eps_cu1_binds_below_fcm_56_9_mpa(self):
        # 2.8 + 14 r^4 = 3.5 at r^4 = 0.05, r = 0.4729, fcm = 108 (1 - r) = 56.9 MPa, i.e. fck = 48.9 MPa
        self.assertAlmostEqual(108.0 * (1.0 - 0.05 ** 0.25), 56.9, places=1)
        self.assertEqual(vsv.en2023_eps_cu1(20.0), 0.0035)             # fcm 28: formula gives 7.0 per mille
        self.assertEqual(vsv.en2023_eps_cu1(48.0), 0.0035)             # fcm 56: 3.55 per mille
        self.assertAlmostEqual(vsv.en2023_eps_cu1(49.0), (2.8 + 14.0 * (1.0 - 57.0 / 108.0) ** 4) / 1000.0, places=12)
        self.assertLess(vsv.en2023_eps_cu1(49.0), 0.0035)              # fcm 57: 3.496 per mille
        self.assertAlmostEqual(vsv.en2023_eps_cu1(90.0), 0.0028010, places=6)   # fcm 98: 2.8 + 14 (0.0926)^4
        self.assertTrue(all(vsv.en2023_eps_cu1(f) <= v("plain.eps_cu1_cap") + 1e-15 for f in range(12, 101, 4)))

    def test_plain_uls_strains_are_the_non_fibre_values(self):
        self.assertEqual((v("plain.uls_eps_c2"), v("plain.uls_eps_cu")), (0.0020, 0.0035))
        self.assertGreater(v("sfrc.uls_eps_c2"), v("plain.uls_eps_c2"))
        self.assertGreater(v("sfrc.uls_eps_cu"), v("plain.uls_eps_cu"))


class SteelFibreEquations(unittest.TestCase):
    def test_eq1_eq2_by_hand(self):
        # fcm 64: cube root 4; fR,1k 4.0: 0.7 x 4 x 1.12 = 3.136 per mille ; k = 1 + 20 / sqrt(82 - 8.8)
        self.assertAlmostEqual(vsv.ruiz2023_sfrc_eps_c1(64.0, 4.0), 0.7 * 4.0 * 1.12 / 1000.0, places=12)
        self.assertAlmostEqual(vsv.ruiz2023_sfrc_k_descending(4.0), 1.0 + 20.0 / math.sqrt(73.2), places=12)
        self.assertAlmostEqual(vsv.ruiz2023_sfrc_eps_c1(64.0, 0.0), 0.0028, places=12)         # no fibres: plain Eq. 5 without the cap
        self.assertAlmostEqual(vsv.ruiz2023_sfrc_k_descending(0.0), 1.0 + 20.0 / math.sqrt(82.0), places=12)
        for bad in ((0.0, 1.0), (30.0, -1.0)):
            with self.assertRaises(ValueError):
                vsv.ruiz2023_sfrc_eps_c1(*bad)
        with self.assertRaises(ValueError):
            vsv.ruiz2023_sfrc_k_descending(82.0 / 2.2 + 0.1)

    def test_eq21_by_hand(self):
        # class a, SC 1.0: fR,1k 1.0 and fR,3k 0.5 -> (-1.77 + 1.807 + 4.56) / (0.1839 + 0.02203) = 4.597 / 0.20593
        self.assertAlmostEqual(vsv.ruiz2023_sfrc_fcm_for_class(1.0, 0.5), 4.597 / 0.20593, places=9)
        self.assertAlmostEqual(vsv.ruiz2023_sfrc_fcm_for_class(1.0, 0.5), 22.32, places=2)
        # C35/45 4.0b of the example needs fcm 43.5 MPa (Table 3 prints 43; the paper says at least 43 MPa)
        self.assertAlmostEqual(vsv.ruiz2023_sfrc_fcm_for_class(4.0, 2.8), 43.53, places=2)
        with self.assertRaises(ValueError):
            vsv.ruiz2023_sfrc_fcm_for_class(0.0, 1.0)

    def test_table2_ratios_give_the_printed_fr3k_rows(self):
        for c, row in T2.items():
            self.assertEqual(v(f"sfrc.table2.ratio_{c}"), RATIO[c])
            self.assertEqual(tuple(round(RATIO[c] * sc + 1e-9, 1) for sc in SC), row, c)

    def test_table3_fcm_reproduces_from_eq21_except_one_printed_value(self):
        worst = 0.0
        for c in "abcde":
            for sc, printed in zip(SC, T3_FCM[c]):
                calc = vsv.ruiz2023_sfrc_fcm_for_class(sc, RATIO[c] * sc)
                if (c, sc) == ("a", 4.5):
                    self.assertEqual(printed, v("discrepancy.table3_fcm_class_a_SC45_printed"))
                    self.assertAlmostEqual(calc, 38.59, places=2)
                    self.assertGreater(calc - printed, 1.5)
                    continue
                worst = max(worst, abs(calc - printed))
                self.assertLess(abs(calc - printed), 1.0, (c, sc, calc, printed))    # printed values are rounded or truncated to whole MPa
        self.assertLess(worst, 1.0)

    def test_table4_strains_reproduce_from_eqs_1_2_and_23(self):
        for c in "abcde":
            for i, sc in enumerate(SC):
                fcm = vsv.ruiz2023_sfrc_fcm_for_class(sc, RATIO[c] * sc)
                e1 = vsv.ruiz2023_sfrc_eps_c1(fcm, sc)
                k = vsv.ruiz2023_sfrc_k_descending(sc)
                s_r = v("sfrc.sigR_over_fcm_const") + v("sfrc.sigR_over_fcm_slope") * sc          # sigma_R / fcm of Eq. 12
                efu = e1 * (2.0 / 3.0 * ((k - 1.0) - 0.75 * (k - 3.0) * s_r) + 1.0)                 # Eq. 23 with eps_f2 = eps_f1
                self.assertAlmostEqual(e1 * 1000.0, T4_EF1[c][i], delta=0.051, msg=(c, sc, "ef1"))
                self.assertAlmostEqual(k * e1 * 1000.0, T4_EFU1[c][i], delta=0.051, msg=(c, sc, "efu1"))
                self.assertAlmostEqual(efu * 1000.0, T4_EFU[c][i], delta=0.051, msg=(c, sc, "efu"))

    def test_annex_values_lie_among_the_class_values_as_the_text_states(self):
        # constants 0.0025 and 0.0060 roughly coincide with class 3.0 a (2.4, 6.1) and 2.0 b (2.5, 6.1); 1.0 a gives 2.0 and 5.0, 8.0 e gives 3.5 and 9.1
        self.assertAlmostEqual(v("sfrc.uls_eps_c2") * 1000.0, T4_EF1["a"][4], delta=0.11)
        self.assertAlmostEqual(v("sfrc.uls_eps_cu") * 1000.0, T4_EFU["a"][4], delta=0.11)
        self.assertAlmostEqual(v("sfrc.uls_eps_c2") * 1000.0, T4_EF1["b"][2], delta=0.011)
        self.assertEqual((T4_EF1["a"][0], T4_EFU["a"][0], T4_EF1["e"][-1], T4_EFU["e"][-1]), (2.0, 5.0, 3.5, 9.1))
        self.assertLess(T4_EF1["a"][0] / 1000.0, v("sfrc.uls_eps_c2"))               # constants overestimate the weaker classes
        self.assertGreater(T4_EF1["e"][-1] / 1000.0, v("sfrc.uls_eps_c2"))           # and underestimate the stronger ones

    def test_table1_statistics_and_the_strain_chain(self):
        self.assertAlmostEqual(v("derived.eps_fu_over_eps_f2_from_table1"), 2.0 / 3.0 * v("sfrc.table1.W2.mean") / v("sfrc.table1.W1.mean") + 1.0)
        self.assertAlmostEqual(v("derived.eps_fu_over_eps_f2_from_table1"), v("sfrc.text.eps_fu_over_eps_f2"), delta=0.0051)
        self.assertAlmostEqual(v("derived.eps_f2_from_W1"), v("sfrc.text.eps_f2_from_W1"), places=12)
        self.assertAlmostEqual(v("sfrc.text.eps_f2_from_W1") * v("sfrc.text.eps_fu_over_eps_f2"), v("sfrc.text.eps_fu_for_0029"), delta=0.00005)
        self.assertAlmostEqual(v("sfrc.uls_eps_c2") * v("sfrc.text.eps_fu_over_eps_f2"), v("sfrc.text.eps_fu_for_0025"), delta=0.0001)   # 0.00575 printed 0.0057
        self.assertEqual(v("sfrc.text.energy_up_to_peak_increase_pct"), round((v("sfrc.table1.W1.mean") - 1.0) * 100.0))
        self.assertEqual(v("sfrc.text.energy_post_peak_increase_pct"), round((v("sfrc.table1.W2.mean") - 1.0) * 100.0))
        for w in ("W1", "W2"):
            self.assertTrue(v(f"sfrc.table1.{w}.min") < v(f"sfrc.table1.{w}.mean") < v(f"sfrc.table1.{w}.max"))
        self.assertEqual(v("sfrc.uls_eps_cu"), 0.0060)
        self.assertEqual(v("sfrc.database.compression_tests") + v("sfrc.database.flexural_tests"), 681.0)

    def test_eq12_and_eq20_agree_on_sigma_r(self):
        # Eq. 12 gives sigma_R/fcm; Eq. 20 gives sigma_R in MPa; Eq. 21 is their ratio, so the product returns Eq. 20
        for sc, r in ((1.0, 0.5), (4.0, 0.7), (8.0, 1.3)):
            fcm = vsv.ruiz2023_sfrc_fcm_for_class(sc, r * sc)
            eq12 = (0.1839 + 0.02203 * sc) * fcm
            eq20 = -1.77 + 1.807 * sc + 9.12 * r
            self.assertAlmostEqual(eq12, eq20, places=9)


class CompositeExample(unittest.TestCase):
    def test_gains_against_the_en1994_reference(self):
        ref = v("example.M_simple_en1994_2005")
        for m, pct in (("M_simple_pren1994_2021", "gain_simple_pct"), ("M_advanced_plain", "gain_advanced_plain_pct"), ("M_advanced_sfrc", "gain_advanced_sfrc_pct")):
            self.assertAlmostEqual((v("example." + m) / ref - 1.0) * 100.0, v("example." + pct), delta=0.051, msg=m)
        # the abstract rounds 15.4 to 15 percent
        self.assertAlmostEqual(v("example.gain_advanced_sfrc_pct"), 15.0, delta=0.5)
        self.assertLess(v("example.M_advanced_sfrc"), v("example.M_full_plastic"))

    def test_fig7_end_ratios_follow_from_the_resistances(self):
        # the SFRC curve ends at 98.1 percent of the full-plastic moment: 0.981 x 3132 = 3072.5 against the tabulated 3071
        self.assertAlmostEqual(v("example.fig7_sfrc_ratio_pct") / 100.0 * v("example.M_full_plastic"), v("example.M_advanced_sfrc"), delta=2.0)
        self.assertAlmostEqual(v("example.fig7_plain_ratio_pct") / 100.0 * v("example.M_full_plastic"), 2875.0, delta=1.0)
        self.assertLess(v("example.fig7_plain_ratio_pct"), v("example.fig7_sfrc_ratio_pct"))
        self.assertEqual(v("example.ductility_gain_pct"), 100.0)

    def test_fcd_matches_a_c35_45_grade(self):
        # fcd = fck / 1.5 = 35 / 1.5 = 23.3 MPa for alpha_cc 1; 19.8 MPa corresponds to alpha_cc x fck / gamma_c = 0.85 x 35 / 1.5
        self.assertAlmostEqual(0.85 * 35.0 / 1.5, v("example.fcd"), delta=0.05)


class ReferenceOnly(unittest.TestCase):
    def test_no_building_model_module_reads_the_ruiz_keys(self):
        import re
        pat = re.compile(r"ruiz2023")
        readers = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "components").rglob("*.py") if pat.search(p.read_text(encoding="utf-8", errors="ignore")))
        self.assertEqual(readers, ["components/sections/verified_source_values.py"])

    def test_model_layer_eps_c1_and_eps_cu1_are_unchanged(self):
        self.assertAlmostEqual(vsv.en2023_eps_c1(30.0), 0.7 * 38.0 ** (1.0 / 3.0) / 1000.0, places=12)
        self.assertEqual(vsv.en2023_eps_c1(100.0), 0.0028)                           # cap
        self.assertEqual(vsv.en2023_eps_cu1(20.0), 0.0035)


if __name__ == "__main__":
    unittest.main()
