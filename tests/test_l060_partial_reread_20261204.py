"""Checks of the L060 (NCEER-94-0006) partial re-read additions against hand-derived values and numbers printed in the report. [REF L060]

Expected values are worked by hand from the printed equations (shown in comments) or are numbers printed in the report; none is the code formula re-typed.
Comparison only; a passing test is not engineering acceptance and nothing here is applied to the building model.
"""
import math
import unittest

import numpy as np

from components.sections import verified_source_values as V
from components.sections import concrete_chang_mander_1994 as C
from components.sections import concrete_cyclic_rules_chang_mander_1994 as R
from components.sections import column_rc_cola_chang_mander_1994 as K
from components.sections import steel_cyclic_chang_mander_1994 as SC
from components.sections import steel_damage_chang_mander_1994 as SD
from components.sections import mander_confinement as MC

PSI = 145.0377


class ReviewForms(unittest.TestCase):
    def test_tulin_gerstle_is_popovics_r3_not_saenz(self):
        # Eq. 3-10 at x = 2: 3*2/(2 + 8) = 0.60; Popovics Eq. 3-12 with r = 3: 3*2/(2 + 2^3) = 0.60; Saenz Eq. 3-8 with n = 1.5: 1.5*2/(1 - 1 + 4) = 0.75
        self.assertAlmostEqual(C.tulin_gerstle_stress(2.0), 0.60, 12)
        self.assertAlmostEqual(C.popovics_stress(2.0, 3.0), 0.60, 12)
        self.assertAlmostEqual(C.saenz_stress(2.0, 1.5), 0.75, 12)
        self.assertEqual(V.value("chang_mander1994.discrepancy.tulin_gerstle_printed_tsai_n"), 1.5)

    def test_eq_3_11_with_r_equal_a_plus_1_is_eq_3_12(self):
        for x in (0.3, 1.0, 2.5):
            self.assertAlmostEqual(C.tulin_gerstle_general(x, 4.0, 5.0), C.popovics_stress(x, 5.0), 12)

    def test_saenz_R_form(self):
        # n = 2, Rf = 2, Re = 2: R = 2(2-1)/(2-1)^2 - 1/2 = 1.5; y(2) = 4/(1 + 1.5*2 - 2*4 + 1.5*8) = 4/8 = 0.5 = 1/Rf (the point is reproduced)
        self.assertAlmostEqual(C.saenz_R_parameter(2.0, 2.0, 2.0), 1.5, 12)
        self.assertAlmostEqual(C.saenz_R_stress(2.0, 2.0, 1.5), 0.5, 12)
        for x in (0.4, 1.0, 3.0):  # R = 0 reduces to Eq. 3-8, n = 2 as well to Desayi-Krishnan
            self.assertAlmostEqual(C.saenz_R_stress(x, 1.7, 0.0), C.saenz_stress(x, 1.7), 12)
            self.assertAlmostEqual(C.saenz_R_stress(x, 2.0, 0.0), C.desayi_krishnan_stress(x), 12)

    def test_desayi_young_and_parabola(self):
        self.assertAlmostEqual(C.desayi_krishnan_stress(2.0), 0.8, 12)  # 4/5
        self.assertAlmostEqual(C.young_cubic(0.5, 3.0), 0.875, 12)  # 0.5 [0.25 - 1.5 + 3]
        for x in (0.2, 1.0, 1.7):  # n = 2 gives the parabola of Eq. 3-7
            self.assertAlmostEqual(C.young_cubic(x, 2.0), C.saenz_parabola(x), 12)
        h = 1e-6  # y(1) = 1, y'(1) = 0 for any n; slope n at the origin
        for n in (1.5, 2.0, 2.5):
            self.assertAlmostEqual(C.young_cubic(1.0, n), 1.0, 12)
            self.assertLess(abs((C.young_cubic(1 + h, n) - C.young_cubic(1 - h, n)) / (2 * h)), 1e-6)
            self.assertAlmostEqual(C.young_cubic(h, n) / h, n, 4)
        # n = 2.5: y' = 2.5 - 4x + 1.5 x^2 has roots 1 and 5/3, so the cubic has a local minimum at x = 5/3 and then rises (report: unusable above about n = 2.4)
        self.assertLess(C.young_cubic(5.0 / 3.0, 2.5), C.young_cubic(1.4, 2.5))
        self.assertGreater(C.young_cubic(3.0, 2.5), C.young_cubic(5.0 / 3.0, 2.5))
        self.assertAlmostEqual(C.young_exp(1.0), 1.0, 12)
        self.assertAlmostEqual(C.young_sin(1.0), 1.0, 12)
        self.assertAlmostEqual(V.value("chang_mander1994.review.forms.young_exp_fixed_n"), math.e, 12)
        self.assertAlmostEqual(V.value("chang_mander1994.review.forms.young_sin_fixed_n"), math.pi / 2, 12)

    def test_sargin_fafitis_thorenfeldt(self):
        for x in (0.5, 2.0):
            self.assertAlmostEqual(C.sargin_stress(x, 3.0, 1.0), C.saenz_stress(x, 3.0), 12)
        self.assertAlmostEqual(C.sargin_stress(1.0, 3.0, 0.7), 1.0, 12)  # (n + D - 1)/(n - 1 + D)
        self.assertLess(C.sargin_stress(4.0, 2.0, 0.2), 0.0)  # (8 - 12.8)/(1 + 3.2), the negative stress the report warns about
        self.assertAlmostEqual(C.fafitis_shah_stress(0.5, 2.0, 1.0), 0.75, 12)  # 1 - 0.5^2
        self.assertAlmostEqual(C.fafitis_shah_stress(2.0, 2.0, 1.0), math.exp(-1.0), 12)  # exp(-a (x-1)^1.15) at x = 2
        self.assertAlmostEqual(C.fafitis_shah_stress(1e-6, 2.0, 1.0) / 1e-6, 2.0, 4)
        for x in (0.5, 1.0):  # k = 1 is Popovics
            self.assertAlmostEqual(C.thorenfeldt_stress(x, 3.0, 1.0), C.popovics_stress(x, 3.0), 12)
        self.assertAlmostEqual(C.thorenfeldt_stress(2.0, 3.0, 1.5), 6.0 / (2.0 + 2.0 ** 4.5), 12)  # r x/(r - 1 + x^(r k))

    def test_collins_mitchell(self):
        # f'c = 30 MPa: r = 0.8 + 30/17 = 2.5647 (Eq. 3-40b); k = 0.67 + 30/62 = 1.1539 beyond the peak (Eq. 3-40c); y(2) = 0.5490
        self.assertAlmostEqual(C.collins_mitchell_stress(1.0, 30.0), 1.0, 12)
        self.assertAlmostEqual(C.collins_mitchell_stress(2.0, 30.0), 0.5490, 4)
        self.assertAlmostEqual(C.collins_mitchell_stress(0.5, 30.0), C.popovics_stress(0.5, 0.8 + 30.0 / 17.0), 12)

    def test_kabaila_and_mirza_hsu_hand_values(self):
        self.assertAlmostEqual(C.kabaila_stress(1.0), 0.99, 12)  # 2 - 1.189 + 0.1763 + 0.0027
        d = lambda x: 2.0 - 2.378 * x + 0.5289 * x * x + 0.0108 * x ** 3  # derivative of Eq. 3-6
        self.assertLess(abs(d(1.1333)), 1e-3)  # printed peak abscissa
        self.assertAlmostEqual(C.mirza_hsu_stress(0.5), math.sin(math.pi / 4) + 0.2 * 0.5 * (-0.5) * (math.exp(0.5) - 1.0), 12)
        self.assertAlmostEqual(C.mirza_hsu_stress(2.0), 0.644, 12)  # 0.226 + 4.314 - 7.64 + 4.768 - 1.024
        self.assertAlmostEqual(C.mirza_hsu_stress(1.0), 1.0, 12)
        self.assertAlmostEqual(C.mirza_hsu_stress(1.0 + 1e-12), 1.005, 3)  # the printed quartic jumps by 0.005 at x = 1 (printed-coefficient rounding)
        with self.assertRaises(ValueError):
            C.mirza_hsu_stress(3.5)

    def test_bach(self):
        self.assertAlmostEqual(C.bach_stress(0.25, 1.0, 0.5), 0.5, 12)
        self.assertGreater(C.bach_stress(1e-8, 1.0, 0.5) / 1e-8, 1e3)  # infinite initial tangent

    def test_popovics_delegates_to_l031(self):
        # r = n/(n-1): Ec = 3, Esec = 1 -> n = 3, r = 1.5; L031 function with f = eps = 1
        self.assertAlmostEqual(C.popovics_stress(2.0, 1.5), MC.popovics_confined_stress(2.0, 1.0, 1.0, 3.0), 12)

    def test_tsai_tension_peak_and_initial_slope(self):
        ft, et, ec, r = 3.0, 1.0e-4, 30000.0, 1.5
        self.assertAlmostEqual(C.tsai_tension_stress(et, ft, et, ec, r), ft, 9)
        self.assertAlmostEqual(C.tsai_tension_stress(1e-9, ft, et, ec, r) / 1e-9, ec, delta=ec * 1e-3)


