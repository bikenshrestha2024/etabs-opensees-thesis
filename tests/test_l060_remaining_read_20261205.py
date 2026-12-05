"""Checks for the L060 (NCEER-94-0006) remaining-read pass of 2026-12-05: Sec. 2.5, Sec. 2.7, Sec. 3.10 (figure annotations), Ch. 4 pp. 4-1 to 4-31
(strip and element sums, Eqs. 4-32 to 4-51, Park-Paulay shear zones Eqs. 4-117 to 4-124, CIST step c.1) and the Concrete07-type inputs. [REF L060]

Expected values are worked by hand from the printed equations or are numbers printed in the report; each test names the plausible wrong implementation
it catches. Comparison only; a passing test is not engineering acceptance and nothing here is applied to the building model.
"""
import math
import unittest

import numpy as np

from components.sections import verified_source_values as V
from components.sections import concrete_chang_mander_1994 as C
from components.sections import concrete_cyclic_rules_chang_mander_1994 as R
from components.sections import column_rc_cola_chang_mander_1994 as K
from components.sections import shear_cist_chang_mander_1994 as H
from components.sections import steel_cyclic_chang_mander_1994 as SC

PSI = 145.0377  # psi per MPa


def _gauss(fun, a, b, n=12):
    x, w = np.polynomial.legendre.leggauss(n)
    xm, xr = 0.5 * (a + b), 0.5 * (b - a)
    return float(sum(wi * fun(xm + xr * xi) for xi, wi in zip(x, w)) * xr)


