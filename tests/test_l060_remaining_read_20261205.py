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
    def test_steel_limiting_case_is_the_concrete_transition_curve(self):
        # Eq. 2-42 to 2-44 (p. 2-9) and Eq. 3-120 to 3-123 (p. 3-51) are the same curve; p. 2-9 says so. Both functions must agree.
        # Wrong implementation caught: A computed with E_f in place of E_sec in one of the two copies.
        for x in (0.1, 0.37, 0.8, 1.0):
            self.assertAlmostEqual(SC.limiting_case_stress(x, 0.0, 0.0, 200.0, 1.0, 100.0, 10.0),
                                   C.transition_curve_stress(x, 0.0, 0.0, 1.0, 100.0, 200.0, 10.0), 12)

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
            fc = V._TABLE["chang_mander1994.verification.sec3_10.%s.fc" % spec].printed_value
            ec = V._TABLE["chang_mander1994.verification.sec3_10.%s.eps_c" % spec].printed_value
            self.assertGreater(abs(ec - fc ** 0.25 / 4000.0), 0.1 * ec, spec)
        self.assertEqual(V._TABLE["chang_mander1994.verification.sec3_10.sinha1964.eps_c"].printed_value, 0.0026)
        self.assertAlmostEqual(V.value("chang_mander1994.verification.sec3_10.yankelevsky1987.ft", "MPa"), 500.0 / PSI, 3)

    def test_sec_2_7_fatigue_amplitudes_are_registered_as_printed(self):
        want = {"P6": 0.015, "P11": 0.0125, "P2": 0.01, "R11": 0.0175, "R7_a": 0.015, "R7_b": 0.0125}
        for k, v in want.items():
            e = V._TABLE["chang_mander1994.verification.sec2_7.%s.strain_amplitude" % k]
            self.assertEqual(e.printed_value, v)
            self.assertTrue(e.meaning.startswith("DIRECT_PUBLISHED: "))

    def test_new_discrepancies_are_locators(self):
        for k in ("eq_4_38_missing_b0", "eq_4_142_denominator", "eq_4_52_not_printed", "karsan_jirsa_year_p3_67", "fig_2_44_caption",
                  "fig_2_48_caption", "sec_3_6_3_cross_reference", "program_name_p4_1"):
            m = V._TABLE["chang_mander1994.discrepancy.label." + k].meaning
            self.assertTrue(m.startswith("DOCUMENTED_DISCREPANCY: ") and "LOCATOR" in m, k)


if __name__ == "__main__":
    unittest.main()