class DescendingPoints(unittest.TestCase):
    def test_kent_park(self):
        e, f = C.kent_park_descending_point(30.0)  # (0.02 + 0.06)/(30 - 6.9), 0.5 f'c
        self.assertAlmostEqual(e, 0.08 / 23.1, 12)
        self.assertAlmostEqual(f, 15.0, 12)
        psi = (3.0 + 0.002 * 30.0 * PSI) / (30.0 * PSI - 1000.0)  # psi form of the same equation (3-36a)
        self.assertLess(abs(psi / e - 1.0), 0.01)

    def test_sulayfani_sakai_muguruma(self):
        e, f = C.sulayfani_descending_point(30.0, 0.002)  # (1.68 - 0.24) 0.002, 0.85 f'c
        self.assertAlmostEqual(e, 0.00288, 12)
        self.assertAlmostEqual(f, 25.5, 12)
        self.assertEqual(C.muguruma_descending_point(), (0.004, 0.0))
        es, fs = C.sakai_descending_point(30.0)
        self.assertEqual(es, 0.005)
        self.assertLess(abs(3.3 * (30.0 * PSI) ** 0.83 / PSI / fs - 1.0), 0.02)  # psi form 3.3 f'^0.83 against 1.4 f'^0.83 MPa


class ModulusAndStrain(unittest.TestCase):
    def test_printed_mpa_forms_at_30_mpa(self):
        self.assertAlmostEqual(C.ec_review_mpa("aci1956", 30.0), 30000.0, 6)
        self.assertAlmostEqual(C.ec_review_mpa("aci_asce323", 30.0), 27400.0, 6)  # 12400 + 500*30
        self.assertAlmostEqual(C.ec_review_mpa("lyse", 30.0), 26200.0, 6)  # 12400 + 460*30
        self.assertAlmostEqual(C.ec_review_mpa("jensen", 30.0), 41000.0 / (1.0 + 14.0 / 30.0), 6)  # 27954.5
        self.assertAlmostEqual(C.ec_review_mpa("aci_sqrt", 30.0), 25742.96, 2)  # 4700 sqrt(30)
        self.assertAlmostEqual(C.ec_review_mpa("carrasquillo", 30.0), 24974.84, 2)  # 3300 sqrt(30) + 6900
        self.assertAlmostEqual(C.ec_review_mpa("saenz", 30.0), 32603.46, 1)

    def test_psi_forms_agree_with_eq_3_23_as_the_report_states(self):
        # Eq. 3-23 is Eq. 3-22 at w = 145 pcf: the two differ by less than 2 percent
        self.assertLess(abs(C.ec_review_mpa("pauw", 30.0) / C.ec_review_mpa("aci_sqrt", 30.0) - 1.0), 0.02)

    def test_eq_3_25_with_3_41_gives_eq_3_42(self):
        for fc in (20.0, 30.0, 50.0):
            e = C.ec_review_mpa("pauw3", fc, w_pcf=C.klink_unit_weight_pcf(fc))
            self.assertLess(abs(e / C.secant_modulus_045(fc) - 1.0), 0.01)

    def test_klink_is_about_fifty_percent_higher(self):
        for fc in (20.0, 30.0):  # the report: "about 50 percent higher than those calculated for the other formulae"
            self.assertTrue(1.3 < C.ec_review_mpa("klink", fc) / C.ec_review_mpa("aci_sqrt", fc) < 1.9)

    def test_initial_over_secant_modulus(self):
        self.assertLess(abs(C.initial_modulus(30.0) / C.secant_modulus_045(30.0) / 1.15 - 1.0), 0.01)  # 8200/7200 = 1.139 against the quoted 1.15

    def test_strain_at_peak_forms_at_30_mpa(self):
        hand = {"saenz": 23.3783 * 8.1217e-5,  # (31.5 - 4351^0.25) 4351^0.25 1e-5
                "ros": 0.000546 + 3.71e-5 * 30.0, "brandtzaeg": 30.0 / (4690.0 + 260.0 * 30.0), "jager": 4.5e-4 * math.sqrt(30.0),
                "hungarian": 30.0 / 17300.0, "carreira_chu": 0.00168 + 7.08e-6 * 30.0, "sulayfani": 0.001962}
        for name, val in hand.items():
            self.assertAlmostEqual(C.eps_peak_review(name, 30.0), val, delta=2.5e-6, msg=name)
        self.assertEqual(C.eps_peak_review("park_paulay", 30.0), 0.002)
        self.assertAlmostEqual(C.strain_at_peak(30.0), 0.0020304, 6)  # 4351^0.25/4000 = 8.1217/4000

    def test_printed_mpa_divisors_are_inconsistent_with_the_psi_forms(self):
        printed = 30.0 ** 0.25 / V.value("chang_mander1994.discrepancy.eps_c_mpa_divisor_printed")  # 2.3403/28
        self.assertAlmostEqual(printed, 0.0836, 4)
        self.assertGreater(printed / C.strain_at_peak(30.0), 30.0)
        self.assertLess((14.3 - 29.4 * 30.0 ** 0.25) * 30.0 ** 0.25, 0.0)  # printed MPa Saenz form is negative


