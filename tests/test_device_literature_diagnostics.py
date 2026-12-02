"""Analytical checks, not native solver or experimental verification."""
import math
import unittest

from components.sections.devices import (
    brb_glp_turning_points, brb_normalized_work,
    maxwell_fvd_energy_balance, park_ang_component_index,
    convert_fvd_cd_mm_to_m, brb_cumulative_plastic_ductility,
)


class TestDeviceLiteratureDiagnostics(unittest.TestCase):
    def test_glp_qualification_turning_points(self):
        for protocol, amplitudes, ylr in (
            ("GLP-1", [0.002, 0.010, 0.018, 0.024, 0.030, 0.040], 0.50),
            ("GLP-2", [0.002, 0.008, 0.015, 0.020, 0.025, 0.033], 0.60),
        ):
            with self.subTest(protocol=protocol):
                out = brb_glp_turning_points(protocol, yield_strain=0.002,
                                             yielding_length_m=2)
                expected = [0.]
                for a, count in zip(amplitudes, (3, 3, 2, 2, 2, 2)):
                    for _ in range(count):
                        expected.extend((2*a, -2*a, 0.))
                self.assertEqual(out["turning_points_m"], expected)
                self.assertEqual(out["cycles"], 14)
                self.assertEqual(out["reference_ylr"], ylr)
        with self.assertRaises(ValueError):
            brb_glp_turning_points("GLP-2", yield_strain=0.01, yielding_length_m=1)

    def test_maxwell_steady_dashpot_force(self):
        # Constant force implies constant spring extension. All work is heat.
        out = maxwell_fvd_energy_balance([0, 1, 2], [0, 0.1, 0.2],
                                         [0.1]*3, [10]*3,
                                         K_kN_m=1000, Cd_kN_s_m_alpha=100,
                                         alpha=1)
        self.assertAlmostEqual(out["dashpot_dissipation_kN_m"], 2.)
        self.assertAlmostEqual(out["spring_energy_change_kN_m"], 0.)
        self.assertAlmostEqual(out["maxwell_energy_balance_residual_kN_m"], 0.)
        reverse = maxwell_fvd_energy_balance([0, 1, 2], [0, -0.1, -0.2],
                                             [-0.1]*3, [-10]*3,
                                             K_kN_m=1000, Cd_kN_s_m_alpha=100,
                                             alpha=1)
        self.assertAlmostEqual(reverse["dashpot_dissipation_kN_m"], 2.)

    def test_maxwell_nonlinear_units(self):
        # Equal physical velocities in mm/s and m/s give equal forces.
        cd = convert_fvd_cd_mm_to_m(700, 0.3)
        self.assertAlmostEqual(cd * 0.002**0.3, 700 * 2**0.3)
        force = cd * 0.002**0.3
        out = maxwell_fvd_energy_balance([0, 1], [0, 0.002],
                                         [0.002]*2, [force]*2,
                                         K_kN_m=1000, Cd_kN_s_m_alpha=cd,
                                         alpha=0.3)
        self.assertAlmostEqual(out["maxwell_energy_balance_residual_kN_m"], 0.)

    def test_brb_work_and_cpd_are_distinct(self):
        # Closed rectangular idealized loop: 4 kN m work.
        u, f = [-1, -1, 1, 1, -1], [-1, 1, 1, -1, -1]
        out = brb_normalized_work(u, f, yield_force_kN=1, yield_displacement_m=0.5)
        self.assertEqual(out["signed_axial_work_kN_m"], 4)
        self.assertEqual(out["normalized_axial_work"], 8)
        self.assertEqual(out["peak_absolute_total_ductility"], 2)
        self.assertEqual(brb_cumulative_plastic_ductility([0, 0.5, 0], 0.5), 2)

    def test_park_ang_and_invalid_inputs(self):
        self.assertAlmostEqual(park_ang_component_index(
            maximum_deformation=0.1, ultimate_deformation=0.2,
            yield_strength=100, hysteretic_energy=20, beta=0.05), 0.55)
        with self.assertRaises(ValueError):
            park_ang_component_index(maximum_deformation=0.1,
                                     ultimate_deformation=0, yield_strength=100,
                                     hysteretic_energy=20, beta=0.05)
        with self.assertRaises(ValueError):
            brb_normalized_work([0, 1], [0, math.nan],
                                yield_force_kN=1, yield_displacement_m=1)


if __name__ == "__main__":
    unittest.main()
