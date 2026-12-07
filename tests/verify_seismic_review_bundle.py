"""Local read-only ESM/MRSM ZIP and lossless dedup regression."""
import hashlib
import json
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch
from components.validation.seismic_review_bundle import bundle_seismic_review


class SeismicReviewBundleTests(unittest.TestCase):
    def test_mrsm_reuses_unchanged_zip_but_keeps_changed_revisions(self):
        result = self.out / "MRSM_ULS" / "MRSM_Results_V132.json"
        original = bundle_seismic_review(self.src, self.out, method="MRSM",
                                         include_comparison_template=False)
        repeated = bundle_seismic_review(self.src, self.out, method="MRSM",
                                         include_comparison_template=False)
        self.assertEqual(original["zip"], repeated["zip"])
        result.write_text('{"ULS_X_E0":{"base_shear_kN":33}}')
        changed = bundle_seismic_review(self.src, self.out, method="MRSM",
                                        include_comparison_template=False)
        self.assertNotEqual(original["zip"], changed["zip"])
        self.assertTrue(Path(original["zip"]).is_file())

    def test_canonical_mrsm_collects_only_matching_verified_native_evidence(self):
        run = self.src / "05_MRSM" / "RUNS" / "ULS" / "state_run"
        results = run / "02_RESULTS"
        results.mkdir(parents=True)
        edb = self.src / "source.EDB"
        edb.write_bytes(b"native source")
        (self.src / "OpenSees_Element_Connectivity.json").write_text(
            json.dumps({"source_edb": str(edb)}))
        model_sha = hashlib.sha256((self.src / "OpenSees_Complete_Model_Data_V118.json").read_bytes()).hexdigest()
        sources = run / "00_INPUT_SOURCE"
        sources.mkdir()
        (sources / "CASE_MANIFEST.json").write_text(
            json.dumps({"stage": "05_MRSM", "state": "ULS", "model_sha256": model_sha}))
        (results / "MRSM_Results_V132.json").write_text('{"X_E0":{"base_shear_kN":22.5}}')
        native = self.src / "08_ETABS_COMPARISONS" / "ETABS_Comparison_V148"
        native.mkdir(parents=True)
        csv = native / "ETABS_API_Normalized.csv"
        csv.write_text("method,limit_state,case,axis,location,metric,unit,basis,value,etabs_source_case\n"
                       "MRSM,ULS,X_E0,X,BASE,base_shear,kN,CQC_force_scaled,22.5,RSX\n")
        mapping = native / "ETABS_API_Mapping_SELECTED.json"
        mapping.write_text(json.dumps({
            "source_edb": str(edb), "assumptions_verified": True, "cases": [{
                "method": "MRSM", "limit_state": "ULS", "case": "X_E0", "axis": "X",
                "etabs_case": "RSX", "story_map": {"Story1": 1}, "force_basis_verified": True,
                "force_scale_note": "synthetic case", "sign_convention_note": "fixture",
            }],
        }))
        (native / "ETABS_API_Provenance.json").write_text(json.dumps({
            "edb_path": str(edb), "edb_sha256": hashlib.sha256(edb.read_bytes()).hexdigest(),
            "source_model_sha256": model_sha,
            "mapping_sha256": hashlib.sha256(mapping.read_bytes()).hexdigest(),
            "native_csv_sha256": hashlib.sha256(csv.read_bytes()).hexdigest(),
        }))
        review = bundle_seismic_review(self.src, results, method="MRSM",
                                       include_comparison_template=False)
        self.assertTrue(review["manifest"]["independent_ETABS_response_verified"])
        self.assertTrue(any(row["path"] == "ETABS_Native/ETABS_API_Normalized.csv"
                            for row in review["manifest"]["collected"]))
        edb.write_bytes(b"changed native source")
        stale = bundle_seismic_review(self.src, results, method="MRSM",
                                      include_comparison_template=False)
        self.assertFalse(stale["manifest"]["independent_ETABS_response_verified"])
        self.assertNotEqual(review["zip"], stale["zip"])

    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.src=self.root/"model";self.src.mkdir()
        self.out=self.root/"output";self.out.mkdir()
        (self.src/"OpenSees_Complete_Model_Config_V118.json").write_text(
            '{"etabs_beam_weight_policy":"ETABS_BEAM_CLEAR_LENGTH"}')
        (self.src/"OpenSees_Complete_Model_Data_V118.json").write_text(
            '{"nodes":{},"supports":{}}')
        (self.src/"OpenSees_Source_Model_Metadata_V118.json").write_text(
            '{"model":"synthetic"}')
        (self.out/"NBC105_ESM_Force_Profile_ULS_X+_E0_V111.json").write_text(
            '{"force_kN":25}')
        (self.out/"NBC105_ESM_Force_Profile_ULS_Y+_E0_V111.json").write_text(
            '{"force_kN":25}')
        (self.out/"ULTIMATE_ETABS_LINKED_ESM.xlsx").write_bytes(b"sample native reference")
        (self.out/"MRSM_ULS").mkdir()
        (self.out/"MRSM_ULS"/"MRSM_Results_V132.json").write_text(
            '{"ULS_X_E0":{"base_shear_kN":22.5}}')

    def test_esm_zip_destination_race_preserves_prior_review_and_competing_archive(self):
        original = bundle_seismic_review(self.src, self.out, method="ESM",
                                         include_comparison_template=False)
        archive = Path(original["zip"])
        snapshot = Path(original["folder"])
        prior_archive = archive.read_bytes()
        locator = snapshot.parent / "LATEST_ESM_REVIEW.txt"
        prior_locator = locator.read_bytes()
        (self.out / "NBC105_ESM_Force_Profile_ULS_X+_E0_V111.json").write_text('{"force_kN":26}')
        opened = zipfile.ZipFile.open
        contested = []

        def publish_competing_archive(bundle, *args, **kwargs):
            if bundle.mode == "r" and bundle.filename.endswith("_UPLOAD.zip"):
                target = archive.parent / Path(bundle.filename).name
                if target != archive and not contested:
                    target.write_bytes(b"competing archive")
                    contested.append(target)
            return opened(bundle, *args, **kwargs)

        with patch.object(zipfile.ZipFile, "open", publish_competing_archive):
            with self.assertRaises(FileExistsError):
                bundle_seismic_review(self.src, self.out, method="ESM",
                                      include_comparison_template=False)

        target, = contested
        self.assertEqual(target.read_bytes(), b"competing archive")
        self.assertEqual(archive.read_bytes(), prior_archive)
        self.assertEqual(locator.read_bytes(), prior_locator)
        self.assertEqual(set(snapshot.parent.iterdir()), {snapshot, locator})

    def test_esm_exact_bytes_deduplicated_restorable(self):
        log = StringIO()
        with redirect_stdout(log):
            r=bundle_seismic_review(self.src,self.out,method="ESM")
        self.assertIn("[TIMING] Seismic review package export | completed |", log.getvalue())
        assert Path(r["zip"]).is_file()
        with zipfile.ZipFile(r["zip"]) as archive:
            names=archive.namelist()
            self.assertTrue(any(n.startswith("ETABS_Linked/") for n in names))
            self.assertTrue(any(n.startswith("OpenSees_Direct/") for n in names))
            self.assertIn("Comparisons/ETABS_OpenSees_Response_Check_Template.xlsx",names)
            self.assertIn("REVIEW_MANIFEST.json",names)
            manifest=json.loads(archive.read("REVIEW_MANIFEST.json"))
            self.assertEqual(manifest["validation"],"NOT_STRUCTURALLY_CERTIFIED")
            self.assertGreaterEqual(manifest["deduplicated_alias_count"],1)
            for duplicate in manifest["duplicates"]:
                self.assertEqual(duplicate["sha256"],
                    hashlib.sha256(archive.read(duplicate["same_content_as"])).hexdigest())
            self.assertFalse(manifest["independent_ETABS_response_verified"])
        self.assertTrue(Path(r["folder"]).is_dir())

    def test_current_hash_verified_esm_story_and_node_rows_only(self):
        import csv
        from components.validation.etabs_comparison import collect
        model=self.src/"OpenSees_Complete_Model_Data_V118.json"
        digest=hashlib.sha256(model.read_bytes()).hexdigest()
        (self.src/"OpenSees_Element_Connectivity.json").write_text(
            json.dumps({"source_edb":"D:/Thesis/ULTIMATE LOAD - TEST.EDB",
                        "node_map":[{"opensees_node_tag":1,
                                     "etabs_point_name":"P-1"}]}))
        response=self.out/"NBC105_ESM_OpenSees_Response_ULS_X+_E0.json"
        response.write_text(json.dumps([{"story_number":3,"height_m":11.2,
            "response_case":"ULS_X+_E0","U_design_m":.002,
            "design_drift_ratio":.0003,"story_shear_kN":3000.}]))
        meta=self.out/"NBC105_ESM_OpenSees_Response_META_ULS_X+_E0.json"
        meta.write_text(json.dumps({"model_sha256":digest,
            "limit_state":"ULS","axis":"X","response_case":"ULS_X+_E0"}))
        node=self.out/"NBC105_ESM_All_Node_Displacements_ULS_X+_E0.csv"
        with node.open("w",newline="",encoding="utf-8") as f:
            writer=csv.DictWriter(f,fieldnames=["opensees_node_tag",
                "etabs_point_name","model_sha256","limit_state","response_case",
                "du_x_m","design_du_x_m"])
            writer.writeheader()
            writer.writerow({"opensees_node_tag":1,"etabs_point_name":"P-1",
                "model_sha256":digest,"limit_state":"ULS",
                "response_case":"ULS_X+_E0","du_x_m":.001,
                "design_du_x_m":.002})
        issues=[]
        before=collect(self.src,issues,results_root=self.out)
        self.assertTrue(any(x["metric"]=="displacement" and
            x["location"]=="P-1" and x["basis"]=="static_elastic_increment"
            for x in before))
        self.assertTrue(any(x["metric"]=="story_shear" and
            x["basis"]=="applied_floor_force_cumulative_NOT_recovered"
            for x in before))
        self.assertFalse(any(x["metric"]=="story_shear" and
            x["basis"]=="static_design" for x in before))
        bundle_seismic_review(self.src,self.out,method="ESM")
        after=collect(self.src,[],results_root=self.out)
        self.assertEqual(before,after)
        meta.write_text(json.dumps({"model_sha256":"wrong",
            "limit_state":"ULS","axis":"X","response_case":"ULS_X+_E0"}))
        rejected=collect(self.src,[],results_root=self.out)
        self.assertFalse(any(x["location"]=="3" for x in rejected))

    def test_mrsm_no_overwrite_or_archive_recursion(self):
        first=bundle_seismic_review(self.src,self.out,method="MRSM")
        sha=hashlib.sha256(Path(first["zip"]).read_bytes()).hexdigest()
        second=bundle_seismic_review(self.src,self.out,method="MRSM")
        self.assertEqual(first["zip"],second["zip"])
        self.assertEqual(sha,hashlib.sha256(Path(first["zip"]).read_bytes()).hexdigest())
        with zipfile.ZipFile(second["zip"]) as archive:
            names=archive.namelist()
            self.assertTrue(any("MRSM_Results_V132.json" in n for n in names))
            self.assertFalse(any("MRSM_Review_" in n for n in names))
            self.assertFalse(any("UPLOAD.zip" in n for n in names))
        self.assertTrue((self.out/"Seismic_Review_Packages"/
                         "LATEST_MRSM_REVIEW.txt").is_file())

    def test_esm_repeat_reuses_zip_and_snapshot_without_rendering_template(self):
        first = bundle_seismic_review(self.src, self.out, method="ESM")
        original = hashlib.sha256(Path(first["zip"]).read_bytes()).hexdigest()
        with patch("components.validation.seismic_review_bundle._write_template",
                   side_effect=AssertionError("Unchanged review rendered again")):
            second = bundle_seismic_review(self.src, self.out, method="ESM")
        self.assertEqual(first["zip"], second["zip"])
        self.assertEqual(first["folder"], second["folder"])
        self.assertEqual(first["manifest"], second["manifest"])
        self.assertEqual(hashlib.sha256(Path(second["zip"]).read_bytes()).hexdigest(), original)

    def test_esm_new_template_rows_and_invalid_zip_publish_distinct_revisions(self):
        with patch("components.validation.etabs_comparison.collect", return_value=[]):
            empty = bundle_seismic_review(self.src, self.out, method="ESM")
        rows = [{"method": "ESM", "case": "ULS_X+_E0", "value": 5.0,
                 "source_file": str((self.out/"NBC105_ESM_Force_Profile_ULS_X+_E0_V111.json").resolve())}]
        with patch("components.validation.etabs_comparison.collect", return_value=rows):
            filled = bundle_seismic_review(self.src, self.out, method="ESM")
            self.assertNotEqual(empty["zip"], filled["zip"])
            Path(filled["zip"]).write_bytes(b"truncated legacy package")
            rebuilt = bundle_seismic_review(self.src, self.out, method="ESM")
            self.assertNotEqual(filled["zip"], rebuilt["zip"])
            self.assertEqual(Path(filled["zip"]).read_bytes(), b"truncated legacy package")
            self.assertEqual(rebuilt["zip"], bundle_seismic_review(self.src, self.out, method="ESM")["zip"])

    def test_legacy_selected_esm_includes_exact_canonical_run_and_excludes_archives(self):
        case_name = "ULS_Floor_3_model"
        legacy = self.src/"OpenSees_Analysis_Results"/case_name
        legacy.mkdir(parents=True)
        (legacy/"NBC105_Rayleigh_Preliminary_V127_ULS.log").write_text("legacy diagnostic")
        canonical = self.src/"03_ESM"/"RUNS"/"ULS"/case_name
        canonical.mkdir(parents=True)
        solver = canonical/"NBC105_ESM_OpenSees_Response_ULS_X+_E0.json"
        solver.write_text("[]")
        stale = legacy/"ESM_Review_20261206_171644_058037"/"OpenSees_Direct"
        stale.mkdir(parents=True)
        (stale/solver.name).write_text("stale archived response")
        other = self.src/"02_GRAVITY"/"RUNS"/"another_model"
        other.mkdir(parents=True)
        (other/"OpenSees_Complete_Model_Data_V118.json").write_text("unrelated model")
        review = bundle_seismic_review(self.src, legacy, method="ESM", include_comparison_template=False)
        self.assertEqual(Path(review["zip"]).parent, self.src.resolve()/"03_ESM"/"07_EXPORT_ZIP")
        evidence = {Path(item["source"]) for item in review["manifest"]["collected"]}
        self.assertIn(solver.resolve(), evidence)
        self.assertIn((legacy/"NBC105_Rayleigh_Preliminary_V127_ULS.log").resolve(), evidence)
        self.assertNotIn((stale/solver.name).resolve(), evidence)
        self.assertNotIn((other/"OpenSees_Complete_Model_Data_V118.json").resolve(), evidence)
        self.assertEqual(review["manifest"]["analysis_output"], str(canonical.resolve()))
        repeat = bundle_seismic_review(
            self.src, canonical, method="ESM", include_comparison_template=False)
        self.assertEqual(review["zip"], repeat["zip"])

    def test_esm_rejects_oversize_before_copy_and_keeps_linked_excel_revision(self):
        large = self.src/"OpenSees_Complete_Model_Data_V118.json"
        large.write_bytes(b"x"*512)
        linked = self.out/"ULTIMATE_ETABS_LINKED_ESM.xlsx"
        with patch("components.validation.seismic_review_bundle._ESM_MAX_FILE_BYTES", 256):
            first = bundle_seismic_review(
                self.src, self.out, method="ESM", include_comparison_template=False)
            linked.write_bytes(b"new original ETABS reference evidence")
            second = bundle_seismic_review(
                self.src, self.out, method="ESM", include_comparison_template=False)
        self.assertNotEqual(first["zip"], second["zip"])
        self.assertEqual(first["manifest"]["oversize_excluded"][0]["source"], str(large.resolve()))
        for export in (first, second):
            self.assertFalse((Path(export["folder"])/"Source_Provenance"/large.name).exists())
            with zipfile.ZipFile(export["zip"]) as archive:
                self.assertFalse(any(name.endswith(large.name) for name in archive.namelist()))

    def test_esm_batch_status_keeps_only_the_current_runner_evidence(self):
        canonical = self.src/"03_ESM"/"RUNS"/"ULS"/"ULS_Floor_3_model"
        canonical.mkdir(parents=True)
        runner = canonical/"OpenSees_Direct_NBC105_ESM_Load_And_Static_Analysis_ULS_X+_E0_V111.py"
        runner.write_text("solver version 1")
        for name, digest in (
            ("20261206_171644_058037", hashlib.sha256(runner.read_bytes()).hexdigest()),
            ("20261206_180105_897773", "obsolete"),
        ):
            batch = self.src/"03_ESM"/"STATUS"/name
            batch.mkdir(parents=True)
            log = batch/"solver.log"
            log.write_text("failed analysis diagnostic")
            (batch/"CASE_STATUS.json").write_text(json.dumps([{
                "runner_path": str(runner.resolve()), "case": runner.name,
                "runner_sha256": digest, "status": "FAILED", "log": str(log.resolve()),
            }]))
        review = bundle_seismic_review(
            self.src, canonical, method="ESM", include_comparison_template=False)
        files = [row["source"] for row in review["manifest"]["collected"]]
        self.assertTrue(any("20261206_171644_058037" in name and name.endswith("CASE_STATUS.json")
                            for name in files))
        self.assertTrue(any("20261206_171644_058037" in name and name.endswith("solver.log")
                            for name in files))
        self.assertFalse(any("20261206_180105_897773" in name for name in files))


if __name__=="__main__":
    unittest.main()