class Confinement(unittest.TestCase):
    def test_surface_values(self):
        self.assertAlmostEqual(C.surface_A(0.0), 6.8886 - 0.6069, 12)  # 6.2817
        self.assertAlmostEqual(C.surface_B(0.0), 19.72, 2)
        self.assertAlmostEqual(C.confined_strength_ratio_approx(0.0), 1.0, 12)
        self.assertAlmostEqual(C.confined_strength_ratio_approx(0.1, 0.0), 1.2530, 4)
        self.assertAlmostEqual(C.confined_strength_ratio_approx(0.1, 0.5), 1.5155, 3)

    def test_surface_vs_symmetric_mander(self):
        for i in range(1, 31):
            x = i / 100
            self.assertLess(abs(C.confined_strength_ratio_approx(x, 1.0) / C.mander_K_symmetric(x) - 1.0), 0.004, x)

    def test_k1_form(self):
        k = C.confined_strength_ratio_approx(0.1, 1.0)
        self.assertTrue(3.5 < C.k1_from_ratio(k, 0.1) < 6.0)  # Richart 4.1, Balmer 4.5 to 7: the same order
        self.assertAlmostEqual(C.k1_from_ratio(1.41, 0.1), 4.1, 12)  # K = 1 + 4.1 x

    def test_descending_drop_hand_value(self):
        self.assertAlmostEqual(C.confined_descending_drop(1.0, 0.37), 0.37, 12)
        self.assertAlmostEqual(C.confined_descending_drop(2.0, 0.4), 0.18, 12)  # 2*0.4*(0.8/32 + 0.2)

    def test_effectiveness_hand_values_and_l031_ties(self):
        self.assertAlmostEqual(C.confined_circular_effectiveness(0.1, 0.5, 0.0, spiral=True), 0.9, 12)  # 1 - 0.05/0.5 ... (1 - 0.5*0.2)
        self.assertAlmostEqual(C.confined_circular_effectiveness(0.1, 0.5, 0.0), 0.81, 12)
        # bc = dc = 0.4, 8 gaps of 0.1, s' = 0.1, rho = 0.02: (1 - 0.08/0.96)(0.875)^2/0.98 = 0.7161
        ke = C.confined_rect_effectiveness(0.4, 0.4, [0.1] * 8, 0.1, 0.02)
        self.assertAlmostEqual(ke, 0.916667 * 0.765625 / 0.98, 5)
        self.assertEqual(ke, MC.confinement_effectiveness_rectangular(0.4, 0.4, 0.1, [0.1] * 8, 0.02))
        self.assertEqual(C.confined_circular_effectiveness(0.1, 0.5, 0.02, True), MC.confinement_effectiveness_circular(0.5, 0.1, 0.02, spiral=True))


