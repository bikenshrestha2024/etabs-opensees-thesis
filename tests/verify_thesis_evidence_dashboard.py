"""Fail-closed thesis evidence dashboard tests, with optional Matplotlib checks."""
import csv
import hashlib
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch
from components.validation.thesis_evidence_dashboard import STAGES, audit, main, save_reports

class EvidenceDashboardChecks(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        (self.root/"source.txt").write_text("reproducible source",encoding="utf8")
        self.digest=hashlib.sha256((self.root/"source.txt").read_bytes()).hexdigest()

    def payload(self,n=0):
        return {"stages":{name:{"status":"VERIFIED" if idx<n else "NOT_STARTED",
             "evidence":[{"path":"source.txt","sha256":self.digest}] if idx<n else []}
             for idx,(name,_) in enumerate(STAGES)}}

    def check(self,data):
        return audit(data,manifest_dir=self.root)

    def test_no_evidence_cannot_pass(self):
        p=self.payload()
        p["stages"][STAGES[0][0]]={"status":"VERIFIED","evidence":[]}
        r=self.check(p)
        self.assertFalse(r["stages"][0]["identity_verified"])
        self.assertFalse(r["engineering_accepted"])

    def test_modified_evidence_fails(self):
        p=self.payload(1)
        (self.root/"source.txt").write_text("changed")
        self.assertEqual(self.check(p)["stages"][0]["evaluated_status"],"BLOCKED")

    def test_stage_cannot_skip_predecessor(self):
        p=self.payload()
        p["stages"][STAGES[1][0]]={"status":"VERIFIED",
            "evidence":[{"path":"source.txt","sha256":self.digest}]}
        self.assertIn("Earlier stage",self.check(p)["stages"][1]["issues"])

    def test_all_verified_identity_is_not_code_approval(self):
        r=self.check(self.payload(len(STAGES)))
        self.assertTrue(r["all_stage_identities_verified"])
        self.assertFalse(r["engineering_accepted"])
        save_reports(r,self.root/"out")
        self.assertTrue((self.root/"out"/"Thesis_Evidence_Dashboard.csv").is_file())
        self.assertTrue((self.root/"out"/"Thesis_Evidence_Dashboard.json").is_file())

    def test_nonexistent_or_bad_hash_blocks(self):
        p=self.payload(1)
        p["stages"][STAGES[0][0]]["evidence"]=[{"path":"not-here.csv","sha256":"bad"}]
        r=self.check(p)
        self.assertIn("not found",r["stages"][0]["issues"])
        self.assertEqual(r["stages"][0]["evaluated_status"],"BLOCKED")

    def test_invalid_status_rejected(self):
        p=self.payload()
        p["stages"][STAGES[0][0]]["status"]="CERTIFIED"
        with self.assertRaises(ValueError):
            self.check(p)

    def test_unknown_stage_rejected_even_with_complete_known_stages(self):
        p=self.payload(len(STAGES))
        p["stages"]["11_UNKNOWN"]={"status":"VERIFIED","evidence":[]}
        with self.assertRaisesRegex(ValueError,"Unknown evidence stage"):
            self.check(p)

    def test_invalid_status_types_rejected(self):
        for bad in ([], {}, None, 1, True):
            with self.subTest(bad=bad):
                p=self.payload()
                p["stages"][STAGES[0][0]]["status"]=bad
                with self.assertRaisesRegex(ValueError,"invalid declared status"):
                    self.check(p)

    def test_unknown_stage_evidence_cannot_be_overwritten(self):
        evidence=self.root/"Thesis_Evidence_Dashboard.csv"
        original=b"previous CSV evidence"
        evidence.write_bytes(original)
        payload=self.payload(len(STAGES))
        payload["stages"]["11_UNKNOWN"]={"status":"VERIFIED","evidence":[{
            "path":evidence.name,"sha256":hashlib.sha256(original).hexdigest(),
        }]}
        manifest=self.root/"manifest.json"
        manifest.write_text(json.dumps(payload),encoding="utf-8")
        with self.assertRaisesRegex(ValueError,"Unknown evidence stage"):
            main(["--manifest",str(manifest),"--output-dir",str(self.root)])
        self.assertEqual(evidence.read_bytes(),original)
        self.assertFalse((self.root/"Thesis_Evidence_Dashboard.json").exists())

    def test_dashboard_cannot_replace_manifest(self):
        manifest=self.root/"Thesis_Evidence_Dashboard.json"
        original=json.dumps(self.payload()).encode()
        manifest.write_bytes(original)
        with self.assertRaisesRegex(ValueError,"overwrite input"):
            main(["--manifest",str(manifest),"--output-dir",str(self.root)])
        self.assertEqual(manifest.read_bytes(),original)
        self.assertFalse((self.root/"Thesis_Evidence_Dashboard.csv").exists())

    def test_dashboard_cannot_replace_an_evidence_file(self):
        evidence=self.root/"Thesis_Evidence_Dashboard.csv"
        evidence.write_bytes(b"previous CSV evidence")
        payload=self.payload(1)
        payload["stages"][STAGES[0][0]]["evidence"]=[{
            "path":evidence.name,"sha256":hashlib.sha256(evidence.read_bytes()).hexdigest(),
        }]
        manifest=self.root/"manifest.json"
        manifest.write_text(json.dumps(payload),encoding="utf-8")
        with self.assertRaisesRegex(ValueError,"overwrite input"):
            main(["--manifest",str(manifest),"--output-dir",str(self.root)])
        self.assertEqual(evidence.read_bytes(),b"previous CSV evidence")
        self.assertFalse((self.root/"Thesis_Evidence_Dashboard.json").exists())

    def test_duplicate_json_stage_cannot_override_a_blocked_declaration(self):
        stage = STAGES[0][0]
        verified = self.payload(len(STAGES))["stages"]
        manifest = self.root / "manifest.json"
        manifest.write_text('{"stages": {' + json.dumps(stage) + ': {"status":"BLOCKED"},'
                            + json.dumps(verified)[1:] + '}', encoding="utf-8")
        out = self.root / "reports"
        with self.assertRaisesRegex(ValueError, "Duplicate manifest key"):
            main(["--manifest", str(manifest), "--output-dir", str(out)])
        self.assertFalse(out.exists())

    def test_invalid_evidence_path_blocks_its_stage_and_later_claims(self):
        payload = self.payload(2)
        payload["stages"][STAGES[0][0]]["evidence"][0]["path"] = "invalid\x00path"
        result = self.check(payload)
        self.assertIn("Invalid evidence path", result["stages"][0]["issues"])
        self.assertIn("Earlier stage", result["stages"][1]["issues"])

    def test_same_stable_file_is_hashed_once_per_audit(self):
        from components.validation import thesis_evidence_dashboard as dashboard

        with patch.object(dashboard, "sha256_file", wraps=dashboard.sha256_file) as digest:
            result = self.check(self.payload(len(STAGES)))
        self.assertTrue(result["all_stage_identities_verified"])
        self.assertEqual(digest.call_count, 1)

    def test_file_changed_during_hash_cannot_pass(self):
        from components.validation import thesis_evidence_dashboard as dashboard

        real_digest = dashboard.sha256_file

        def read_then_change(path):
            original = real_digest(path)
            path.write_bytes(b"evidence changed after a read")
            return original

        with patch.object(dashboard, "sha256_file", side_effect=read_then_change):
            result = self.check(self.payload(1))
        self.assertFalse(result["stages"][0]["identity_verified"])
        self.assertIn("Evidence file changed during audit", result["stages"][0]["issues"])

    def test_png_render_failure_preserves_existing_report_set(self):
        try:
            from matplotlib.figure import Figure
        except ImportError:
            self.skipTest("Matplotlib is required to exercise PNG publication")
        out = self.root / "reports"
        out.mkdir()
        for suffix in ("json", "csv", "png"):
            (out / f"Thesis_Evidence_Dashboard.{suffix}").write_bytes(b"previous reports")
        with patch.object(Figure, "savefig", side_effect=OSError("render failed")):
            with self.assertRaisesRegex(OSError, "render failed"):
                save_reports(self.check(self.payload(1)), out, png=True)
        self.assertEqual({path.suffix: path.read_bytes() for path in out.iterdir()},
                         {f".{suffix}": b"previous reports" for suffix in ("json", "csv", "png")})

    def test_publication_failure_restores_reports_already_replaced(self):
        out = self.root / "reports"
        out.mkdir()
        json_path = out / "Thesis_Evidence_Dashboard.json"
        csv_path = out / "Thesis_Evidence_Dashboard.csv"
        json_path.write_bytes(b"previous JSON")
        csv_path.write_bytes(b"previous CSV")
        replace = Path.replace

        def replace_except_locked_json(source, destination):
            if destination == json_path:
                raise PermissionError("existing JSON in use")
            return replace(source, destination)

        with patch.object(Path, "replace", replace_except_locked_json):
            with self.assertRaisesRegex(PermissionError, "existing JSON in use"):
                save_reports(self.check(self.payload(1)), out)
        self.assertEqual({path.name: path.read_bytes() for path in out.iterdir()},
                         {json_path.name: b"previous JSON", csv_path.name: b"previous CSV"})

    def test_concurrent_publisher_leaves_active_writer_and_reports_intact(self):
        report = self.root / "Thesis_Evidence_Dashboard.json"
        report.write_bytes(b"previous dashboard")
        lock = self.root / ".stage37-publish"
        lock.mkdir()
        with self.assertRaisesRegex(ValueError, "already locked for publication"):
            save_reports(self.check(self.payload(1)), self.root)
        self.assertEqual(report.read_bytes(), b"previous dashboard")
        self.assertEqual(list(self.root.glob(".stage37-*")), [lock])
        self.assertFalse((self.root / "Thesis_Evidence_Dashboard.csv").exists())

    def test_failed_rollback_retains_previous_report_for_recovery(self):
        json_path = self.root / "Thesis_Evidence_Dashboard.json"
        csv_path = self.root / "Thesis_Evidence_Dashboard.csv"
        json_path.write_bytes(b"previous JSON")
        csv_path.write_bytes(b"previous CSV")
        replace = Path.replace

        def fail_publication_and_rollback(source, destination):
            if destination == json_path or (destination == csv_path and source.parent.name == "previous"):
                raise PermissionError(f"File in use: {destination.name}")
            return replace(source, destination)

        with patch.object(Path, "replace", fail_publication_and_rollback):
            with self.assertRaises(PermissionError) as failure:
                save_reports(self.check(self.payload(1)), self.root)
        recovery = self.root / ".stage37-publish" / "previous" / csv_path.name
        self.assertEqual(recovery.read_bytes(), b"previous CSV")
        self.assertTrue(any(str(recovery.parent) in note for note in failure.exception.__notes__))
        self.assertEqual(json_path.read_bytes(), b"previous JSON")

    def test_linked_report_names_are_published_as_separate_files(self):
        json_path = self.root / "Thesis_Evidence_Dashboard.json"
        csv_path = self.root / "Thesis_Evidence_Dashboard.csv"
        json_path.write_bytes(b"shared derived output inode")
        try:
            csv_path.hardlink_to(json_path)
        except OSError as exc:
            self.skipTest(f"Hard links unavailable: {exc}")
        result = self.check(self.payload(1))
        save_reports(result, self.root)
        self.assertEqual(json.loads(json_path.read_text(encoding="utf-8")), result)
        with csv_path.open(newline="", encoding="utf-8-sig") as stream:
            self.assertEqual(next(csv.DictReader(stream))["evaluated_status"], "VERIFIED_IDENTITY_ONLY")

    def test_cli_report_records_hash_of_manifest_bytes(self):
        manifest = self.root / "manifest.json"
        payload = b"\xef\xbb\xbf" + json.dumps(self.payload(len(STAGES))).encode("utf-8")
        manifest.write_bytes(payload)
        output = self.root / "reports"
        self.assertEqual(main(["--manifest", str(manifest), "--output-dir", str(output)]), 0)
        saved = json.loads((output / "Thesis_Evidence_Dashboard.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["manifest_sha256"], hashlib.sha256(payload).hexdigest())
        self.assertFalse(saved["engineering_accepted"])

    def test_cli_summary_reports_the_actual_expanded_output_directory(self):
        manifest = self.root / "manifest.json"
        manifest.write_text(json.dumps(self.payload(1)), encoding="utf-8")
        stdout = io.StringIO()
        with patch.dict(os.environ, {"HOME": str(self.root), "USERPROFILE": str(self.root)}):
            with redirect_stdout(stdout):
                code = main(["--manifest", str(manifest), "--output-dir", "~/review"])
        self.assertEqual(code, 2)
        self.assertEqual(Path(json.loads(stdout.getvalue())["output_dir"]), (self.root / "review").resolve())

if __name__=="__main__":
    unittest.main()
