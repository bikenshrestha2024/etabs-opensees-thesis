"""Analytical and paper-based checks of the L060 (NCEER-94-0006) complete-read additions. [REF L060] Comparison only; a passing test is not engineering acceptance."""
import math
import unittest

from components.sections import verified_source_values as V
from components.sections import concrete_chang_mander_1994 as C


def _rel(a, b):
    return abs(a / b - 1.0)


class ReviewForms(unittest.TestCase):
    def test_tsai_r2_is_saenz_and_popovics_is_tsai(self):
        for n in (1.5, 2.0, 3.0):
            for x in (0.3, 1.0, 2.5):
                tsai = n * x / (1 + (n - 2) * x + x ** 2)
                self.assertAlmostEqual(C.saenz_stress(x, n), tsai, 12)
        for r in (2.5, 3.0, 4.0):
            n_t = r / (r - 1.0)
            for x in (0.2, 1.0, 3.0):
                tsai = n_t * x / (1 + (n_t - r / (r - 1)) * x + x ** r / (r - 1))
                self.assertAlmostEqual(C.popovics_stress(x, r), tsai, 12)

    def test_tulin_gerstle_is_popovics_not_saenz(self):
        for x in (0.5, 2.0):
            self.assertAlmostEqual(C.tulin_gerstle_stress(x), C.popovics_stress(x, 3.0), 12)
        self.assertGreater(abs(C.tulin_gerstle_stress(2.0) - C.saenz_stress(2.0, 1.5)), 0.05)
        self.assertEqual(V.value("chang_mander1994.discrepancy.tulin_gerstle_label_n"), 1.5)

    def test_saenz_R_free_values(self):
        self.assertAlmostEqual(C.saenz_stress(1.0, 2.0), 1.0, 12)
        self.assertAlmostEqual(C.saenz_stress(2.0, 2.0), 0.8, 12)

    def test_peak_values_and_zero_slope(self):
        h = 1e-6
        self.assertAlmostEqual(C.mirza_hsu_stress(1.0), 1.0, 12)
        self.assertLess(abs((C.mirza_hsu_stress(1.0) - C.mirza_hsu_stress(1.0 - h)) / h), 1e-4)
        xs = [i / 10000 for i in range(5000, 20000)]
        xpk = max(xs, key=C.kabaila_stress)
        self.assertAlmostEqual(xpk, V.value("chang_mander1994.review.forms.kabaila_peak_x"), delta=2e-3)
        self.assertGreater(C.kabaila_stress(xpk), 1.0)

    def test_mirza_hsu_printed_polynomial_jump_is_rounding(self):
        # the printed quartic gives 1.005 at x = 1 (printed-coefficient rounding), recorded rather than corrected
        self.assertLess(abs(C.mirza_hsu_stress(1.0 + 1e-9) - 1.0), 0.006)


class ModulusAndStrain(unittest.TestCase):
    def test_pauw3_with_klink_weight_reproduces_eq_3_42(self):
        for fc in (20.0, 30.0, 50.0):
            e = C.ec_review_mpa("pauw3", fc, w_pcf=C.klink_unit_weight_pcf(fc))
            self.assertLess(_rel(e, C.secant_modulus_045(fc)), 0.01)

    def test_klink_is_about_fifty_percent_higher(self):
        # the report states Eq. 3-28 gives values about 50 percent above the other formulae
        for fc in (20.0, 30.0):
            self.assertTrue(1.3 < C.ec_review_mpa("klink", fc) / C.ec_review_mpa("aci_sqrt", fc) < 1.9)

    def test_aci_forms_at_30_mpa(self):
        self.assertAlmostEqual(C.ec_review_mpa("aci_sqrt", 30.0), 4700 * math.sqrt(30.0), 6)
        self.assertLess(_rel(C.ec_review_mpa("pauw", 30.0), 4700 * math.sqrt(30.0)), 0.02)
        self.assertAlmostEqual(C.ec_review_mpa("aci_asce323", 30.0), 12400 + 500 * 30.0, 6)

    def test_eps_peak_forms_agree_near_0_002(self):
        for name in ("saenz", "ros", "brandtzaeg", "hungarian", "carreira_chu", "sulayfani", "jager"):
            e = C.eps_peak_review(name, 30.0)
            self.assertTrue(0.0015 < e < 0.0030, (name, e))

    def test_printed_mpa_divisor_is_inconsistent(self):
        printed = (30.0) ** 0.25 / V.value("chang_mander1994.discrepancy.eps_c_mpa_divisor_printed")
        self.assertGreater(abs(printed - C.strain_at_peak(30.0)), 0.05)
        n_psi = C.tsai_n(30.0)
        self.assertLess(_rel(n_psi, 46.25 / (30.0 * 145.0377) ** 0.375), 0.1)


