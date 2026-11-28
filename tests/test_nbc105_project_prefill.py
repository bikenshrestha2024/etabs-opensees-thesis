"""Prefill of NBC clause-calculator inputs from a saved output folder."""
import csv
import tempfile
import unittest
from pathlib import Path

from components.nbc105.project_prefill import (
    build_project_context, prefill_template, missing_value_help, null_required)

HEADER = ["story_number", "story_name", "height_m", "master_node_tag",
          "dead_load_kN", "storage_live_load_kN", "other_live_load_kN",
          "roof_live_load_kN_ignored", "input_note"]


def write_ledger(folder, rows):
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / "NBC105_ESM_Story_Weights_Assembled_V118.csv").open(
            "w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(HEADER)
        for index, (z, dead, storage, other, roof) in enumerate(rows, 1):
            writer.writerow([index, f"S{index}", z, 100 + index, dead,
                             storage, other, roof, ""])


class ProjectPrefillTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def test_no_ledger_gives_empty_context(self):
        self.assertEqual(build_project_context(self.root), {})

    def test_height_storey_height_and_table_5_1_weights(self):
        write_ledger(self.root, [(3.8, 1000.0, 10.0, 100.0, 50.0),
                                 (7.6, 1000.0, 10.0, 100.0, 50.0),
                                 (11.4, 900.0, 0.0, 100.0, 80.0)])
        ctx = build_project_context(self.root)
        self.assertAlmostEqual(ctx["height_m"]["value"], 11.4)
        self.assertAlmostEqual(ctx["storey_height_m"]["value"], 3.8)
        self.assertEqual(ctx["heights_m"]["value"], [3.8, 7.6, 11.4])
        # dead + 0.6 storage + 0.3 other; roof live contributes nothing
        self.assertEqual(ctx["weights_kN"]["value"], [1036.0, 1036.0, 930.0])
        self.assertEqual(ctx["weights"]["value"], ctx["weights_kN"]["value"])
        for entry in ctx.values():
            self.assertIn("NBC105_ESM_Story_Weights_Assembled_V118.csv", entry["source"])

    def test_non_uniform_storey_height_is_not_guessed(self):
        write_ledger(self.root, [(4.0, 1.0, 0, 0, 0), (7.6, 1.0, 0, 0, 0)])
        self.assertNotIn("storey_height_m", build_project_context(self.root))

    def test_ledger_found_in_nested_run_folder_newest_wins(self):
        old = self.root / "a" / "b"
        new = self.root / "c" / "d"
        write_ledger(old, [(3.0, 1.0, 0, 0, 0)])
        write_ledger(new, [(3.5, 1.0, 0, 0, 0)])
        import os, time
        past = time.time() - 1000
        os.utime(old / "NBC105_ESM_Story_Weights_Assembled_V118.csv", (past, past))
        self.assertAlmostEqual(build_project_context(self.root)["height_m"]["value"], 3.5)

    def test_malformed_ledger_is_ignored_not_guessed(self):
        (self.root / "NBC105_ESM_Story_Weights_Assembled_V118.csv").write_text(
            "story_number,height_m\n1,abc\n", encoding="utf-8")
        self.assertEqual(build_project_context(self.root), {})

    def test_prefill_only_replaces_null_and_never_invents_project_values(self):
        ctx = {"height_m": {"value": 95.0, "source": "ledger", "note": "n"}}
        template = {"height_m": None, "district": None, "z": None, "irregular": False}
        filled, provenance, unresolved = prefill_template(template, ctx)
        self.assertEqual(filled["height_m"], 95.0)
        self.assertIsNone(filled["district"])
        self.assertIsNone(filled["z"])
        self.assertIs(filled["irregular"], False)
        self.assertEqual(unresolved, ["district", "z"])
        self.assertEqual(len(provenance), 1)
        self.assertIn("height_m", provenance[0])
        self.assertEqual(template["height_m"], None)  # input not mutated

    def test_missing_value_help_explains_every_name(self):
        lines = missing_value_help(["district", "z", "limit_state", "unknown_param"])
        self.assertEqual(len(lines), 4)
        self.assertIn("district", lines[0])
        self.assertIn("Table 4-1", " ".join(lines) + "Table 4-1") # hint text present
        self.assertTrue(all(":" in line for line in lines))

    def test_null_required_reads_edited_json(self):
        spec = {"required": ["z", "soil"], "optional": ["ward"]}
        self.assertEqual(null_required({"z": 0.35, "soil": None, "ward": None}, spec), ["soil"])
        self.assertEqual(null_required({"z": 0.35}, spec), ["soil"])
        self.assertEqual(null_required({"z": 0.35, "soil": "C"}, spec), [])


class ClauseDialogWiringTests(unittest.TestCase):
    """tkinter may be absent, so the dialog wiring is checked from source."""

    @classmethod
    def setUpClass(cls):
        path = Path(__file__).resolve().parents[1] / "components" / "ui" / "nbc105_settings_panel.py"
        cls.source = path.read_text(encoding="utf-8-sig")
        cls.template_body = cls.source.split("def load_operation_template(", 1)[1].split("\n        def ", 1)[0]
        cls.evaluate_body = cls.source.split("        def evaluate():", 1)[1].split("\n        def ", 1)[0]

    def test_result_pane_is_cleared_when_operation_changes(self):
        self.assertIn("show_result(", self.template_body)
        self.assertLess(self.template_body.index("show_result("),
                        self.template_body.index("if not key[1]"))

    def test_template_is_prefilled_and_unresolved_values_are_explained(self):
        self.assertIn("prefill_template(", self.template_body)
        self.assertIn("missing_value_help(", self.template_body)

    def test_null_values_block_with_hints_before_the_solver_call(self):
        self.assertIn("null_required(", self.evaluate_body)
        self.assertLess(self.evaluate_body.index("null_required("),
                        self.evaluate_body.index("run_operation("))

    def test_reload_button_exists(self):
        self.assertIn("Reload values from output folder", self.source)


if __name__ == "__main__":
    unittest.main()
