"""Birrell et al. 2021, Structural Safety 90, 102062 (L003): hand-derivable checks of the printed equations, tables and counts.
[REF docs/source/components/sections/birrell_2021_gmp_steel.py.md]
[REF L003 doi:10.1016/j.strusafe.2020.102062 Eqs. 2-10, 18-20, Tables 1-12, Secs. 2-5, Appendix A]
Registry values and tools only; the distribution is US Grade 60 coupon reference material, no model behaviour is changed and no NLTHA or native acceptance is implied."""
import math
import re
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from components.nonlinear_time_history import steel02_carreno_reference as car  # noqa: E402
from components.sections import birrell_2021_gmp_steel as B  # noqa: E402
from components.sections import verified_source_values as vsv  # noqa: E402

S = "birrell2021."
CLASSES = ("DIRECT_PUBLISHED: ", "DIGITIZED: ", "DERIVED_FROM_PUBLISHED: ", "DOCUMENTED_DISCREPANCY: ")
GROUPS6 = ("A6", "B6", "C6", "A7", "B7", "C7")


def v(key, unit=None):
    return vsv.value(S + key, unit)


class RegistryBlock(unittest.TestCase):
    def test_every_key_has_source_class_and_locator(self):
        ks = vsv.keys(S)
        self.assertEqual(len(ks), 948)
        for k in ks:
            e = vsv.get(k)
            self.assertEqual(e.source, "L003", k)
            self.assertTrue(e.meaning.startswith(CLASSES), k)
            self.assertTrue(e.locator, k)

    def test_discrepancy_keys_carry_the_discrepancy_class(self):
        ks = vsv.keys(S + "discrepancy.")
        self.assertEqual(len(ks), 7)  # 6 paper-internal, 1 ambiguous label
        for k in ks:
            self.assertTrue(vsv.get(k).meaning.startswith("DOCUMENTED_DISCREPANCY: "), k)
        self.assertEqual(len([k for k in vsv.keys(S) if vsv.get(k).meaning.startswith("DOCUMENTED_DISCREPANCY: ")]), 7)

    def test_units_and_percent_convention(self):
        self.assertAlmostEqual(v("test.machined_diameter", "m"), 0.009)
        self.assertAlmostEqual(v("table9.A615.E.mean"), 206000.0)  # printed 206 GPa
        self.assertAlmostEqual(v("table3.E.mean", "kN/m2"), 205000.0 * 1000.0)
        self.assertEqual(vsv.get(S + "table3.Fy.cov_pct").value, 15.0)  # stored as printed percent

    def test_no_key_collides_with_other_steel_sources(self):
        self.assertTrue(all(vsv.get(k).source == "L091" for k in vsv.keys("carreno.")))
        self.assertTrue(all(vsv.get(k).source == "L003" for k in vsv.keys(S)))


class Tables1And2(unittest.TestCase):
    def test_chemistry_counts_and_dash(self):
        self.assertEqual(len(vsv.keys(S + "table1.")), 6 * 11 - 1)  # B6 vanadium is printed as a dash
        with self.assertRaises(KeyError):
            vsv.get(S + "table1.B6.V_pct")
        self.assertAlmostEqual(v("table1.A6.CE_pct"), 0.64)

    def test_carbon_equivalent_with_assumed_astm_a706_formula(self):
        # ASSUMPTION ONLY: the paper prints no CE formula; the ASTM A706 formula is assumed here and the loose 0.035 tolerance is not a paper value
        for g in GROUPS6:
            x = {el: (v(f"table1.{g}.{el}_pct") if g != "B6" or el != "V" else 0.0) for el in ("C", "Mn", "Cu", "Ni", "Cr", "V", "Mo")}
            ce = x["C"] + x["Mn"] / 6 + x["Cu"] / 40 + x["Ni"] / 20 + x["Cr"] / 10 - x["Mo"] / 50 - x["V"] / 10
            self.assertAlmostEqual(ce, v(f"table1.{g}.CE_pct"), delta=0.035, msg=g)

    def test_fu_over_fy_matches_printed_ratio(self):
        for g in GROUPS6:
            self.assertAlmostEqual(v(f"table2.{g}.fu") / v(f"table2.{g}.fy"), v(f"table2.{g}.fu_over_fy"), delta=0.006, msg=g)

    def test_test_programme_arithmetic(self):
        self.assertEqual(v("test.n_groups") * v("test.n_cyclic_per_group"), v("test.n_coupons_cyclic"))
        self.assertEqual(v("test.n_groups") * v("test.n_monotonic_per_group"), v("derived.n_monotonic_coupons"))
        self.assertEqual(v("test.n_mills") * 2, v("test.n_groups"))
        self.assertAlmostEqual(v("test.machined_length") / v("test.machined_diameter"), v("derived.machined_slenderness_L_over_D"))
        self.assertEqual(v("derived.n_cyclic_datasets"), v("mcmc.n_datasets"))
        self.assertEqual(v("test.n_histories_low") + v("test.n_histories_high"), 6.0)  # coupons 4 to 9 take one history each
        self.assertAlmostEqual(v("test.rate_high") / v("test.rate_low"), 20.0)


