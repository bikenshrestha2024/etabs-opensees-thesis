"""Second, complete read of L073 (Shegay, Motter, Elwood, Henry 2019, Earthquake Spectra 35(3) 1189-1212, doi:10.1193/080118EQS193M).
Hand-derivable checks of Eqs. 1-9, the Fig. 4/5 trend lines, the Table 5 statistics, Table 2 against Table A1, and the documented discrepancies.
Comparison/screening only; no model behaviour is changed. [REF L073 Eqs. 1-9, Tables 1-5, A1, Figs. 1, 4-7, 11]"""
import statistics as st
import unittest

from components.sections import verified_source_values as V
from components.sections import wall_deformation_capacity as W

_S = "shegay2019."


def _keys():
    return V.keys(_S)


class Eq1To3(unittest.TestCase):
    def test_eq1_hand_calculation(self):
        # Lw 2 m, eps_y 0.0021 -> phi_y 0.0021 /m; heff 4 m; Lp = min(0.15*4, 0.5*2) = 0.6; Lsp 0.1; du = 2 percent drift
        phi_y = 2 * 0.0021 / 2.0
        lp = W.nzs3101_lp(4.0, 2.0)
        self.assertAlmostEqual(lp, 0.6)
        out = W.plastic_rotation_from_displacement(0.02 * 4.0, 4.0, phi_y, lp, 0.1)
        self.assertAlmostEqual(out["delta_y"], 0.0021 * 16 / 3)          # 0.0112
        self.assertAlmostEqual(out["theta_p"], (0.08 - 0.0112) / (4.0 - (0.3 - 0.1)))
        self.assertAlmostEqual(out["theta_p"], 0.018105263, places=8)

    def test_kd_roundtrip_with_eq9(self):
        for kd in (3.0, 11.5, 22.0):
            th = W.plastic_rotation_from_kd(kd, 0.6, 0.0021)
            self.assertAlmostEqual(W.kd_from_plastic_rotation(th, 0.6, 0.0021), kd)

    def test_eq2_equals_eq9_inverse_when_lp_is_half_lw(self):
        # Lp = 0.5 Lw and phi_y = 2 eps_y / Lw give Lp phi_y = eps_y, the derivation stated under Eq. 2
        lw, ey, th = 3.0, 0.0021, 0.012
        self.assertAlmostEqual(W.kd_from_asce41_rotation(th, ey), W.kd_from_plastic_rotation(th, 0.5 * lw, 2 * ey / lw))

    def test_asce41_converted_to_kd(self):
        self.assertAlmostEqual(W.asce41_equivalent_kd(0.10, True), 0.020 / 0.0021 + 1.0)    # 10.5238
        self.assertAlmostEqual(W.asce41_equivalent_kd(0.50, True), 0.012 / 0.0021 + 1.0)    # 6.7143
        self.assertAlmostEqual(W.asce41_equivalent_kd(0.10, False), 0.015 / 0.0021 + 1.0)
        self.assertAlmostEqual(W.asce41_equivalent_kd(0.50, False), 0.005 / 0.0021 + 1.0)
        # conservative against the proposed assessment limit at c/Lw 0.3 (Ductile, s/db 4): paper reports mean test-to-ASCE ratio about 2
        prop = W.shegay_curvature_ductility(0.30, 0.0021, 4.0)["Kd"]
        self.assertAlmostEqual(prop, 0.018 / (2 * 0.0021 * 0.3))
        self.assertGreater(prop / W.asce41_equivalent_kd(0.30, True), 1.3)

    def test_eq3_eq5_eq6_and_eq8_consistent(self):
        lw, c, ey = 1.0, 0.25, 0.0021
        phi_cap = W.curvature_capacity_concrete(0.018, c * lw)            # Eq. 3
        self.assertAlmostEqual(phi_cap / (2 * ey / lw), W.shegay_curvature_ductility(0.25, ey, 4.0)["Kd_strain"])   # Eq. 4 = Eq. 3 / phi_y
        phi_b = W.curvature_capacity_buckling(W.moyer_kowalsky_eps_sc(4.0), lw)   # Eq. 5 with Eq. 7
        self.assertAlmostEqual(phi_b / (2 * ey / lw), W.buckling_kd_max(4.0))     # Eq. 6
        self.assertAlmostEqual(W.buckling_kd_max(4.0), 3 * 4 ** -2.5 / (2 * ey))   # 22.32


