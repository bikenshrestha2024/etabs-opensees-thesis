"""Test private literature hash audit without exposing or uploading PDF content."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "LITERATURE" / "tools" / "audit_private_pdf_uploads.py"
spec = importlib.util.spec_from_file_location("audit_private_pdf_uploads", SOURCE)
pdf_audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pdf_audit)


class LiteraturePdfAuditTests(unittest.TestCase):
    def test_duplicate_hash_groups_and_non_destructive_behavior(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "PRIVATE_PDFS"
            root.mkdir()
            a = root / "first.pdf"
            b = root / "second.pdf"
            c = root / "not_a_pdf.txt"
            a.write_bytes(b"%PDF-1.7\nsynthetic")
            b.write_bytes(a.read_bytes())
            c.write_bytes(b"%PDF-1.7\nsynthetic")
            report = pdf_audit.inventory(root)
            self.assertEqual(report["file_count"], 2)
            self.assertEqual(len(report["duplicate_sha256_groups"]), 1)
            self.assertEqual(set(report["duplicate_sha256_groups"][0]["filenames"]),
                             {"first.pdf", "second.pdf"})
            self.assertTrue(all(record["is_pdf_signature"] for record in report["files"]))
            target = Path(td) / "PRIVATE_AUDIT" / "inventory.json"
            pdf_audit.save_private_json(report, target)
            self.assertTrue(target.is_file())
            self.assertEqual(json.loads(target.read_text())["file_count"], 2)
            self.assertEqual(a.read_bytes(), b"%PDF-1.7\nsynthetic")
            self.assertEqual(b.read_bytes(), a.read_bytes())

    def test_non_pdf_signature_is_explicitly_flagged(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "fake.pdf").write_bytes(b"not a real PDF")
            report = pdf_audit.inventory(root)
            self.assertEqual(report["file_count"], 1)
            self.assertFalse(report["files"][0]["is_pdf_signature"])

    def test_manifest_cannot_replace_a_source_or_hard_link_alias(self):
        with tempfile.TemporaryDirectory() as td:
            directory = Path(td)
            root = directory / "private_sources"
            root.mkdir()
            source = root / "original.PDF"
            original = b"%PDF-1.7\nsynthetic"
            source.write_bytes(original)
            report = pdf_audit.inventory(root)
            with self.assertRaisesRegex(ValueError, "overwrite input"):
                pdf_audit.save_private_json(report, source)
            self.assertEqual(source.read_bytes(), original)

            alias = directory / "audit.json"
            alias.hardlink_to(source)
            with self.assertRaisesRegex(ValueError, "overwrite input"):
                pdf_audit.save_private_json(report, alias)
            self.assertEqual(alias.read_bytes(), original)

    def test_signature_size_and_digest_share_one_open_file(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = root / "nested" / "source.PDF"
            source.parent.mkdir()
            payload = b"%PDF-1.7\n" + b"fixture" * 180_000
            source.write_bytes(payload)
            opened = []
            original_open = Path.open

            def track_open(path, *args, **kwargs):
                if path == source:
                    opened.append(path)
                return original_open(path, *args, **kwargs)

            with patch.object(Path, "open", track_open):
                [record] = pdf_audit.inventory(root)["files"]
            self.assertEqual(opened, [source])
            self.assertEqual(record["relative_filename"], "nested/source.PDF")
            self.assertEqual(record["byte_size"], len(payload))
            self.assertEqual(record["sha256"], hashlib.sha256(payload).hexdigest())
            self.assertTrue(record["is_pdf_signature"])

    def test_file_change_refuses_to_replace_previous_manifest(self):
        with tempfile.TemporaryDirectory() as td:
            directory = Path(td)
            source = directory / "fixture.pdf"
            source.write_bytes(b"%PDF-1.7\noriginal")
            initial_identity = source.stat()
            source.write_bytes(b"%PDF-1.7\nupdated content has a different size")
            target = directory / "inventory.json"
            target.write_bytes(b'{"prior": true}\n')
            with patch.object(pdf_audit.os, "fstat", return_value=initial_identity):
                with self.assertRaises(SystemExit) as exc:
                    pdf_audit.main([str(directory), "--output", str(target)])
            self.assertEqual(exc.exception.code, 2)
            self.assertEqual(target.read_bytes(), b'{"prior": true}\n')

    def test_path_and_descriptor_ctime_can_differ_on_windows(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = root / "fixture.pdf"
            source.write_bytes(b"%PDF-1.7\nunchanged")
            path_identity = source.lstat()
            descriptor_identity = SimpleNamespace(
                st_dev=path_identity.st_dev, st_ino=path_identity.st_ino,
                st_size=path_identity.st_size, st_mtime_ns=path_identity.st_mtime_ns,
                st_ctime_ns=path_identity.st_ctime_ns + 1,
            )
            with patch.object(pdf_audit.os, "fstat", return_value=descriptor_identity):
                self.assertEqual(pdf_audit.inventory(root)["file_count"], 1)

    def test_pdf_swapped_for_symlink_before_open_is_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            directory = Path(td)
            root = directory / "intake"
            root.mkdir()
            source = root / "fixture.pdf"
            source.write_bytes(b"%PDF-1.7\nselected file")
            outside = directory / "other.pdf"
            outside.write_bytes(b"%PDF-1.7\nseparate fixture")
            link = directory / "replacement"
            try:
                link.symlink_to(outside)
            except OSError as exc:
                self.skipTest(f"Cannot create a test symlink: {exc}")
            original_open = Path.open

            def swap_before_open(path, *args, **kwargs):
                if path == source:
                    link.replace(source)
                return original_open(path, *args, **kwargs)

            with patch.object(Path, "open", swap_before_open):
                with self.assertRaisesRegex(ValueError, "changed|linked"):
                    pdf_audit.inventory(root)


if __name__ == "__main__":
    unittest.main()
