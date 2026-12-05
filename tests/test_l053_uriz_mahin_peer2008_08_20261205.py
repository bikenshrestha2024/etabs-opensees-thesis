"""Checks for the L053 full read (Uriz and Mahin 2008, PEER 2008/08, 401 pages) of 2026-12-05. [REF L053]

Expected values are numbers printed in the report (tables, worked examples) or hand-worked from its printed equations;
each test names the plausible wrong implementation it catches. Report page = PDF page minus 21 to 25 (see the ledger in
engineering/agent_edits/20261205_L053_uriz_mahin_peer2008_08.md). Comparison only: nothing here is applied to the
building model, and a passing test is not engineering acceptance.
"""
import math
import unittest

from components.sections import devices as D
from components.sections import steel_brace_models as S
from components.sections import verified_source_values as V


class FatigueParameters(unittest.TestCase):
    def test_section_5_4_parameter_sets(self):
        # Sec. 5.4 (pp. 123-125) and Table 6.16 (p. 224). Wrong implementation caught: the Karamanci-Lignos eps0 formula
        # (L090) or m = -0.300 being returned for the Uriz-Mahin HSS brace.
        exp = {"wide_flange": (-0.458, 0.191), "hss_brace_reinforced": (-0.5, 0.095),
               "hss_net_section_unreinforced": (-0.458, 0.091), "brb_single_test": (-0.458, 0.12),
               "rebar_brown_kunnath": (-0.43, 0.081)}
        for comp, (m, e0) in exp.items():
            p = S.uriz_fatigue_parameters(comp)
            self.assertAlmostEqual(p["m"], m, places=12, msg=comp)
            self.assertAlmostEqual(p["E0"], e0, places=12, msg=comp)
            self.assertEqual(p["source"], S.SOURCE_LABEL[S.URIZ])
        with self.assertRaises(ValueError):
            S.uriz_fatigue_parameters("pipe")

    def test_wf_eps0_text_versus_figure_is_documented(self):
        # Registry/schema guard (no code path): Sec. 5.3.4 text (p. 112) prints 0.190; Fig. 5.6, Sec. 5.4 and Table 6.16 print 0.191.
        # Both are kept; the function path is checked by FatigueParameters.test_section_5_4_parameter_sets.
        self.assertEqual(V.value("uriz2008.discrepancy.wf_eps0_text_sec5_3_4"), 0.190)
        self.assertEqual(V.value("uriz2008.fatigue.wf.eps0"), 0.191)
        self.assertTrue(V.get("uriz2008.discrepancy.wf_eps0_text_sec5_3_4").meaning.startswith("DOCUMENTED_DISCREPANCY"))

    def test_brb_m_is_negative(self):
        # Sec. 5.4 (p. 124) text says "m equal to 0.458" but the parenthesis prints m = -0.458. Wrong: sign dropped,
        # which would make Nf grow with strain range.
        self.assertLess(S.uriz_fatigue_parameters("brb_single_test")["m"], 0.0)


class CoffinMansonMiner(unittest.TestCase):
    def test_eq_5_5_round_trip_and_one_cycle_at_eps0(self):
        # Eq. 5.5 eps_i = eps0 Nf^m. At eps_i = eps0 one complete cycle fails (p. 101). Wrong: Nf = (eps0/eps)^m (inverted).
        self.assertAlmostEqual(S.coffin_manson_cycles_to_failure(0.095, 0.095, -0.5), 1.0, places=12)
        nf = S.coffin_manson_cycles_to_failure(0.03, 0.095, -0.5)
        self.assertAlmostEqual(nf, (0.03 / 0.095) ** (-2.0), places=10)  # 10.03 cycles, hand value
        self.assertAlmostEqual(0.095 * nf ** -0.5, 0.03, places=12)

    def test_eqs_5_6_to_5_8_and_appendix_a(self):
        # Full cycle adds 1/Nf, half cycle 1/(2 Nf) (Eqs. 5.7, 5.8; Appendix A: DI += 1/|(X/E0)^(1/m)|).
        # Wrong implementation caught: half cycles counted as full (doubles their damage).
        e0, m = 0.191, -0.458
        nf = lambda x: (x / e0) ** (1.0 / m)
        d = S.uriz_miner_damage([0.02, 0.02], [0.05], e0, m)
        self.assertAlmostEqual(d, 2.0 / nf(0.02) + 0.5 / nf(0.05), places=12)
        self.assertAlmostEqual(S.uriz_miner_damage([], [e0], e0, m), 0.5, places=12)