class StripIntegrals(unittest.TestCase):
    F = (2.0, 3.0, 5.0)

    def test_printed_general_sum_eq_4_32_with_eq_4_31(self):
        # Eq. 4-32 as printed: Dy^(n+1) sum_k 2^(n+1+k)/((n+1+k)(n+2+k)(n+3+k)) [(-n+1-k) f0 + 4(n+1+k) f1 + (n+1+k)^2 f2] B_k,
        # B0 = b0, B1 = -3/2 b0 + 2 b1 - 1/2 b2, B2 = 1/2 b0 - b1 + 1/2 b2 (Eq. 4-31, read on the rendered p. 4-6).
        # Wrong implementation caught: a strip integral that drops the parabolic width term (B2) or uses the trapezoid rule.
        f0, f1, f2 = self.F
        b = (1.0, 1.4, 2.0)
        dy = 0.3
        B = (b[0], -1.5 * b[0] + 2 * b[1] - 0.5 * b[2], 0.5 * b[0] - b[1] + 0.5 * b[2])
        for n in range(3):
            printed = dy ** (n + 1) * sum(2 ** (n + 1 + k) / ((n + 1 + k) * (n + 2 + k) * (n + 3 + k))
                                          * ((-n + 1 - k) * f0 + 4 * (n + 1 + k) * f1 + (n + 1 + k) ** 2 * f2) * B[k] for k in range(3))
            self.assertAlmostEqual(K.strip_integral_parabolic(self.F, b, dy, n), printed, 12, msg=n)

    def test_eq_4_38_as_printed_omits_b0_and_the_code_does_not(self):
        # Printed Eq. 4-38 (p. 4-8): Dy^3 [2/15(-f0 + 12 f1 + 9 f2) + 2/15(-f0 + 8 f1 + 8 f2)(b2 - b0)]: the first term has no b0 factor,
        # unlike Eq. 4-41 and the element form Eq. 4-46. Exact value for b0 = 2, b2 = 3, dy = 0.3 by Gauss quadrature of xi^2 f(xi) b(xi).
        # Wrong implementation caught: transcribing the printed Eq. 4-38 literally (off by the factor b0 on the first term).
        f0, f1, f2 = self.F
        dy, b0, b2 = 0.3, 2.0, 3.0
        cf = np.polyfit([0.0, dy, 2 * dy], self.F, 2)
        exact = _gauss(lambda x: x * x * np.polyval(cf, x) * (b0 + (b2 - b0) * x / (2 * dy)), 0.0, 2 * dy)
        printed = dy ** 3 * (2 / 15 * (-f0 + 12 * f1 + 9 * f2) + 2 / 15 * (-f0 + 8 * f1 + 8 * f2) * (b2 - b0))
        got = K.strip_integrals_linear_width(self.F, b0, b2, dy)[2]
        self.assertAlmostEqual(got, exact, 12)
        self.assertGreater(abs(printed - exact), 0.05 * abs(exact))
        d = V._TABLE["chang_mander1994.discrepancy.label.eq_4_38_missing_b0"]
        self.assertTrue(d.meaning.startswith("DOCUMENTED_DISCREPANCY: ") and "LOCATOR" in d.meaning)

    def test_section_response_tapered_strip_equals_exact_integrals_eq_4_42_to_4_51(self):
        # Trapezoid section (width 0.2 at y = 0 to 0.4 at y = 0.6), stress quadratic in strain so f(y) is a parabola and f b a cubic: the strip formulas
        # are exact. Reference by Gauss quadrature of the global integrals of Eq. 4-21 (P, M about y0, EA, EZ, EI).
        # Wrong implementation caught: the y_oi transfer of Eq. 4-43/4-45/4-46 applied to the local integral (e.g. + y_oi^2 dEA instead of - y_oi^2 dEA).
        a1, a2 = 30000.0, -4.0e6
        conc = lambda e: (a1 * e + a2 * e * e, a1 + 2 * a2 * e)
        steel = lambda e: (0.0, 0.0)
        e0, phi, y0, h = 4e-4, 2e-3, 0.25, 0.6
        width = lambda y: 0.2 + 0.2 * y / h
        fibers = [(0.0, 0.1), (0.2, 0.1), (0.4, 0.1)]
        r = K.section_response(e0, phi, y0, fibers[:1], 0.2, 0.2 + 0.2 * 0.2 / h, conc, [], steel)
        # first strip alone, its own taper
        strain = lambda y: e0 + phi * (y - y0)
        ref = {"P": _gauss(lambda y: conc(strain(y))[0] * width(y), 0.0, 0.2),
               "M": _gauss(lambda y: (y - y0) * conc(strain(y))[0] * width(y), 0.0, 0.2),
               "EA": _gauss(lambda y: conc(strain(y))[1] * width(y), 0.0, 0.2),
               "EZ": _gauss(lambda y: (y - y0) * conc(strain(y))[1] * width(y), 0.0, 0.2),
               "EI": _gauss(lambda y: (y - y0) ** 2 * conc(strain(y))[1] * width(y), 0.0, 0.2)}
        for k, v in ref.items():
            self.assertAlmostEqual(r[k], v, 9, msg=k)
        # whole section: each strip carries its own b0 -> b2; sum the three strips through the public function one by one
        tot = {k: 0.0 for k in ref}
        for y_oi, dy in fibers:
            rr = K.section_response(e0, phi, y0, [(y_oi, dy)], width(y_oi), width(y_oi + 2 * dy), conc, [], steel)
            for k in tot:
                tot[k] += rr[k]
        for k, fun in (("P", lambda y: conc(strain(y))[0] * width(y)), ("EI", lambda y: (y - y0) ** 2 * conc(strain(y))[1] * width(y))):
            self.assertAlmostEqual(tot[k], _gauss(fun, 0.0, h), 9, msg=k)


