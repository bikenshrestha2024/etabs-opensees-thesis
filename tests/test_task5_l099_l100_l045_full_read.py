"""Task 5 (plan 2): checks added after reading L099, L100 and L045 page by page.

Expected values are the printed numbers (tables, worked examples, printed curve coefficients) or hand calculations.
Each test names the plausible wrong implementation it rejects.
"""
from __future__ import annotations

import math

import numpy as np
import pytest

from components.sections import concrete_murugesan2009 as mu
from components.sections import rayleigh_damping_charney2008 as ch
from components.sections import sensitivity_nist2254 as ns
from components.sections import verified_source_values as vsv


# --------------------------------------------------------------------------- L099 Murugesan Reddiar 2009
class TestMurugesanFullRead:
    def _cp(self):
        return mu.unconfined_params(30.0), mu.confined_params(30.0, 1.5)

    def test_closed_form_equals_exact_integrals_on_every_branch(self):
        # Wrong implementation caught: a sign error in B3 (Eq. 117) or A2 written as (12 + f'c(2K-1))/(2f'c) without K.
        u, c = self._cp()
        tc, tt = mu.timber_compression_params(), mu.timber_tension_params()
        for p, ref in ((u, 30.0), (c, 45.0), (tc, tc["f_peak"]), (tt, tt["f_peak"])):
            for r in (0.3, 0.9, 1.0, 1.7, 0.999 * p["eps_u"] / p["eps_peak"], 1.001 * p["eps_u"] / p["eps_peak"],
                      0.5 * (p["eps_u"] + p["eps_f"]) / p["eps_peak"], 1.2 * p["eps_f"] / p["eps_peak"]):
                e = r * p["eps_peak"]
                cf = mu.stress_block_closed_form(e, p)
                ex = mu.stress_block(e, p, fc_ref=ref)
                assert cf["alpha_beta"] == pytest.approx(ex["alpha_beta"], rel=1e-10, abs=1e-12)
                assert cf["beta"] == pytest.approx(ex["beta"], rel=1e-10)

    @pytest.mark.parametrize("which,eps,alpha,beta", [
        ("u", 0.003, 0.8164, 0.8555),     # Table 4 cover layer
        ("u", 0.006, 0.4590, 1.1425),     # Table 5 cover layer
        ("u", 0.009, 0.2898, 1.3341),     # Table 6 cover layer (spalling strain)
        ("c", 0.009, 0.9718, 0.8736),     # Table 7 confined concrete
        ("c", 0.0135, 0.9475, 0.9257),    # Table 8 confined concrete (2 eps_cc)
    ])
    def test_printed_table_alpha_beta(self, which, eps, alpha, beta):
        # Wrong implementation caught: confined alpha normalised by f'c instead of f'cc (gives 1.5 x the printed alpha).
        u, c = self._cp()
        p = u if which == "u" else c
        r = mu.stress_block_closed_form(eps, p)
        assert r["alpha"] == pytest.approx(alpha, abs=6e-5) and r["beta"] == pytest.approx(beta, abs=6e-5)
        if which == "c":
            assert mu.stress_block(eps, p)["alpha"] == pytest.approx(1.5 * alpha, abs=1e-3)   # default fc_ref = f'c is not the printed basis

    def test_appendix_listing_form_does_not_reproduce_table_8(self):
        # The appendix listing writes the confined post-peak term as (12 - fc)/(2 fc) without K; Table 8 follows the printed Eq. 107.
        c = self._cp()[1]
        x = 0.0135 / c["eps_peak"]
        n, xu = c["n"], c["eps_u"] / c["eps_peak"]
        listing_ab = n / (x * (n + 1)) + (1 - 1 / x) * (1 + (12 - 30.0) * (x - 1) / (2 * 30.0 * (xu - 1)))
        printed_ab = 0.9475 * 0.9257
        assert mu.stress_block_closed_form(0.0135, c)["alpha_beta"] == pytest.approx(printed_ab, abs=2e-4)
        assert abs(listing_ab - printed_ab) > 0.01
        assert vsv.get("murugesan2009.discrepancy.listing_confined_poststress_terms").meaning.startswith("DOCUMENTED_DISCREPANCY")

    def test_section_2_4_inputs_follow_the_printed_fits(self):
        # Wrong implementation caught: taking the Sec. 3.4 inputs (eps_sp 0.007, Ec 27000, esh 0.012) for the Sec. 2.4 example.
        d = mu.section_2_4_inputs()
        assert (d["b"], d["h"], d["cover"], d["P"], d["fc"], d["fcc"]) == (600.0, 600.0, 50.0, 2000.0, 30.0, 45.0)
        assert round(mu.eps_co(30.0), 4) == d["eps_co"] and mu.eps_sp(30.0) == pytest.approx(d["eps_sp"])
        assert mu.eps_cc(30.0, 1.5) == pytest.approx(d["eps_cc"], abs=5e-6) and abs(mu.modulus(30.0) - d["Ec"]) < 1.5
        assert d["esh"] == 0.008 and d["esh"] != vsv.value("murugesan2009.example.steel.esh")

    def test_eq130_steel_table_4(self):
        # Wrong implementation caught: an elastic-perfectly-plastic steel (gives 430.00 for the two tension layers, printed 429.81 and 431.10).
        r = mu.section_2_4_hand_row(200.5, 0.003)
        assert r["steel_stress"] == pytest.approx([-375.89, 72.87, 429.81, 431.10], abs=0.01)
        assert r["steel_force"] == pytest.approx([-738.06, 71.54, 421.96, 846.46], abs=0.01)

    @pytest.mark.parametrize("c,mode,stress", [
        (235.10, "yield", [-237.89, -15.24, 207.48, 415.53]),     # Table 3
        (193.0, 0.006, [-430.49, 198.01, 431.87, 449.76]),      # Table 5
        (196.4, 0.009, [-431.78, 260.69, 438.26, 481.42]),      # Table 6
        (200.75, "sp", [-436.93, 299.58, 453.03, 512.41]),      # Table 7
        (205.40, "2ecc", [-459.60, 351.03, 483.11, 555.24]),    # Table 8 (strain-hardening branch of Eq. 130)
    ])
    def test_eq130_steel_tables_3_5_to_8(self, c, mode, stress):
        # Wrong implementation caught: Eq. 130 with the hardening term dropped (Table 8 layer 4 would be about 430 MPa, printed 555.24).
        a = 56.0
        if mode == "yield":
            eps = (430.0 / 200000.0) / (525.5 - c) * c
        elif mode == "sp":
            eps = mu.eps_sp(30.0) * c / (c - a)
        elif mode == "2ecc":
            eps = 2 * mu.eps_cc(30.0, 1.5) * c / (c - a)
        else:
            eps = mode
        assert mu.section_2_4_hand_row(c, eps)["steel_stress"] == pytest.approx(stress, abs=0.01)

    @pytest.mark.parametrize("c,eps_top,P,M,cover_force,conf_force", [
        (200.5, 0.003, -2000.04, 942.24, -2520.7, -1503.60),          # Table 4
        (193.0, 0.006, -1999.71, 931.38, -1821.9, -2080.79),          # Table 5
        (196.4, 0.009, -1999.32, 936.00, -1366.9, -2449.91),          # Table 6
        (200.75, None, -1999.70, 947.25, -1007.4, -2698.73),          # Table 7: spalling strain at the core edge
        (205.40, "2ecc", -2000.35, 978.78, -693.2, -2877.65),         # Table 8: core fibre at 2 eps_cc
    ])
    def test_hand_rows_tables_4_to_8(self, c, eps_top, P, M, cover_force, conf_force):
        # Wrong implementations caught: omitting the core subtraction (cover block over the whole c x b only), or moments about the top fibre.
        a = 50.0 + 6.0
        if eps_top is None:
            eps_top = mu.eps_sp(30.0) * c / (c - a)
        elif eps_top == "2ecc":
            eps_top = 2 * mu.eps_cc(30.0, 1.5) * c / (c - a)
        r = mu.section_2_4_hand_row(c, eps_top)
        assert r["P"] == pytest.approx(P, abs=0.02) and r["M"] == pytest.approx(M, abs=0.02)
        assert r["F_cover"] == pytest.approx(cover_force, abs=0.06) and r["F_confined"] == pytest.approx(conf_force, abs=0.01)

    def test_hand_row_table_3_first_yield(self):
        c = 235.10
        d4 = 50 + 12 + 12.5 + 3 * (600 - 2 * 74.5) / 3
        phi = (430.0 / 200000.0) / (d4 - c)
        r = mu.section_2_4_hand_row(c, phi * c)
        assert r["phi"] == pytest.approx(7.4036e-6, rel=1e-4)
        assert r["P"] == pytest.approx(-1998.23, abs=0.05) and r["M"] == pytest.approx(851.16, abs=0.05)

    def test_tables_7_8_cover_rows_print_the_spalling_values(self):
        # Tables 7-8 list cover alpha/beta 0.2898/1.3341 (strain capped at eps_sp) while the printed force uses the actual strain.
        a = 56.0
        r = mu.section_2_4_hand_row(200.75, mu.eps_sp(30.0) * 200.75 / (200.75 - a))
        printed = -0.2898 * 1.3341 * 30.0 * 600 * 200.75 / 1000.0
        assert abs(printed - (-1007.4)) > 300 and r["F_cover"] == pytest.approx(-1007.4, abs=0.06)
        assert "DOCUMENTED_DISCREPANCY" in vsv.get("murugesan2009.discrepancy.tables7_8_cover_alpha_beta").meaning

    def test_tension_fraction_and_figure_8_failure_strain(self):
        assert vsv.value("murugesan2009.tension.fraction_of_compression") == 0.1
        c = self._cp()[1]
        assert c["eps_f"] == pytest.approx(0.03775)          # Fig. 8 confined curve ends just below 0.038 (consistent with the listing)


