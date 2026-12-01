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
    effective_lateral_pressure, ultimate_strain_energy_balance,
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


if __name__ == "__main__":
    unittest.main()
