"""L150-L163 (2026-12-09): wall, damping, damper and record-selection modelling literature. Reference only; no model default is touched."""
import unittest

from components.nbc105.constants import GRAVITY_M_S2
from components.sections import modelling_validation_literature as ml
from components.sections import verified_source_values as v

NEW = ("sun2023.", "janevski2023.", "tsai2025.", "zapata2025.", "navarro2024.", "gremer2022.", "dedomenico2021.", "kiral2024.", "pant2016.", "mehmood2020.")


class RayleighSun2023(unittest.TestCase):
    def test_coefficients_hit_target_at_both_anchor_modes(self):
        w1, w9 = 6.0, 40.0
        a0, a1 = ml.rayleigh_coefficients(0.025, w1, w9)
        self.assertAlmostEqual(ml.rayleigh_ratio(a0, a1, w1), 0.025, places=12)
        self.assertAlmostEqual(ml.rayleigh_ratio(a0, a1, w9), 0.025, places=12)

    def test_between_anchors_below_target_and_outside_above(self):
        a0, a1 = ml.rayleigh_coefficients(0.025, 6.0, 40.0)
        self.assertLess(ml.rayleigh_ratio(a0, a1, 15.0), 0.025)
        self.assertGreater(ml.rayleigh_ratio(a0, a1, 200.0), 0.025)
        self.assertGreater(ml.rayleigh_ratio(a0, a1, 1.0), 0.0)

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError):
            ml.rayleigh_coefficients(0.025, 10.0, 10.0)
        with self.assertRaises(ValueError):
            ml.rayleigh_coefficients(-0.01, 5.0, 20.0)

    def test_printed_values(self):
        self.assertEqual(v.value("sun2023.damping.target"), 0.025)
        self.assertEqual(v.value("sun2023.damping.target"), v.value("sun2023.damping.asce7_cap"))
        self.assertGreater(v.value("sun2023.damping.measured_wall"), v.value("sun2023.damping.measured_frame"))
        self.assertEqual((v.value("sun2023.damping.mode_a"), v.value("sun2023.damping.mode_b")), (1.0, 9.0))
        self.assertTrue(ml.sun2023_target_within_asce_cap())


class Janevski2023(unittest.TestCase):
    def test_drift_overprediction_wall_direction(self):
        self.assertAlmostEqual(ml.relative_error(1.9, 1.5), 0.2667, places=3)
        self.assertAlmostEqual(ml.janevski2023_wall_drift_error(), 0.2667, places=3)

    def test_frame_direction_errors_have_opposite_signs(self):
        self.assertLess(ml.janevski2023_frame_drift_error(), 0.0)
        self.assertLess(ml.janevski2023_frame_acc_error(), 0.0)
        self.assertGreater(ml.janevski2023_wall_acc_error(), 0.0)

    def test_acceleration_stored_in_g(self):
        self.assertAlmostEqual(v.value("janevski2023.acc.wall_calc"), 13.8 / GRAVITY_M_S2, places=9)
        self.assertEqual(v.get("janevski2023.acc.wall_calc").unit, "g")

    def test_relative_error_rejects_zero_reference(self):
        with self.assertRaises(ValueError):
            ml.relative_error(1.0, 0.0)


class Dampers(unittest.TestCase):
    def test_alpha_range_discrepancy_documented(self):
        self.assertTrue(v.get("dedomenico2021.alpha.vs_kiral").meaning.startswith("DOCUMENTED_DISCREPANCY"))
        self.assertEqual(ml.alpha_in_range(0.3, "dedomenico2021"), True)
        self.assertEqual(ml.alpha_in_range(1.0, "dedomenico2021"), False)
        self.assertEqual(ml.alpha_in_range(1.0, "kiral2024"), True)
        with self.assertRaises(ValueError):
            ml.alpha_in_range(0.3, "nobody")

    def test_isolated_period_longer_than_fixed(self):
        self.assertGreater(v.value("kiral2024.period.isolated"), v.value("kiral2024.period.fixed"))


class RecordSelection(unittest.TestCase):
    def test_pant_minimum_and_subset_range(self):
        self.assertEqual(v.value("pant2016.records.min"), 7.0)
        self.assertEqual((v.value("pant2016.records.subset_min"), v.value("pant2016.records.subset_max")), (7.0, 14.0))
        self.assertTrue(ml.pant2016_count_meets_minimum(7))
        self.assertFalse(ml.pant2016_count_meets_minimum(5))


class WallStatistics(unittest.TestCase):
    def test_zapata_slab_factor_range_and_thickness(self):
        lo, hi = v.value("zapata2025.slab.factor_min"), v.value("zapata2025.slab.factor_max")
        self.assertTrue(1.0 < lo < hi)
        self.assertAlmostEqual(v.value("zapata2025.wall.thickness_min"), 0.08, places=9)
        self.assertAlmostEqual(v.value("zapata2025.wall.thickness_max"), 0.15, places=9)

    def test_counts(self):
        self.assertEqual(v.value("navarro2024.tests.count"), 23.0)
        self.assertEqual(v.value("mehmood2020.bldg.storeys"), 44.0)
        self.assertEqual(v.value("tsai2025.eq.mw"), 6.3)


class RegisterHygiene(unittest.TestCase):
    def test_sources_and_provenance(self):
        known = {"DIRECT_PUBLISHED", "SECONDARY_CITED", "DERIVED_FROM_PUBLISHED", "DOCUMENTED_DISCREPANCY", "NBC2020_AS_QUOTED"}
        want = {"sun2023": "L150", "janevski2023": "L151", "tsai2025": "L152", "zapata2025": "L153", "navarro2024": "L155", "gremer2022": "L157",
                "dedomenico2021": "L158", "kiral2024": "L159", "pant2016": "L160", "mehmood2020": "L162"}
        keys = [k for k in v._TABLE if k.startswith(NEW)]
        self.assertGreaterEqual(len(keys), 35)
        for k in keys:
            self.assertIn(v.get(k).meaning.split(":")[0], known, k)
            self.assertEqual(v.get(k).source, want[k.split(".")[0]], k)


if __name__ == "__main__":
    unittest.main()