class TablesThreeAndFour(unittest.TestCase):
    def test_mean_inside_bounds_and_priors_repeat_table3(self):
        for p in ("Fy", "E", "b", "R0", "cR1", "cR2", "a1", "a3"):
            self.assertLess(v(f"table3.{p}.lower"), v(f"table3.{p}.mean"))
            self.assertLess(v(f"table3.{p}.mean"), v(f"table3.{p}.upper"))
        for p in B.PARAMETERS:
            self.assertEqual(v(f"table4.{p}.mean"), v(f"table3.{p}.mean"), p)
            self.assertEqual(v(f"table4.{p}.cov_pct"), v(f"table3.{p}.cov_pct"), p)
        with self.assertRaises(KeyError):
            vsv.get(S + "table4.R0.mean")  # R0 is fixed, not estimated

    def test_printed_a1_a3_cov_is_implausible_against_bounds(self):
        for p, cov in (("a1", 3.75), ("a3", 5.0)):
            sd = v(f"table3.{p}.mean") * cov  # sd implied by the printed 375 and 500 percent
            self.assertGreater(sd, v(f"table3.{p}.upper") - v(f"table3.{p}.lower"))  # wider than the whole printed sampling interval
        self.assertEqual(v("discrepancy.table3_4_cov_a1"), 375.0)

    def test_sobol_and_mcmc_arithmetic(self):
        self.assertEqual(B.sobol_evaluation_count(7000, 8), 70000)
        self.assertEqual(B.sobol_evaluation_count(7000, 8), int(v("sa.n_sobol_evaluations")))
        self.assertEqual(B.chain_sample_count(3, 17000, 2000), 45000)
        self.assertEqual(B.chain_sample_count(int(v("mcmc.n_chains")), int(v("mcmc.samples_per_chain")), int(v("mcmc.burn_in"))), int(v("mcmc.combined_samples")))
        self.assertEqual(int(v("model.n_parameters_sensitivity")), 8)
        self.assertEqual(int(v("model.n_parameters_estimated")), len(B.PARAMETERS))
        with self.assertRaises(ValueError):
            B.chain_sample_count(3, 2000, 2000)

    def test_vats_minimum_ess_reproduces_printed_2880(self):
        chi2_99_p7 = 18.475306906582357  # chi-square quantile (0.99, 7 degrees of freedom)
        ess = B.vats_min_ess(7, chi2_99_p7, 0.1)
        self.assertAlmostEqual(ess, 2879.1994301871478, places=6)
        self.assertEqual(math.ceil(ess), int(v("mcmc.min_mess")))
        self.assertAlmostEqual(ess, v("derived.vats_min_ess_p7"), places=6)
        self.assertAlmostEqual(v("mcmc.mess_confidence"), 0.99)
        with self.assertRaises(ValueError):
            B.vats_min_ess(0, chi2_99_p7, 0.1)


