"""Read-only NBC 105 seismic-vs-gravity purpose audit tests."""
import unittest

from components.model.load_case_purpose import (
    audit_load_case_purpose,
    classify_load_pattern,
    fill_missing_seismic_pattern_factors,
    GRAVITY_ONLY_FACTORS,
    SEISMIC_FACTORS,
)
from components.gravity.storey_loads import classify as storey_classify


class LoadCasePurposeTests(unittest.TestCase):
    def setUp(self):
        self.names = {
            "Self Weight": "DEAD",
            "Dead": "DEAD",
            "Live": "OTHER_LIVE",
            "Storage Live": "STORAGE_LIVE",
            "Roof Live": "ROOF_LIVE",
        }
        self.mass = {name: SEISMIC_FACTORS[category]
                     for name, category in self.names.items()}

    def test_full_gravity_is_all_dead_live_and_roof_live(self):
        gravity = {name: GRAVITY_ONLY_FACTORS[category]
                   for name, category in self.names.items()}
        audit = audit_load_case_purpose(
            "GRAVITY_1.0D_1.0L", gravity, self.mass)
        self.assertEqual(audit["status"], "MATCHES_DECLARED_PURPOSE_FOR_CLASSIFIED_PATTERNS")
        self.assertEqual(audit["purpose"], "FULL_GRAVITY_COMPARISON")
        roof = next(r for r in audit["rows"] if r["pattern"] == "Roof Live")
        self.assertEqual(roof["gravity_factor"], 1.0)
        self.assertEqual(roof["seismic_mass_factor"], 0.0)
        self.assertEqual(roof["expected_gravity_factor"], 1.0)

    def test_seismic_preload_separate_from_gravity_only_case(self):
        factors = dict(self.mass)
        audit = audit_load_case_purpose(
            "AS_CONFIGURED", factors, self.mass)
        self.assertEqual(audit["status"], "MATCHES_DECLARED_PURPOSE_FOR_CLASSIFIED_PATTERNS")
        self.assertEqual(audit["purpose"], "SEISMIC_PRELOAD_CONFIGURED_REVIEW_REQUIRED")
        self.assertIn("must not", audit["comparison_policy"])

    def test_misclassified_roof_live_fails_without_silent_correction(self):
        bad = dict(self.mass)
        bad["Roof Live"] = 0.3
        audit = audit_load_case_purpose("SEISMIC_SOURCE", bad, self.mass)
        self.assertEqual(audit["status"], "REVIEW_REQUIRED")
        self.assertIn("GRAVITY_FACTOR_MISMATCH", audit["issues"][0]["issues"])
        self.assertEqual(bad["Roof Live"], 0.3)

    def test_storage_requires_storage_factor_not_ordinary_live_factor(self):
        bad = dict(self.mass)
        bad["Storage Live"] = 0.3
        audit = audit_load_case_purpose("SEISMIC_SOURCE", bad, bad)
        self.assertIn("SEISMIC_MASS_FACTOR_MISMATCH",
                      next(x for x in audit["issues"]
                           if x["pattern"] == "Storage Live")["issues"])

    def test_known_source_patterns_fill_legacy_config_without_changing_explicit_values(self):
        cfg = {"gravity_factors": {"Live": 0.7}, "mass_factors": {},
               "seismic_load_categories": {"Room Imposed A": "STORAGE_LIVE"}}
        fill_missing_seismic_pattern_factors(
            cfg, ["Dead", "Live", "Storage Live", "Roof Live", "Room Imposed A", "Unknown"])
        self.assertEqual(cfg["gravity_factors"],
                         {"Dead": 1.0, "Live": 0.7, "Storage Live": 0.6,
                          "Roof Live": 0.0, "Room Imposed A": 0.6})
        self.assertEqual(cfg["mass_factors"], {**cfg["gravity_factors"], "Live": 0.3})

    def test_unknown_names_require_review_and_declared_categories_are_supported(self):
        report = audit_load_case_purpose("AS_CONFIGURED",
                                        {"Special A": 0.6},
                                        {"Special A": 0.6})
        self.assertEqual(report["status"], "REVIEW_REQUIRED")
        accepted = audit_load_case_purpose(
            "AS_CONFIGURED", {"Special A": 0.6}, {"Special A": 0.6},
            category_overrides={"Special A": "STORAGE_LIVE"})
        self.assertEqual(accepted["status"],
                         "MATCHES_DECLARED_PURPOSE_FOR_CLASSIFIED_PATTERNS")
        self.assertEqual(classify_load_pattern("Roof Live"), "ROOF_LIVE")
        self.assertEqual(classify_load_pattern("Storage"), "STORAGE_LIVE")

    def test_story_load_ledger_uses_separate_storage_column(self):
        self.assertEqual(storey_classify("area_load", "Storage Live"),
                         ("storage_live_kN", "LIVE"))
        self.assertEqual(storey_classify("area_load", "Roof Live"),
                         ("roof_live_kN", "LIVE"))

    def test_nan_and_missing_factors_fail_closed(self):
        report = audit_load_case_purpose("SEISMIC_SOURCE",
                                        {"Live": float("nan")}, {})
        self.assertEqual(report["status"], "REVIEW_REQUIRED")
        issues = report["issues"][0]["issues"]
        self.assertIn("INVALID_GRAVITY_FACTOR", issues)
        self.assertIn("MISSING_SEISMIC_MASS_FACTOR", issues)

    def test_explicitly_empty_source_patterns_cannot_pass(self):
        report = audit_load_case_purpose(
            "SEISMIC_SOURCE", {"Dead": 1.0}, {"Dead": 1.0},
            present_patterns={},
        )
        self.assertEqual(report["status"], "REVIEW_REQUIRED")
        self.assertTrue(any(
            "EMPTY_SOURCE_PATTERN_SET" in issue["issues"]
            for issue in report["issues"]
        ))

    def test_all_empty_maps_fail_closed(self):
        report = audit_load_case_purpose("AS_CONFIGURED", {}, {})
        self.assertEqual(report["status"], "REVIEW_REQUIRED")
        self.assertTrue(any(
            "NO_LOAD_PATTERNS_TO_AUDIT" in issue["issues"]
            for issue in report["issues"]
        ))

    def test_boolean_is_not_valid_numeric_factor(self):
        report = audit_load_case_purpose(
            "SEISMIC_SOURCE", {"Dead": True}, {"Dead": 1.0},
        )
        self.assertIn("INVALID_GRAVITY_FACTOR",
                      report["issues"][0]["issues"])

    def test_profile_and_mass_are_separate(self):
        gravity = {name: GRAVITY_ONLY_FACTORS[category]
                   for name, category in self.names.items()}
        audit = audit_load_case_purpose("GRAVITY_1.0D_1.0L", gravity, self.mass)
        live = next(row for row in audit["rows"] if row["pattern"] == "Live")
        self.assertEqual(live["gravity_factor"], 1.0)
        self.assertEqual(live["seismic_mass_factor"], 0.3)
        self.assertEqual(len(audit["issues"]), 0)

    def test_strict_seismic_profile_cannot_use_full_gravity(self):
        from components.model.load_case_purpose import require_seismic_profile
        self.assertEqual(require_seismic_profile(None), "SEISMIC_SOURCE")
        self.assertEqual(require_seismic_profile("AS_CONFIGURED"), "SEISMIC_SOURCE")
        self.assertEqual(require_seismic_profile("SEISMIC_SOURCE"), "SEISMIC_SOURCE")
        for profile in ("GRAVITY_1.0D_1.0L", "GRAVITY_1.2D_1.5L", "UPLIFT_0.9D", ""):
            with self.subTest(profile=profile), self.assertRaises(ValueError):
                require_seismic_profile(profile)

    def test_strict_seismic_checks_actual_load_and_mass(self):
        from copy import deepcopy
        from components.model.load_case_purpose import require_nbc_seismic_basis
        from components.nbc105.constants import GRAVITY_M_S2
        patterns = {name: {"1": [0, 0, -100, 0, 0, 0]} for name in self.names}
        cfg = {"gravity_factors": dict(self.mass), "mass_factors": dict(self.mass)}
        gravity = {name: {"1": [0, 0, -100*factor, 0, 0, 0]}
                   for name, factor in self.mass.items()}
        weight = 100*sum(self.mass.values())
        data = {"nodes": {"1": [0,0,3], "2": [0,0,0]},
                "unfactored_patterns": patterns, "gravity": gravity,
                "nodal_mass": {"1": weight/GRAVITY_M_S2, "2": 0.0},
                "gravity_by_pattern_kN": {k: 100*v for k,v in self.mass.items()},
                "total_downward_load_kN": weight}
        before = deepcopy((data, cfg))
        evidence = require_nbc_seismic_basis(data, cfg)
        self.assertEqual(evidence["status"], "NBC_SEISMIC_FACTORS_AND_ASSEMBLED_LEDGER_VERIFIED")
        self.assertAlmostEqual(evidence["seismic_weight_including_fixed_nodes_kN"], 290.)
        self.assertEqual((data,cfg), before)
        for pattern in ("Roof Live", "Storage Live", "Live"):
            with self.subTest(pattern=pattern):
                bad = deepcopy(cfg)
                bad["mass_factors"][pattern] = 1.0
                with self.assertRaisesRegex(ValueError, "Table 5-1"):
                    require_nbc_seismic_basis(data, bad)
        for field in ("gravity", "nodal_mass", "gravity_by_pattern_kN", "total_downward_load_kN"):
            with self.subTest(field=field):
                bad = deepcopy(data)
                if field == "gravity":
                    bad[field]["Roof Live"]["1"][2] = -100
                elif field == "nodal_mass":
                    bad[field]["1"] += 100/GRAVITY_M_S2
                elif field == "gravity_by_pattern_kN":
                    bad[field]["Roof Live"] = 100.
                else:
                    bad[field] += 100.
                with self.assertRaisesRegex(ValueError, "assembled"):
                    require_nbc_seismic_basis(bad, cfg)

    def test_roof_dead_is_not_roof_live(self):
        self.assertEqual(classify_load_pattern("Roof Dead"), "DEAD")
        self.assertEqual(classify_load_pattern("Roof Dead Load"), "DEAD")
        self.assertEqual(classify_load_pattern("Roof Load"), "UNCLASSIFIED")

    def test_missing_or_legacy_runtime_basis_is_not_verified(self):
        from components.model.load_case_purpose import require_seismic_build_report
        for report in (None, {}, {"gravity_context":{"profile":"AS_CONFIGURED"}},
                       {"load_case_purpose_audit": None}, {"load_case_purpose_audit": []}):
            with self.subTest(report=report), self.assertRaisesRegex(ValueError, "Rebuild"):
                require_seismic_build_report(report)


    def test_storage_permanent_is_not_storage_live(self):
        for name in ("Storage Dead", "Warehouse DL", "Stock Permanent"):
            with self.subTest(name=name):
                self.assertEqual(classify_load_pattern(name), "DEAD")
                self.assertEqual(storey_classify("area_load", name), ("other_dead_kN", "DEAD"))

    def test_ambiguous_or_other_action_needs_review(self):
        for name in ("Storage Wind", "Warehouse Seismic", "Roof Dead Live", "Storage Dead Live"):
            with self.subTest(name=name):
                self.assertEqual(classify_load_pattern(name), "UNCLASSIFIED")

    def test_live_categories_preserved(self):
        for name, category in (("Storage", "STORAGE_LIVE"), ("Storage Live", "STORAGE_LIVE"),
                               ("Warehouse LL", "STORAGE_LIVE"), ("Roof Live", "ROOF_LIVE"),
                               ("Live", "OTHER_LIVE")):
            with self.subTest(name=name):
                self.assertEqual(classify_load_pattern(name), category)

    def test_story_column_is_classified_independently_of_factor(self):
        from components.model.load_case_purpose import seismic_story_load_column
        for name, factor, column in (("Roof Dead", 1., "dead_load_kN"),
                                      ("Storage Live", .6, "storage_live_load_kN"),
                                      ("Live", .3, "other_live_load_kN"),
                                      ("Roof Live", 0., "roof_live_load_kN_ignored")):
            with self.subTest(name=name):
                self.assertEqual(seismic_story_load_column(name, factor), column)
        for name, factor in (("Storage Live", .3), ("Roof Live", 1.), ("Dead", .6),
                             ("Unknown", .3), ("Roof Live", False)):
            with self.subTest(name=name), self.assertRaises(ValueError):
                seismic_story_load_column(name, factor)
        self.assertEqual(seismic_story_load_column("Special A", .6,
                         explicit_category="STORAGE_LIVE"), "storage_live_load_kN")

    def test_storey_gravity_uses_explicit_category(self):
        self.assertEqual(storey_classify("area_load", "Special A",
                         explicit_category="STORAGE_LIVE"), ("storage_live_kN", "LIVE"))
        self.assertEqual(storey_classify("area_load", "Storage Live",
                         explicit_category="DEAD"), ("other_dead_kN", "DEAD"))


if __name__ == "__main__":
    unittest.main()
