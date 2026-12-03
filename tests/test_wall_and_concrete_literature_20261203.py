"""Reproduces printed internal relations of L008, L073, L032 and L060. [REF L008, L073, L032, L060] Comparison only."""
import math
import unittest

from components.sections import verified_source_values as V
from components.sections import wall_deformation_capacity as W
from components.sections import concrete_chang_mander_1994 as C


class Shegay2019(unittest.TestCase):
    def test_table4_limits(self):
        self.assertEqual(W.shegay_eps_cm("ductile", "probable"), 0.018)
        self.assertEqual(W.shegay_eps_cm("ductile", "lower"), 0.014)
        self.assertEqual(W.shegay_eps_cm("limited", "probable"), 0.012)
        self.assertEqual(W.shegay_eps_cm("nominally", "lower"), 0.008)

    def test_kd_max_interpolation(self):
        self.assertEqual(W.shegay_kd_max(3.0), 22.0)
        self.assertEqual(W.shegay_kd_max(5.0), 12.0)
        self.assertAlmostEqual(W.shegay_kd_max(4.5), 17.0)
        self.assertEqual(W.shegay_kd_max(2.0, "limited"), 12.0)

    def test_buckling_strain(self):
        self.assertAlmostEqual(W.moyer_kowalsky_eps_sc(4.0), 3.0 / 32.0)

    def test_kd_selects_governing_limit(self):
        a = W.shegay_curvature_ductility(0.10, 0.0021, 4.0)      # small c/Lw: strain limit large, Kd_max governs
        self.assertEqual(a["governs"], "buckling s/db"); self.assertEqual(a["Kd"], 22.0)
        b = W.shegay_curvature_ductility(0.30, 0.0021, 4.0)      # 0.018/(2*0.0021*0.3) = 14.3 < 22
        self.assertAlmostEqual(b["Kd"], 0.018 / (2 * 0.0021 * 0.30)); self.assertEqual(b["governs"], "concrete strain")
        self.assertAlmostEqual(W.shegay_curvature_ductility(0.30, 0.0025, 4.0)["Kd"], b["Kd"])  # eps_y capped at 0.0021

    def test_nz_limits(self):
        self.assertEqual(W.nz_eps_cm(1.0, 1.0, 1.0, 1.0), 0.05)
        self.assertAlmostEqual(W.nz_eps_cm(0.01, 400.0, 0.10, 40.0), 0.004 + 0.6 * 0.01 * 400 * 0.10 / 40)
        self.assertEqual(W.nz_eps_sm(0.2), 0.06)
        self.assertAlmostEqual(W.nz_eps_sm(0.08), 0.048)


class Ji2023(unittest.TestCase):
    def test_yield_drift(self):
        self.assertAlmostEqual(W.yield_drift(1700.0, 4000.0), 11 / 40 * 0.0025 / 1700 * 4000)

    def test_printed_predictions_imply_one_neutral_axis_depth(self):
        # Eqs. 4-5 gave 1.24 percent (TSW1) and 1.82 percent (TSW3) from web-toe strains -0.0154 and -0.0240; same N, so c should agree.
        ty = W.yield_drift(V.value("ji2023.spec.web_length") * 1000.0, V.value("ji2023.spec.height") * 1000.0)
        b = V.value("ji2023.spec.thickness") * 1000.0
        a = V.value("ji2023.drift.alpha_used")
        c1 = W.implied_neutral_axis_depth(V.value("ji2023.drift.pred_TSW1"), ty, b, a, abs(V.value("ji2023.strain.web_toe_TSW1")))
        c3 = W.implied_neutral_axis_depth(V.value("ji2023.drift.pred_TSW3"), ty, b, a, abs(V.value("ji2023.strain.web_toe_TSW3")))
        self.assertLess(abs(c1 - c3) / c3, 0.05)
        self.assertTrue(500.0 < c1 < 900.0)
        # round trip through Eq. 4 and Eq. 5 not governing
        self.assertAlmostEqual(W.drift_limit_compression(ty, c1, b, a, 0.0154), V.value("ji2023.drift.pred_TSW1"))
        self.assertGreater(W.drift_limit_tension(ty, c1, 1700.0), V.value("ji2023.drift.pred_TSW1"))

    def test_adebar(self):
        r = W.adebar_effective_stiffness_bounds(0.19)
        self.assertAlmostEqual(r["lower"], 0.675); self.assertAlmostEqual(r["upper"], 0.79)
        self.assertEqual(W.adebar_effective_stiffness_bounds(0.9)["lower"], 0.7)
        self.assertEqual(W.adebar_effective_stiffness_bounds(0.9)["upper"], 1.0)

    def test_table4_drift_ordering(self):
        for n in ("TSW1", "TSW2", "TSW3", "TSW4"):
            for d in ("comp", "tens"):
                self.assertGreater(abs(V.value(f"ji2023.table4.{n}.{d}.Vp")), abs(V.value(f"ji2023.table4.{n}.{d}.Vy")))

    def test_axial_ratio_matches_force(self):
        area = 0.2 * (1.7 + 1.4 - 0.2)  # T-section gross area with the web and flange overlap removed, m^2
        fc = 0.76 * 53.2e3              # kPa
        self.assertAlmostEqual(V.value("ji2023.spec.axial_force") / (area * fc), V.value("ji2023.spec.axial_ratio"), delta=0.03)