class Table5(unittest.TestCase):
    def test_posterior_mean_between_quantiles_and_label_discrepancy(self):
        for p in B.PARAMETERS:
            self.assertLess(v(f"table5.C67.{p}.q025"), v(f"table5.C67.{p}.mu"), p)
            self.assertLess(v(f"table5.C67.{p}.mu"), v(f"table5.C67.{p}.q975"), p)
            self.assertLess(v(f"table5.C67.{p}.rhat"), 1.01, p)  # converged chains
        # the interval of the fifth row is 0.073 to 0.112, the cR2 axis of Fig. 6 (0.077 to 0.108), not the cR1 interval 0.897 to 0.906
        self.assertAlmostEqual(v("discrepancy.table5_row5_label"), v("table5.C67.cR2.mu"))
        self.assertGreater(v("table5.C67.cR1.q025"), 0.89)

    def test_normal_interval_is_about_four_sigma(self):
        for p in ("Fy", "E", "cR2"):  # for b, cR1, a1, a3 the printed digits are too coarse for this check
            width = v(f"table5.C67.{p}.q975") - v(f"table5.C67.{p}.q025")
            self.assertAlmostEqual(width / v(f"table5.C67.{p}.sigma"), 2 * 1.96, delta=0.3, msg=p)

    def test_fig6_and_table5_c67_agree_on_fy_a1_sign(self):
        self.assertLess(v("fig6.corr.Fy_a1"), -0.85)
        self.assertGreater(v("fig6.corr.E_cR1"), 0.5)
        self.assertEqual(len(vsv.keys(S + "fig6.corr.")), 21)


class Tables6To9(unittest.TestCase):
    def test_table9_means_are_the_averages_of_table6_group_means(self):
        for p in B.PARAMETERS:
            m6 = B.table6_group_means(p)
            for grade, vals in (("A615", m6[:3]), ("A706", m6[3:])):
                avg = sum(vals) / 3.0
                printed = v(f"table9.{grade}.{p}.mean") if p != "E" else v(f"table9.{grade}.E.mean")
                tol = {"Fy": 1.0, "E": 1000.0}.get(p, 0.0016)
                self.assertAlmostEqual(avg, printed, delta=tol, msg=(grade, p))

    def test_table9_equals_table7_and_8_last_column(self):
        for grade, tn in (("A615", "table7"), ("A706", "table8")):
            for p in B.PARAMETERS:
                m9, m78 = v(f"table9.{grade}.{p}.mean"), v(f"{tn}.ABC456789.{p}.mean")
                self.assertAlmostEqual(m9, m78, delta=1000.0 if p == "E" else 1e-12, msg=(grade, p))
                self.assertEqual(v(f"table9.{grade}.{p}.cov_pct"), v(f"{tn}.ABC456789.{p}.cov_pct"), (grade, p))

    def test_table9_e_unit_discrepancy(self):
        self.assertAlmostEqual(v("discrepancy.table9_E_unit"), 206.0)
        self.assertAlmostEqual(v("table7.ABC456789.E.mean") / 1000.0, 206.686)
        self.assertAlmostEqual(v("table8.ABC456789.E.mean") / 1000.0, 205.795)

    def test_correlation_matrix_is_symmetric_unit_diagonal_positive_definite(self):
        c = B.table9_correlation_matrix()
        self.assertEqual(c.shape, (7, 7))
        self.assertTrue(np.allclose(c, c.T))
        self.assertTrue(np.allclose(np.diag(c), 1.0))
        self.assertGreater(float(np.linalg.eigvalsh(c).min()), 0.05)  # smallest eigenvalue 0.0587: usable for sampling
        self.assertEqual(len(vsv.keys(S + "table9.corr.")), 21)
        self.assertEqual(c[0, 5], -0.9)  # Fy - a1
        self.assertEqual(c[3, 1], 0.7)   # cR1 - E

    def test_strong_correlations_named_in_text_are_in_the_matrix(self):
        for key in ("Fy_a1", "Fy_a3", "b_cR1", "a1_a3"):
            self.assertGreaterEqual(abs(v(f"table9.corr.{key}")), 0.7, key)
        self.assertEqual(v("table9.corr.E_cR1"), 0.7)
        self.assertEqual(v("table9.corr.Fy_cR2"), -0.4)

    def test_text_moderate_b_a3_pair_is_zero_in_matrix(self):
        self.assertEqual(v("table9.corr.b_a3"), 0.0)
        self.assertEqual(v("discrepancy.corr_b_a3_text_vs_matrix"), 0.0)
        self.assertEqual(v("table9.corr.b_cR2"), -0.3)
        self.assertEqual(v("fig6.corr.b_a3"), -0.57)  # only the single-coupon posterior has it
        self.assertEqual(v("fig9.corr.b_a3"), -0.06)

    def test_fig9_matrix_values_close_to_table9_within_sampling_noise(self):
        for key in ("Fy_a1", "b_cR1", "cR1_cR2", "a1_a3", "Fy_a3"):
            self.assertAlmostEqual(v(f"fig9.corr.{key}"), v(f"table9.corr.{key}"), delta=0.1, msg=key)
        self.assertAlmostEqual(v("fig9.corr.Fy_E") - v("table9.corr.Fy_E"), -0.11, places=9)
        self.assertEqual(v("note.table9_fig9_fy_E_sample_correlation_gap"), -0.11)
        self.assertTrue(vsv.get(S + "note.table9_fig9_fy_E_sample_correlation_gap").meaning.startswith("DERIVED_FROM_PUBLISHED: NOT A PAPER INCONSISTENCY"))

    def test_c_o_v_is_largest_for_isotropic_hardening(self):
        for g in B.GRADES:
            self.assertGreater(v(f"table9.{g}.a3.cov_pct"), v(f"table9.{g}.Fy.cov_pct"))
            self.assertEqual(v(f"table9.{g}.cR1.cov_pct"), min(v(f"table9.{g}.{p}.cov_pct") for p in B.PARAMETERS))  # cR1 is the best-determined parameter

    def test_table6_rrmse_range_matches_text(self):
        r = B.table6_group_means("RRMSE")
        self.assertTrue(all(v("posterior.rrmse_range_low_pct") <= x <= v("posterior.rrmse_range_high_pct") for x in r))
        covs = [v(f"table6.{g}.RRMSE.cov_pct") for g in GROUPS6]
        self.assertTrue(11.0 <= min(covs) and max(covs) <= 18.0)


