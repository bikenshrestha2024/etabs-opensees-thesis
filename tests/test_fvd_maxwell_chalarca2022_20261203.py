import pytest
import math
import unittest

from components.sections import fvd_maxwell_chalarca2022 as F
from components.sections import verified_source_values as V


class TestChalarca2022(unittest.TestCase):
    def test_table1_mass_weight_and_period_consistent(self):
        for n in F.SDOF:
            s = F.sdof(n)
            kmod = V.value("chalarca2022.sdof.Kmod", "kN/mm")
            # omega is printed to three figures (M2: 12.6 for 12.566), so mass is checked against the exact 2 pi / T
            self.assertAlmostEqual(s["mass_kNs2_per_mm"], kmod / (2 * math.pi / s["T_s"]) ** 2, delta=0.005 * s["mass_kNs2_per_mm"])
            self.assertAlmostEqual(s["omega"] * s["T_s"], 2 * math.pi, delta=0.03)
            self.assertAlmostEqual(s["weight_kN"] / 1000.0, s["mass_kNs2_per_mm"] * 9810.0 / 1000.0, delta=0.01 * s["weight_kN"] / 1000.0)

    def test_table2_reproduced_by_eq4_and_eq5(self):
        worst = 0.0
        for xi in F.XI_LEVELS:
            for n in F.SDOF:
                s = F.sdof(n)
                cl = F.linear_damping_coefficient(xi / 100.0, s["omega"], s["mass_kNs2_per_mm"])
                x0 = F.table2_x0_mm(xi, n)
                for a in F.ALPHAS:
                    calc = cl if a == 1.0 else F.nonlinear_damping_coefficient(cl, s["omega"], x0, a)
                    printed = F.table2_C(xi, n, a)
                    worst = max(worst, abs(calc - printed) / printed)
        self.assertLess(worst, 0.03)  # 2.4 percent, the rounding of the printed 1.3 against 1.27

    def test_table3_braced_period(self):
        for r in F.KD_RATIOS:
            self.assertAlmostEqual(F.braced_period_ratio(r), V.value(f"chalarca2022.braced_period.Kd{r:g}"), delta=0.005)

    def test_configuration_count_matches_printed(self):
        self.assertEqual(F.configuration_count(), int(V.value("chalarca2022.n_configurations")))

    def test_series_stiffness(self):
        self.assertAlmostEqual(F.series_stiffness(100.0, 100.0, 100.0), 25.0)

    def test_unit_conversion_of_C_and_x0(self):
        self.assertAlmostEqual(V.value("chalarca2022.table2.xi10.M1.x0"), 0.0223)  # canonical metres
        c_mm = F.table2_C(10, "M3", 0.5)
        self.assertAlmostEqual(V.damping_coefficient(c_mm, "kN/(mm/s)^a", "kN/(m/s)^a", 0.5), c_mm * 1000.0 ** 0.5)  # F = C (v_mm/s)^a = C 1000^a (v_m/s)^a

    def test_maxwell_stiff_spring_approaches_dashpot_force(self):
        c, a, kd, w, x0 = 5.0, 0.5, 1e6, 6.28, 10.0
        dt = 0.002
        t = [k * dt for k in range(int(2.0 / dt))]
        v = [w * x0 * math.cos(w * tk) for tk in t]
        f = F.maxwell_integrate(v, dt, c, a, kd)
        ref = [F.damper_force(vk, c, a) for vk in v[1:]]
        err = max(abs(x - y) for x, y in zip(f[200:], ref[200:])) / max(abs(y) for y in ref)
        self.assertLess(err, 0.02)

    def test_flexible_spring_limits_force(self):
        c, a, w, x0 = 5.0, 0.5, 6.28, 10.0
        dt = 0.002
        v = [w * x0 * math.cos(w * k * dt) for k in range(int(2.0 / dt))]
        soft = max(abs(x) for x in F.maxwell_integrate(v, dt, c, a, 0.05))
        stiff = max(abs(x) for x in F.maxwell_integrate(v, dt, c, a, 1e6))
        self.assertLess(soft, 0.5 * stiff)


if __name__ == "__main__":
    unittest.main()


class TestChalarcaAccessors(unittest.TestCase):
    def test_accessors(self):
        self.assertEqual(F.table3_braced_period(1.0), 0.71)
        self.assertEqual(F.intensity_sa1s_g("MCE"), 0.9)
        self.assertEqual(F.intensity_sa1s_g("DE", 2), 0.73)
        self.assertEqual(F.reported_gpr_errors_percent()["MPFASA"], 31.14)
        self.assertEqual(F.reported_braced_period_difference_percent()["max"], 4.9)
        self.assertEqual(F.minimum_efficient_stiffness_ratio(), 2.0)
        self.assertEqual(F.parametric_ranges()["n_configurations"], 735)

    def test_2pct_to_5pct_intensity_ratio_is_constant(self):
        r = [F.intensity_sa1s_g(k, 2) / F.intensity_sa1s_g(k, 5) for k in ("0.6DE", "DE", "MCE", "1.33MCE")]
        self.assertLess(max(r) - min(r), 0.02)


