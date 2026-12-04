"""Fail-closed thesis evidence dashboard regression tests (standard library)."""
import hashlib
import json
import os
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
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

    def test_duplicate_json_keys_rejected_before_report_writes(self):
        manifest = self.root / "manifest.json"
        output = self.root / "out"
        samples = (
            '{"stages": {}, "stages": {}}',
            '{"stages": {"00_PROVENANCE": {}, "00_PROVENANCE": {}}}',
            '{"stages": {"00_PROVENANCE": {"status": "BLOCKED", "status": "VERIFIED"}}}',
            '{"stages": {"00_PROVENANCE": {"evidence": [{"path": "a", "path": "b"}]}}}',
        )
        for sample in samples:
            with self.subTest(sample=sample):
                manifest.write_text(sample, encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "Duplicate manifest JSON key"):
                    main(["--manifest", str(manifest), "--output-dir", str(output)])
                self.assertFalse(output.exists())

    def test_nonstandard_json_constants_rejected(self):
        manifest = self.root / "manifest.json"
        output = self.root / "out"
        for constant in ("NaN", "Infinity", "-Infinity"):
            with self.subTest(constant=constant):
                manifest.write_text('{"stages": {}, "extra": ' + constant + '}',
                                    encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "Invalid manifest JSON constant"):
                    main(["--manifest", str(manifest), "--output-dir", str(output)])
                self.assertFalse(output.exists())

    def test_unreadable_evidence_blocks_stage_and_successor(self):
        with patch("components.validation.thesis_evidence_dashboard.sha256_file",
                   side_effect=PermissionError("read denied")):
            result = self.check(self.payload(2))
        self.assertEqual(result["stages"][0]["evaluated_status"], "BLOCKED")
        self.assertIn("Evidence file unreadable", result["stages"][0]["issues"])
        self.assertIn("Earlier stage not VERIFIED", result["stages"][1]["issues"])
        self.assertFalse(result["all_stage_identities_verified"])
        self.assertFalse(result["engineering_accepted"])

    def test_unresolvable_evidence_prevents_publication(self):
        manifest = self.root / "manifest.json"
        output = self.root / "out"
        payload = self.payload(1)
        payload["stages"][STAGES[0][0]]["evidence"][0]["path"] = "bad\x00path"
        manifest.write_text(json.dumps(payload), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "cannot resolve evidence path"):
            main(["--manifest", str(manifest), "--output-dir", str(output)])
        self.assertFalse(output.exists())



    def test_manifest_digest_identifies_exact_consumed_bytes(self):
        from components.validation import thesis_evidence_dashboard as dashboard
        manifest = self.root / "manifest.json"
        original = json.dumps(self.payload(1), indent=2).encode("utf-8-sig")
        manifest.write_bytes(original)
        real_audit = dashboard.audit

        def mutate_after_parse(*args, **kwargs):
            manifest.write_text('{"stages": {}}', encoding="utf-8")
            return real_audit(*args, **kwargs)

        out = self.root / "out"
        with patch.object(dashboard, "audit", side_effect=mutate_after_parse):
            self.assertEqual(main(["--manifest", str(manifest), "--output-dir", str(out)]), 2)
        report = json.loads((out/"Thesis_Evidence_Dashboard.json").read_text())
        self.assertEqual(report["manifest_sha256"], hashlib.sha256(original).hexdigest())
        self.assertEqual(report["manifest_source_binding"], "EXACT_PARSED_JSON_BYTES")
        self.assertTrue(report["stages"][0]["identity_verified"])
        self.assertFalse(report["engineering_accepted"])
        self.assertTrue((out/"Thesis_Evidence_Dashboard.csv").read_bytes().startswith(bytes((239,187,191))))

    def test_report_aliases_rejected_before_any_publication(self):
        result = self.check(self.payload())
        out = self.root / "out"
        out.mkdir()
        a = out / "Thesis_Evidence_Dashboard.json"
        b = out / "Thesis_Evidence_Dashboard.csv"
        a.write_bytes(b"previous report")
        try:
            os.link(a, b)
        except OSError as exc:
            self.skipTest("Hard-link creation unavailable: " + str(exc))
        with self.assertRaisesRegex(ValueError, "overwrite input"):
            save_reports(result, out)
        self.assertEqual(a.read_bytes(), b"previous report")
        self.assertEqual(b.read_bytes(), b"previous report")

    def test_plot_generation_failure_preserves_previous_bundle(self):
        result = self.check(self.payload())
        out = self.root / "out"
        out.mkdir()
        names = ("Thesis_Evidence_Dashboard.json", "Thesis_Evidence_Dashboard.csv",
                 "Thesis_Evidence_Dashboard.png")
        for name in names:
            (out/name).write_bytes(name.encode())
        with patch("components.validation.thesis_evidence_dashboard._render_dashboard_png",
                   side_effect=RuntimeError("plot failure")):
            with self.assertRaisesRegex(RuntimeError, "plot failure"):
                save_reports(result, out, png=True)
        self.assertEqual({p.name:p.read_bytes() for p in out.iterdir()},
                         {name:name.encode() for name in names})

if __name__ == "__main__":
    unittest.main()