class ParkPaulayShearZones(unittest.TestCase):
    V_, L, KVE, KVH, KVC = 100.0, 3000.0, 5.0e6, 4.0e5, 2.5e5

    def test_eq_4_117_equals_zone_sum_eq_4_124_when_cracking_stays_in_hinge(self):
        # No yield (L_pc = 0), M_cr/M_max = 0.8: L_e = 2400, cracked 600 inside a 1000 hinge -> Dse = V (2400/Kve + 600/Kvh).
        # Wrong implementation caught: the uncracked fraction (1 - M_cr/M_max) used with K_ve, or K_vc used inside the hinge.
        want = self.V_ * (2400.0 / self.KVE + 600.0 / self.KVH)
        self.assertAlmostEqual(H.elastic_shear_deflection_cracked_in_hinge(self.V_, self.L, 80.0, 100.0, self.KVE, self.KVH), want, 12)
        z = K.shear_zone_lengths(self.L, 80.0, 100.0, 1000.0, 0.0)
        self.assertAlmostEqual(K.elastic_shear_deflection_zones(self.V_, z["L_e"], z["L_crc"], z["L_crh"], self.KVE, self.KVC, self.KVH), want, 12)

    def test_eq_4_121_equals_zone_sum_eq_4_124_when_cracking_passes_the_hinge(self):
        # M_cr/M_max = 0.5, hinge 400: L_e = 1500, L_crh = 400 (K_vh), L_crc = 1100 (K_vc).
        # Wrong implementation caught: K_vh and K_vc exchanged (the two zones have different hoop spacing s_h and s_u).
        want = self.V_ * (1500.0 / self.KVE + 400.0 / self.KVH + 1100.0 / self.KVC)
        got = H.elastic_shear_deflection_cracked_beyond_hinge(self.V_, self.L, 400.0, 50.0, 100.0, self.KVE, self.KVH, self.KVC)
        self.assertAlmostEqual(got, want, 12)
        z = K.shear_zone_lengths(self.L, 50.0, 100.0, 400.0, 0.0)
        self.assertAlmostEqual(K.elastic_shear_deflection_zones(self.V_, z["L_e"], z["L_crc"], z["L_crh"], self.KVE, self.KVC, self.KVH), want, 12)


class CistStepC1(unittest.TestCase):
    def test_average_strain_location_is_the_lesser_half(self):
        # Step c.1(i), p. 4-28: y = lesser of L_cr/2 and (jd cot theta)/2. jd = 400, theta = 45 deg -> 200; L_cr = 300 -> 150; L_cr = 1000 -> 200.
        # Wrong implementation caught: the larger of the two, or the halves omitted.
        self.assertAlmostEqual(K.average_strain_location(300.0, 400.0, math.radians(45.0)), 150.0, 9)
        self.assertAlmostEqual(K.average_strain_location(1000.0, 400.0, math.radians(45.0)), 200.0, 9)
        self.assertAlmostEqual(K.average_strain_location(1000.0, 400.0, math.radians(60.0)), 200.0 / math.tan(math.radians(60.0)), 9)

    def test_eq_4_142_follows_the_printed_denominator(self):
        # Printed Eq. 4-142: M*_cr = M (L - L_cr)/L_cr. With L = 2000, L_cr = 500, M = 4 (so M_cr = M L_e/L = 3): printed M*_cr = 4*1500/500 = 12,
        # the moment-gradient value would be M (L - L_cr)/L = 3 = M_cr. e*_ocr = e_oo + (e_ocr - e_oo) |M*_cr/M_cr| = 0 + 0.001 * 4 = 0.004;
        # y = 250 < L_cr: e_oe = e0 + (e*_ocr - e0) y/L_cr = 0.0002 + (0.004 - 0.0002)*0.5 = 0.0021.
        # Wrong implementation caught: a silent "correction" of the printed denominator to L (gives 0.0006). The discrepancy is registered.
        got = K.average_longitudinal_strain(4.0, 10.0, 250.0, 0.0002, 0.0, 0.001, 0.0, 2000.0, 500.0, 3.0)
        self.assertAlmostEqual(got, 0.0021, 12)
        self.assertIn("chang_mander1994.discrepancy.label.eq_4_142_denominator", V._TABLE)