class TestTable5AndFigure21:
    def test_table5_alpha1_matches_eq4(self):
        from components.sections import fvd_maxwell_chalarca2022 as F
        for name, xi in (("M6", 0.15), ("M7", 0.30)):
            s = F.sdof(name)
            cl = F.linear_damping_coefficient(xi, s["omega"], s["mass_kNs2_per_mm"])
            assert abs(cl - F.table5_C(name, 1.0)) / F.table5_C(name, 1.0) < 0.02

    def test_table5_nonlinear_values_match_eq5(self):
        from components.sections import fvd_maxwell_chalarca2022 as F
        for name, xi in (("M6", 0.15), ("M7", 0.30)):
            s = F.sdof(name)
            cl = F.linear_damping_coefficient(xi, s["omega"], s["mass_kNs2_per_mm"])
            for a in (0.8, 0.6, 0.4, 0.2):
                c = F.nonlinear_damping_coefficient(cl, s["omega"], F.table5_x0_mm(name), a)
                assert abs(c - F.table5_C(name, a)) / F.table5_C(name, a) < 0.06, (name, a, c)

    def test_table5_printed_values(self):
        from components.sections import fvd_maxwell_chalarca2022 as F
        assert (F.table5_x0_mm("M6"), F.table5_x0_mm("M7")) == (125.0, 189.0)
        assert [F.table5_C("M6", a) for a in (1.0, 0.8, 0.6, 0.4, 0.2)] == [7.6, 29.1, 110.4, 417.2, 1569.5]
        assert [F.table5_C("M7", a) for a in (1.0, 0.8, 0.6, 0.4, 0.2)] == [32.5, 115.6, 410.2, 1450.0, 5100.6]

    def test_figure21_control_values(self):
        from components.sections import fvd_maxwell_chalarca2022 as F
        c6, c7 = F.fig21_control("M6"), F.fig21_control("M7")
        assert (c6["MPFAA_g"], c6["MPFASA_g"], c6["MPRV_mm_s"], c6["MPRD_mm"]) == (1.18, 7.75, 1473.32, 188.07)
        assert (c7["MPFAA_g"], c7["MPFASA_g"], c7["MPRV_mm_s"], c7["MPRD_mm"]) == (0.44, 2.45, 1194.33, 316.47)


class TestGaussianProcessRegression:
    def test_rq_kernel_at_zero_distance_is_output_variance(self):
        import numpy as np
        from components.sections import fvd_maxwell_chalarca2022 as F
        k = F.rq_kernel(np.array([[0.3, 1.0]]), np.array([[0.3, 1.0]]), 2.5, 1.2, 0.7)
        assert k[0, 0] == pytest.approx(2.5)

    def test_rq_kernel_matches_eq10(self):
        import numpy as np
        from components.sections import fvd_maxwell_chalarca2022 as F
        x, y = np.array([[0.0]]), np.array([[1.5]])
        assert F.rq_kernel(x, y, 2.0, 0.8, 1.1)[0, 0] == pytest.approx(2.0 * (1 + 1.5 ** 2 / (2 * 0.8 * 1.1 ** 2)) ** -0.8)

    def test_posterior_interpolates_training_points_without_noise(self):
        import numpy as np
        from components.sections import fvd_maxwell_chalarca2022 as F
        x = np.linspace(0, 3, 7).reshape(-1, 1)
        f = np.sin(x[:, 0])
        mu, cov = F.gpr_posterior(x, f, x, 1.0, 1.0, 1.0)
        assert np.allclose(mu, f, atol=1e-5)
        assert np.all(np.abs(np.diag(cov)) < 1e-5)

    def test_posterior_tracks_smooth_function_between_points_and_variance_is_positive(self):
        import numpy as np
        from components.sections import fvd_maxwell_chalarca2022 as F
        x = np.linspace(0, 3, 9).reshape(-1, 1)
        xs = np.array([[0.4], [1.3], [2.2]])
        mu, cov = F.gpr_posterior(x, np.sin(x[:, 0]), xs, 1.0, 1.0, 1.0)
        assert np.allclose(mu, np.sin(xs[:, 0]), atol=2e-3)
        assert np.all(np.diag(cov) >= -1e-12)

    def test_reported_fit_statistics(self):
        from components.sections import fvd_maxwell_chalarca2022 as F
        s = F.reported_gpr_fit()
        assert s["n_training"] == 2880 and s["R2"] == 0.99
        assert s["max_residual"] == {"MPFAA": 0.137, "MPFASA": 0.150, "MPRV": 0.081, "MPRD": 0.072}
