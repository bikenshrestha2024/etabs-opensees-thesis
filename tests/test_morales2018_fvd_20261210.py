"""L172 Morales-Beltran 2018 (doi:10.1002/tal.1554): optimum damped-outrigger data are read from verified values; reference only."""
import unittest

from components.sections import outrigger_damper_literature as od
from components.sections import verified_source_values as v


class Morales2018(unittest.TestCase):
    def test_values_registered_with_source_l172(self):
        keys = [k for k in v.keys() if k.startswith("morales2018.")]
        self.assertGreaterEqual(len(keys), 40)
        for k in keys:
            self.assertEqual(v.get(k).source, "L172")
        self.assertAlmostEqual(v.value("morales2018.single.Cd_opt", "kN*s/m"), 9.6e4)
        self.assertAlmostEqual(v.value("morales2018.bldg.inherent_damping", "1"), 0.02)

    def test_optimum_card_is_reference_only_and_linear(self):
        c = od.morales2018_optimum("single")
        self.assertEqual((c["lambda_min"], c["lambda_max"], c["alpha"]), (0.7, 0.8, 1.0))
        self.assertAlmostEqual(c["Cd_kN_s_per_m"], 9.6e4)
        self.assertAlmostEqual(c["zeta_absolute"], 0.08)
        self.assertTrue(c["reference_only"])
        self.assertEqual(c["source"], "L172")

    def test_double_card_has_two_levels(self):
        c = od.morales2018_optimum("double")
        self.assertEqual(c["lambda"], (0.5, 0.8))
        self.assertEqual(c["Cd_kN_s_per_m"], (1.68e5, 3.84e5))
        self.assertAlmostEqual(c["zeta_absolute"], 0.088)

    def test_unknown_configuration_rejected(self):
        with self.assertRaises(ValueError):
            od.morales2018_optimum("triple")

    def test_position_check_flags_storey3_outrigger(self):
        r = od.morales2018_position_check(0.10)
        self.assertFalse(r["inside_optimum_band"])
        self.assertTrue(od.morales2018_position_check(0.75)["inside_optimum_band"])


if __name__ == "__main__":
    unittest.main()
