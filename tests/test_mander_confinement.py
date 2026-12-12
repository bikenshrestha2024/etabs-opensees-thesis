"""Hand-computed checks for components.sections.mander_confinement.

Hand values: f'l/f'co = 2/24 = 0.083333; sqrt(1+7.94*0.083333)=1.28909;
f'cc/f'co = -1.254 + 2.254*1.28909 - 0.166667 = 1.48487 -> f'cc = 35.637 MPa;
eps_cc = 0.002*(1+5*0.48487) = 0.0068487;
ke: bc=dc=0.4, s'=0.1, eight gaps w'=0.12, rho_cc=0.02
    = (1-8*0.0144/0.96)(1-0.125)^2/0.98 = 0.88*0.765625/0.98 = 0.6875.
"""
import unittest

from components.sections.mander_confinement import (
    confined_peak_strain, confined_peak_strength, confinement_effectiveness_rectangular,
    column_confinement_from_detailing, effective_lateral_pressure,
    ultimate_strain_energy_balance,
)


class ManderConfinementTests(unittest.TestCase):
    def test_confinement_effectiveness_hand_value(self):
        ke = confinement_effectiveness_rectangular(0.4, 0.4, 0.1, [0.12] * 8, 0.02)
        self.assertAlmostEqual(ke, 0.6875, places=10)

    def test_peak_strength_and_strain_hand_values(self):
        fcc = confined_peak_strength(24.0, 2.0)
        self.assertAlmostEqual(fcc, 35.6368, places=3)
        self.assertAlmostEqual(confined_peak_strain(0.002, 24.0, fcc), 0.0068487, places=6)

    def test_zero_confinement_returns_unconfined_values(self):
        self.assertAlmostEqual(confined_peak_strength(30.0, 0.0), 30.0 * (-1.254 + 2.254), places=12)
        fcc = confined_peak_strength(30.0, 0.0)
        self.assertAlmostEqual(fcc, 30.0, places=12)
        self.assertAlmostEqual(confined_peak_strain(0.002, 30.0, fcc), 0.002, places=12)

    def test_strength_increases_with_pressure(self):
        values = [confined_peak_strength(24.0, p) for p in (0.0, 0.5, 1.0, 2.0, 4.0)]
        self.assertEqual(values, sorted(values))

    def test_lateral_pressure_uses_smaller_direction(self):
        fl = effective_lateral_pressure(0.6875, 0.010, 0.006, 400.0)
        self.assertAlmostEqual(fl, 0.6875 * 0.006 * 400.0, places=12)

    def test_ultimate_strain_requires_explicit_coefficient_and_matches_hand_value(self):
        fcc = confined_peak_strength(24.0, 2.0)
        with self.assertRaises(TypeError):
            ultimate_strain_energy_balance(0.012, 400.0, 0.12, fcc)
        ecu = ultimate_strain_energy_balance(0.012, 400.0, 0.12, fcc, coefficient=1.4)
        self.assertAlmostEqual(ecu, 0.0266283, places=6)

    def test_invalid_inputs_fail_closed(self):
        with self.assertRaises(ValueError):
            confined_peak_strength(0.0, 1.0)
        with self.assertRaises(ValueError):
            confined_peak_strength(24.0, float("nan"))
        with self.assertRaises(ValueError):
            confined_peak_strain(0.002, 24.0, 20.0)
        with self.assertRaises(ValueError):
            confinement_effectiveness_rectangular(0.4, 0.4, 0.1, [], 0.02)
        with self.assertRaises(ValueError):
            confinement_effectiveness_rectangular(0.4, 0.4, 0.1, [0.12], 1.0)
        with self.assertRaises(ValueError):
            confined_peak_strength(True, 1.0)

    def test_column_detailing_composition_matches_independent_hand_calculation(self):
        # Independent arithmetic (see commit note): 1100 mm column, cover 40 to hoop face,
        # 12 mm hoops at 100 mm, 16 x 25 mm bars (5 per side), 5 legs each way,
        # fco 24, fyh 500, eps_co 0.002, hoop eps_su 0.10.
        r = column_confinement_from_detailing(
            width_mm=1100, depth_mm=1100, cover_mm=40, hoop_diameter_mm=12,
            hoop_spacing_mm=100, longitudinal_bar_diameter_mm=25, bars_per_side=5,
            legs_x=5, legs_y=5, fco_mpa=24.0, fyh_mpa=500.0, eps_co=0.002,
            hoop_ultimate_strain=0.10, ecu_coefficients=(1.4, 0.6))
        self.assertAlmostEqual(r["core_width_centreline_mm"], 1008.0, places=9)
        self.assertAlmostEqual(r["clear_bar_gap_x_mm"], 217.75, places=9)
        self.assertAlmostEqual(r["rho_cc"], 0.00772981, places=7)
        self.assertAlmostEqual(r["ke"], 0.8070276, places=6)
        self.assertAlmostEqual(r["rho_x"], 0.00560999, places=7)
        self.assertAlmostEqual(r["effective_lateral_pressure_mpa"], 2.263707, places=5)
        self.assertAlmostEqual(r["fcc_mpa"], 36.91657, places=4)
        self.assertAlmostEqual(r["eps_cc"], 0.0073819, places=6)
        self.assertAlmostEqual(r["eps_cu_by_coefficient"]["1.4"], 0.0252749, places=6)
        self.assertAlmostEqual(r["eps_cu_by_coefficient"]["0.6"], 0.0131178, places=6)

    def test_column_detailing_rejects_impossible_geometry(self):
        base = dict(width_mm=400, depth_mm=400, cover_mm=40, hoop_diameter_mm=12,
                    hoop_spacing_mm=100, longitudinal_bar_diameter_mm=25, bars_per_side=3,
                    legs_x=3, legs_y=3, fco_mpa=24.0, fyh_mpa=500.0, eps_co=0.002,
                    hoop_ultimate_strain=0.10, ecu_coefficients=(0.6,))
        column_confinement_from_detailing(**base)
        with self.assertRaises(ValueError):
            column_confinement_from_detailing(**dict(base, hoop_spacing_mm=12))
        with self.assertRaises(ValueError):
            column_confinement_from_detailing(**dict(base, ecu_coefficients=()))
        with self.assertRaises(ValueError):
            column_confinement_from_detailing(**dict(base, bars_per_side=1))
        with self.assertRaises(ValueError):
            column_confinement_from_detailing(**dict(base, bars_per_side=20))

    def test_rectangular_template_spaces_hoop_legs_across_the_perpendicular_core_dimension(self):
        from components.sections.column_confinement_option import column_detailing

        template = dict(width_mm=1100, depth_mm=800, cover_mm=40,
                        tie_diameter_mm=12, bar_diameter_mm=25)
        result = column_detailing(template)
        self.assertEqual((result["legs_x"], result["legs_y"]), (4, 5))
        self.assertEqual(result["max_leg_spacing_mm"], max(708 / 3, 1008 / 4))
        rotated = column_detailing(dict(template, width_mm=800, depth_mm=1100))
        self.assertEqual((rotated["legs_x"], rotated["legs_y"]), (5, 4))
        self.assertEqual(rotated["max_leg_spacing_mm"], result["max_leg_spacing_mm"])


if __name__ == "__main__":
    unittest.main()