class Tables10To12(unittest.TestCase):
    A615 = [f"{m}6{n}" for m in "ABC" for n in range(4, 10)]
    A706 = [f"{m}7{n}" for m in "ABC" for n in range(4, 10)]

    def test_table12_averages_are_means_of_rows(self):
        for grade, labels in (("A615", self.A615), ("A706", self.A706)):
            prop = [v(f"table12.{c}.proposed") for c in labels]
            unc = [v(f"table12.{c}.uncorrelated") for c in labels]
            self.assertAlmostEqual(sum(prop) / 18.0, v(f"table12.{grade}.average.proposed"), delta=0.05)
            self.assertAlmostEqual(sum(unc) / 18.0, v(f"table12.{grade}.average.uncorrelated"), delta=0.05)

    def test_correlation_always_reduces_error(self):
        for c in self.A615 + self.A706:
            self.assertLess(B.table12_rrmse(c, True), B.table12_rrmse(c, False), c)

    def test_text_ranges_against_table12_and_recorded_discrepancy(self):
        a, b = [B.table12_rrmse(c, True) for c in self.A615], [B.table12_rrmse(c, True) for c in self.A706]
        self.assertEqual((min(a), max(a), min(b), max(b)), (v("validation.text_corr_min_a615_pct"), v("validation.text_corr_max_a615_pct"),
                                                          v("validation.text_corr_min_a706_pct"), v("validation.text_corr_max_a706_pct")))
        ua, ub = [B.table12_rrmse(c, False) for c in self.A615], [B.table12_rrmse(c, False) for c in self.A706]
        self.assertEqual(min(ua), v("validation.text_uncorr_min_a615_pct"))
        self.assertEqual((max(ua), max(ub)), (19.1, 17.5))  # text prints 19.2 and 18.2
        self.assertEqual(min(ub), 10.5)  # text prints 10.6
        self.assertNotEqual(max(ub), v("validation.text_uncorr_max_a706_pct"))
        self.assertEqual(v("discrepancy.text_uncorr_max_a706_vs_table12"), 18.2)

    def test_tables_10_11_abc_columns_differ_from_table12_label_is_ambiguous(self):
        # Sec. 5.3 has five cases but Tables 10/11 show four pairs, so ABC may be ABC456; a possible inconsistency, not a proven one
        diffs_abc, diffs_nabc, agree = [], [], 0
        for tn, labels in (("table10", self.A615), ("table11", self.A706)):
            for c in labels:
                d1 = abs(v(f"{tn}.{c}.ABC") - v(f"table12.{c}.proposed"))
                d2 = abs(v(f"{tn}.{c}.NABC") - v(f"table12.{c}.uncorrelated"))
                diffs_abc.append(d1)
                diffs_nabc.append(d2)
                agree += d1 < 0.05 and d2 < 0.05
        self.assertEqual(agree, 0)
        self.assertAlmostEqual(max(diffs_abc), 1.8, places=6)
        self.assertAlmostEqual(max(diffs_nabc), 2.8, places=6)
        self.assertEqual(v("discrepancy.tables10_11_vs_table12"), 36.0)
        self.assertIn("AMBIGUOUS LABEL", vsv.get(S + "discrepancy.tables10_11_vs_table12").meaning)
        self.assertAlmostEqual(sum(v(f"table10.{c}.ABC") for c in self.A615) / 18.0, 11.9, delta=0.06)  # against 12.4 in Table 12
        self.assertAlmostEqual(sum(v(f"table10.{c}.NABC") for c in self.A615) / 18.0, 12.4, delta=0.1)  # against 14.3 in Table 12

    def test_text_claims_on_subset_fits(self):
        bc = [v(f"table10.{c}.BC") for c in self.A615]  # BC4567 fit over all A615 coupons
        self.assertEqual((min(bc), max(bc)), (v("validation.bc_a615_min_pct"), v("validation.bc_a615_max_pct")))
        limit = v("validation.max_rrmse_excl_ab_pct")
        for tn, labels in (("table10", self.A615), ("table11", self.A706)):
            for c in labels:
                for col in ("AC", "NAC", "BC", "NBC", "ABC", "NABC"):
                    self.assertLess(v(f"{tn}.{c}.{col}"), limit, (c, col))
        self.assertGreater(max(v(f"table10.{c}.AB") for c in self.A615), limit)  # the AB fit fails for mill C

    def test_each_uncorrelated_column_is_not_below_its_correlated_twin(self):
        for tn, labels in (("table10", self.A615), ("table11", self.A706)):
            for c in labels:
                for a, na in (("AB", "NAB"), ("AC", "NAC"), ("BC", "NBC"), ("ABC", "NABC")):
                    self.assertLessEqual(v(f"{tn}.{c}.{a}"), v(f"{tn}.{c}.{na}") + 1e-12, (c, a))

    def test_fit_error_of_the_training_mills_is_smaller(self):
        for c in self.A615[:12]:  # mills A and B are inside the AB fit
            self.assertLess(v(f"table10.{c}.AB"), 10.0, c)
        self.assertEqual(v("fig7.C67.rrmse_pct"), 3.93)
        self.assertLess(v("fig7.C67.rrmse_pct"), v("table6.C7.RRMSE.mean"))

    def test_r0_prior_text_discrepancy_value(self):
        self.assertEqual(v("discrepancy.R0_prior_text_vs_table4"), v("model.R0_fixed"))