class TrendLinesAndTable5(unittest.TestCase):
    def test_fig4_lines_hand_values(self):
        self.assertAlmostEqual(W.shegay_trend_line("4a", 0.2), 24 - 29 * 0.2)
        self.assertAlmostEqual(W.shegay_trend_line("4b", 0.2), 23 - 31 * 0.2)       # 16.8
        self.assertAlmostEqual(W.shegay_trend_line("4d", 10.0), 17 - 0.23 * 10)
        self.assertAlmostEqual(W.shegay_trend_line("4e", 0.4), 17 + 0.38 * 0.4)
        self.assertAlmostEqual(W.shegay_trend_line("4f", 0.4), 19 - 13.49 * 0.4)

    def test_text_ranges_of_fig4(self):
        # text: |m| 0.06 to 2.09 and R2 0.00 to 0.11 for s/db and shear stress; R2 0.33 to 0.45 and m 3.93 to 4.12 for c/Lw
        weak = [W._s(f"fig4{p}.m_standardized") for p in "cdef"]
        self.assertEqual((min(abs(m) for m in weak), max(abs(m) for m in weak)), (0.06, 2.09))
        r2_weak = [W._s(f"fig4{p}.R2") for p in "cdef"]
        self.assertEqual((min(r2_weak), max(r2_weak)), (0.0, 0.11))
        self.assertEqual(sorted(W._s(f"fig4{p}.R2") for p in "ab"), [0.33, 0.45])
        self.assertEqual(sorted(abs(W._s(f"fig4{p}.m_standardized")) for p in "ab"), [3.93, 4.12])

    def test_fig5_lines(self):
        self.assertAlmostEqual(-W._s("fig5a.intercept") / W._s("fig5a.slope"), 29 / 44)     # Kd reaches zero at c/Lw 0.659
        self.assertAlmostEqual(W.shegay_trend_line("5b", 0.3), 20 - 26 * 0.3)
        self.assertGreater(W._s("fig5a.R2"), W._s("fig4b.R2"))                              # 0.69 against 0.45, text
        self.assertEqual(W._s("fig5b.R2"), 0.48)

    def test_table5_against_text_statements(self):
        t = W.shegay_trend_stats
        nzs = [t("nzs3101", d, "c_over_Lw") for d in ("ductile", "nominally_limited")]
        self.assertEqual(sorted(abs(x["m"]) for x in nzs), [0.21, 0.43])                  # "m = -0.21 to -0.43; R2 = 0.27-0.39"
        self.assertEqual(sorted(x["R2"] for x in nzs), [0.27, 0.39])
        asce = [t("asce41", d, "shear") for d in ("ductile", "nominally_limited")]
        self.assertEqual(sorted(x["m"] for x in asce), [0.01, 0.05])                        # "m = 0.01-0.05, R2 = 0-0.01"
        self.assertEqual(sorted(x["R2"] for x in asce), [0.0, 0.01])
        nz = t("nz_assessment", "nominally_limited", "s_over_db")
        self.assertEqual((nz["m"], nz["R2"]), (0.66, 0.36))                                # "(m = 0.66; R2 = 0.36)"
        self.assertEqual(t("nz_assessment", "nominally_limited", "shear"), {"R2": 0.24, "m": 0.54})
        pa = t("proposed_assessment", "ductile", "s_over_db")
        self.assertEqual((pa["m"], pa["R2"]), (0.17, 0.31))                                # text "m = 0.17 (tracked edit of 0.19); R2 = 0.31"

    def test_table5_statistics_are_in_plausible_ranges(self):
        for method in ("nz_assessment", "asce41", "proposed_assessment", "nzs3101", "proposed_design"):
            for det in ("ductile", "nominally_limited"):
                for par in ("c_over_Lw", "s_over_db", "shear"):
                    s = W.shegay_trend_stats(method, det, par)
                    self.assertTrue(0.0 <= s["R2"] <= 1.0)
                    self.assertTrue(-0.7 <= s["m"] <= 0.7)

    def test_signs_of_m_for_printed_trends(self):
        t = W.shegay_trend_stats
        for d in ("ductile", "nominally_limited"):
            self.assertLess(t("nzs3101", d, "c_over_Lw")["m"], 0.0)          # NZS 3101 over-predicts at high c/Lw (text)
            self.assertLess(t("asce41", d, "c_over_Lw")["m"], 0.0)
            self.assertGreater(t("proposed_design", d, "shear")["m"], 0.0)
        self.assertGreater(t("nz_assessment", "nominally_limited", "s_over_db")["m"], 0.0)
        self.assertLess(t("proposed_assessment", "nominally_limited", "c_over_Lw")["m"], 0.0)

    def test_cov_and_mean_ranges_in_text(self):
        a = W.shegay_prediction_accuracy
        existing_duct = [a(m, "ductile")["cov_percent"] for m in ("nz_assessment", "asce41", "nzs3101")]
        self.assertEqual((min(existing_duct), max(existing_duct)), (22.0, 33.0))                     # "Ductile walls (22%-33%)"
        existing_nl = [a(m, "nominally_limited")["cov_percent"] for m in ("nz_assessment", "asce41", "nzs3101")]
        self.assertEqual((min(existing_nl), max(existing_nl)), (39.0, 44.0))                         # "(39%-44%)"
        design = [a("proposed_design", d)["cov_percent"] for d in ("ductile", "nominally_limited")]
        self.assertEqual((min(design), max(design)), (20.0, 34.0))                                    # "20-34% in the proposed model"
        assess_mean = [a("proposed_assessment", d)["mean_accuracy"] for d in ("ductile", "nominally_limited")]
        self.assertEqual((min(assess_mean), max(assess_mean)), (1.1, 1.3))
        design_mean = [a("proposed_design", d)["mean_accuracy"] for d in ("ductile", "nominally_limited")]
        self.assertEqual((min(design_mean), max(design_mean)), (1.4, 1.7))                           # "1.4-1.7 times lower"
        nzs_mean = [a("nzs3101", d)["mean_accuracy"] for d in ("ductile", "nominally_limited")]
        self.assertEqual((min(nzs_mean), max(nzs_mean)), (1.2, 1.6))
        old_mean = [a(m, d)["mean_accuracy"] for m in ("nz_assessment", "asce41") for d in ("ductile", "nominally_limited")]
        self.assertEqual((min(old_mean), max(old_mean)), (1.7, 2.5))                                 # "1.7-2.5"

    def test_fig7_envelopes_bracket_table4(self):
        duct = [W._s(f"fig7a.eps_cm_curve{i}") for i in (1, 2, 3, 4)]
        self.assertIn(W.shegay_eps_cm("ductile", "probable"), duct)
        self.assertIn(W.shegay_eps_cm("ductile", "lower"), duct)
        nl = [W._s(f"fig7b.eps_cm_curve{i}") for i in (1, 2, 3)]
        self.assertIn(W.shegay_eps_cm("limited", "probable"), nl)
        self.assertIn(W.shegay_eps_cm("limited", "lower"), nl)
        self.assertEqual(duct, sorted(duct, reverse=True))


