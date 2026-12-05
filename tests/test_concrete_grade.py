"""Tests for components/sections/concrete_grade.py: one grade input drives every grade-dependent concrete value."""
import math
import os
import unittest
from unittest import mock

from components.sections import concrete_grade as cg
from components.sections.column_confinement_option import ASSUMPTIONS, literature_core_values
from components.sections import definitions as defs

KEY = "RC_COLUMN_1100x1100_FIBER"


class GradeTests(unittest.TestCase):
    def test_source_registry_migration_preserves_existing_results(self):
        # [REF L069 L079] The source of constants changed, not the numerical model.
        for fc in range(20, 61):
            self.assertEqual(cg.grade_properties(fc)["Ec_mpa"], 5000.0 * math.sqrt(fc))
        self.assertEqual(cg.EN1992_CLASSES, {"C20/25": (20.,25.,2.21), "C25/30": (25.,30.,2.56),
            "C30/37": (30.,37.,2.90), "C35/45": (35.,45.,3.21), "C40/50": (40.,50.,3.51),
            "C45/55": (45.,55.,3.80), "C50/60": (50.,60.,4.07)})

    def test_m30_matches_the_existing_24_mpa_baseline(self):
        p = cg.grade_properties("M30")
        self.assertAlmostEqual(p["fc_cylinder_mpa"], 24.0)
        self.assertAlmostEqual(p["Ec_mpa"], 5000.0 * math.sqrt(30.0))

    def test_every_derived_value_increases_with_grade(self):
        cfg = defs.RC_SECTION_CONFIG[KEY]
        prev = None
        for g in ("M30", "M35", "M40", "M45"):
            p = cg.grade_properties(g)
            lit = literature_core_values(cfg, fco_mpa=p["fc_cylinder_mpa"], fyh_mpa=ASSUMPTIONS["fyh_mpa"], ecu_coefficient=0.6)
            cur = (p["fc_cylinder_mpa"], p["Ec_mpa"], p["fctm_mpa"], lit["core_fcc_mpa"])
            if prev:
                self.assertTrue(all(a > b for a, b in zip(cur, prev)), g)
            prev = cur
        self.assertAlmostEqual(cg.grade_properties("M45")["fc_cylinder_mpa"], 36.0)

    def test_wall_card_gets_strength_modulus_tension_but_keeps_shape(self):
        card = {"fpcc": -24.0, "epcc": -0.002, "Ec": 24000.0, "rc": 7.0, "xcrn": 1.035, "ft": 2.0, "et": 8e-5, "rt": 1.2, "xcrp": 10000.0}
        out = cg.apply_to_wall_concrete(card, cg.grade_properties("M45"))
        self.assertAlmostEqual(out["fpcc"], -36.0)
        self.assertGreater(out["Ec"], 30000.0)
        self.assertEqual((out["rc"], out["xcrn"], out["rt"], out["xcrp"]), (7.0, 1.035, 1.2, 10000.0))
        self.assertAlmostEqual(out["et"], out["ft"] / out["Ec"])

    def test_unset_means_existing_behaviour_and_bad_names_fail(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop(cg.ENV_GRADE, None)
            self.assertIsNone(cg.selected_grade_properties())
        with mock.patch.dict(os.environ, {cg.ENV_GRADE: "m40"}):
            self.assertEqual(cg.selected_grade_properties()["grade"], "M40")
        for bad in ("X45", "M10", "M99", "45MPa"):
            with self.assertRaises(ValueError):
                cg.grade_properties(bad)

    def test_cylinder_factor_setting_changes_fc_and_follow_on_values(self):
        with mock.patch.dict(os.environ, {cg.ENV_GRADE: "M45", cg.ENV_CYLINDER_FACTOR: "0.85"}):
            p = cg.selected_grade_properties()
        self.assertAlmostEqual(p["fc_cylinder_mpa"], 38.25)
        self.assertAlmostEqual(p["Ec_mpa"], 5000.0 * math.sqrt(45.0))  # Ec stays on the cube grade (IS 456)
        self.assertAlmostEqual(p["wall_concrete_updates"]["fpcc"], -38.25)
        self.assertGreater(p["fctm_mpa"], cg.grade_properties("M45")["fctm_mpa"])
        with mock.patch.dict(os.environ, {cg.ENV_GRADE: "M45", cg.ENV_CYLINDER_FACTOR: ""}):
            self.assertAlmostEqual(cg.selected_grade_properties()["fc_cylinder_mpa"], 36.0)
        for bad in ("0.3", "1.4", "abc"):
            with mock.patch.dict(os.environ, {cg.ENV_GRADE: "M45", cg.ENV_CYLINDER_FACTOR: bad}):
                with self.assertRaises(ValueError):
                    cg.selected_grade_properties()

    def test_default_factor_is_inside_the_en1992_implied_range_and_eps_c1_is_reported(self):
        ratios = cg.en1992_implied_cylinder_ratios().values()
        self.assertLessEqual(min(ratios), cg.CYLINDER_FACTOR)
        self.assertGreaterEqual(max(ratios), cg.CYLINDER_FACTOR)
        self.assertAlmostEqual(cg.en1992_implied_cylinder_ratios()["C25/30"], 25.0 / 30.0)
        p = cg.grade_properties("M30")
        self.assertAlmostEqual(p["eps_c1_en1992_not_applied"], 0.7 * 32.0 ** 0.31 / 1000.0)
        self.assertEqual(p["eps_c0"], -0.002)  # the applied peak strain is unchanged
        self.assertLess(abs(p["eps_c1_en1992_not_applied"] - 0.002), 0.0004)
        self.assertAlmostEqual(cg.grade_properties("M30")["fctm_mpa"], 2.50, places=2)

    def test_mc2010_binary_interval_matches_original_bits(self):
        import random
        import struct

        def reference(strength):
            fc = float(strength)
            table = cg.MC2010_EPS_C1_PER_MILLE
            keys = sorted(table)
            if not keys[0] <= fc <= keys[-1]:
                raise ValueError("MC2010 Table 5.1-8 interpolation is defined for 12-120 MPa cylinder strength")
            for lo, hi in zip(keys, keys[1:]):
                if lo <= fc <= hi:
                    t = (fc - lo) / (hi - lo)
                    return (table[lo] * (1 - t) + table[hi] * t) / 1000.0

        rng = random.Random(1203)
        samples = [rng.uniform(12, 120) for _ in range(10000)]
        for key in cg.MC2010_EPS_C1_PER_MILLE:
            samples.extend((key, math.nextafter(key, -math.inf),
                            math.nextafter(key, math.inf)))
        samples.extend((0, 121, math.nan, math.inf, -math.inf, "24", None))

        def outcome(fn, strength):
            try:
                return ("value", struct.pack("!d", fn(strength)))
            except (ValueError, TypeError) as exc:
                return (type(exc).__name__, str(exc))

        for strength in samples:
            self.assertEqual(outcome(cg.mc2010_eps_c1, strength),
                             outcome(reference, strength))
        # Do not persist an index across calls if the comparison table changes.
        with mock.patch.dict(cg.MC2010_EPS_C1_PER_MILLE, {27.0: 2.25}):
            for strength in samples:
                self.assertEqual(outcome(cg.mc2010_eps_c1, strength),
                                 outcome(reference, strength))
        expected = reference(87.0)
        with mock.patch("builtins.zip", side_effect=AssertionError("linear interval scan")):
            self.assertEqual(cg.mc2010_eps_c1(87.0), expected)

    def test_mc2010_table_5_1_8_and_en2023_formulas_as_coded(self):
        self.assertAlmostEqual(cg.mc2010_eps_c1(30.0), 0.0023)
        self.assertAlmostEqual(cg.mc2010_eps_c1(35.0), 0.0023)
        self.assertAlmostEqual(cg.mc2010_eps_c1(24.0), (2.1 * 0.2 + 2.2 * 0.8) / 1000.0)
        with self.assertRaises(ValueError):
            cg.mc2010_eps_c1(130.0)
        self.assertAlmostEqual(cg.en1992_2023_eps_c1(24.0), 0.7 * 32.0 ** (1 / 3) / 1000.0)
        self.assertAlmostEqual(cg.en1992_2023_ecm(24.0), 9500.0 * 32.0 ** (1 / 3))
        self.assertAlmostEqual(cg.en1992_2023_eps_c1(120.0), 0.0028)  # capped
        with self.assertRaises(ValueError):
            cg.en1992_2023_ecm(24.0, kE=20000.0)
        for g in ("M30", "M35", "M40", "M45"):
            p = cg.grade_properties(g)
            for key in ("eps_c1_mc2010_not_applied", "eps_c1_en1992_not_applied", "eps_c1_en1992_2023_not_applied"):
                self.assertGreater(p[key], 0.002)
            self.assertEqual(p["eps_c0"], -0.002)  # the applied peak strain is unchanged


if __name__ == "__main__":
    unittest.main()
