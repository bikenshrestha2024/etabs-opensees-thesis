"""Component README links must reflect actual current code, not V134 snapshots.

[REF docs/architecture/ACTIVE_MODULE_INTEGRATION_AUDIT_20261122.md]
"""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.audit_component_readmes import audit, main


class ComponentReadmeCatalogTests(unittest.TestCase):
    def test_catalog_can_publish_escaped_filesystem_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "components" / "gravity"
            folder.mkdir(parents=True)
            try:
                name = os.fsdecode(b"case_\xff.py")
                (folder / name).touch()
            except (OSError, UnicodeError):
                self.skipTest("Filesystem cannot create the escaped filename fixture")
            summary = root / "catalog.json"
            result = main(["--root", str(root), "--output", str(summary), "--check"])
            self.assertEqual(result, 2)
            self.assertEqual(json.loads(summary.read_text(encoding="utf-8"))
                             ["issues"][0]["missing_links"], [name])

    def test_failed_publication_preserves_prior_catalog_and_check_reports_issues(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "components" / "gravity"
            folder.mkdir(parents=True)
            source = folder / "case.py"
            source.touch()
            readme = folder / "README.md"
            readme.write_text("[case.py](case.py)\n", encoding="utf-8")
            summary = root / "reports" / "catalog.json"
            args = ["--root", str(root), "--output", str(summary), "--check"]
            self.assertEqual(main(args), 0)
            previous = summary.read_bytes()
            readme.write_text("# Gravity\n", encoding="utf-8")
            with patch("components.inputs.output_contract.os.replace",
                       side_effect=OSError("simulated publication failure")):
                with self.assertRaisesRegex(OSError, "publication failure"):
                    main(args)
            self.assertEqual(summary.read_bytes(), previous)
            self.assertEqual(list(summary.parent.iterdir()), [summary])
            self.assertEqual(main(args), 2)
            catalog = json.loads(summary.read_bytes())
            self.assertEqual(catalog["issues"][0]["missing_links"], [source.name])

    def test_catalog_refuses_a_linked_output_parent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "components").mkdir()
            previous = root / "published"
            previous.mkdir()
            alias = root / "alias"
            try:
                alias.symlink_to(previous, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("Symlink creation unavailable")
            with self.assertRaisesRegex(ValueError, "linked path"):
                main(["--root", str(root), "--output", str(alias / "catalog.json")])
            self.assertEqual(list(previous.iterdir()), [])

    def test_missing_and_stale_module_links_fail_closed_without_rewriting(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            folder=root/"components"/"gravity";folder.mkdir(parents=True)
            (folder/"new_case.py").write_text("pass\n")
            readme=folder/"README.md"
            readme.write_text("# Gravity\n[old.py](old.py)\n")
            found=audit(root)
            self.assertEqual(found["packaging_status"],"INCOMPLETE")
            self.assertEqual(found["issues"][0]["missing_links"],["new_case.py"])
            self.assertEqual(found["issues"][0]["stale_links"],["old.py"])
            self.assertTrue((folder/"new_case.py").exists())
            readme.write_text("# Gravity\n[new_case.py](new_case.py)\n")
            self.assertEqual(audit(root)["packaging_status"],"CURRENT")

    def test_all_live_component_folders_have_current_module_catalog(self):
        repo=Path(__file__).resolve().parents[1]
        result=audit(repo)
        self.assertEqual(result["issues"],[],result["issues"])
        self.assertGreaterEqual(len(result["packages"]),13)
        self.assertTrue(any(x["module"]=="nbc105" for x in result["packages"]))
        self.assertFalse(result["source_files_moved"])


if __name__=="__main__":
    unittest.main()
