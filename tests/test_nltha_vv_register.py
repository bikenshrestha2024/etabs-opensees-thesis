"""Integrity tests for the NLTHA verification and validation register.

[REF tools/build_nltha_vv_register.py] These tests keep the register from rotting: every
module, test and literature ID it names must exist, the gate vocabulary must not be
merged, every NLTHA module must belong to a step, and the committed files must be the
current output of the generator.
"""
import csv
import importlib.util
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
_spec = importlib.util.spec_from_file_location("vv_register", ROOT / "tools" / "build_nltha_vv_register.py")
vv = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vv)


class RegisterIntegrity(unittest.TestCase):
    def test_every_named_module_and_test_exists(self):
        missing = [(s["id"], p) for s in vv.STEPS for p in s["modules"] + s["tests"] if not (ROOT / p).exists()]
        self.assertEqual(missing, [])

    def test_every_literature_id_is_in_the_master_index(self):
        with vv.INDEX_CSV.open(encoding="utf-8", newline="") as handle:
            ids = {r["ID"] for r in csv.DictReader(handle)}
        unknown = [(s["id"], l) for s in vv.STEPS for l in s["literature"] if l not in ids]
        self.assertEqual(unknown, [])

    def test_every_step_has_content_and_a_valid_blocker(self):
        seen = set()
        for s in vv.STEPS:
            self.assertNotIn(s["id"], seen)
            seen.add(s["id"])
            for key in ("title", "verified", "next_step"):
                self.assertTrue(s[key].strip(), (s["id"], key))
            for key in ("modules", "tests", "open_items", "literature", "clauses", "gates"):
                self.assertTrue(s[key], (s["id"], key))
            self.assertIn(s["blocker"], vv.BLOCKERS)
        self.assertEqual(len(seen), 12)

    def test_no_step_claims_more_than_source_checked(self):
        data = vv.build()
        self.assertEqual(data["gate_vocabulary"], ["SOURCE_CHECKED", "NUMERICALLY_CONVERGED", "ETABS_OPENSEES_MATCHED",
                                                   "EXPERIMENT_VALIDATED", "CODE_ACCEPTED"])
        for s in data["steps"]:
            self.assertEqual(s["highest_gate_in_repo"], "SOURCE_CHECKED")

    def test_every_nltha_module_belongs_to_a_step_or_is_declared_unmapped(self):
        claimed = {Path(m).name for s in vv.STEPS for m in s["modules"] if m.startswith("components/nonlinear_time_history/")}
        present = {p.name for p in vv.NLTHA_DIR.glob("*.py") if p.name != "__init__.py"}
        self.assertEqual(sorted(present - claimed - set(vv.UNMAPPED)), [],
                         "New NLTHA module: add it to a step in tools/build_nltha_vv_register.py")
        self.assertEqual(sorted(set(vv.UNMAPPED) - present), [], "Unmapped entry names a module that no longer exists")

    def test_committed_register_is_current(self):
        committed = json.loads(vv.REGISTER_JSON.read_text(encoding="utf-8"))
        self.assertEqual(committed, json.loads(json.dumps(vv.build())))
        evidence = json.loads(vv.EVIDENCE_JSON.read_text(encoding="utf-8")) if vv.EVIDENCE_JSON.exists() else None
        self.assertEqual(vv.REGISTER_MD.read_text(encoding="utf-8"), vv._markdown(vv.build(), evidence))


class RunEvidenceSchema(unittest.TestCase):
    def test_recorded_run_evidence_covers_every_step_and_passes(self):
        self.assertTrue(vv.EVIDENCE_JSON.exists(), "Run: python tools/build_nltha_vv_register.py --run")
        ev = json.loads(vv.EVIDENCE_JSON.read_text(encoding="utf-8"))
        for key in ("commit", "python", "openseespy", "recorded_utc", "scope", "steps"):
            self.assertIn(key, ev)
        self.assertEqual(sorted(ev["steps"]), sorted(s["id"] for s in vv.STEPS))
        for sid, r in ev["steps"].items():
            self.assertEqual(r["result"], "PASS", sid)
            self.assertGreater(r["passed"], 0, sid)


if __name__ == "__main__":
    unittest.main()