class MenegottoPintoLimit(unittest.TestCase):
    def test_limiting_case_eq_2_42_hand_value(self):
        # Eqs. 2-42 to 2-44 (p. 2-9) with x0 = y0 = 0, E0 = 200, end (1, 100), Ef = 10: E_sec = 100, R = (10 - 100)/(100 - 200) = 0.9,
        # A = (100 - 200)/1^0.9 = -100; y(0.5) = 200*0.5 - 100*0.5*0.5^0.9 = 100 - 50*0.535887 = 73.20564. End point y(1) = 100.
        # Wrong implementation caught: A built with E_f - E0 in place of E_sec - E0 (gives 49.09) or the exponent R + 1 (gives 86.60).
        self.assertAlmostEqual(SC.limiting_case_stress(0.5, 0.0, 0.0, 200.0, 1.0, 100.0, 10.0), 100.0 - 50.0 * 0.5 ** 0.9, 12)
        self.assertAlmostEqual(SC.limiting_case_stress(0.5, 0.0, 0.0, 200.0, 1.0, 100.0, 10.0), 73.20564, 4)
        self.assertAlmostEqual(SC.limiting_case_stress(1.0, 0.0, 0.0, 200.0, 1.0, 100.0, 10.0), 100.0, 12)

    def test_menegotto_pinto_approaches_the_limit_as_R_tends_to_Rmin(self):
        # Sec. 2.3.2: as R -> R_min (a -> 1) the M-P curve tends to Eq. 2-41/2-42. E0 = 200000, end (0.01, 350) with E_f = 2000:
        # E_sec = 35000, R_min = (2000 - 35000)/(35000 - 200000) = 0.2. Midpoint error must shrink when R moves from R_min + 2 to R_min + 0.01.
        # Wrong implementation caught: a limiting case with the wrong exponent (R + 1 in place of R) does not become the M-P limit.
        e0, f_f, e_f, eps_f = 200000.0, 350.0, 2000.0, 0.01
        lim = SC.limiting_case_stress(0.005, 0.0, 0.0, e0, eps_f, f_f, e_f)
        errs = []
        for r in (2.2, 0.21):
            q, fch, rr = SC.mp_parameters(0.0, 0.0, e0, eps_f, f_f, e_f, r)
            errs.append(abs(SC.mp_stress(0.005, 0.0, 0.0, e0, q, rr, fch) - lim))
        self.assertLess(errs[1], errs[0])
        self.assertLess(errs[1], 0.03 * lim)


class Concrete07Inputs(unittest.TestCase):
    def test_spalling_strain_gives_two_critical_strains_for_aycardi(self):
        # Table 4-2 (p. 4-33): f'co = 4.35 ksi, Ec = 4280 ksi, e'co = 0.0023, e_spall = 0.02, r = 2.44 -> n = 4280*0.0023/4.35 = 2.263, x_sp = 8.696.
        # Eq. 3-129 x_sp(x_cr) falls from +inf just past the peak to a minimum (about 4.67 near x_cr = 2) and rises again, so two x_cr reproduce x_sp.
        # Wrong implementation caught: a one-sided solver that silently returns a single x_cr (the report prints neither).
        n = 4280.0 * 0.0023 / 4.35
        x_sp = 0.02 / 0.0023
        roots = R.critical_strain_roots_from_spalling(x_sp, n, 2.44)
        self.assertEqual(len(roots), 2)
        self.assertLess(roots[0], 1.5)
        self.assertGreater(roots[1], 4.0)
        for x in roots:
            self.assertAlmostEqual(R.spalling_strain_ratio(x, n, 2.44), x_sp, 8)
        self.assertEqual(R.critical_strain_roots_from_spalling(4.0, n, 2.44), [])  # below the minimum: no tangent line reaches it

    def test_concrete07_inputs_from_equations_leave_unprinted_inputs_empty(self):
        # f'c = 30 MPa: Ec = 8200*30^0.375 (Eq. 3-43), e'c = (30*145.0377)^0.25/4000 (Eq. 3-44), r = 30/5.2 - 1.9 (Eq. 3-45), ft = 0.33 sqrt(30) (Eq. 3-85).
        # Wrong implementation caught: filling e_t, x_p, x_n with solver defaults that L060 does not print.
        d = C.concrete07_inputs_from_equations(30.0)
        self.assertAlmostEqual(d["Ec"], 8200.0 * 30.0 ** 0.375, 9)
        self.assertAlmostEqual(d["ec"], (30.0 * PSI) ** 0.25 / 4000.0, 12)
        self.assertAlmostEqual(d["r"], 30.0 / 5.2 - 1.9, 12)
        self.assertAlmostEqual(d["ft"], 0.33 * math.sqrt(30.0), 12)
        self.assertEqual(d["fc"], 30.0)
        for k in ("et", "xp", "xn"):
            self.assertIsNone(d[k])
        self.assertEqual(sorted(d["not_in_source"]), ["et", "xn", "xp"])

    def test_concrete07_inputs_aycardi_table_4_2(self):
        # Table 4-2 values in MPa: 4.35 ksi = 29.99 MPa, 4280 ksi = 29510 MPa; x_n candidates are the two Eq. 3-129 roots.
        # Wrong implementation caught: the printed ksi numbers passed through without conversion (fc = 4.35), or e'co and Ec swapped
        # (the dict key "ec" is the peak strain, "Ec" the modulus), or x_n filled with one of the candidates.
        d = C.concrete07_inputs_aycardi()
        self.assertAlmostEqual(d["fc"], 4.35 * 6.894757, 3)
        self.assertAlmostEqual(d["Ec"], 4280.0 * 6.894757, 0)
        self.assertEqual((d["ec"], d["r"]), (0.0023, 2.44))
        self.assertIsNone(d["xn"])
        self.assertEqual(len(d["xn_candidates"]), 2)
        self.assertEqual(sorted(d["not_in_source"]), ["et", "ft", "xn", "xp"])


