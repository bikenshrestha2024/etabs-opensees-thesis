"""Repository-layout inventory regression tests (stdlib; no ETABS required)."""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from tools.audit_repository_layout import audit, main


class LayoutAuditTests(unittest.TestCase):
    def test_layout_report_can_publish_escaped_tracked_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            try:
                name = os.fsdecode(b"note_\xff.md")
                (root / name).touch()
            except (OSError, UnicodeError):
                self.skipTest("Filesystem cannot create the escaped filename fixture")
            subprocess.run(["git", "-C", str(root), "add", "--", name], check=True)
            summary = root / "layout.json"
            argv = ["audit_repository_layout.py", "--root", str(root), "--output", str(summary)]
            with patch("sys.argv", argv):
                main()
            paths = [row["path"] for row in json.loads(summary.read_bytes())["root_files"]]
            self.assertEqual(paths, [name])

    def test_failed_layout_report_replacement_preserves_previous_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            summary = root / "reports" / "layout.json"
            args = ["--root", str(root), "--output", str(summary)]
            with patch("sys.argv", ["audit_repository_layout.py", *args]):
                self.assertIsNone(main())
            previous = summary.read_bytes()
            (root / "README.md").write_text("new indexed file", encoding="utf-8")
            subprocess.run(["git", "-C", str(root), "add", "README.md"], check=True)

            with patch("components.inputs.output_contract.os.replace",
                       side_effect=OSError("simulated publication failure")):
                with self.assertRaisesRegex(OSError, "publication failure"):
                    with patch("sys.argv", ["audit_repository_layout.py", *args]):
                        main()
            self.assertEqual(summary.read_bytes(), previous)
            self.assertEqual(list(summary.parent.iterdir()), [summary])
            with patch("sys.argv", ["audit_repository_layout.py", *args]):
                self.assertIsNone(main())
            self.assertEqual(json.loads(summary.read_bytes())["total_tracked_files"], 1)

    def test_layout_report_refuses_a_linked_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            prior = root / "previous.json"
            prior.write_bytes(b'{"earlier": true}')
            alias = root / "alias.json"
            try:
                alias.symlink_to(prior)
            except (OSError, NotImplementedError):
                self.skipTest("Symlink creation unavailable")
            argv = ["audit_repository_layout.py", "--root", str(root), "--output", str(alias)]
            with patch("sys.argv", argv), self.assertRaisesRegex(ValueError, "linked path"):
                main()
            self.assertTrue(alias.is_symlink())
            self.assertEqual(prior.read_bytes(), b'{"earlier": true}')

    def test_rejects_tracked_symlink_without_reading_external_content(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "repo"
            external = Path(tmp) / "private.txt"
            root.mkdir()
            external.write_text("SECRET OUTSIDE CHECKOUT", encoding="utf-8")
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            link = root / "external.txt"
            try:
                link.symlink_to(external)
            except (OSError, NotImplementedError):
                self.skipTest("Symlink creation unavailable")
            (root / "OLD_NOTE.md").write_text("history", encoding="utf-8")
            subprocess.run(["git", "-C", str(root), "add", "."], check=True)
            report = audit(root)
            self.assertIn("external.txt", report["skipped_text_files"])
            note = next(x for x in report["root_files"] if x["path"] == "OLD_NOTE.md")
            self.assertEqual(note["relocation_status"], "HOLD_REVIEW_REQUIRED")
            self.assertEqual(external.read_text(), "SECRET OUTSIDE CHECKOUT")

    def test_malformed_tracked_utf8_blocks_relocation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            (root / "BROKEN.md").write_bytes(bytes((0xff, 0xfe)))
            (root / "OLD_NOTE.md").write_text("history", encoding="utf-8")
            subprocess.run(["git", "-C", str(root), "add", "."], check=True)
            report = audit(root)
            self.assertIn("BROKEN.md", report["skipped_text_files"])
            note = next(x for x in report["root_files"] if x["path"] == "OLD_NOTE.md")
            self.assertEqual(note["relocation_status"], "HOLD_REVIEW_REQUIRED")

    def test_inventory_is_read_only_and_blocks_referenced_documents(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            (root / "01_MAIN.py").write_text("print('one')\n", encoding="utf-8")
            (root / "01_OLD.py").write_text("print('two')\n", encoding="utf-8")
            (root / "OLD_NOTE.md").write_text("history\n", encoding="utf-8")
            (root / "README.md").write_text("See OLD_NOTE.md\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(root), "add", "."], check=True)
            before = {p.name: p.read_bytes() for p in root.iterdir() if p.is_file()}
            report = audit(root)
            after = {p.name: p.read_bytes() for p in root.iterdir() if p.is_file()}
            self.assertEqual(before, after)
            self.assertFalse(report["source_changes_performed"])
            self.assertEqual(report["total_tracked_files"], 4)
            self.assertIn("01", report["duplicate_numbered_prefixes"])
            note = next(x for x in report["root_files"] if x["path"] == "OLD_NOTE.md")
            self.assertEqual(note["relocation_status"], "HOLD_REVIEW_REQUIRED")
            self.assertEqual(note["reference_files"], ["README.md"])
            self.assertEqual(next(x for x in report["root_files"]
                                  if x["path"] == "01_MAIN.py")["relocation_status"],
                             "PINNED")


if __name__ == "__main__":
    unittest.main()