class SofteningTension(unittest.TestCase):
    def test_hand_values(self):
        self.assertAlmostEqual(C.softening_model_1982(0.0), 1.0 / 0.87, 12)
        self.assertAlmostEqual(C.softening_model_1982(1.0), 1.0 / 0.60, 12)
        self.assertAlmostEqual(C.softening_model_1986(0.0), 1.25, 12)
        self.assertAlmostEqual(C.softening_mikame(1.0), 1.0 / 1.23, 12)
        self.assertAlmostEqual(C.softening_ueda(0.0), 0.89262, 5)  # 1/(0.8 + 0.6 * 0.2^0.39)
        self.assertAlmostEqual(C.softening_factor_model_b(0.37), 1.0, 12)

    def test_tension_after_cracking(self):
        self.assertAlmostEqual(C.tension_vecchio_collins(2e-3, 2.0, 1e-4), 1.0, 12)  # sqrt(500*0.002) = 1, 2/(1+1)
        with self.assertRaises(ValueError):
            C.tension_vecchio_collins(1e-4, 2.0, 1e-4)
        self.assertEqual(V.value("chang_mander1994.discrepancy.label.eq_3_86_eps_t"), 86.0)


class PartialLoops(unittest.TestCase):
    def test_eq_3_97_and_3_98(self):
        xun, xro, xta, dx0 = 1.0, 0.4, -1.0, 0.3
        dx1 = C.partial_unloading_shift(xun, xro, xta, dx0)
        self.assertAlmostEqual(dx1, 0.6 / 2.0 * 0.3, 12)  # (1 - 0.4)/(1 + 1) dx0
        s0, s1 = 2 * (xun - xta) + dx0, 2 * (xun - xro) + dx1
        self.assertAlmostEqual(dx1 / s1, dx0 / s0, 12)  # Eq. 3-97
        self.assertAlmostEqual(C.partial_unloading_shift(1.0, -1.0, -1.0, 0.3), 0.3, 12)  # complete unloading
        self.assertAlmostEqual(C.partial_unloading_shift(1.0, 1.0, -1.0, 0.3), 0.0, 12)  # no movement

    def test_eq_3_102_limits(self):
        xun, xro, xre1, dx1 = 1.0, 0.2, 1.4, 0.4
        self.assertAlmostEqual(C.partial_reloading_unloading_point(xun, xro, xro, xre1, dx1), xun, 12)
        self.assertAlmostEqual(C.partial_reloading_unloading_point(xun, xro, xre1, xre1, dx1), xre1, 12)  # xun + dx1 with dx1 = xre1 - xun

    def test_eq_3_108_general_case(self):
        xun, xro, xta, xrb, dx0 = 1.0, 0.1, -1.0, 0.7, 0.3
        dx1 = C.partial_unloading_shift_general(xun, xro, xta, xrb, dx0)
        self.assertAlmostEqual(dx1, (0.7 + 1.0 - 0.2) / (0.7 + 1.0 + 2.0) * 0.3, 12)
        s0, s1 = xrb + xun - 2 * xta + dx0, xrb + xun - 2 * xro + dx1  # Eqs. 3-105, 3-107
        self.assertAlmostEqual(dx1 / s1, dx0 / s0, 12)
        self.assertAlmostEqual(C.partial_unloading_shift_general(xun, xro, xta, xun, dx0), C.partial_unloading_shift(xun, xro, xta, dx0), 12)  # Eq. 3-98 is the special case


class Sec39Cyclic(unittest.TestCase):
    def test_tsai_properties(self):
        for n, r in ((2.0, 2.0), (2.6, 3.0), (1.5, 1.0)):
            self.assertAlmostEqual(R.tsai_y(1.0, n, r), 1.0, 12)  # peak ordinate
            self.assertAlmostEqual(R.tsai_z(1.0, n, r), 0.0, 12)  # zero tangent at the peak (Eq. 3-125)
            self.assertAlmostEqual(R.tsai_z(1e-9, n, r), 1.0, 6)  # initial tangent Ec

    def test_envelope_continuous_at_critical_strain_and_zero_when_spalled(self):
        ec, ecc, fcc, r, xcr = 30000.0, 0.002, 30.0, 3.0, 2.0
        lo = R.compression_envelope(-ecc * (xcr - 1e-9), ec, ecc, fcc, r, xcr)
        hi = R.compression_envelope(-ecc * (xcr + 1e-9), ec, ecc, fcc, r, xcr)
        self.assertAlmostEqual(lo[0], hi[0], 5)
        self.assertEqual(R.compression_envelope(-1.0, ec, ecc, fcc, r, xcr), (0.0, 0.0))  # Rule 5, Eq. 3-135

    def test_unloading_regression_hand_values(self):
        ec, e_cc = 30000.0, 0.002
        res = C.compression_unloading(e_cc, 30.0, e_cc, ec)  # x_u = 1
        self.assertAlmostEqual(res["df"], 0.09 * 30.0, 12)  # Eq. 3-152
        self.assertAlmostEqual(res["e_re"] - e_cc, e_cc / 3.9, 9)  # de = e_un/(1.15 + 2.75 x_u), Eq. 3-153
        t = C.tension_unloading(1e-4, 3.0, 0.0, 1e-4, ec)
        self.assertAlmostEqual(t["df"], 0.15 * 3.0, 12)  # Eq. 3-162
        self.assertAlmostEqual(t["e_re"] - 1e-4, 0.22 * 1e-4, 12)  # Eq. 3-163
        self.assertAlmostEqual(t["E_pl"], ec / 2.0, 6)  # x_u = 1: Ec/(1 + 1)