class BRBCumulative(unittest.TestCase):
    def test_sec_5_4_example_300_over_12_is_25_cycles(self):
        # Sec. 5.4 (p. 124): Nf = 300/(4 (4 - 1)) = 25 at mu = 4. Wrong: one excursion per cycle (2 (mu - 1)) gives 50.
        self.assertAlmostEqual(S.brb_cycles_to_failure_cumulative(4.0), 25.0, places=12)
        self.assertAlmostEqual(V.value("uriz2008.brb.cumulative_capacity_over_dby"), 300.0)
        with self.assertRaises(ValueError):
            S.brb_cycles_to_failure_cumulative(1.0)

    def test_tables_6_9_6_11_totals_by_plastic_travel(self):
        # Tables 6.9 and 6.11 (pp. 158, 167): sum mu_p = 4 x cycles x (mu_p per peak) per set, totals 256.9 and 262.2.
        # Uses the existing devices.brb_cumulative_plastic_ductility (no duplicate): a cycle 0 -> +p -> 0 -> -p -> 0 travels 4p.
        # Wrong: counting 2p per cycle would give about half the printed totals.
        for sets, total in (([(6, 0.57), (4, 2.84), (4, 6.83), (2, 11.06)], 256.9),
                            ([(6, 0.45), (4, 2.99), (4, 7.11), (2, 11.23)], 262.2)):
            hist = [0.0]
            for n, p in sets:
                hist += [p, 0.0, -p, 0.0] * n
            self.assertAlmostEqual(D.brb_cumulative_plastic_ductility(hist, 1.0), total, delta=0.1)
        self.assertEqual(V.value("uriz2008.brbf1.sum_mu_p"), 256.9)

    def test_brbf_yield_force_from_table_6_3(self):
        # Table 6.8: brace yield force 259 kip = 6.33 in2 x 40.9 ksi (258.9). Table 6.12 prints 477.8 kip for CP-3 where
        # 11.69 x 40.9 = 478.1 (documented). Wrong: nominal 36 ksi or area mixed up between CP-1 and CP-3.
        fy = V.value("uriz2008.brbf.core_fy", "ksi")
        a1 = V.value("uriz2008.brbf.cp1.area", "m2") / 0.0254 ** 2
        a3 = V.value("uriz2008.brbf.cp3.area", "m2") / 0.0254 ** 2
        self.assertAlmostEqual(a1 * fy, 259.0, delta=0.2)
        self.assertAlmostEqual(a3 * fy, V.value("uriz2008.discrepancy.brbf3_yield_force_kip", "kip"), delta=0.5)


class SectionDamage(unittest.TestCase):
    def test_eq_8_1_area_weighted(self):
        # Eq. 8.1 (p. 299): sum(Ai Di)/Atot. Wrong: unweighted mean of Di (0.5 here instead of 0.25).
        self.assertAlmostEqual(S.normalized_section_damage([3.0, 1.0], [0.0, 1.0]), 0.25, places=12)
        with self.assertRaises(ValueError):
            S.normalized_section_damage([1.0], [1.2])


class ColumnWebShear(unittest.TestCase):
    def test_eqs_6_1_to_6_5(self):
        # Eq. 6.3: tau = 55/sqrt(3) = 31.75 ksi; Eq. 6.4: V = 2 x 320 x 55 / 97 = 362.88 kip; Eq. 6.5: 362.88/(0.830 x 11.25) = 38.9 ksi.
        # Wrong: tau = sqrt(fy^2 - sigma^2) without 1/sqrt(3) (55 ksi) or 0.6 fy (33 ksi).
        self.assertAlmostEqual(S.von_mises_web_shear_yield(55.0), 31.75, delta=0.005)
        self.assertAlmostEqual(S.von_mises_web_shear_yield(55.0, 30.0), math.sqrt(55 ** 2 - 30 ** 2) / math.sqrt(3), places=12)
        v = 2 * 320 * 55 / 97.0
        self.assertAlmostEqual(v, V.value("uriz2008.brbf.column_shear_kip", "kN") / 4.4482216152605, delta=0.01)
        # Transcription check only (no code called): Eq. 6.5 printed result from the printed inputs.
        self.assertAlmostEqual(v / (0.830 * 11.25), 38.9, delta=0.05)


