"""Non-native regression tests for nondestructive Windows output auditing."""
import tempfile
import unittest
import json
import os
import subprocess
import sys
from pathlib import Path

from tools.audit_output_storage import scan_output, write_report


class OutputStorageAuditTests(unittest.TestCase):
    def test_linked_names_do_not_count_as_independent_copies(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            original = root / "result.json"
            original.write_bytes(b"same result")
            os.link(original, root / "linked-result.json")
            (root / "independent-result.json").write_bytes(original.read_bytes())
            report = scan_output(root)
            group, = report["exact_duplicate_groups"]
            self.assertEqual(group["repeat_count"], 3)
            self.assertEqual(group["distinct_file_count"], 2)
            self.assertEqual(group["independent_duplicate_bytes"], original.stat().st_size)
            self.assertEqual(report["exact_duplicate_independent_bytes"], original.stat().st_size)

    def test_gravity_compaction_plan_preserves_hardlinks_and_unique_runs(self):
        from tools.compact_gravity_storage import plan_compaction

        with tempfile.TemporaryDirectory() as td:
            gravity = Path(td) / "02_GRAVITY"
            runs = gravity / "RUNS"
            runs.mkdir(parents=True)
            original = runs / "solver.json"
            original.write_bytes(b"same result" * 1000)
            os.link(original, runs / "linked-result.json")
            replica = runs / "independent-result.json"
            replica.write_bytes(original.read_bytes())
            (runs / "another-run.json").write_bytes(b"distinct result")
            before = {p: p.read_bytes() for p in runs.iterdir()}
            planned = plan_compaction(gravity)
            self.assertEqual([item["path"] for item in planned], ["RUNS/independent-result.json"])
            self.assertEqual({p: p.read_bytes() for p in runs.iterdir()}, before)
            os.link(replica, Path(td) / "outside-result.json")
            self.assertEqual(plan_compaction(gravity), [])

    def test_gravity_compaction_counts_a_separate_in_scope_link_set_once(self):
        from tools.compact_gravity_storage import plan_compaction

        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "02_GRAVITY"
            owner = root / "RUNS" / "model" / "02_RESULTS"
            owner.mkdir(parents=True)
            primary = owner / "result.csv"
            primary.write_bytes(b"same result" * 1000)
            retired = owner.parent / "review.csv"
            retired.write_bytes(primary.read_bytes())
            os.link(retired, owner.parent / "review-copy.csv")
            candidate, = plan_compaction(root)
            self.assertEqual(candidate["link_count"], 2)
            self.assertTrue(os.path.samefile(retired, root / candidate["path"]))

    @unittest.skipUnless(os.name == "nt", "NTFS compression requires Windows")
    def test_gravity_compaction_preserves_the_file_identity(self):
        from tools.compact_gravity_storage import _NtfsCompression, plan_compaction

        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "02_GRAVITY"
            runs = root / "RUNS"
            runs.mkdir(parents=True)
            first = runs / "a.json"
            repeated = runs / "b.json"
            contents = b'{"values":[' + b'0,' * 131072 + b'0]}'
            first.write_bytes(contents)
            repeated.write_bytes(contents)
            before = repeated.stat()
            try:
                compressor = _NtfsCompression(root)
            except OSError as exc:
                self.skipTest(str(exc))
            candidate, = plan_compaction(root)
            self.assertGreater(compressor.compact(repeated, candidate), 0)
            self.assertEqual(repeated.stat().st_ino, before.st_ino)
            self.assertEqual(repeated.stat().st_mtime_ns, before.st_mtime_ns)
            self.assertEqual(repeated.read_bytes(), contents)
            self.assertEqual(first.read_bytes(), contents)
            self.assertEqual(plan_compaction(root), [])

    def test_direct_script_writes_report_without_pythonpath(self):
        script = Path(__file__).resolve().parents[1] / "tools" / "audit_output_storage.py"
        with tempfile.TemporaryDirectory() as td:
            folder = Path(td)
            root = folder / "case"
            root.mkdir()
            (root / "Gravity_Result.json").write_text("{}", encoding="utf-8")
            destination = folder / "audit"
            result = subprocess.run(
                [sys.executable, "-E", str(script), "--root", str(root),
                 "--out", str(destination), "--no-hash", "--validate-files"],
                cwd=folder, capture_output=True, text=True, timeout=15,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue((destination / "JSON" / "DISK_AUDIT.json").is_file())
            result = subprocess.run(
                [sys.executable, "-E", str(script), "--root", str(root), "--no-hash"],
                cwd=folder, capture_output=True, text=True, timeout=15,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            runs = root / "09_SOFTWARE_DIAGNOSTICS" / "DISK_AUDITS" / "RUNS"
            self.assertEqual(len(list(runs.glob("*/JSON/DISK_AUDIT.json"))), 1)

    def test_exact_bytes_only_and_never_change_sources(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "project"
            root.mkdir()
            (root / "02_GRAVITY").mkdir()
            (root / "OpenSees_Analysis_Results").mkdir()
            a = root / "02_GRAVITY" / "same.txt"
            b = root / "OpenSees_Analysis_Results" / "duplicate.txt"
            c = root / "02_GRAVITY" / "different.txt"
            a.write_bytes(b"same source evidence")
            b.write_bytes(b"same source evidence")
            c.write_bytes(b"another solver case")
            before = {p: p.read_bytes() for p in (a, b, c)}
            audit = scan_output(root)
            self.assertEqual(audit["total_files"], 3)
            self.assertEqual(audit["total_bytes"],
                             sum(len(x) for x in before.values()))
            self.assertEqual(len(audit["exact_duplicate_groups"]), 1)
            group = audit["exact_duplicate_groups"][0]
            self.assertEqual(group["repeat_count"], 2)
            self.assertEqual(group["redundant_bytes"], len(before[a]))
            self.assertTrue(group["review_only"])
            dest = Path(td) / "disk_report"
            write_report(audit, dest)
            self.assertTrue((dest / "REPORT" / "READ_FIRST.md").is_file())
            self.assertTrue((dest / "JSON" / "DISK_AUDIT.json").is_file())
            self.assertTrue((dest / "CSV" / "EXACT_DUPLICATES.csv").is_file())
            with self.assertRaises(FileExistsError):
                write_report(audit, dest)
            self.assertEqual(before, {p: p.read_bytes() for p in before})

    def test_cli_default_uses_canonical_diagnostics_per_run(self):
        from tools.audit_output_storage import main
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)/"case"
            root.mkdir()
            (root/"Gravity_Result.json").write_text("{}")
            self.assertEqual(main(["--root",str(root),"--no-hash"]),0)
            runs=root/"09_SOFTWARE_DIAGNOSTICS"/"DISK_AUDITS"/"RUNS"
            results=list(runs.glob("*/JSON/DISK_AUDIT.json"))
            self.assertEqual(len(results),1)
            self.assertEqual(len(list(runs.glob("*/CSV/EXACT_DUPLICATES.csv"))),1)
            self.assertEqual(len(list(runs.glob("*/REPORT/READ_FIRST.md"))),1)
            report=json.loads(results[0].read_text())
            self.assertEqual(report["total_files"],1)
            self.assertEqual(report["status"],"DISK_FOOTPRINT_ONLY_NOT_ENGINEERING_EQUIVALENCE")

    def test_linked_source_and_output_roots_are_refused_before_resolution(self):
        with tempfile.TemporaryDirectory() as td:
            base=Path(td)
            original=base/"original"
            original.mkdir()
            (original/"private_result.json").write_text('{"private":true}')
            redirected=base/"linked_root"
            try:
                redirected.symlink_to(original,target_is_directory=True)
            except (OSError,NotImplementedError):
                self.skipTest("Host cannot create a directory symlink")
            with self.assertRaisesRegex(ValueError,"linked disk-audit"):
                scan_output(redirected)
            with self.assertRaisesRegex(ValueError,"linked disk-audit"):
                write_report({"status":"synthetic"},redirected/"new_audit")
            self.assertEqual([p.name for p in original.iterdir()],
                             ["private_result.json"])
            self.assertFalse((original/"new_audit").exists())

    def test_linked_parent_in_report_path_cannot_redirect_outputs(self):
        with tempfile.TemporaryDirectory() as td:
            base=Path(td)
            outside=base/"outside"
            outside.mkdir()
            alias=base/"alias"
            try:
                alias.symlink_to(outside,target_is_directory=True)
            except (OSError,NotImplementedError):
                self.skipTest("Host cannot create a directory symlink")
            with self.assertRaisesRegex(ValueError,"linked disk-audit"):
                write_report({},alias/"08_AUDIT")
            self.assertEqual(list(outside.iterdir()),[])

    def test_full_inventory_and_format_checks_are_read_only(self):
        from zipfile import ZipFile
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            for i in range(55):
                (root/f"{i}.json").write_text('{"ok":true}',encoding="utf-8")
            (root/"broken.json").write_text("{",encoding="utf-8")
            (root/"bad.png").write_bytes(b"not a png")
            with ZipFile(root/"valid.zip","w") as archive:
                archive.writestr("report.txt","test")
            before={p.name:p.read_bytes() for p in root.iterdir()}
            result=scan_output(root,include_entries=True,validate_files=True)
            self.assertEqual(len(result["files"]),58)
            self.assertEqual(len(result["largest_files"]),50)
            self.assertEqual(result["format_check_counts"]["JSON_PARSED"],55)
            self.assertEqual(result["format_check_counts"]["FORMAT_CHECK_FAILED"],2)
            self.assertEqual(result["format_check_counts"]["ZIP_CRC_CHECKED"],1)
            self.assertEqual(len(result["exact_duplicate_groups"]),1)
            self.assertEqual(before,{p.name:p.read_bytes() for p in root.iterdir()})

    def test_archive_and_workbook_caches_are_inspected_without_recalculation(self):
        from io import BytesIO
        from zipfile import ZipFile
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)/"source"
            root.mkdir()
            book=BytesIO()
            ns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"
            with ZipFile(book,"w") as z:
                z.writestr("xl/workbook.xml",f'<workbook xmlns="{ns}"/>')
                z.writestr("xl/worksheets/sheet1.xml",
                           f'<worksheet xmlns="{ns}"><sheetData><row>'
                           '<c r="A1"><f>1+1</f><v/></c>'
                           '<c r="B1"><f>0</f><v>0</v></c>'
                           '<c r="C1" t="e"><f>1/0</f><v>#DIV/0!</v></c>'
                           '</row></sheetData></worksheet>')
            (root/"source.xlsx").write_bytes(book.getvalue())
            with ZipFile(root/"evidence.zip","w") as z:
                z.writestr("report.xlsx",book.getvalue())
                z.writestr("bad.json","{")
                z.writestr("nested.zip",b"not inspected")
            before={p.name:p.read_bytes() for p in root.iterdir()}
            result=scan_output(root,include_entries=True,validate_files=True)
            self.assertEqual(result["excel_formula_cache_inventory"],{
                "workbook_instances":2,"formula_cells":6,
                "missing_cached_formula_values":2,"cached_formula_errors":2})
            self.assertEqual(result["file_evidence_review_required_count"],3)
            self.assertEqual(result["embedded_format_check_counts"]["FORMAT_CHECK_FAILED"],1)
            self.assertEqual(len(result["scan_errors"]),1)
            self.assertEqual(before,{p.name:p.read_bytes() for p in root.iterdir()})
            write_report(result,Path(td)/"report")

    def test_known_archive_manifests_verify_actual_members_and_aliases(self):
        import hashlib
        from zipfile import ZipFile
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            digest=hashlib.sha256(b"{}").hexdigest()
            with ZipFile(root/"mesh.zip","w") as z:
                z.writestr("MESH_04/result.json","{}")
                z.writestr("MESH_04/ZIP_SHA256_MANIFEST.json",json.dumps({
                    "files":{"result.json":digest,"missing.json":digest}}))
            with ZipFile(root/"review.zip","w") as z:
                z.writestr("result.json","{}")
                z.writestr("REVIEW_MANIFEST.json",json.dumps({
                    "collected":[{"path":"result.json","bytes":2,"sha256":digest}],
                    "duplicates":[{"path":"alias.json","same_content_as":"result.json","bytes":2,"sha256":digest}]}))
            for name,key in (("EVIDENCE_MANIFEST.json","archive_path"),
                             ("ESM_Export_Manifest.json","snapshot_path")):
                with ZipFile(root/(name+".zip"),"w") as z:
                    z.writestr("result.json","{}")
                    z.writestr(name,json.dumps({"files":[{key:"result.json","sha256":digest,"bytes":2}]}))
            audit=scan_output(root,include_entries=True,validate_files=True)
            self.assertEqual(audit["archive_manifest_inventory"],{
                "manifests":4,"matched":4,"alias_matched":1,"failed":1})
            self.assertEqual(audit["file_evidence_review_required_count"],1)

    def test_no_hash_does_not_infer_duplicate_from_equal_size(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "a.txt").write_bytes(b"aaaa")
            (root / "b.txt").write_bytes(b"bbbb")
            audit = scan_output(root, hash_duplicates=False)
            self.assertEqual(audit["exact_duplicate_groups"], [])
            self.assertEqual(audit["total_bytes"], 8)
            self.assertFalse(audit["hash_duplicates"])


if __name__ == "__main__":
    unittest.main()