class Energy(unittest.TestCase):
    def test_constants_tie_to_the_l031_registry_keys(self):
        self.assertEqual(V.value("chang_mander1994.energy.Usf_hoop"), V.value("mander1988.Usf_MJ_per_m3"))
        self.assertEqual(V.value("chang_mander1994.energy.Uco_coeff"), V.value("mander1988.Uco_coeff_MJ_per_m3"))

    def test_unit_forms(self):
        self.assertLess(abs(V.value("chang_mander1994.energy.Usf_hoop") / (16.0 * 6.894757) - 1.0), 0.005)  # 16 ksi = 110.3 MPa
        self.assertLess(abs(C.unconfined_energy_capacity(30.0) / (0.205 * math.sqrt(30.0 * PSI) * 0.006894757) - 1.0), 0.005)  # psi form
        self.assertAlmostEqual(C.hoop_fracture_energy_density(0.01), 1.1, 12)

    def test_energy_balance_residual(self):
        rho_sh, rho_cc, fc, fcc, ecc, ec, fyl = 0.012, 0.02, 30.0, 45.0, 0.005, 25000.0, 400.0
        e = C.first_hoop_fracture_strain(rho_sh, rho_cc, fc, fcc, ecc, ec, fyl)
        self.assertIsNotNone(e)
        self.assertEqual(e, MC.ultimate_strain_numerical_energy_balance(rho_sh, fc, fcc, ecc, ec, rho_cc, fyl, 200000.0))
        n = 4000  # independent midpoint check of Eq. 3-206: Usf = Ucc - Uco + Usc
        h = e / n
        ucc = sum(C.popovics_stress(((i + 0.5) * h) / ecc, 1.0 / (1.0 - (fcc / ecc) / ec)) * fcc for i in range(n)) * h
        ey = fyl / 200000.0
        usc = rho_cc * (0.5 * 200000.0 * ey ** 2 + fyl * (e - ey))
        self.assertAlmostEqual((ucc + usc - 0.017 * math.sqrt(fc)) / (110.0 * rho_sh), 1.0, delta=2e-3)


class Chapter2(unittest.TestCase):
    def test_limiting_case_eq_2_42_to_2_44(self):
        # E0 = 200, Ef = 10, (xf, yf) = (1, 100): Esec = 100, R = (10 - 100)/(100 - 200) = 0.9, A = -100; slope E0 + A (R+1) x^R: 200 at 0 and 10 at 1
        f = lambda x: SC.limiting_case_stress(x, 0.0, 0.0, 200.0, 1.0, 100.0, 10.0)
        self.assertAlmostEqual(f(1.0), 100.0, 9)
        h = 1e-7
        self.assertAlmostEqual((f(1.0) - f(1.0 - h)) / h, 10.0, 3)
        self.assertAlmostEqual(f(h) / h, 200.0, 2)

    def test_reversal_parameters_eq_2_63_to_2_66(self):
        fy, es, de = 400.0, 200000.0, 0.01
        self.assertAlmostEqual(SC.initial_modulus_unloading(es, de), 0.97 * es, 6)
        self.assertAlmostEqual(SC.initial_modulus_loading(es, de), 0.99 * es, 6)
        c = 0.002 ** (1.0 / 3.0)  # 0.12599
        self.assertAlmostEqual(SC.r_unloading(fy, es, de), 16 * c * 0.9, 9)  # 1.8143
        self.assertAlmostEqual(SC.r_loading(fy, es, de), 20 * c * 0.8, 9)  # 2.0159
        self.assertAlmostEqual(SC.k_rev(0.0, 0.002), 1.0, 12)
        self.assertAlmostEqual(SC.k_rev(5000 * 0.002 ** 2, 0.002), math.exp(-1.0), 12)  # Eq. 2-57

    def test_degradation_eq_2_85_and_damage_eq_2_104_to_2_110(self):
        self.assertAlmostEqual(SC.degradation_m(1.0), 2.0, 12)
        self.assertAlmostEqual(SC.degradation_m(0.5), 1.0 + math.exp(-10.0), 12)
        self.assertAlmostEqual(SD.damage_A(29000.0, 0.002), 29000.0 / 13400.0 * 0.39378, 3)  # 0.002^0.15 = 0.39378
        self.assertAlmostEqual(SD.damage_B(0.002), -5.7 * 0.211474, 4)  # 0.002^0.25
        self.assertAlmostEqual(SD.fracture_factor(0.0), 0.5, 12)
        self.assertLess(SD.fracture_factor(3.0), 0.01)
        self.assertGreater(SD.fracture_factor(-3.0), 0.99)
        self.assertAlmostEqual(SD.mean_damage(True), 1.1, 12)  # 1 + 0.2/2
        self.assertAlmostEqual(SD.mean_damage(False, True), 1.4, 12)  # 1.2 + 0.4/2
        self.assertAlmostEqual(SD.fracture_u(1.3, True), 2.0 * 0.2 / 0.2, 12)  # 2 (1.3 - 1.1)/0.2

    def test_printed_table_a_b(self):
        self.assertAlmostEqual(V.value("chang_mander1994.steel.damage.A_reinforcing_ksi"), 1.22, 12)
        self.assertAlmostEqual(V.value("chang_mander1994.steel.damage.A_prestressing_ksi"), 1.09, 12)
        self.assertAlmostEqual(V.value("chang_mander1994.steel.damage.B_reinforcing"), -1.06, 12)
        self.assertAlmostEqual(V.value("chang_mander1994.steel.damage.B_prestressing"), -1.4, 12)