class SdofChapter7(unittest.TestCase):
    def test_eq_7_1_reproduces_table_7_2_for_klr_60(self):
        # Eq. 7.1a with Fy = 60 ksi, E = 29800 ksi (Sec. 7.2.1) gives 44.1 ksi (Table 7.2). Wrong: E = 29000 gives 43.7.
        self.assertAlmostEqual(S.aisc1993_critical_stress(60.0, 60.0, 29800.0), 44.1, delta=0.05)

    def test_table_7_2_klr_120_is_a_documented_discrepancy(self):
        # Eq. 7.1b gives 0.877/lambda^2 Fy = 17.9 ksi at kl/r 120, but Table 7.2 prints 15.7 ksi (documented, not adopted).
        f = S.aisc1993_critical_stress(120.0, 60.0, 29800.0)
        self.assertAlmostEqual(f, 17.91, delta=0.02)
        self.assertEqual(V.value("uriz2008.sdof.klr120.fcr", "ksi"), 15.7)

    def test_eqs_7_2_to_7_4_reproduce_table_7_2(self):
        # Table 7.2 printed A, L, m from Fcr (printed), Sd = 2.94 in (Fig. 7.15), R = 6, T = 0.5 s, E = 29800 ksi.
        # Wrong: m = T^2/(4 pi^2) AE/L (one brace, half the printed mass) or S = L sqrt(A/12).
        for klr, fcr, a, l, m in ((60, 44.1, 365, 331, 416), (120, 15.7, 718, 928, 292)):
            r = S.sdof_buckling_brace(klr, 0.5, 2.94, 6.0, fcr, 29800.0)
            self.assertAlmostEqual(r["L"], l, delta=0.01 * l)
            self.assertAlmostEqual(r["A"], a, delta=0.015 * a)
            self.assertAlmostEqual(r["mass"], m, delta=0.02 * m)

    def test_eq_7_7_50_in_50_column_of_table_7_5(self):
        # Table 7.5, 50% in 50 years: 57%, 47%, 53% from Table 7.4 and Table 7.1. The 10% and 2% columns are not
        # reproduced (documented). Wrong: log10 instead of ln.
        for key, im, mu, p in (("klr60", 1.52, 4.0, 0.57), ("klr120", 1.52, 4.0, 0.47), ("bilinear", 3.47, 1.0, 0.53)):
            g = lambda n: V.value(f"uriz2008.sdof.reg.{key}.{n}")
            self.assertAlmostEqual(S.edp_exceedance_probability(im, g("m"), g("b"), g("sigma"), mu), p, delta=0.015, msg=key)