class Equations(unittest.TestCase):
    def test_eq2_hand_values(self):
        self.assertEqual(B.gmp_normalized_stress(0.0, 0.02, 20.0), 0.0)
        self.assertAlmostEqual(B.gmp_normalized_stress(1.0, 0.0, 1.0), 0.5)  # eps / (1 + |eps|)
        self.assertAlmostEqual(B.gmp_normalized_stress(1.0, 0.0, 2.0), 1.0 / math.sqrt(2.0))
        self.assertAlmostEqual(B.gmp_normalized_stress(1.0, 0.02, 20.0), 0.02 + 0.98 / 2.0 ** 0.05, places=12)
        self.assertAlmostEqual(B.gmp_normalized_stress(1.0, 0.02, 20.0), 0.96665, places=4)
        self.assertAlmostEqual(B.gmp_normalized_stress(-0.5, 0.0, 2.0), -B.gmp_normalized_stress(0.5, 0.0, 2.0))  # odd
        self.assertAlmostEqual(B.gmp_normalized_stress(1000.0, 0.02, 20.0) / 1000.0, 0.02 + 0.98 / 1000.0, places=6)  # asymptote slope b
        with self.assertRaises(ValueError):
            B.gmp_normalized_stress(1.0, 1.0, 20.0)

    def test_eq3_eq4_normalisation(self):
        self.assertAlmostEqual(B.normalized_strain(0.003, 0.001, 0.005), 0.5)
        self.assertAlmostEqual(B.normalized_stress(300.0, 100.0, 500.0), 0.5)
        self.assertEqual(B.normalized_strain(0.005, 0.001, 0.005), 1.0)  # at the updated yield point
        with self.assertRaises(ValueError):
            B.normalized_strain(0.0, 0.1, 0.1)

    def test_eq5_eq6_bauschinger(self):
        self.assertAlmostEqual(B.bauschinger_curvature(0.0, 20.0, 0.9, 0.08), 20.0)
        self.assertAlmostEqual(B.bauschinger_curvature(1.0, 20.0, 0.9, 0.08), 20.0 * (1.0 - 0.9 / 1.08))
        self.assertAlmostEqual(B.bauschinger_curvature(1.0, 20.0, 0.9, 0.08), 10.0 / 3.0)
        self.assertAlmostEqual(B.bauschinger_curvature(1e9, 20.0, 0.9, 0.08), 20.0 * 0.1, places=6)  # R0 (1 - cR1) as xi grows
        self.assertAlmostEqual(B.plastic_range_xi(0.004, -0.002, 0.0024), 2.5)
        self.assertAlmostEqual(B.plastic_range_xi(-0.004, 0.002, 0.0024), 2.5)  # absolute value
        with self.assertRaises(ValueError):
            B.bauschinger_curvature(1.0, 20.0, 1.2, 0.08)  # R would be negative
        with self.assertRaises(ValueError):
            B.plastic_range_xi(0.0, 0.0, 0.0)

    def test_eq5_with_published_mean_card_stays_positive_and_decreases(self):
        card = B.reference_us_grade60_mean_set("A615")
        values = [B.bauschinger_curvature(xi, card["R0"], card["cR1"], card["cR2"]) for xi in (0.0, 0.5, 1.0, 5.0, 50.0)]
        self.assertEqual(values[0], 20.0)
        self.assertTrue(all(a > b for a, b in zip(values, values[1:])))
        self.assertGreater(values[-1], 0.0)

    def test_eq7_eq8_shift(self):
        fy, ey = 480.0, 0.0024
        self.assertAlmostEqual(B.asymptote_shift_tension(fy, 0.03, 1.0, 2 * ey, ey), 480.0 * 0.03)  # d_eps = 2 eps_y -> factor 1
        self.assertAlmostEqual(B.asymptote_shift_compression(fy, 0.04, 1.0, 2 * ey, ey), 480.0 * 0.04)
        self.assertAlmostEqual(B.asymptote_shift_tension(fy, 0.03, 2.0, 2 * ey, ey), 14.4 / 2.0 ** 0.8)
        self.assertAlmostEqual(B.asymptote_shift_tension(fy, 0.03, 1.0, 2 * ey, ey), 14.4)
        self.assertAlmostEqual(B.asymptote_shift_tension(fy, 0.03, 1.0, 16 * ey, ey), 14.4 * 8.0 ** 0.8)  # (16/2)^0.8
        self.assertEqual(B.asymptote_shift_tension(fy, 0.03, 1.0, 0.0, ey), 0.0)
        with self.assertRaises(ValueError):
            B.asymptote_shift_tension(fy, 0.03, 0.0, 1.0, ey)

    def test_eq10_rrmse(self):
        self.assertAlmostEqual(B.rrmse_percent([3.0, 4.0], [3.0, 2.0]), 40.0)  # sqrt(2 / 12.5) = 0.4
        self.assertEqual(B.rrmse_percent([1.0, -2.0, 3.0], [1.0, -2.0, 3.0]), 0.0)
        self.assertAlmostEqual(B.rrmse_percent([2.0, 2.0], [0.0, 0.0]), 100.0)  # model of zero gives 100 percent
        with self.assertRaises(ValueError):
            B.rrmse_percent([0.0, 0.0], [1.0, 1.0])
        with self.assertRaises(ValueError):
            B.rrmse_percent([1.0], [1.0, 2.0])

    def test_eq9_io_correlation(self):
        self.assertAlmostEqual(B.io_correlation([1, 2, 3], [2, 4, 6]), 1.0)
        self.assertAlmostEqual(B.io_correlation([1, 2, 3], [3, 2, 1]), -1.0)
        self.assertAlmostEqual(B.io_correlation([1, 2, 3], [1, 0, 1]), 0.0)
        with self.assertRaises(ValueError):
            B.io_correlation([1, 1, 1], [1, 2, 3])

    def test_janon_estimator_on_an_additive_model(self):
        # Y = x1 + 2 x2 with independent U(0,1): Var = 1/12 + 4/12 = 5/12; S1 = 1/5, S2 = 4/5 (hand), total of x1 = 1 - S2 = 1/5
        rng = np.random.default_rng(12345)
        n = 400000
        x1, x2, x1b = rng.random(n), rng.random(n), rng.random(n)
        y, y_keep_x2 = x1 + 2 * x2, x1b + 2 * x2
        s2 = B.janon_estimator(y, y_keep_x2)
        self.assertAlmostEqual(s2, 0.8, delta=0.01)
        self.assertAlmostEqual(B.sobol_total_index(s2), 0.2, delta=0.01)
        self.assertAlmostEqual(B.janon_estimator(y, y), 1.0, places=12)
        with self.assertRaises(ValueError):
            B.janon_estimator([1.0, 1.0], [1.0, 1.0])