class FigureAnnotations(unittest.TestCase):
    def test_sec_3_10_figures_use_measured_peak_strains_not_eq_3_44(self):
        # Fig. 3-34 (p. 3-71) prints f'c = 4060 psi, e'c = 0.0026; Eq. 3-44 gives 4060^0.25/4000 = 0.00200, 23 percent lower.
        # Fig. 3-37 prints 5800 psi, 0.00186; Eq. 3-44 gives 0.00218. The figure strains are test values, not the equation.
        # Wrong implementation caught: registering Eq. 3-44 output as the figure value.
        for spec in ("sinha1964", "okamoto1976_b"):
            fc_mpa = V.value("chang_mander1994.verification.sec3_10.%s.fc" % spec, "MPa")
            ec = V.value("chang_mander1994.verification.sec3_10.%s.eps_c" % spec)
            self.assertGreater(abs(ec - C.strain_at_peak(fc_mpa)), 0.1 * ec, spec)
        self.assertEqual(V._TABLE["chang_mander1994.verification.sec3_10.sinha1964.eps_c"].printed_value, 0.0026)
        self.assertAlmostEqual(V.value("chang_mander1994.verification.sec3_10.yankelevsky1987.ft", "MPa"), 500.0 / PSI, 3)

    def test_new_discrepancies_are_locators(self):
        # Schema guard, not a model check: catches a discrepancy registered under DIRECT_PUBLISHED or without the LOCATOR wording that
        # tells readers the value is a label (equation, figure, page or year), not a parameter.
        for k in ("eq_4_38_missing_b0", "eq_4_142_denominator", "eq_4_52_not_printed", "karsan_jirsa_year_p3_67", "fig_2_44_caption",
                  "fig_2_48_caption", "sec_3_6_3_cross_reference", "program_name_p4_1", "eq_3_13_cited_for_sargin",
                  "eq_3_11_cited_for_popovics", "section_2_cited_for_concrete", "fig_2_7_R_floor", "fy_range_p2_1"):
            m = V._TABLE["chang_mander1994.discrepancy.label." + k].meaning
            self.assertTrue(m.startswith("DOCUMENTED_DISCREPANCY: ") and "LOCATOR" in m, k)


