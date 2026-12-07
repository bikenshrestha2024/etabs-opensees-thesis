"""Source-aware preflight performance and correctness regressions."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from components.inputs import lfs_workbook_recovery as recovery


class WorkbookPreflightHashTests(unittest.TestCase):
    def test_edb_hashed_once_for_four_optional_roles(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            edb = root / "source.EDB"
            edb.write_bytes(b"original-thesis-model")
            runtime = root / "runtime"
            runtime.mkdir()
            output = root / "output"
            output.mkdir()
            authentic = recovery.digest
            readings = []

            def counted_digest(path):
                readings.append(Path(path).resolve())
                return authentic(path)

            with patch.object(recovery, "digest", side_effect=counted_digest):
                result = recovery.audit_optional_gui_workbooks(
                    runtime, output, edb)
            self.assertEqual(readings.count(edb.resolve()), 1)
            self.assertEqual(result["conversion_blocked"], False)
            self.assertEqual(
                set(result["roles"]),
                {"etabs_full_table", "etabs_assignment",
                 "nbc_calculator", "slab_load_path"})
            self.assertEqual(len(readings), 1)
            self.assertEqual(edb.read_bytes(), b"original-thesis-model")

    def test_registered_sources_remain_digest_verified(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            edb = root / "test.EDB"
            edb.write_bytes(b"source")
            runtime = root / "runtime"
            runtime.mkdir()
            output = root / "output"
            output.mkdir()
            workbook = root / "source.xlsx"
            workbook.write_bytes(b"original-data")
            registry = {
                "source_edb_sha256": recovery.digest(edb),
                "sources": {
                    "etabs_full_table": {
                        "path": str(workbook),
                        "sha256": recovery.digest(workbook)
                    }
                }
            }
            (output / "project_sources.private.json").write_text(
                json.dumps(registry), encoding="utf-8")
            good = recovery.audit_optional_gui_workbooks(
                runtime, output, edb)
            self.assertEqual(
                good["roles"]["etabs_full_table"]["status"],
                "SHA256_VERIFIED")
            workbook.write_bytes(b"tampered")
            bad = recovery.audit_optional_gui_workbooks(
                runtime, output, edb)
            self.assertEqual(
                bad["roles"]["etabs_full_table"]["status"],
                "SHA256_MISMATCH_NOT_ACCEPTED")

    def test_nested_selection_uses_the_owning_manifest_and_refuses_old_registry_fallback(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            edb = root / "source.EDB"
            edb.write_bytes(b"project source")
            workbook = root / "source.xlsx"
            workbook.write_bytes(b"registered bytes")
            export = root / "export"
            manifest_dir = export / "01_ETABS_EXPORT/00_MANIFEST"
            manifest_dir.mkdir(parents=True)
            nested = export / "03_ESM/RUNS/ULS"
            nested.mkdir(parents=True)
            canonical = manifest_dir / "PROJECT_SOURCES.private.json"
            digest = recovery.digest(edb)
            registered = {"source_edb_sha256": digest, "sources": {"etabs_full_table": {
                "path": str(workbook), "sha256": recovery.digest(workbook),
            }}}
            (export / "project_sources.private.json").write_text(json.dumps(registered), encoding="utf-8")
            canonical.write_text(json.dumps({"source_edb_sha256": digest, "sources": {}}), encoding="utf-8")
            name = "Optional_Workbook_Conversion_Audit.json"
            previous = export / name
            previous.write_bytes(b"historical report")

            without_role = recovery.audit_optional_gui_workbooks(root, nested, edb)
            self.assertEqual(without_role["roles"]["etabs_full_table"]["status"], "NOT_REGISTERED_OPTIONAL")
            canonical.write_text(json.dumps(registered), encoding="utf-8")
            verified = recovery.audit_optional_gui_workbooks(root, nested, edb)
            self.assertEqual(verified["roles"]["etabs_full_table"]["status"], "SHA256_VERIFIED")
            self.assertEqual(json.loads((manifest_dir / name).read_text(encoding="utf-8")), verified)
            self.assertEqual(previous.read_bytes(), b"historical report")
            self.assertFalse((nested / name).exists())

    def test_audit_rejects_a_linked_report_without_changing_its_target(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            edb = root / "source.EDB"
            edb.write_bytes(b"project source")
            export = root / "export"
            manifest_dir = export / "01_ETABS_EXPORT/00_MANIFEST"
            manifest_dir.mkdir(parents=True)
            unrelated = root / "unrelated.json"
            unrelated.write_bytes(b"previous evidence")
            try:
                (manifest_dir / "Optional_Workbook_Conversion_Audit.json").symlink_to(unrelated)
            except (OSError, NotImplementedError):
                self.skipTest("File symlinks unavailable")
            with self.assertRaisesRegex(ValueError, "linked"):
                recovery.audit_optional_gui_workbooks(root, export, edb)
            self.assertEqual(unrelated.read_bytes(), b"previous evidence")


if __name__ == "__main__":
    unittest.main()