class DatabaseChecks(unittest.TestCase):
    def setUp(self):
        self.db = W.load_database_A1()

    def test_table2_remaining_columns_match_within_printed_rounding(self):
        # Table 2 prints one or two significant digits; every COV of the transcribed Table A1 (values rounded in the appendix) is within two percentage points
        cols = (("P_over_Agfc", "P", 1.0), ("Vu_over_Ag_sqrtfc_MPa", "Vu_MPa", 1.0), ("rho_l_percent", "rho_l", 0.01), ("M_over_VLw", "M_over_VLw", 1.0),
                ("Lw_over_tw", "Lw_over_tw", 1.0), ("c_over_Lw", "c_over_Lw", 1.0), ("s_over_db", "s_over_db", 1.0), ("drift_capacity_percent", "drift_percent", 1.0))
        for col, key, sc in cols:
            x = [r[col] for r in self.db]
            cov = 100 * st.stdev(x) / st.mean(x)
            self.assertAlmostEqual(cov, V.value(f"{_S}table2.{key}.cov_percent"), delta=2.0, msg=key)
            self.assertAlmostEqual(max(x) * sc, V.value(f"{_S}table2.{key}.max"), delta=0.011 if key == "rho_l" else 0.06 * max(1.0, V.value(f"{_S}table2.{key}.max")), msg=key)
        for key, col, delta in (("Vu_MPa", "Vu_over_Ag_sqrtfc_MPa", 0.01), ("drift_percent", "drift_capacity_percent", 0.01), ("c_over_Lw", "c_over_Lw", 0.0)):
            self.assertAlmostEqual(min(r[col] for r in self.db), V.value(f"{_S}table2.{key}.min"), delta=delta + 0.006, msg=key)

    def test_database_shapes_and_studies(self):
        self.assertEqual(len(self.db), int(V.value(_S + "database.walls")))
        self.assertEqual(len({r["study"] for r in self.db}), int(V.value(_S + "database.studies")))
        self.assertEqual(sum(1 for r in self.db if r["shape"] == "Rect"), 61)
        self.assertEqual(sum(1 for r in self.db if r["shape"] == "T-shape"), 7)
        self.assertTrue(all(r["M_over_VLw"] >= V.value(_S + "db.criteria.min_shear_span") for r in self.db))      # exclusion criterion (iv)

    def test_fig1_inset_walls_match_table_a1(self):
        shegay_walls = [r for r in self.db if r["study"].startswith("Shegay et al. 2018")]
        self.assertEqual(len(shegay_walls), 4)
        for r in shegay_walls:
            self.assertAlmostEqual(r["M_over_VLw"], V.value(_S + "fig1.confined.shear_span_ratio"))
            self.assertAlmostEqual(r["Lw_over_tw"], V.value(_S + "fig1.confined.section_label_long") / V.value(_S + "fig1.confined.section_label_short"), delta=0.06)
        alarcon = [r for r in self.db if r["study"].startswith("Alarcon")]
        for r in alarcon:
            self.assertAlmostEqual(r["M_over_VLw"], V.value(_S + "fig1.unconfined.shear_span_ratio"))
            self.assertAlmostEqual(r["Lw_over_tw"], V.value(_S + "fig1.unconfined.section_label_long") / V.value(_S + "fig1.unconfined.section_label_short"))

    def test_kd_from_database_wall_hand_value(self):
        w1 = next(r for r in self.db if r["study"].startswith("Alarcon") and r["wall"] == "W1")
        heff, phi_y = 2.5, 2 * 0.0021
        lp = 0.15 * heff                                     # 0.375 < 0.5 Lw
        dy = phi_y * heff ** 2 / 3
        th = (0.024 * heff - dy) / (heff - 0.5 * lp)
        self.assertAlmostEqual(W.kd_from_database_wall(w1), th / (lp * phi_y) + 1.0)
        self.assertAlmostEqual(W.kd_from_database_wall(w1), 15.07, places=1)

    def test_approximate_reproduction_of_fig4a_trend(self):
        """The database lacks per-wall eps_y, fy, db and heff, so Fig. 4a (Kd = 24 - 29 c/Lw, R2 0.33) is reproduced only approximately
        (observed here: about 21 - 24 c/Lw, R2 0.24). The check bounds sign and size; it is not a claim of reproduction."""
        x = [r["c_over_Lw"] for r in self.db]
        y = [W.kd_from_database_wall(r) for r in self.db]
        mx, my = st.mean(x), st.mean(y)
        slope = sum((a - mx) * (b - my) for a, b in zip(x, y)) / sum((a - mx) ** 2 for a in x)
        intercept = my - slope * mx
        r2 = (sum((a - mx) * (b - my) for a, b in zip(x, y))) ** 2 / (sum((a - mx) ** 2 for a in x) * sum((b - my) ** 2 for b in y))
        self.assertTrue(18.0 < intercept < 26.0, intercept)
        self.assertTrue(-32.0 < slope < -20.0, slope)
        self.assertTrue(0.15 < r2 < 0.45, r2)
        self.assertAlmostEqual(W.shegay_trend_line("4a", 0.0), 24.0)
        self.assertLess(abs(intercept / 24.0 - 1.0), 0.20)
        self.assertLess(abs(slope / -29.0 - 1.0), 0.25)