class Chapter2And3CloseRead(unittest.TestCase):
    """Fix round 1 (2026-12-05): checks from the close read of PDF pp. 34-48, 83-131 and 138-145."""

    def test_printed_mpa_review_forms_equal_the_printed_psi_forms(self):
        # Psi forms read on the rendered pp. 3-13 to 3-15, 3-17, 3-18 (each converted with 1 MPa = 145.0377 psi), at f'c = 30 MPa (4351 psi):
        # the MPa coefficients printed beside them are rounded conversions. Tolerance 0.2 percent, except 1.5 percent where the printed MPa coefficient
        # is visibly rounded (Jensen 41000 and 14, ACI 4700, Jager 4.5e-4, Carrasquillo 3300 and 6900: deviations 1.37, 0.70, 0.99, 0.45 percent).
        # Wrong implementation caught: a mistyped MPa coefficient in the registry (e.g. Hungarian 5540 for 5450, Carrasquillo 3030 for 3300).
        fp = 30.0 * PSI
        sq = math.sqrt(fp)
        ec_psi = {"aci_asce323": 1.8e6 + 500.0 * fp, "lyse": 1.8e6 + 460.0 * fp, "jensen": 6.0e6 / (1.0 + 2000.0 / fp),
                  "aci_sqrt": 57000.0 * sq, "carrasquillo": 40000.0 * sq + 1.0e6, "saenz": 1.0e5 * sq / (1.0 + 0.006 * sq)}
        loose = ("jensen", "aci_sqrt", "jager", "carrasquillo")
        for name, e_psi in ec_psi.items():
            self.assertLess(abs(C.ec_review_mpa(name, 30.0) / (e_psi / PSI) - 1.0), 0.015 if name in loose else 0.002, name)
        eps_psi = {"ros": 0.000546 + 2.56e-7 * fp, "brandtzaeg": fp / (680000.0 + 260.0 * fp), "jager": 3.7e-5 * sq,
                   "hungarian": fp / (790000.0 + 395.0 * fp), "carreira_chu": (168.0 + 4.88e-3 * fp) * 1e-5, "sulayfani": 2.5e-4 * fp ** 0.246}
        for name, e in eps_psi.items():
            self.assertLess(abs(C.eps_peak_review(name, 30.0) / e - 1.0), 0.015 if name in loose else 0.002, name)
        self.assertLess(abs(C.secant_modulus_045(30.0) / (162000.0 * fp ** 0.375 / PSI) - 1.0), 0.02)  # Eq. 3-42 psi form
        self.assertLess(abs(C.initial_modulus(30.0) / (185000.0 * fp ** 0.375 / PSI) - 1.0), 0.02)  # Eq. 3-43 psi form

    def test_fig_3_13_end_values_of_n_and_r(self):
        # Fig. 3-13 (p. 3-22), read from the rendered page: n is about 2.65 at 2000 psi and 1.35 at 12000 psi; r is about 0.77 and 14.1
        # (DIGITIZED, axis gridlines 0.5 for n and 5 for r). Hand values: r = 2000/750 - 1.9 = 0.767, 12000/750 - 1.9 = 14.1.
        # Wrong implementation caught: n built with the printed MPa strain form f'c^(1/4)/28 (n near 100) or r with the psi divisor applied to MPa.
        for f_psi, n_fig, r_fig in ((2000.0, 2.65, 0.767), (12000.0, 1.35, 14.1)):
            fc = f_psi / PSI
            self.assertAlmostEqual(C.tsai_n(fc), n_fig, delta=0.05)
            self.assertAlmostEqual(C.tsai_r(fc), r_fig, delta=0.1)  # MPa divisor 5.2 is the rounded 750/145.04 = 5.171: 14.01 against 14.1
        # r < 1 below about 15 MPa (r = 1 at f'c = 2.9 x 5.2 = 15.08 MPa): Fig. 3-13 runs down to 2000 psi (13.8 MPa), where r = 0.77
        self.assertLess(C.tsai_r(13.79), 1.0)
        self.assertAlmostEqual(C.tsai_r(15.08), 1.0, 9)

    def test_collins_mitchell_ft_is_two_thirds_of_carreira_chu(self):
        # p. 3-36: Eq. 3-85 "implicitly assumes that the average concrete stress between diagonal cracks is two-thirds" of Eq. 3-84.
        # psi forms 6 sqrt(f'c) and 4 sqrt(f'c) converted: 6/sqrt(145.0377) = 0.498, 4/sqrt(145.0377) = 0.332 MPa^0.5.
        # Wrong implementation caught: a tensile_strength basis mapped to the wrong coefficient (0.5 and 0.33 swapped or 0.33 typed 0.30).
        cm, cc = C.tensile_strength(30.0, "collins_mitchell"), C.tensile_strength(30.0, "carreira_chu")
        self.assertAlmostEqual(cm / cc, 2.0 / 3.0, delta=0.01)
        self.assertLess(abs(cc / (6.0 * math.sqrt(30.0 * PSI) / PSI) - 1.0), 0.01)  # printed 0.5 against 0.498
        self.assertLess(abs(cm / (4.0 * math.sqrt(30.0 * PSI) / PSI) - 1.0), 0.01)  # printed 0.33 against 0.332

    def test_initial_modulus_ratio_lies_in_the_reported_band(self):
        # p. 3-18: initial modulus found 10 to 18 percent above the 0.45 f'c secant modulus; Eqs. 3-42/3-43 give 8200/7200 = 1.139.
        # Wrong implementation caught: Ec coefficient 7200 used for both, or the exponent 0.375 applied only to one of the two equations.
        lo = V.value("chang_mander1994.unconfined.initial_over_secant_min")
        hi = V.value("chang_mander1994.unconfined.initial_over_secant_max")
        for fc in (20.0, 40.0, 80.0):
            ratio = C.initial_modulus(fc) / C.secant_modulus_045(fc)
            self.assertTrue(lo <= ratio <= hi, fc)
            self.assertAlmostEqual(ratio, 8200.0 / 7200.0, 12)

    def test_r_loading_follows_eq_2_66_without_the_figure_floor(self):
        # Fig. 2-9b (p. 2-19, threadbars fy = 123 ksi): the fitted R+ line falls to 1.0 near 3.4 percent and then stays at 1.0.
        # Eq. 2-66 with Es = 29000 ksi (ASSUMED here, not printed for these bars): R+ = 20 (123/29000)^(1/3)(1 - 20 x 0.034) = 3.2381 x 0.32 = 1.036,
        # close to the kink; at 4.5 percent it gives 3.2381 x 0.1 = 0.324, below the plotted floor. The code follows the equation.
        # Wrong implementation caught: an unprinted floor R >= 1 added to r_loading (registered discrepancy fig_2_7_R_floor), or the slope 10 of R-.
        fy = V.value("chang_mander1994.verification.sec2_4.fy_threadbar", "MPa")
        es = 29000.0 * 6.894757293168361
        r0 = 20.0 * (123.0 / 29000.0) ** (1.0 / 3.0)
        self.assertAlmostEqual(SC.r_loading(fy, es, 0.034), r0 * (1.0 - 0.68), 9)
        self.assertAlmostEqual(SC.r_loading(fy, es, 0.034), 1.036, 2)
        self.assertLess(SC.r_loading(fy, es, 0.045), 0.5)
        # the figure grade exceeds the yield range stated on p. 2-1 (registered discrepancy fy_range_p2_1)
        self.assertGreater(fy, V.value("chang_mander1994.steel.applicability.fy_max", "MPa"))
        self.assertLess(V.value("chang_mander1994.verification.sec2_4.fy_reinforcing", "MPa"), V.value("chang_mander1994.steel.applicability.fy_max", "MPa"))
        self.assertGreater(V.value("chang_mander1994.verification.sec2_4.fy_reinforcing", "MPa"), V.value("chang_mander1994.steel.applicability.fy_min", "MPa"))


if __name__ == "__main__":
    unittest.main()
