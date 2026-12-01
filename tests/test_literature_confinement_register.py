"""The literature/code-minimum confinement register is reproducible and matches hand values."""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("lit_conf_register", ROOT / "tools" / "build_literature_confinement_register.py")
MOD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MOD)


class LiteratureConfinementRegisterTests(unittest.TestCase):
    def test_1100_column_matches_independent_hand_values(self):
        data = MOD.build()
        row = next(r for r in data["columns"] if r["section_key"] == "RC_COLUMN_1100x1100_FIBER")
        self.assertEqual(row["adopted_detailing"]["hoop_spacing_mm"], 100.0)
        self.assertEqual(row["adopted_detailing"]["legs_x"], 5)
        self.assertAlmostEqual(row["mander"]["fcc_mpa"], 36.91657, places=4)
        self.assertAlmostEqual(row["annex_a_checks"]["ash_required_mm2"], 90.0, places=9)
        self.assertFalse(row["annex_a_checks"]["checks"]["rho_between_0.01_and_0.04"])
        self.assertEqual(data["status"], "CODE_MINIMUM_DETAILING_ASSUMED_NOT_PROJECT_VERIFIED")

    def test_committed_register_is_current(self):
        committed = json.loads((ROOT / "docs" / "validation" / "20261201_LITERATURE_CONFINEMENT_REGISTER.json").read_text(encoding="utf-8"))
        self.assertEqual(committed, json.loads(json.dumps(MOD.build())))

    def test_no_project_approval_status_is_forged(self):
        text = json.dumps(MOD.build())
        self.assertNotIn("APPROVED_FROM_ETABS_DRAWINGS", text)


if __name__ == "__main__":
    unittest.main()