class Chapter4(unittest.TestCase):
    F = (2.0, 3.0, 5.0)

    def test_printed_closed_forms_4_33b_4_34_4_35(self):
        f0, f1, f2 = self.F
        b0, b1, b2, dy = 1.0, 1.4, 2.0, 0.3
        B1, B2 = -3 * b0 + 4 * b1 - b2, b0 - 2 * b1 + b2
        e433 = dy * ((f0 + 4 * f1 + f2) / 3 * b0 + (2 * f1 + f2) / 3 * B1 + (-f0 + 12 * f1 + 9 * f2) / 15 * B2)
        e434 = dy ** 2 * (2 / 3 * (2 * f1 + f2) * b0 + (-f0 + 12 * f1 + 9 * f2) / 15 * B1 + 2 / 15 * (-f0 + 8 * f1 + 8 * f2) * B2)
        e435 = dy ** 3 * (2 / 15 * (-f0 + 12 * f1 + 9 * f2) * b0 + 2 / 15 * (-f0 + 8 * f1 + 8 * f2) * B1 + 8 / 105 * (-3 * f0 + 20 * f1 + 25 * f2) * B2)
        for p, val in enumerate((e433, e434, e435)):
            self.assertAlmostEqual(K.strip_integral_parabolic(self.F, (b0, b1, b2), dy, p), val, 12)

    def test_constant_integrand_hand_values(self):
        dy = 0.25  # f = b = 1 over a strip of height h = 2 dy = 0.5: int 1 = h, int xi = h^2/2, int xi^2 = h^3/3
        for p, want in enumerate((0.5, 0.125, 0.5 ** 3 / 3.0)):
            self.assertAlmostEqual(K.strip_integral_parabolic((1, 1, 1), (1, 1, 1), dy, p), want, 12)

    def test_linear_width_4_36_to_4_38_and_constant_width_4_39(self):
        dy = 0.3
        lin = K.strip_integrals_linear_width(self.F, 1.0, 2.0, dy)
        par = [K.strip_integral_parabolic(self.F, (1.0, 1.5, 2.0), dy, p) for p in range(3)]
        for a, b in zip(lin, par):
            self.assertAlmostEqual(a, b, 12)
        const = K.strip_integrals_linear_width(self.F, 1.7, 1.7, dy)
        self.assertAlmostEqual(const[0], dy / 3 * (2.0 + 12.0 + 5.0) * 1.7, 12)  # Simpson's rule, Eq. 4-39

    def test_interp_coefficients_reproduce_printed_eqs_4_79_to_4_84(self):
        printed = {(0, 0): [1, 1, 1, 8, 1, 12], (1, 0): [0, 1, 0, 4, 1, 12], (0, 1): [0, 0, 1, 4, 1, 12],
                   (1, 1): [-1, 1, 1, 12, 5, 72], (2, 0): [-4, 27, -5, 76, 26, 360], (0, 2): [-4, -5, 27, 76, 26, 360]}
        for (m, n), row in printed.items():
            got = K.interp_coefficients(m, n)
            for g, w in zip(got, row[:5]):
                self.assertAlmostEqual(g, w / row[5], 12, msg=(m, n))

    def test_explicit_element_sums_4_85_to_4_93_equal_the_integrals(self):
        nodes = [2.0, 3.0, 5.0, 7.0, 11.0]
        e = K.element_integrals(nodes, 0.2, 0.3, 0.5, 0.7)
        s = K.element_explicit_sums(nodes, 0.2, 0.3, 0.5, 0.7)
        for got, key in zip((s[0], s[1], s[2], s[6], s[7], s[8]), ("f", "yf", "xf", "y2f", "x2f", "xyf")):
            self.assertAlmostEqual(got, e[key], 12, msg=key)
        self.assertAlmostEqual(K.element_explicit_sums([1.0] * 5, 0.2, 0.3, 0.0, 0.0)[0], 0.06, 12)  # unit stress over dx dy

    def test_elastic_rectangle_eqs_4_21(self):
        # b = 0.3, h = 0.6, E = 25000, y0 = h/2: EA = E b h, EZ = 0, EI = E b h^3/12; P = EA e0 and M = EI phi for linear E
        E, b, h = 25000.0, 0.3, 0.6
        conc = lambda e: (E * e, E)
        steel = lambda e: (0.0, 0.0)
        r = K.section_response(1e-4, 2e-4, h / 2, [(0.0, h / 4), (h / 2, h / 4)], b, b, conc, [], steel)
        self.assertAlmostEqual(r["EA"], E * b * h, 6)
        self.assertAlmostEqual(r["EZ"], 0.0, 6)
        self.assertAlmostEqual(r["EI"], E * b * h ** 3 / 12.0, 6)
        self.assertAlmostEqual(r["P"], E * b * h * 1e-4, 6)
        self.assertAlmostEqual(r["M"], E * b * h ** 3 / 12.0 * 2e-4, 6)

    def test_tangent_stiffness_is_the_derivative_of_the_forces_4_11_4_16_4_20(self):
        a, w = 20.0, 0.003
        conc = lambda e: (a * math.tanh(e / w), a / w / math.cosh(e / w) ** 2)
        steel = lambda e: (200000.0 * e, 200000.0)
        fibers = [(i * 0.1, 0.05) for i in range(6)]
        bars = [(0.05, 0.002), (0.55, 0.002)]
        resp = lambda e0, ph: K.section_response(e0, ph, 0.3, fibers, 0.3, 0.3, conc, bars, steel)
        e0, ph, h = 0.0005, 0.004, 1e-7
        r = resp(e0, ph)
        dP_de = (resp(e0 + h, ph)["P"] - resp(e0 - h, ph)["P"]) / (2 * h)
        dM_dph = (resp(e0, ph + h)["M"] - resp(e0, ph - h)["M"]) / (2 * h)
        dP_dph = (resp(e0, ph + h)["P"] - resp(e0, ph - h)["P"]) / (2 * h)
        self.assertAlmostEqual(dP_de / r["EA"], 1.0, 5)
        # EI of Eq. 4-20 integrates E over a parabola, the derivative of the integrated M differs by the quadrature error of the cubic term (about 2e-5 here)
        self.assertAlmostEqual(dM_dph / r["EI"], 1.0, delta=1e-3)
        self.assertAlmostEqual(dP_dph / r["EZ"], 1.0, 5)


