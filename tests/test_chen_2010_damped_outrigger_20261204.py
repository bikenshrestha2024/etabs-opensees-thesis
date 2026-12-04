"""Chen et al. (2010) beam-damper model of a damped outrigger (L033). [REF docs/source/components/sections/damped_outrigger_chen_2010.py.md]"""
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from components.sections import damped_outrigger_chen_2010 as ch  # noqa: E402
from components.sections import verified_source_values as vsv  # noqa: E402


class PublishedConstantsTests(unittest.TestCase):
    def test_empirical_coefficients_registered_from_L033(self):
        for key, val in (("xi_max.a0", -0.01233), ("xi_max.a1", 1.266), ("xi_max.a2", 5.942), ("xi_max.a3", 9.292),
                         ("c_opt.a0", 0.1352), ("c_opt.a1", 0.2272), ("c_opt.a2", 0.2787)):
            v = vsv.get("chen2010." + key)
            self.assertEqual(v.source, "L033")
            self.assertAlmostEqual(v.value, val, places=12, msg=key)


class NondimensionalTests(unittest.TestCase):
    def test_eq_11_nondimensional_damping(self):
        # c = Cd r^2 / (l sqrt(m EI))
        self.assertAlmostEqual(ch.nondimensional_damping(Cd=2.0, r=3.0, length=10.0, m=4.0, EI=25.0),
                               2.0*9.0/(10.0*math.sqrt(100.0)))

    def test_inverse_round_trip(self):
        c = ch.nondimensional_damping(1.3, 2.0, 50.0, 7.0, 9.0e4)
        self.assertAlmostEqual(ch.damper_coefficient_from_nondimensional(c, 2.0, 50.0, 7.0, 9.0e4), 1.3, places=12)

    def test_invalid_inputs_rejected(self):
        with self.assertRaises(ValueError):
            ch.nondimensional_damping(1.0, 1.0, 0.0, 1.0, 1.0)
        with self.assertRaises(ValueError):
            ch.nondimensional_damping(-1.0, 1.0, 1.0, 1.0, 1.0)


class EmpiricalEquationTests(unittest.TestCase):
    def test_eq_27_peak_positions(self):
        self.assertEqual(ch.peak_positions(1), [0.5])
        self.assertEqual(ch.peak_positions(2), [0.25, 0.75])
        self.assertEqual(ch.peak_positions(3), [1/6, 0.5, 5/6])
        with self.assertRaises(ValueError):
            ch.peak_positions(0)

    def test_eq_50_and_51_hand_values(self):
        a = 0.51
        want50 = -0.01233 + 1.266*a/(1 - 5.942*a**2 + 9.292*a**3)
        self.assertAlmostEqual(ch.xi_max_fit(a), want50, places=12)
        self.assertAlmostEqual(ch.c_opt_fit(1.0), 0.1352 - 0.2272 + 0.2787, places=12)
        self.assertAlmostEqual(ch.c_opt_fit(0.5), 0.1352/0.5 - 0.2272*0.5 + 0.2787, places=12)

    def test_paper_stated_peak_value_at_alpha_051(self):
        # Sec. "Modal Damping Ratios": numerical 0.93 at alpha 0.51; fit is stated to follow the numerical curve.
        self.assertAlmostEqual(ch.xi_max_fit(0.51), 0.93, delta=0.02)

    def test_fit_domain_guard(self):
        for bad in (0.0, -0.1, 1.01):
            with self.assertRaises(ValueError):
                ch.xi_max_fit(bad)
            with self.assertRaises(ValueError):
                ch.c_opt_fit(bad)


class ExactSolutionCheckTests(unittest.TestCase):
    """Independent re-derivation of the beam-damper eigenproblem (Eqs. 10-13), checked against the paper's own numbers."""

    def test_no_damper_recovers_clamped_free_roots_table_1(self):
        for mode, lam in enumerate((1.875, 4.694, 7.855), start=1):
            w = ch.exact_complex_frequency(alpha=0.5, c=1e-9, mode=mode)
            self.assertAlmostEqual(math.sqrt(abs(w.real)), lam, delta=0.002)
            self.assertAlmostEqual(w.imag, 0.0, delta=1e-6)

    def test_very_stiff_damper_recovers_clamped_sliding_roots_table_1(self):
        w = ch.exact_complex_frequency(alpha=1.0, c=1e4, mode=1)
        self.assertAlmostEqual(math.sqrt(abs(w)), 2.365, delta=0.01)

    def test_damping_ratio_positive_and_fit_eq_50_matches_exact_max(self):
        best = max(ch.damping_ratio(0.51, c/100.0) for c in range(5, 150, 3))
        self.assertAlmostEqual(best, 0.93, delta=0.03)             # numerical value quoted in the paper
        self.assertAlmostEqual(best, ch.xi_max_fit(0.51), delta=0.04)

    def test_eq_51_close_to_exact_optimum_at_free_end(self):
        cs = [i/200.0 for i in range(10, 120)]
        c_best = max(cs, key=lambda c: ch.damping_ratio(1.0, c))
        self.assertAlmostEqual(c_best, ch.c_opt_fit(1.0), delta=0.04)


class TaylorApproximationTests(unittest.TestCase):
    def test_low_damping_limit_gives_clamped_free_frequency(self):
        w, xi = ch.first_mode_approximation(alpha=0.5, c=1e-6)
        # Taylor series truncated at lambda^6 gives 2 sqrt(3) = 3.464 vs 3.516: about 1.5 percent, inherent to the approximation
        self.assertAlmostEqual(w, 1.875**2, delta=0.02*1.875**2)
        self.assertAlmostEqual(xi, 0.0, delta=1e-3)

    def test_approximation_within_paper_stated_error_of_exact(self):
        # Paper: approximate equations underestimate damping, worst error about 17 percent near alpha 0.51, c 0.47.
        for a, c in ((0.5, 0.2), (0.3, 0.1), (0.8, 0.1)):
            w, xi = ch.first_mode_approximation(a, c)
            exact = ch.damping_ratio(a, c)
            self.assertLess(abs(xi - exact), 0.2*max(exact, 0.05), (a, c, xi, exact))


if __name__ == "__main__":
    unittest.main()
