"""Offline tests for canonical 5W1H knowledge-card navigation integrity."""
from __future__ import annotations

import csv
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from tools.audit_knowledge_map import audit_knowledge_cards, main, MANDATORY, CARD_FILE


class KnowledgeMapTests(unittest.TestCase):
    def write_fixture(self, root, rows):
        root = Path(root)
        file = root / CARD_FILE
        file.parent.mkdir(parents=True, exist_ok=True)
        with file.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=MANDATORY)
            writer.writeheader()
            writer.writerows(rows)

    def row(self, **override):
        values = {
            "ID": "TEST", "Title": "Demo", "When": "Before running",
            "Why": "Reduce mistakes", "How": "Verify source and guide",
            "Where_Canonical_Source": "components/model/example.py",
            "Which_Inputs": "Verified inputs",
            "Who_Accountable_Roles": "Engineer and maintainer",
            "Acceptance_Gate": "Not physical acceptance",
            "Guide": "docs/source/example.md", "Priority": "P0",
        }
        values.update(override)
        return values

    def test_valid_source_and_guide_pass_navigation_only(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            for path in ("components/model/example.py", "docs/source/example.md"):
                file = root / path
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text("fixture only", encoding="utf-8")
            self.write_fixture(root, [self.row()])
            result = audit_knowledge_cards(root)
            self.assertEqual(result["status"], "PASS_NAVIGATION_ONLY")
            self.assertEqual(result["cards"], 1)
            self.assertIn("not", result["limitations"].lower())

    def test_missing_guide_and_empty_owner_fail_closed(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self.write_fixture(root, [self.row(Who_Accountable_Roles="")])
            result = audit_knowledge_cards(root)
            self.assertEqual(result["status"], "INVALID")
            self.assertTrue(any("Who_Accountable_Roles" in x for x in result["errors"]))
            self.assertTrue(any("Guide" in x for x in result["errors"]))

    def test_duplicate_ids_and_parent_traversal_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self.write_fixture(root, [self.row(), self.row(Guide="../private.txt")])
            result = audit_knowledge_cards(root)
            self.assertEqual(result["status"], "INVALID")
            self.assertTrue(any("Duplicate" in x for x in result["errors"]))
            self.assertTrue(any("Unsafe" in x for x in result["errors"]))

    def test_missing_empty_and_malformed_registers_use_the_same_report_fields(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            register = root / CARD_FILE
            fields = set(audit_knowledge_cards(Path(__file__).resolve().parents[1]))
            result = audit_knowledge_cards(root)
            self.assertEqual(set(result), fields)
            self.assertEqual(result["status"], "INVALID")

            self.write_fixture(root, [])
            self.assertEqual(audit_knowledge_cards(root)["status"], "INVALID")
            with register.open("a", encoding="utf-8") as handle:
                handle.write('"unclosed')
            result = audit_knowledge_cards(root)
            self.assertEqual(set(result), fields)
            self.assertTrue(any("Malformed" in error for error in result["errors"]))

    def test_reject_ambiguous_columns_and_nonportable_source_path(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self.write_fixture(root, [self.row(Guide="C:guide.md")])
            register = root / CARD_FILE
            header, row = register.read_text(encoding="utf-8").splitlines()
            register.write_text(f"{header},ID\n{row},SECOND\n", encoding="utf-8")
            errors = audit_knowledge_cards(root)["errors"]
            self.assertTrue(any("Duplicate CSV" in error for error in errors))
            self.assertTrue(any("Unsafe Guide" in error for error in errors))

    def test_json_report_matches_stdout_and_protects_input_files(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self.write_fixture(root, [self.row()])
            source = root / "components/model/example.py"
            guide = root / "docs/source/example.md"
            for path in (source, guide):
                path.parent.mkdir(parents=True)
                path.write_text("fixture only", encoding="utf-8")
            report = root / "audit/knowledge-map.json"
            with redirect_stdout(io.StringIO()) as stdout:
                self.assertEqual(main(["--root", str(root), "--json-out", str(report)]), 0)
            self.assertEqual(json.loads(stdout.getvalue()), json.loads(report.read_bytes()))
            for path in (root / CARD_FILE, source, guide):
                with self.subTest(path=path):
                    original = path.read_bytes()
                    with redirect_stderr(io.StringIO()) as stderr, self.assertRaises(SystemExit) as exc:
                        main(["--root", str(root), "--json-out", str(path)])
                    self.assertEqual(exc.exception.code, 2)
                    self.assertIn("overwrite input", stderr.getvalue())
                    self.assertEqual(path.read_bytes(), original)

            with (root / CARD_FILE).open("a", encoding="utf-8") as handle:
                handle.write('"unclosed')
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exc:
                main(["--root", str(root), "--json-out", str(source)])
            self.assertEqual(exc.exception.code, 2)
            self.assertEqual(source.read_text(encoding="utf-8"), "fixture only")
            with redirect_stdout(io.StringIO()) as stdout:
                self.assertEqual(main(["--root", str(root), "--json-out", str(report)]), 1)
            invalid = json.loads(report.read_bytes())
            self.assertEqual(invalid, json.loads(stdout.getvalue()))
            self.assertEqual(invalid["status"], "INVALID")


if __name__ == "__main__":
    unittest.main()
