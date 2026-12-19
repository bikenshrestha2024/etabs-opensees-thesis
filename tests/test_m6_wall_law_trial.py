"""Independent arithmetic and unit-coupon checks for the M6 damage sensitivity."""

import unittest

from tools.kobe_recovery.m6_wall_law_trial import check_sample, peak, targets


class WallLawTests(unittest.TestCase):
    def test_cards_are_weighted_by_panel_count_and_checked_against_control(self):
        panels = {
            str(k): {
                "section_tag": k,
                "confined_initial_modulus_mpa": 30000.0,
                "confined_peak_mpa": 60.0,
                "confined_peak_strain": 0.008,
            }
            for k in (10, 11)
        }
        control = {"10": [30000000.0, 0.2, 2500.0, 60000.0]}
        self.assertEqual(targets(panels, control), {(60.0, 0.008): 2})
        control["10"][-1] = 60.0
        with self.assertRaises(ValueError):
            targets(panels, control)

    def test_loaded_edge_sign_and_free_transverse_stress_both_axes(self):
        for axis, force, stress in (
            (0, [10, 0, -10, 0, -10, 0, 10, 0], [-20, 0, 0]),
            (1, [0, 10, 0, 10, 0, -10, 0, -10], [0, -20, 0]),
        ):
            self.assertEqual(check_sample(axis, force, stress * 4), (20, 0))
            with self.assertRaises(ValueError):
                check_sample(axis, force, stress * 3 + [-20, -1, 0])

    def test_peak_comparison_uses_measured_strain_and_target_index(self):
        result = peak(
            [(0.004, 25), (0.008, 55), (0.012, 60), (0.016, 59)], 2, 50, 0.008
        )
        self.assertAlmostEqual(result["peak_error_pct"], 20)
        self.assertAlmostEqual(result["strain_error_pct"], 50)
        self.assertAlmostEqual(result["stress_at_target_error_pct"], 10)
        with self.assertRaises(ValueError):
            peak([(0.004, 25), (0.008, 55)], 2, 50, 0.008)