class ChangMander1994(unittest.TestCase):
    def test_modulus_ratio_and_peak_strain(self):
        for fc in (25.0, 30.0, 50.0):
            self.assertAlmostEqual(C.initial_modulus(fc) / C.secant_modulus_045(fc), 8200 / 7200)
            self.assertLess(abs(C.strain_at_peak(fc) - fc ** 0.25 / 1150.0) / C.strain_at_peak(fc), 0.01)
        self.assertAlmostEqual(C.strain_at_peak(30.0), 0.0020, delta=0.0001)

    def test_r_psi_and_mpa_forms_agree(self):
        fc = 30.0
        self.assertAlmostEqual(C.tsai_r(fc), fc * _psi() / 750.0 - 1.9, delta=0.05)  # 5.2 MPa vs 750 psi: 0.6 percent rounding in the report

    def test_tsai_curve_peaks_at_fc(self):
        fc = 30.0
        self.assertAlmostEqual(C.tsai_stress(C.strain_at_peak(fc), fc), fc)
        self.assertLess(C.tsai_stress(5 * C.strain_at_peak(fc), fc), 0.5 * fc)
        self.assertGreater(C.tsai_n(fc), 1.0)

    def test_tension_and_softening(self):
        self.assertAlmostEqual(C.tensile_strength(30.0), 0.33 * math.sqrt(30.0))
        self.assertAlmostEqual(C.tensile_strength(30.0, "carreira_chu"), 0.5 * math.sqrt(30.0))
        self.assertEqual(C.softening_factor_model_b(0.2), 1.0)
        self.assertLess(C.softening_factor_model_b(3.0), 1.0)

    def test_confinement_relations(self):
        self.assertAlmostEqual(C.mander_K_symmetric(0.0), 1.0, places=3)
        self.assertAlmostEqual(C.balmer_K(0.0), 1.0)
        x = 0.1
        self.assertTrue(1.3 < C.mander_K_symmetric(x) < 1.9)
        self.assertAlmostEqual(C.richart_K(x), 1.41)
        self.assertAlmostEqual(C.confined_peak_strain(0.002, 4.1, x), 0.002 * (1 + 5 * 4.1 * x))
        self.assertLess(C.confined_peak_strain(0.002, 4.1, x, 3.0), C.confined_peak_strain(0.002, 4.1, x))


def _psi():
    return 145.0377


class Mander1988(unittest.TestCase):
    def test_statistics_and_ranges(self):
        self.assertLess(abs(V.value("mander1988b.agreement.fcc_exp_over_theory") - 1.0), 0.02)
        self.assertLess(abs(V.value("mander1988b.agreement.ecc_exp_over_theory") - 1.0), 0.02)
        self.assertAlmostEqual(V.value("mander1988b.agreement.ecu_exp_over_theory"), 1.095)
        self.assertLess(V.value("mander1988b.ke.rect_wall_max"), V.value("mander1988b.ke.circular_min"))
        self.assertLess(V.value("mander1988b.column4.eps_hoop_fracture"), V.value("mander1988b.column7.eps_hoop_fracture"))

    def test_registered_families_exist(self):
        for fam in ("ji2023.", "shegay2019.", "mander1988b.", "chang_mander1994."):
            self.assertGreater(len(V.keys(fam)), 20)


if __name__ == "__main__":
    unittest.main()