class DocumentedDiscrepancies(unittest.TestCase):
    """DOCUMENTED_DISCREPANCY keys: both numbers are kept, the Table 5 value is the one used by the accessors."""

    def test_text_cov_vs_table5(self):
        self.assertEqual(V.value(_S + "disc.cov_nz_assessment_duct_text"), 20.0)
        self.assertEqual(V.value(_S + "table5.nz_assessment.duct.cov_percent"), 22.0)
        self.assertEqual(W.shegay_prediction_accuracy("nz_assessment")["cov_percent"], 22.0)

    def test_fig6_c_over_lw_panel_and_fig11c_annotations_vs_table5(self):
        self.assertNotEqual(V.value(_S + "disc.fig6a_duct_R2_figure"), W.shegay_trend_stats("nz_assessment", "ductile", "c_over_Lw")["R2"])
        self.assertAlmostEqual(abs(V.value(_S + "disc.fig6a_duct_R2_figure") - 0.17), 0.01)
        self.assertAlmostEqual(abs(V.value(_S + "disc.fig6a_nomlim_R2_figure") - W.shegay_trend_stats("nz_assessment", "nominally_limited", "c_over_Lw")["R2"]), 0.09)
        self.assertAlmostEqual(abs(V.value(_S + "disc.fig11c_duct_m_figure") - W.shegay_trend_stats("proposed_assessment", "ductile", "shear")["m"]), 0.02)

    def test_table4_kd_max_versus_equation(self):
        self.assertEqual(W.shegay_kd_max(5.0), 12.0)
        self.assertLess(abs(W.buckling_kd_max(5.0) / 12.0 - 1.0), 0.08)
        self.assertGreater(W.buckling_kd_max(5.0), 12.0)

    def test_overestimate_counts_plausibility(self):
        # ASSUMPTION: Table 5 "% walls under-predicted" is the text's "walls that overestimate Kd" (4, 5, 20 walls)
        n_nl = (V.value(_S + "db.overestimated_nz_assessment") / 0.12 + V.value(_S + "db.overestimated_asce41") / 0.16) / 2.0
        self.assertAlmostEqual(n_nl, V.value(_S + "derived.nomlim_group_size"), delta=1.5)
        for n in (32, 33):                       # integer sizes reproducing the printed 12 and 16 percent after rounding
            self.assertEqual(round(100 * 4 / n), 12)
        self.assertEqual(round(100 * 5 / 32), 16)
        self.assertNotEqual(round(100 * 5 / 33), 16)
        n_d = V.value(_S + "database.walls") - V.value(_S + "derived.nomlim_group_size")
        self.assertEqual(n_d, V.value(_S + "derived.ductile_group_size"))
        implied = 0.31 * n_d + 0.18 * V.value(_S + "derived.nomlim_group_size")
        self.assertAlmostEqual(implied, V.value(_S + "derived.nzs3101_overestimated_implied"), delta=0.05)
        self.assertGreater(V.value(_S + "db.overestimated_nzs3101") - implied, 2.0)       # printed 20 against about 17.7: unresolved
        self.assertAlmostEqual(V.value(_S + "db.overestimated_nzs3101") / V.value(_S + "database.walls"), 0.28, delta=0.005)
        self.assertAlmostEqual(V.value(_S + "db.overestimated_nz_assessment") / V.value(_S + "database.walls"), 0.06, delta=0.005)