class ProposedDistribution(unittest.TestCase):
    def test_covariance_formula(self):
        cov = B.covariance_from_correlation([2.0, 3.0], [[1.0, 0.5], [0.5, 1.0]])
        self.assertTrue(np.allclose(cov, [[4.0, 3.0], [3.0, 9.0]]))
        with self.assertRaises(ValueError):
            B.covariance_from_correlation([1.0, 1.0], [[1.0, 0.5], [0.4, 1.0]])

    def test_proposed_covariance_entries(self):
        d = B.proposed_mvn("A615")
        self.assertAlmostEqual(d["std"][0], 512.0 * 0.05)  # Fy sd 25.6 MPa
        self.assertAlmostEqual(d["covariance"][0, 5], 25.6 * (0.035 * 0.45) * -0.9)  # Fy - a1, hand value -0.36288
        self.assertAlmostEqual(d["covariance"][0, 5], -0.36288, places=5)
        self.assertEqual(d["covariance"].shape, (7, 7))
        self.assertGreater(float(np.linalg.eigvalsh(d["covariance"]).min()), 0.0)
        self.assertAlmostEqual(B.proposed_mvn("A706")["std"][0], 46.7)

    def test_mean_card_is_reference_only_and_not_carreno(self):
        card = B.reference_us_grade60_mean_set("A615")
        self.assertEqual((card["Fy"], card["b"], card["R0"], card["a2"], card["a4"]), (512.0, 0.023, 20.0, 1.0, 1.0))
        self.assertEqual(card["E"], 206000.0)
        self.assertNotEqual(card["cR2"], vsv.value("carreno.cR2"))
        self.assertIn("REFERENCE_ONLY", B.APPLICABILITY)

    def test_difference_to_carreno_table12_is_recorded_not_merged(self):
        a615, a706 = B.reference_us_grade60_mean_set("A615"), B.reference_us_grade60_mean_set("A706")
        self.assertAlmostEqual(a615["Fy"] / vsv.value("carreno.fy_A615") - 1.0, 0.0667, places=3)
        self.assertAlmostEqual(a615["b"] / vsv.value("carreno.b_A615") - 1.0, 0.15, places=9)
        self.assertAlmostEqual(a706["b"] / vsv.value("carreno.b_A706") - 1.0, 0.5, places=9)
        self.assertAlmostEqual(a706["a1"], vsv.value("carreno.a1"))  # identical printed 0.039
        self.assertAlmostEqual(a706["a3"], vsv.value("carreno.a3"))  # identical printed 0.029
        self.assertEqual(vsv.value("carreno.R0"), a615["R0"])  # both fix R0 = 20
        self.assertAlmostEqual(a615["cR1"], vsv.value("carreno.cR1"), delta=0.01)
        self.assertGreater(a615["cR2"], vsv.value("carreno.cR2"))

    def test_sampling_reproduces_correlation_and_moments(self):
        n = 40000
        corr = B.sample_proposed_mvn("A615", n, seed=7, correlated=True)
        d = B.proposed_mvn("A615")
        self.assertAlmostEqual(float(np.mean(corr[:, 0])), d["mean"][0], delta=0.5)
        self.assertAlmostEqual(float(np.std(corr[:, 0])), d["std"][0], delta=0.5)
        self.assertAlmostEqual(float(np.corrcoef(corr[:, 0], corr[:, 5])[0, 1]), -0.9, delta=0.02)
        self.assertAlmostEqual(float(np.corrcoef(corr[:, 5], corr[:, 6])[0, 1]), 0.8, delta=0.02)
        unc = B.sample_proposed_mvn("A615", n, seed=7, correlated=False)
        self.assertAlmostEqual(float(np.corrcoef(unc[:, 0], unc[:, 5])[0, 1]), 0.0, delta=0.02)
        self.assertTrue(np.array_equal(B.sample_proposed_mvn("A706", 5, seed=3), B.sample_proposed_mvn("A706", 5, seed=3)))
        with self.assertRaises(ValueError):
            B.sample_proposed_mvn("A615", 0)

    def test_normal_distribution_allows_negative_hardening_draws(self):
        # Phi(-1 / 0.51) = 0.0249 for a3 of A615: the proposed normal law is not truncated and the paper does not say how this is handled
        self.assertAlmostEqual(B.probability_negative(0.022, 0.51), 0.0249, delta=0.0005)
        self.assertAlmostEqual(B.probability_negative(1.0, 1.0), 0.158655, places=5)
        self.assertLess(B.probability_negative(512.0, 0.05), 1e-80)
        draws = B.sample_proposed_mvn("A615", 40000, seed=11)
        self.assertAlmostEqual(float(np.mean(draws[:, 6] < 0.0)), 0.0249, delta=0.004)

    def test_bad_inputs(self):
        with self.assertRaises(ValueError):
            B.table9_mean("R0", "A615")
        with self.assertRaises(ValueError):
            B.table9_mean("Fy", "A500")
        with self.assertRaises(ValueError):
            B.probability_negative(-1.0, 0.1)