class FemaSacChapter3(unittest.TestCase):
    def test_tables_3_4_3_6_3_7_factors(self):
        # gamma = exp(k/2b beta^2) (Eq. 3.2), phi = exp(-k/2b beta^2) (Eqs. 3.4, 3.5), k = 3, b = 1.
        # Wrong: k/b without the factor 1/2 (gamma 3V = 4.35 instead of 2.08).
        for beta, g in ((0.70, 2.08), (0.63, 1.81), (0.55, 1.57), (0.15, 1.03), (0.20, 1.06)):
            self.assertAlmostEqual(S.fema_sac_factor(beta), g, delta=0.01)
        for beta, phi in ((0.84, 0.35), (0.82, 0.36), (0.94, 0.27), (1.31, 0.076), (0.15, 0.97), (0.20, 0.94)):
            self.assertAlmostEqual(S.fema_sac_factor(beta, resistance=True), phi, delta=0.006)

    def test_table_3_9_lambda_uses_fema351_phi(self):
        # Table 3.9 lambda = gamma gamma_a D/(phi C) is reproduced only with the FEMA 351 phi column (0.85, 0.70) of Table 3.7,
        # not with the derived phi (0.34, 0.34, 0.26, 0.07) that Sec. 3.2.3 describes (documented). KX from Eq. 3.6.
        rows = (("3V", 2.08, 1.03, 0.056, 0.85, 0.012, 11.76, 0.25, -9.49),
                ("3VB", 1.57, 1.03, 0.039, 0.85, 0.100, 0.74, 0.25, 1.57))
        for _, g, ga, d, phi, c, lam, but, kx in rows:
            r = S.fema_sac_confidence(d, c, g, ga, phi, but)
            self.assertAlmostEqual(r["lambda"], lam, delta=0.02 * lam)
            self.assertAlmostEqual(r["KX"], kx, delta=0.03)
        self.assertAlmostEqual(S.fema_sac_confidence(0.046, 0.062, 1.81, 1.06, 0.70, 0.35)["lambda"], 2.03, delta=0.01)
        # 6V with the tabulated beta_UT 0.35 gives KX = -1.50, not the printed -1.92 (documented).
        self.assertAlmostEqual(S.fema_sac_confidence(0.046, 0.062, 1.81, 1.06, 0.70, 0.35)["KX"], -1.50, delta=0.02)
        self.assertEqual(V.value("uriz2008.discrepancy.table3_9_6V_KX"), -1.92)


class Chapter8Counts(unittest.TestCase):
    def test_collapse_and_fracture_rates(self):
        # Registry transcription guard (no code path): the stored counts must reproduce the rates printed in the text,
        # Sec. 8.5.2.1 (p. 296) 3/20 = 15% (3VF), 6/20 = 30% (3VNET); Sec. 8.6.3 6VF 6 collapses + 8 fractures = 70%.
        # It would catch a transcription that took all ten Table 8.10 records as 2% records (6 + 10 = 80%).
        g = V.value
        self.assertAlmostEqual(g("uriz2008.frame.collapses.3VF") / 20, 0.15)
        self.assertAlmostEqual(g("uriz2008.frame.collapses.3VNET") / 20, 0.30)
        self.assertAlmostEqual((g("uriz2008.frame.collapses.6VF") + g("uriz2008.frame.fracture_only_2pct.6VF")) / 20, 0.70)
        self.assertEqual(g("uriz2008.frame.collapses.6VRCK"), 3.0)
        self.assertEqual(g("uriz2008.discrepancy.6VRCK_collapses_sec8_6_2"), 2.0)

    def test_frame_model_settings(self):
        # Registry transcription guard (no code path): Sec. 8.3 (pp. 280-286) and Sec. 5.3.5.1 values as printed; it guards the
        # registry against the two-element Ch. 4 recommendation being stored for fatigue-bearing braces.
        self.assertEqual(V.value("uriz2008.frame.brace_elements"), 20.0)
        self.assertEqual(V.value("uriz2008.fatigue.min_elements_for_strain"), 20.0)
        self.assertAlmostEqual(V.value("uriz2008.frame.brb_yield_length_ratio"), 0.70)
        self.assertAlmostEqual(V.value("uriz2008.frame.rayleigh_ratio"), 0.04)


class Chapter4Study(unittest.TestCase):
    def test_compactness_limit_and_listing_discrepancy(self):
        # Registry transcription guard (no code path): Sec. 4.4 (p. 77) prints 0.07 E/Fy = 84 for E 29000 ksi, Fy 24 ksi, which the
        # stored E and Fy must reproduce; listing Fig. 4.11 uses 40 ksi, 29800 ksi and a 0.5/100 camber (documented).
        e, fy = V.value("uriz2008.ch4.study.E", "ksi"), V.value("uriz2008.ch4.study.fy", "ksi")
        self.assertAlmostEqual(0.07 * e / fy, 84.0, delta=0.6)
        self.assertEqual(V.value("uriz2008.discrepancy.listing_fy", "ksi"), 40.0)
        self.assertAlmostEqual(V.value("uriz2008.discrepancy.listing_camber_ratio"), 0.005)

    def test_recommendation_locator_corrected(self):
        self.assertIn("p. 94", V.get("uriz2008.brace.camber_min").locator)


if __name__ == "__main__":
    unittest.main()
