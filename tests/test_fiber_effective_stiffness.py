"""Fiber-section effective stiffness tool: machinery check, physical trends and stored-report freshness.

[REF L046 PEER TBI 2017 Table 4-3; OpenSees documentation: zeroLengthSection]
"""
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JSON_PATH = ROOT / "docs" / "validation" / "20261202_FIBER_EFFECTIVE_STIFFNESS_VS_TBI.json"
MD_PATH = ROOT / "docs" / "validation" / "20261202_FIBER_EFFECTIVE_STIFFNESS_VS_TBI.md"


def _tool():
    spec = importlib.util.spec_from_file_location("fiber_stiffness", ROOT / "tools" / "compute_fiber_effective_stiffness.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class FiberEffectiveStiffnessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import openseespy.opensees  # noqa: F401
        except ImportError:
            raise unittest.SkipTest("OpenSeesPy not installed")
        cls.tool = _tool()

    def test_elastic_section_returns_E_Ig(self):
        self.assertLess(self.tool.elastic_check()["relative_error"], 1.0e-3)

    def test_first_yield_found_and_stiffness_rises_with_axial_load(self):
        key, basis, fco = "RC_COLUMN_1100x1100_FIBER", "M30_BASELINE_24MPa", 24.0
        ratios = [self.tool.run_case(key, basis, fco, "UNCONFINED", p, 6)["ratio_first_yield_IS456"] for p in (0.0, 0.1, 0.2, 0.3)]
        self.assertTrue(all(a < b for a, b in zip(ratios, ratios[1:])), ratios)
        self.assertTrue(all(0.05 < r < 0.7 for r in ratios), ratios)

    def test_concrete01_confined_core_is_softer_than_concrete04_and_unconfined(self):
        """The Concrete01 tangent artifact shows up at section level; Concrete04 removes it."""
        key, basis, fco = "RC_COLUMN_1100x1100_FIBER", "M30_BASELINE_24MPa", 24.0
        r = {c: self.tool.run_case(key, basis, fco, c, 0.3, 6)["ratio_first_yield_IS456"]
             for c in ("UNCONFINED", "CONFINED_CONCRETE01", "CONFINED_CONCRETE04")}
        self.assertLess(r["CONFINED_CONCRETE01"], 0.9 * r["UNCONFINED"])
        self.assertGreater(r["CONFINED_CONCRETE04"], 0.97 * r["UNCONFINED"])

    def test_matched_profiles_share_partition_and_native_stiffness_probe(self):
        key, basis, fco = "RC_COLUMN_1100x1100_FIBER", "M30_BASELINE_24MPa", 24.0
        cases = ("UNCONFINED_CONSISTENT", "CONSISTENT_CONCRETE01", "CONSISTENT_CONCRETE04")
        sections = [self.tool._prepare(key, fco, case) for case in cases]
        for q in sections:
            self.assertEqual(q["core_patch_boundary"], "HOOP_CENTRELINE")
            self.assertEqual(q["cover_fc_mpa"], fco)
        self.assertEqual(sections[0]["core_fcc_mpa"], fco)
        self.assertAlmostEqual(sections[2]["core_Ec_mpa"], 2*fco/abs(sections[2]["cover_epsc0"]))
        for case in cases:
            result = self.tool.run_case(key, basis, fco, case, .3, 6)
            self.assertGreater(result["ratio_first_yield_IS456"], 0.)
            self.assertEqual(result["core_case"], case)
        with self.assertRaisesRegex(ValueError, "Unknown fiber stiffness case"):
            self.tool._prepare(key, fco, "UNKNOWN")

    def test_report_reader_does_not_load_native_solver(self):
        tool = _tool()
        self.assertIsNone(tool.ops)
        result = tool.summary(json.loads(JSON_PATH.read_text(encoding="utf-8")))
        self.assertGreater(result["fy_unconfined_p03"], 0.)
        self.assertIsNone(tool.ops)

    def test_default_repo_state_unchanged_by_the_run(self):
        from components.sections import definitions as defs
        before = json.dumps(defs.RC_SECTION_CONFIG, sort_keys=True)
        self.tool.run_case("RC_BEAM_600x800_FIBER", "M30_BASELINE_24MPa", 24.0, "UNCONFINED", 0.0, 6)
        self.assertEqual(before, json.dumps(defs.RC_SECTION_CONFIG, sort_keys=True))

    def test_stored_report_matches_a_fresh_run(self):
        fresh = self.tool.build()
        stored = json.loads(JSON_PATH.read_text(encoding="utf-8"))
        self.assertEqual(len(fresh["runs"]), len(stored["runs"]))
        for a, b in zip(fresh["runs"], stored["runs"]):
            self.assertEqual((a["section"], a["core_case"], a["axial_ratio"], a["bending_depth_mm"]),
                             (b["section"], b["core_case"], b["axial_ratio"], b["bending_depth_mm"]))
            self.assertAlmostEqual(a["ratio_first_yield_IS456"], b["ratio_first_yield_IS456"], places=6)
        self.assertEqual(MD_PATH.read_text(encoding="utf-8"), self.tool.markdown(stored))

    def test_report_makes_no_validation_claim(self):
        text = MD_PATH.read_text(encoding="utf-8")
        self.assertIn("SECTION_CALCULATION_NOT_VALIDATION", text)
        for banned in ("EXPERIMENT_VALIDATED", "CODE_ACCEPTED", "ETABS_OPENSEES_MATCHED"):
            self.assertNotIn(banned, text)


if __name__ == "__main__":
    unittest.main()


def test_real_axial_evidence_is_consistent_and_labelled():
    import json
    import numpy as np
    from tools import compute_fiber_effective_stiffness as tool
    ev = tool.real_axial_stats()
    assert ev["profile"] == "GRAVITY_1.0D_1.0L"
    assert ev["label"] == "EXPLORATORY_REBUILD_NOT_ACCEPTANCE"
    assert "PHYSICAL_32" in ev["support_strategy"]
    by = {}
    for c in ev["columns"]:
        by.setdefault(c["section"], []).append(c["P_compression_kN"])
    assert set(by) == set(tool.SECTION_NAMES.values())
    for name, stats in ev["stats_by_section"].items():
        v = np.array(by[name])
        assert stats["count"] == len(v)
        assert abs(stats["median_kN"] - float(np.median(v))) < 1e-6
        assert abs(stats["p90_kN"] - float(np.percentile(v, 90))) < 1e-6
        assert abs(stats["max_kN"] - float(v.max())) < 1e-9
    stored = json.loads((tool.ROOT / "docs" / "validation" / "20261202_FIBER_EFFECTIVE_STIFFNESS_VS_TBI.json").read_text(encoding="utf-8"))
    assert stored["axial_evidence"]["applied_total_kN"] == ev["applied_total_kN"]
