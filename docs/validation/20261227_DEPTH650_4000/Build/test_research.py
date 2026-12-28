"""Regression checks for the research-only exclusion of the extra RC amplification."""
import json
import unittest
from pathlib import Path
import importlib.util

spec = importlib.util.spec_from_file_location("depth_research", Path(__file__).with_name("research.py"))
policy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(policy)


class ResearchTests(unittest.TestCase):
    def setUp(self):
        self.audit = {r["study"] + "/" + r["branch"]: r
                      for r in policy.rows(policy.frame / "BranchAudit.csv")}

    def test_reported_only(self):
        decision = json.loads((policy.study / "ResearchBasis.json").read_bytes())
        self.assertFalse(decision["design_approved"])
        self.assertTrue(policy.evaluate(self.audit))
        self.assertFalse(decision["remark"]["blocks_research_run"])
        self.assertEqual(decision["remark"]["comparison_factor"], 2.75)
        self.assertEqual(decision["remark"]["comparison_beam_zones_over"], 56)
        for layout in ("M1", "M3", "M5"):
            self.assertEqual(decision["remark"]["per_layout"][layout], {"shear_zones": 48, "columns": 4})

    def test_keep_direct_and_imbalance(self):
        for k in ("Common/Direct", "Nominal/DirectPull"):
            for field in ("column_flags", "beam_flags", "joint_flags", "beam_link_spacing_failures"):
                self.assertFalse(policy.evaluate({**self.audit, k: {**self.audit[k], field: "1"}}))
            with self.assertRaises(ValueError):
                policy.evaluate({**self.audit, k: {**self.audit[k], "adjacency": "2.75"}})


if __name__ == "__main__":
    unittest.main()
