"""Hand-calculated literature benchmarks for NLTHA steps S07 and S09.

[REF Chopra, Dynamics of Structures, Ch. 11 (Rayleigh damping)]
[REF NBC105-2025 §8.1.1.5, §9.3.2.1-§9.3.2.4]

Every expected value below is computed by hand in the comment next to it, not copied
from the code under test. These are verification checks (the code solves the stated
equation correctly). They are not validation against an experiment or a code approval.
"""
import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from components.model.analysis_basis import modal_damping_ratio, rayleigh_coefficients  # noqa: E402
from components.nbc105.clause_09_nonlinear_analysis import (  # noqa: E402
    history_time_step_limit_s, motion_scale_factor, pair_scale_factor,
    required_component_runs, target_spectrum_period_range)
from components.nonlinear_time_history.damping_regions import modal_damping_ratios  # noqa: E402


class RayleighDampingHandChecks(unittest.TestCase):
    # T1 = 2.0 s, T2 = 0.5 s, zeta = 0.05  ->  w1 = pi, w2 = 4 pi
    # alphaM = 2 z w1 w2 / (w1 + w2) = 2*0.05*pi*4pi/(5pi) = 0.08 pi
    # betaK  = 2 z / (w1 + w2)       = 0.10/(5 pi)         = 0.02/pi
    def test_coefficients_match_hand_values(self):
        a, b = rayleigh_coefficients(2.0, 0.5, 0.05)
        self.assertAlmostEqual(a, 0.08 * math.pi, places=12)
        self.assertAlmostEqual(b, 0.02 / math.pi, places=12)

    def test_ratio_equals_target_at_both_reference_modes(self):
        a, b = rayleigh_coefficients(2.0, 0.5, 0.05)
        for period in (2.0, 0.5):
            self.assertAlmostEqual(modal_damping_ratio(a, b, 2 * math.pi / period), 0.05, places=12)

    def test_ratio_below_target_between_and_above_outside(self):
        # Chopra Ch. 11: Rayleigh damping is below zeta between the reference modes
        # and above it outside them. At w = sqrt(w1 w2) = 2 pi the ratio is
        # alphaM/(2w) + betaK w/2 = 0.08pi/(4pi) + (0.02/pi)(2pi)/2 = 0.02 + 0.02 = 0.04.
        # Cross-check by identity: zeta*2*sqrt(w1 w2)/(w1 + w2) = 0.05*2*2pi/(5pi) = 0.04.
        a, b = rayleigh_coefficients(2.0, 0.5, 0.05)
        self.assertAlmostEqual(modal_damping_ratio(a, b, 2 * math.pi), 0.04, places=12)
        # w = 8 pi (T = 0.25 s) is above the upper reference mode:
        # 0.08pi/(16pi) + 0.02/pi*8pi/2 = 0.005 + 0.08 = 0.085
        self.assertAlmostEqual(modal_damping_ratio(a, b, 8 * math.pi), 0.085, places=12)
        # w = pi/2 (T = 4 s) is below the lower reference mode:
        # 0.08pi/(pi) + 0.02/pi*(pi/2)/2 = 0.08 + 0.005 = 0.085
        self.assertAlmostEqual(modal_damping_ratio(a, b, math.pi / 2), 0.085, places=12)

    def test_eigenvalue_form_agrees_with_omega_form(self):
        a, b = rayleigh_coefficients(2.0, 0.5, 0.05)
        omegas = [math.pi, 2 * math.pi, 4 * math.pi]
        ratios = modal_damping_ratios(a, b, [w * w for w in omegas])
        for w, z in zip(omegas, ratios):
            self.assertAlmostEqual(z, modal_damping_ratio(a, b, w), places=12)

    def test_five_percent_cap_for_linear_damping(self):
        # NBC 105:2025 §8.1.1.5: linear viscous damping not above 5 %.
        rayleigh_coefficients(2.0, 0.5, 0.05)
        with self.assertRaises(ValueError):
            rayleigh_coefficients(2.0, 0.5, 0.0501)
        with self.assertRaises(ValueError):
            rayleigh_coefficients(2.0, 0.5, 0.0)


class NbcNonlinearNumericalRuleChecks(unittest.TestCase):
    def test_time_step_each_term_can_govern(self):
        # dt <= min(record dt, T1/100, Tn, 0.01 s)   (§9.3.2.4)
        self.assertAlmostEqual(history_time_step_limit_s(5.0, 0.30, 0.02), 0.01)    # 0.01 s governs
        self.assertAlmostEqual(history_time_step_limit_s(0.8, 0.30, 0.02), 0.008)   # T1/100 = 0.008
        self.assertAlmostEqual(history_time_step_limit_s(5.0, 0.30, 0.005), 0.005)  # record dt governs
        self.assertAlmostEqual(history_time_step_limit_s(5.0, 0.004, 0.02), 0.004)  # Tn governs

    def test_target_period_range(self):
        # [Tn, sqrt(Rmu) T1]; T1 = 2.0 s, Tn = 0.2 s, Rmu = 4 -> [0.2, 2*2.0 = 4.0]
        low, high = target_spectrum_period_range(2.0, 0.2, 4.0)
        self.assertAlmostEqual(low, 0.2)
        self.assertAlmostEqual(high, 4.0)

    def test_scale_factor_limits_are_inclusive_at_033_and_3(self):
        self.assertAlmostEqual(motion_scale_factor(0.33, 1.0), 0.33)
        self.assertAlmostEqual(motion_scale_factor(3.0, 1.0), 3.0)
        for target in (0.3299, 3.0001):
            with self.assertRaises(ValueError):
                motion_scale_factor(target, 1.0)

    def test_pair_uses_the_lower_factor_and_discards_if_either_is_out_of_range(self):
        self.assertAlmostEqual(pair_scale_factor(0.9, 1.4), 0.9)
        # Project interpretation (recorded in the status register): a pair with one
        # independent factor outside 0.33-3 is discarded, which is conservative.
        with self.assertRaises(ValueError):
            pair_scale_factor(3.5, 1.0)

    def test_component_run_count(self):
        # three pairs, torsion-sensitive 3D: two analyses per pair (XY and YX) = 6
        self.assertEqual(required_component_runs(3, is_3d=True), 6)
        self.assertEqual(required_component_runs(7, is_3d=True), 14)
        with self.assertRaises(ValueError):
            required_component_runs(2, is_3d=True)


if __name__ == "__main__":
    unittest.main()