class RegistryDiscipline(unittest.TestCase):
    def test_discrepancy_and_provenance_prefixes(self):
        keys = [k for k in V._TABLE if k.startswith("chang_mander1994.discrepancy.")]
        self.assertGreaterEqual(len(keys), 7)
        for k in keys:
            self.assertTrue(V._TABLE[k].meaning.startswith("DOCUMENTED_DISCREPANCY: "), k)
        for k in keys:
            if ".label." in k:
                self.assertIn("LOCATOR", V._TABLE[k].meaning, k)  # equation-number keys are not parameters
        self.assertTrue(V._TABLE["chang_mander1994.confinement.review.shah_fafitis_b"].meaning.startswith("ASSUMED: "))
        self.assertTrue(V._TABLE["chang_mander1994.aycardi.column.section_width"].meaning.startswith("DERIVED_FROM_PUBLISHED: "))
        self.assertTrue(V._TABLE["chang_mander1994.aycardi.steel.D4.fy"].meaning.startswith("DIRECT_PUBLISHED: "))

    def test_every_l060_review_descending_key_has_a_consumer(self):
        # each key of review.descending is read by a function of the concrete module (no unreferenced transcription)
        import inspect
        src = inspect.getsource(C)
        for k in V._TABLE:
            if k.startswith("chang_mander1994.review.descending.") and not k.endswith(("_psi_den", "_psi_const", "_psi_coeff")):
                self.assertIn(k.replace("chang_mander1994.", ""), src, k)


class AycardiData(unittest.TestCase):
    def test_axial_ratios_from_printed_loads(self):
        fco = 4.35  # ksi, Table 4-2; Ag = 4 x 4 in
        self.assertAlmostEqual(21.2 / (fco * 16.0), 0.305, 3)  # printed P/(f'c Ag) = 0.30
        self.assertAlmostEqual(6.95 / (fco * 16.0), 0.0999, 3)  # printed 0.10
        self.assertAlmostEqual(V.value("chang_mander1994.aycardi.specimen2.axial_load"), 21.2 * 4.448222, 1)

    def test_hollow_column_ratio(self):
        rho = 60 * math.pi * 0.010 ** 2 / 4 / (0.750 ** 2 - 0.510 ** 2)  # 60 D10 bars over the wall area
        self.assertAlmostEqual(rho, 0.0156, 4)  # printed 0.0155
        self.assertLess(abs(rho - V.value("chang_mander1994.aycardi.hollow_columns.rho_long")), 2e-4)

    def test_table_4_2_modulus_against_eq_3_43(self):
        fc = V.value("chang_mander1994.aycardi.concrete.fco")
        self.assertAlmostEqual(C.initial_modulus(fc) / V.value("chang_mander1994.aycardi.concrete.Ec"), 1.0, delta=0.05)  # Eq. 3-43 gives about 29.4 GPa against 4280 ksi
        self.assertAlmostEqual(V.value("chang_mander1994.aycardi.concrete.eps_co"), 0.0023, 12)  # experimental fit, not Eq. 3-44

    def test_unit_conversions_and_cycles(self):
        self.assertAlmostEqual(V.value("chang_mander1994.aycardi.steel.D4.fy"), 65 * 6.894757, 2)
        self.assertAlmostEqual(V.value("chang_mander1994.aycardi.column.section_width"), 4 * 0.0254, 9)
        self.assertEqual(V.value("chang_mander1994.discrepancy.aycardi_31_cycles_failure_mode"), V.value("chang_mander1994.aycardi.hollow_columns.fatigue_cycles_predicted"))


if __name__ == "__main__":
    unittest.main()


