"""Focused fixture tests for root launcher numbering; no solver execution."""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import audit_active_repository as audit


class RootNumberingTests(unittest.TestCase):
    def test_root_numbering_reports_conflicts_gaps_and_unregistered_files(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name in ("01_MAIN_GUI.py", "01.py", "03_CUSTOM.py",
                         "3_other.py", "04bad.py", "100_TOOL.py"):
                (root / name).write_text("pass\n", encoding="utf-8")
            (root / "archive").mkdir()
            (root / "archive/02_ARCHIVE.py").write_text("pass\n", encoding="utf-8")
            with patch.object(audit, "CANONICAL", {1: "01_MAIN_GUI.py", 3: "03_CUSTOM.py"}):
                report = audit.inventory(root)["root_numbering"]
            self.assertEqual(report["numbered_file_count"], 6)
            self.assertEqual(report["duplicate_prefixes"], {
                "01": ["01.py", "01_MAIN_GUI.py"],
                "03": ["03_CUSTOM.py", "3_other.py"],
            })
            self.assertEqual(report["missing_prefixes"], ["02"])
            self.assertEqual(report["invalid_filenames"], ["01.py", "04bad.py", "100_TOOL.py", "3_other.py"])
            self.assertEqual(report["unregistered_root_files"], ["01.py", "04bad.py", "100_TOOL.py", "3_other.py"])
            self.assertEqual(report["status"], "VIOLATIONS")

    def test_contiguous_registered_root_is_clean_and_strict_cli_accepts_it(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            canonical = {1: "01_MAIN_GUI.py", 2: "02_INPUT_READINESS.py"}
            for name in canonical.values():
                (root / name).write_text("pass\n", encoding="utf-8")
            with patch.object(audit, "CANONICAL", canonical):
                clean = audit.inventory(root)
                (root / "01.py").write_text("pass\n", encoding="utf-8")
                dirty = audit.inventory(root)
            self.assertEqual(clean["root_numbering"]["status"], "CLEAN")
            self.assertEqual(dirty["root_numbering"]["status"], "VIOLATIONS")
            path = root / "report.json"
            for report, expected in ((clean, 0), (dirty, 2)):
                with patch.object(audit, "inventory", return_value=report), contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(audit.main(["--output", str(path), "--strict-numbering"]), expected)
                self.assertEqual(json.loads(path.read_text())["root_numbering"], report["root_numbering"])

    def test_case_insensitive_collisions_and_missing_registry_paths(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name in ("01_MAIN_GUI.py", "01_main_gui.PY"):
                (root / name).write_text("pass\n", encoding="utf-8")
            if len(list(root.iterdir())) != 2:
                self.skipTest("case-insensitive filesystem cannot represent both paths")
            with patch.object(audit, "CANONICAL", {1: "01_MAIN_GUI.py", 2: "02_INPUT_READINESS.py"}):
                report = audit.inventory(root)["root_numbering"]
            self.assertEqual(report["case_insensitive_collisions"], [["01_MAIN_GUI.py", "01_main_gui.PY"]])
            self.assertEqual(report["missing_registered_files"], ["02_INPUT_READINESS.py"])
            self.assertEqual(report["status"], "VIOLATIONS")