# --------------------------------------------------------------------------- L100 NIST TN 2254
class TestNist2254FullRead:
    def test_swing_dlor_and_importance_factors(self):
        g = lambda v: 3.0 * v[0] + v[1] ** 2
        assert ns.swing_weight(g, [1.0, 2.0], 1, +0.5) == pytest.approx(2.25) and ns.swing_weight(g, [1.0, 2.0], 0, -1.0) == pytest.approx(-3.0)
        assert ns.dlor(0.2, 0.1) == pytest.approx(math.log(2.25))
        assert ns.second_importance_factor([3, 4, 5, 6, 9]) == 6.0
        assert ns.third_importance_factor([3, 4, 5, 6, 7]) == pytest.approx(2.5)        # ddof 1; population variance would be 2.0
        assert ns.oat_run_count(10) == 21                                                 # Haselton et al.: 2 x 10 + 1 models

    def test_pearson_spearman_partial(self):
        rng = np.random.default_rng(3)
        x = rng.normal(size=200)
        y = 2 * x + rng.normal(size=200)
        assert ns.pearson_r(x, y) == pytest.approx(np.corrcoef(x, y)[0, 1], rel=1e-12)
        assert ns.io_correlation(x, y) == ns.pearson_r(x, y)
        # wrong implementation: the printed denominator read literally (x_ij - xbar_i^2, y_j - ybar^2) is not a correlation
        xm, ym = np.mean(x), np.mean(y)
        lit = np.sum((x - xm) * (y - ym)) / math.sqrt(abs(np.sum(x - xm ** 2) * np.sum(y - ym ** 2)))
        assert abs(lit - ns.pearson_r(x, y)) > 0.1
        assert ns.spearman_rho([1, 2, 3, 4], [10, 20, 30, 1000]) == pytest.approx(1.0)
        x2 = rng.normal(size=5000)
        x1 = x2 + rng.normal(size=5000)
        yy = x2 + rng.normal(size=5000)                     # x1 and y related only through x2
        r = ns.partial_correlation(ns.pearson_r(x1, yy), ns.pearson_r(x1, x2), ns.pearson_r(x2, yy))
        assert abs(r) < 0.05 < abs(ns.pearson_r(x1, yy))

    def test_segmented_statistics_hand_values(self):
        assert ns.smirnov_statistic([1, 2], [3, 4]) == pytest.approx(1.0)
        # largest gap only at a point of sample 2 (x = 2: F1 = 0, F2 = 1); over sample-1 points alone it would be 0.75
        assert ns.smirnov_statistic([5, 6, 7, 8], [1, 2]) == pytest.approx(1.0)
        assert ns.cramer_von_mises_statistic([1, 2], [3, 4]) == pytest.approx(4 / 16 * 1.5)   # (n1+n2) squared, as printed
        assert ns.mann_whitney_rank_sum([1, 5], [2, 3, 4]) == 6.0
        assert ns.squared_ranks_statistic([0, 1, 5], [0, 10, 50]) == 14.0

    def test_mutual_information_index(self):
        assert ns.mutual_information_index([0.5, 0.5], np.array([[0.3, 0.7], [0.3, 0.7]])) == pytest.approx(0.0, abs=1e-12)
        assert ns.mutual_information_index([0.5, 0.5], np.eye(2)) == pytest.approx(1.0)
        # P_y = (0.75, 0.25): I_xy = 0.5 log2(1/0.75) + 0.25 log2(0.5/0.75) + 0.25 log2(0.5/0.25); I_yy = 0.75 log2(1/0.75) + 0.25 log2(4)
        ixy = 0.5 * math.log2(1 / 0.75) + 0.25 * math.log2(0.5 / 0.75) + 0.25 * math.log2(2.0)
        iyy = 0.75 * math.log2(1 / 0.75) + 0.25 * 2.0
        r = ns.mutual_information_index([0.5, 0.5], np.array([[1.0, 0.0], [0.5, 0.5]]))
        assert r == pytest.approx(ixy / iyy) and abs(r - ixy) > 0.05          # rejects a missing I_yy normalisation
        assert "MODEL_ASSUMPTION_NOT_IN_SOURCE" in vsv.get("nist2254.discrepancy.eq19_pooled_ranks").meaning

    def test_tornado_swings_algorithm_1(self):
        l7, l8 = ns.tornado_swings(10.0, 7.0, 12.0)
        assert l7 == pytest.approx(1.9) and l8 == pytest.approx(0.5)
        assert ns.tornado_swings(10.0, 10.0, 10.0) == (2.0, 0.0)                  # line 7 as printed is 2 for an insensitive input

    def test_porter_percentile_factors(self):
        from statistics import NormalDist
        z = NormalDist().inv_cdf(0.9)
        assert round(1 - z * 0.1, 3) == vsv.value("nist2254.porter.p10_factor_cov0p1")
        assert round(1 + z * 0.1, 3) == vsv.value("nist2254.porter.p90_factor_cov0p1")

    def test_existing_sqrt3_key_locator_corrected(self):
        v = vsv.get("nist2254.uniform.halfwidth_in_sigma")
        assert v.value == pytest.approx(math.sqrt(3.0)) and "Sec. 3.10" in v.locator and "Haselton" in v.locator