class ConfinementReviewForms(unittest.TestCase):
    """Hand-worked values of the Sec. 3.4.1 review equations (MPa, mm); comparison of printed forms only."""

    def test_blume_and_soliman_yu(self):
        # 0.5 (2*100*400/(300*100)) = 0.5*2.6667
        self.assertAlmostEqual(C.blume_pressure(100.0, 400.0, 300.0, 100.0), 4.0 / 3.0, 12)
        # q'' = (1.4*0.64 - 0.45)*100*40/(100*100 + 0.0028*300*100) = 0.446*4000/10084; ratio = 1 + 0.05 q''
        self.assertAlmostEqual(C.soliman_yu_strength_ratio(0.64, 1.0, 100.0, 100.0, 60.0, 300.0), 1.0 + 0.05 * 0.446 * 4000.0 / 10084.0, 12)

    def test_iyengar_priestley_pressures(self):
        # (2*78.5*400/300)(1/50 - 1/250) = 209.333*0.016
        self.assertAlmostEqual(C.iyengar_spiral_pressure(78.5, 400.0, 300.0, 50.0, 250.0), 3.34933, 4)
        # 0.174*(2*100*400/300)*(0.01 - 0.004) = 0.174*266.667*0.006
        self.assertAlmostEqual(C.iyengar_stirrup_pressure(100.0, 400.0, 300.0, 100.0, 250.0), 0.2784, 6)
        self.assertAlmostEqual(C.priestley_spiral_pressure(78.5, 400.0, 500.0, 50.0), 2.512, 9)  # 2*78.5*400/25000

    def test_leslie_park_and_vallenas(self):
        # 107/40 * 7.5^1.13 = 2.675 * 9.745
        self.assertAlmostEqual(C.leslie_park_Z(30.0, 40.0, 0.01, 400.0), 26.07, 2)
        # 0.0024 + 0.0005 (1 - 0.734/3)(0.01*400/5.4772)
        self.assertAlmostEqual(C.vallenas_eps_cc(100.0, 300.0, 0.01, 400.0, 30.0), 0.0024 + 0.0005 * (1.0 - 0.734 / 3.0) * 4.0 / 5.4772, 7)
        # 1 + 0.0091 (1 - 0.245/3)(0.01 + 0.8333*0.02)(400/5.4772)
        self.assertAlmostEqual(C.vallenas_strength_ratio(100.0, 300.0, 0.01, 250.0, 300.0, 0.02, 400.0, 30.0), 1.016275, 5)

    def test_sheikh_uzumeri_ahmad_shah_shah_fafitis(self):
        # Pocc = 0.85*30*(90000 - 2000) = 2.244e6; bracket = (1 - 20000/495000)(1 - 1/6)^2 = 0.96040*0.69444
        self.assertAlmostEqual(C.sheikh_uzumeri_strength_ratio(300.0, 8, 50.0, 100.0, 0.02, 400.0, 30.0, 2000.0), 1.20637, 4)
        # (0.02*400/2)(1 - sqrt(100/500)) = 4*0.552786
        self.assertAlmostEqual(C.ahmad_shah_pressure(0.02, 400.0, 100.0, 400.0), 2.21115, 4)
        k1, k2 = C.ahmad_shah_k(2.0, 30.0)  # 6.61*2^0.04/sqrt(30); 0.047*2^0.19/30^1.2
        self.assertAlmostEqual(k1, 1.24074, 4)
        self.assertAlmostEqual(k2, 9.052e-4, 7)
        # fr = 266.667*(0.01 - 1/375) = 1.95556; 3048 psi = 21.016 MPa; 30 + (1.15 + 0.70053)*1.95556
        self.assertAlmostEqual(C.shah_fafitis_strength(30.0, 100.0, 400.0, 300.0, 100.0), 33.6188, 3)


class SofteningFactors(unittest.TestCase):
    def test_model_a_limits_and_branch(self):
        # ratio 1: Kc = 0.35*0.72^0.8 = 0.27 -> floor 1.0; Kf = 0.1825*5.477 = 0.9996 -> floor 1.0; beta = 1/2
        self.assertAlmostEqual(C.softening_model_a(0.002, -0.002, 30.0), 0.5, 12)
        self.assertAlmostEqual(C.softening_model_a(0.0005, -0.002, 30.0), 0.5, 12)  # ratio 0.25 lies below the 0.28 offset
        # ratio 10: Kc = 0.35*9.72^0.8 = 2.159, Kf = 1 -> 1/3.159
        self.assertAlmostEqual(C.softening_model_a(0.02, -0.002, 30.0), 0.3166, 3)

    def test_belarbi_hsu_factors(self):
        # eps1 = 0.004: sigma 0.9/sqrt(1 + 400*0.004) = 0.9/1.6125; eps 1/sqrt(1 + 550*0.004) = 1/1.7889
        bs, be = C.belarbi_hsu_factors(0.004, False, 90)
        self.assertAlmostEqual(bs, 0.55816, 4)
        self.assertAlmostEqual(be, 0.55902, 4)
        self.assertAlmostEqual(C.belarbi_hsu_factors(0.004, False, 45)[1], 1.0 / math.sqrt(1.64), 12)
        bs2, be2 = C.belarbi_hsu_factors(0.004, True, 90)  # K_sigma = 250, K_eps = 0
        self.assertAlmostEqual(bs2, 0.9 / math.sqrt(2.0), 12)
        self.assertEqual(be2, 1.0)