class Provenance(unittest.TestCase):
    def test_every_shegay_value_carries_one_provenance_class(self):
        classes = ("DIRECT_PUBLISHED: ", "DERIVED_FROM_PUBLISHED: ", "DOCUMENTED_DISCREPANCY: ", "DIGITIZED: ")
        keys = _keys()
        self.assertGreater(len(keys), 250)
        for k in keys:
            v = V.get(k)
            self.assertEqual(v.source, "L073", k)
            self.assertEqual(sum(v.meaning.startswith(c) for c in classes), 1, k)

    def test_kd_max_conservative_key_states_direction_and_scope(self):
        m = V.get(_S + "buckling.kd_max_conservative_c_over_lw").meaning
        self.assertIn("at or below 0.25", m)
        self.assertIn("Nominally/Limited Ductile walls only", m)
        # physical check of the direction: the Kd_max = 12 cap governs below c/Lw = 0.012 / (2 x 0.0021 x 12)
        self.assertAlmostEqual(0.012 / (2 * 0.0021 * 12.0), 0.238, places=3)
        self.assertEqual(W.shegay_curvature_ductility(0.2, 0.0021, 5.0, "limited")["governs"], "buckling s/db")
        self.assertEqual(W.shegay_curvature_ductility(0.3, 0.0021, 5.0, "limited")["governs"], "concrete strain")
        self.assertEqual(V.get(_S + "shear.demand_threshold_over_sqrt_fc").locator, "Conclusion 4")

    def test_registered_counts(self):
        keys = _keys()
        self.assertEqual(sum(k.startswith(_S + "table5.") and (".R2_" in k or ".m_" in k) for k in keys), 60)
        self.assertEqual(sum(k.startswith(_S + "fig4") for k in keys), 24)
        self.assertEqual(sum(k.startswith(_S + "disc.") for k in keys), 5)


if __name__ == "__main__":
    unittest.main()