# --------------------------------------------------------------------------- L045 Charney 2008
class TestCharney2008FullRead:
    def test_fig1_matrices_and_table1_frequencies(self):
        # Wrong implementation caught: a full 2k diagonal at the roof DOF (Fig. 1 prints 8.70e4 at DOF 1, 1.74e5 elsewhere).
        m, k = ch.fig1_system("O")
        assert k[0, 0] == pytest.approx(86980.0) and k[4, 4] == pytest.approx(2 * 86980.0) and k[0, 1] == pytest.approx(-86980.0)
        for case, col in (("O", "o"), ("1", "c1"), ("2", "c2")):
            w, _ = ch.frequencies_and_modes(*ch.fig1_system(case))
            printed = [vsv.value(f"charney2008.table1.{col}.mode{i}") for i in range(1, 6)]
            assert w == pytest.approx(printed, abs=0.07)
        a0, a1 = ch.rayleigh_coefficients(0.02, 0.02, *ch.frequencies_and_modes(m, k)[0][[0, 2]])
        assert round(a0, 3) == 0.183 and round(a1, 5) == 0.00128
        c = ch.damping_matrix(m, k, a0, a1)
        assert c[0, 0] == pytest.approx(153, abs=0.6) and c[1, 1] == pytest.approx(265, abs=0.6) and c[0, 1] == pytest.approx(-111, abs=0.8)

    def test_case1_uniform_damage(self):
        # Wrong implementation caught: approach A evaluated on the initial modes (ratio 1.0 instead of the printed exact 1.414).
        m, k0 = ch.fig1_system("O")
        _, k1 = ch.fig1_system("1")
        w0, _ = ch.frequencies_and_modes(m, k0)
        w1, _ = ch.frequencies_and_modes(m, k1)
        a0, a1 = ch.rayleigh_coefficients(0.02, 0.02, w0[0], w0[2])
        r = ch.approach_damping_ratios(m, k0, k1, (0, 2), 0.02)
        base = [ch.damping_ratio(w, a0, a1) for w in w0]
        assert np.array(r["A"]) / base == pytest.approx([vsv.value("charney2008.case1.approachA_ratio")] * 5, abs=5e-4)
        assert np.array(r["C"]) / base == pytest.approx([1.0] * 5, abs=1e-9)
        assert round(2 * a1, 5) == vsv.value("charney2008.case1.approachA.a1")
        c0, c1 = ch.rayleigh_coefficients(0.02, 0.02, w1[0], w1[2])
        # printed coefficients follow from the rounded a0, a1 and frequencies (0.707 and 1.414 factors), hence the rounding tolerance
        assert c0 == pytest.approx(vsv.value("charney2008.case1.approachC.a0"), abs=1e-3) and c1 == pytest.approx(vsv.value("charney2008.case1.approachC.a1"), abs=1.5e-5)

    def test_case2_nonuniform_damage(self):
        # Wrong implementation caught: storey factors applied bottom-up (gives a different first frequency than the printed 2.4 rad/s).
        m, k0 = ch.fig1_system("O")
        _, k2 = ch.fig1_system("2")
        w0, _ = ch.frequencies_and_modes(m, k0)
        w2, _ = ch.frequencies_and_modes(m, k2)
        a0, a1 = ch.rayleigh_coefficients(0.02, 0.02, w0[0], w0[2])
        r = ch.approach_damping_ratios(m, k0, k2, (0, 2), 0.02)
        base = [ch.damping_ratio(w, a0, a1) for w in w0]
        assert round(r["A"][0] / base[0], 1) == vsv.value("charney2008.case2.approachA_lower_mode_factor")
        assert r["B"][0] / base[0] == pytest.approx(2.0, abs=0.05)                       # "effectively doubled"
        c0, c1 = ch.rayleigh_coefficients(0.02, 0.02, w2[0], w2[2])
        # printed coefficients follow from the rounded a0, a1 and frequencies (0.707 and 1.414 factors), hence the rounding tolerance
        assert c0 == pytest.approx(vsv.value("charney2008.case2.approachC.a0"), abs=1e-3) and c1 == pytest.approx(vsv.value("charney2008.case2.approachC.a1"), abs=1.5e-5)
        flipped = ch.storey_stiffness_matrix([86980.0 * f for f in (0.1, 0.3, 0.5, 0.7, 0.9)])
        assert abs(ch.frequencies_and_modes(m, flipped)[0][0] - 2.4) > 0.3

    def test_caughey_eq12_eq13_curves(self):
        m, k0 = ch.fig1_system("O")
        w, _ = ch.frequencies_and_modes(m, k0)
        c12 = ch.caughey_coefficients([0.02] * 3, w[:3], (-1, 0, 1))
        assert c12[0] == pytest.approx(vsv.value("charney2008.eq12.a_minus1"), rel=0.005)
        assert c12[1] == pytest.approx(vsv.value("charney2008.eq12.a0"), rel=0.005)
        # printed a1 0.00913 is a factor-10 misprint: it would give 12 percent damping in mode 3, not 2 percent
        printed_a1 = vsv.value("charney2008.discrepancy.eq12_a1_printed")
        assert c12[2] == pytest.approx(printed_a1 / 10, rel=0.005)
        assert ch.caughey_damping_ratio(w[2], [c12[0], c12[1], printed_a1], (-1, 0, 1)) > 0.1
        assert ch.caughey_damping_ratio(w[2], c12, (-1, 0, 1)) == pytest.approx(0.02)
        c13 = ch.caughey_coefficients([0.02] * 2, w[[0, 2]], (-1, 0))
        assert c13[0] == pytest.approx(vsv.value("charney2008.eq13.a_minus1"), rel=0.015) and c13[1] == pytest.approx(vsv.value("charney2008.eq13.a0"), rel=0.002)
        assert c13[0] < 0 and ch.caughey_damping_ratio(2.0, c13, (-1, 0)) < 0      # negative damping at low frequency (Fig. 10)
        ra, rb = ch.rayleigh_coefficients(0.02, 0.02, w[0], w[2])
        assert ch.caughey_coefficients([0.02] * 2, w[[0, 2]], (0, 1)) == pytest.approx([ra, rb])