class Confinement(unittest.TestCase):
    def test_surface_constants(self):
        self.assertAlmostEqual(C.surface_A(0.0), 6.2817, 4)
        self.assertAlmostEqual(C.surface_B(0.0), 19.72, 2)
        self.assertAlmostEqual(C.confined_strength_ratio_approx(0.1, 0.0), 1.2530, 3)
        self.assertAlmostEqual(C.confined_strength_ratio_approx(0.1, 0.5), 1.5155, 3)

    def test_surface_vs_symmetric_mander(self):
        for i in range(1, 31):
            x = i / 100
            self.assertLess(_rel(C.confined_strength_ratio_approx(x, 1.0), C.mander_K_symmetric(x)), 0.004, x)

    def test_k1_consistency(self):
        x = 0.1
        k = C.confined_strength_ratio_approx(x, 1.0)
        self.assertAlmostEqual(1.0 + C.k1_from_ratio(k, x) * x, k, 12)
        self.assertTrue(3.5 < C.k1_from_ratio(k, x) < 6.0)

    def test_descending_drop(self):
        self.assertAlmostEqual(C.confined_descending_drop(1.0, 0.37), 0.37, 12)
        self.assertLess(C.confined_descending_drop(1.5, 0.37) / (1.5 * 0.37), 1.0)

    def test_effectiveness(self):
        self.assertAlmostEqual(C.confined_circular_effectiveness(0.0, 0.5, 0.02), 1.0 / 0.98, 12)
        self.assertAlmostEqual(C.confined_circular_effectiveness(0.1, 0.5, 0.0, spiral=True), 0.9, 12)
        self.assertAlmostEqual(C.confined_circular_effectiveness(0.1, 0.5, 0.0), 0.81, 12)
        self.assertAlmostEqual(C.confined_rect_effectiveness(0.4, 0.4, [], 0.0, 0.0), 1.0, 12)
        ke = C.confined_rect_effectiveness(0.4, 0.4, [0.1] * 8, 0.1, 0.02)
        self.assertTrue(0.3 < ke < 0.8)


class SofteningTension(unittest.TestCase):
    def test_softening_forms_decrease_with_strain(self):
        for f in (C.softening_factor_model_b, C.softening_model_1986, C.softening_mikame):
            self.assertGreater(f(0.5), f(5.0))
        self.assertAlmostEqual(C.softening_model_1986(0.0), 1.25, 12)

    def test_tension_after_cracking(self):
        self.assertEqual(C.tension_vecchio_collins(1e-4, 2.0, 1e-4), 0.0)
        self.assertAlmostEqual(C.tension_vecchio_collins(2e-3, 2.0, 1e-4), 2.0 / (1 + math.sqrt(1.0)), 12)


class PartialLoops(unittest.TestCase):
    def test_eq_3_97_proportionality(self):
        xun, xro, xta, dx0 = 1.0, 0.4, -1.0, 0.3
        dx1 = C.partial_unloading_shift(xun, xro, xta, dx0)
        s0 = 2 * (xun - xta) + dx0
        s1 = 2 * (xun - xro) + dx1
        self.assertAlmostEqual(dx1 / s1, dx0 / s0, 12)

    def test_limits(self):
        self.assertAlmostEqual(C.partial_unloading_shift(1.0, -1.0, -1.0, 0.3), 0.3, 12)
        self.assertAlmostEqual(C.partial_unloading_shift(1.0, 1.0, -1.0, 0.3), 0.0, 12)
        xun, xro, xre1, dx1 = 1.0, 0.2, 1.4, 0.4
        self.assertAlmostEqual(C.partial_reloading_unloading_point(xun, xro, xro, xre1, dx1), xun, 12)
        self.assertAlmostEqual(C.partial_reloading_unloading_point(xun, xro, xre1, xre1, dx1), xun + dx1, 12)


class Energy(unittest.TestCase):
    def test_constant_stress_closed_form(self):
        a, fy, rho_sh, rho_cc, fc = 40.0, 400.0, 0.01, 0.02, 30.0
        e = C.first_hoop_fracture_strain(rho_sh, rho_cc, fc, lambda _e: a, lambda _e: fy)
        expect = (rho_sh * 110.0 + 0.017 * math.sqrt(fc)) / (a + rho_cc * fy)
        self.assertLess(_rel(e, expect), 1e-6)

    def test_units(self):
        self.assertLess(_rel(V.value("chang_mander1994.energy.Usf_hoop"), 16.0 * 6.894757), 0.005)
        fc = 30.0
        self.assertLess(_rel(C.unconfined_energy_capacity(fc), 0.205 * math.sqrt(fc * 145.0377) * 0.006894757), 0.02)


class AycardiData(unittest.TestCase):
    def test_axial_ratios(self):
        fco = 4.35
        self.assertLess(abs(21.2 / (fco * 16.0) - V.value("chang_mander1994.aycardi.specimen2.axial_ratio")), 0.01)
        self.assertLess(abs(6.95 / (fco * 16.0) - V.value("chang_mander1994.aycardi.specimen4.axial_ratio")), 0.002)

    def test_hollow_column_ratio(self):
        a_bar = math.pi * 0.010 ** 2 / 4
        rho = 60 * a_bar / (0.750 ** 2 - 0.510 ** 2)
        self.assertLess(abs(rho - V.value("chang_mander1994.aycardi.hollow_columns.rho_long")), 2e-4)

    def test_table_4_2_modulus_vs_eq_3_43(self):
        ec_table = V.value("chang_mander1994.aycardi.concrete.Ec")
        fc = V.value("chang_mander1994.aycardi.concrete.fco")
        self.assertLess(_rel(C.initial_modulus(fc), ec_table), 0.05)
        self.assertGreater(abs(C.strain_at_peak(fc) - V.value("chang_mander1994.aycardi.concrete.eps_co")), 1e-5)

    def test_units_converted(self):
        self.assertAlmostEqual(V.value("chang_mander1994.aycardi.steel.D4.fy"), 65 * 6.894757, 2)
        self.assertAlmostEqual(V.value("chang_mander1994.aycardi.column.section_width"), 0.1016, 6)


if __name__ == "__main__":
    unittest.main()