class NotAppliedToTheModel(unittest.TestCase):
    def test_no_production_module_imports_the_module_or_reads_its_keys(self):
        self_path = Path(B.__file__).resolve()
        hits = []
        for p in list((ROOT / "components").rglob("*.py")) + list(ROOT.glob("[0-9][0-9]_*.py")):
            if p.resolve() == self_path or p.name == "verified_source_values.py":
                continue
            t = p.read_text(encoding="utf-8", errors="ignore")
            if "birrell_2021_gmp_steel" in t or S in t:
                hits.append(str(p))
        self.assertEqual(hits, [])

    def test_carreno_reference_cards_unchanged(self):
        self.assertEqual(car.COMMON["R0"], 20.0)
        self.assertEqual(car.COMMON["cR2"], 0.08)
        self.assertEqual(car.COMMON["a1"], 0.039)

    def test_guide_and_readme_entry_exist(self):
        self.assertTrue((ROOT / "docs/source/components/sections/birrell_2021_gmp_steel.py.md").exists())
        self.assertIn("birrell_2021_gmp_steel.py", (ROOT / "components/sections/README.md").read_text(encoding="utf-8"))

    def test_every_public_function_cites_its_guide(self):
        import inspect
        for name, fn in inspect.getmembers(B, inspect.isfunction):
            if fn.__module__ == B.__name__ and not name.startswith("_"):
                self.assertIn("[REF docs/source/components/sections/birrell_2021_gmp_steel.py.md]", fn.__doc__ or "", name)


if __name__ == "__main__":
    unittest.main()
