"""Run must reach the real readiness blockers instead of a bare 'select json' error."""
import json
import tempfile
import unittest
from pathlib import Path

from components.model.readiness import (ensure_readiness_draft, READINESS_CHECK_KEYS,
                                        diagnose_nonlinear_readiness)


class AutoDraftTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.model = self.dir / "OpenSees_Complete_Nonlinear_Model.py"
        self.model.write_text("# model\n", encoding="utf-8")

    def test_blank_selection_creates_unapproved_bound_draft(self):
        path = ensure_readiness_draft(self.model, "")
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertFalse(data["approved_for_nltha"])
        self.assertTrue(all(data["checks"][k] is False for k in READINESS_CHECK_KEYS))
        self.assertEqual(Path(data["model_script"]), self.model.resolve())

    def test_explicit_selection_is_never_replaced(self):
        mine = self.dir / "mine.json"
        mine.write_text("{}", encoding="utf-8")
        self.assertEqual(ensure_readiness_draft(self.model, str(mine)), mine.resolve())
        self.assertEqual(mine.read_text(encoding="utf-8"), "{}")

    def test_no_model_creates_nothing(self):
        self.assertIsNone(ensure_readiness_draft(self.dir / "missing.py", ""))
        self.assertEqual([p.name for p in self.dir.glob("*.json")], [])

    def test_existing_approved_draft_is_kept_and_nothing_is_approved_here(self):
        first = ensure_readiness_draft(self.model, "")
        data = json.loads(first.read_text(encoding="utf-8"))
        data["checks"][READINESS_CHECK_KEYS[0]] = True
        first.write_text(json.dumps(data), encoding="utf-8")
        again = ensure_readiness_draft(self.model, "")
        self.assertEqual(again, first)
        kept = json.loads(first.read_text(encoding="utf-8"))
        self.assertTrue(kept["checks"][READINESS_CHECK_KEYS[0]])
        self.assertFalse(kept["approved_for_nltha"])

    def test_blockers_are_listed_for_the_auto_draft(self):
        path = ensure_readiness_draft(self.model, "")
        diagnosis = diagnose_nonlinear_readiness(
            {"model_script": str(self.model), "model_readiness_json": str(path)})
        codes = {b["code"] for b in diagnosis["blockers"]}
        self.assertFalse(diagnosis["ready"])
        self.assertIn("not_approved", codes)
        self.assertIn("material_file_missing", codes)


if __name__ == "__main__":
    unittest.main()
