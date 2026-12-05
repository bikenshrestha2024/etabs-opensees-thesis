"""Pure deterministic tests; no OpenSeesPy or experimental files required."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from components.nonlinear_time_history.thesis_quality import (
    audit_ground_motion_pair, classify_case_result,
    generate_isolation_configs, review_isolation_runs,
)


class ThesisNLTHAQualityTests(unittest.TestCase):
    def test_reject_nonfinite_acceleration(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"record.txt"
            p.write_text("sample data")
            with self.assertRaisesRegex(ValueError, "non-finite"):
                audit_ground_motion_pair(
                    [([0, float("nan")], .01, "g"), ([0, 1], .01, "g")], [p, p])

    def test_pair_hashes_and_sampling(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"record.txt"
            p.write_text("data")
            report = audit_ground_motion_pair(
                [([0, 1, 0], .01, "g"), ([0, -1, 0], .01, "m/s2")], [p, p])
            self.assertEqual(report["status"], "PRECHECK_PASSED")
            self.assertEqual(report["records"][0]["samples"], 3)
            self.assertEqual(len(report["records"][0]["sha256"]), 64)

    def test_truncated_never_ranks_as_complete(self):
        case = {"orientation": "XY", "status": "COMPLETED_TRUNCATED_TRIAL",
                "physical_time_s": .005, "full_record_duration_s": 25}
        result = classify_case_result(case)
        self.assertFalse(result["full_record_completed"])
        self.assertFalse(result["eligible_for_further_engineering_review"])

    def test_duration_classifier_rejects_invalid_tolerance_and_boolean_clock(self):
        case = {"orientation": "XY", "status": "COMPLETED_EXPLORATORY_RECORD",
                "physical_time_s": .005, "full_record_duration_s": 25.}
        for tolerance in (True, False, float("inf"), float("nan"), -1., 25., 26.):
            with self.subTest(tolerance=tolerance):
                with self.assertRaisesRegex(ValueError, "duration tolerance"):
                    classify_case_result(case, tolerance_s=tolerance)
        for value in (True, False, 0., -1., None, "bad", float("inf")):
            for field in ("physical_time_s", "full_record_duration_s"):
                with self.subTest(value=value, field=field):
                    bad = dict(case, physical_time_s=1., full_record_duration_s=1.)
                    bad[field] = value
                    result = classify_case_result(bad)
                    self.assertFalse(result["full_record_completed"])
                    self.assertFalse(result["eligible_for_further_engineering_review"])
        complete = dict(case, physical_time_s=25.)
        result = classify_case_result(complete)
        self.assertTrue(result["full_record_completed"])
        self.assertTrue(result["eligible_for_further_engineering_review"])
        self.assertFalse(result["validated_thesis_result"])
        self.assertFalse(classify_case_result(case)["full_record_completed"])
        self.assertFalse(classify_case_result(dict(complete, status="FAILED"))
                         ["eligible_for_further_engineering_review"])
        tiny = dict(case, physical_time_s=0., full_record_duration_s=5e-7)
        self.assertFalse(classify_case_result(tiny)["full_record_completed"])
        with self.assertRaisesRegex(ValueError, "duration tolerance"):
            classify_case_result(dict(tiny, physical_time_s=1e-7))
        self.assertTrue(classify_case_result(dict(complete, physical_time_s=25.0000005))
                        ["full_record_completed"])
        self.assertFalse(classify_case_result(dict(complete, physical_time_s=25.000002))
                         ["full_record_completed"])
        # Even a positive tolerance must not admit an essentially empty run.
        with self.assertRaisesRegex(ValueError, "duration tolerance"):
            classify_case_result(case, tolerance_s=24.999)

    def test_probes_are_separate_and_keep_original_config(self):
        with tempfile.TemporaryDirectory() as d:
            model=Path(d)/"export"
            model.mkdir()
            (model/"OpenSees_Complete_Model_Data_V118.json").write_text('{"nodes":{}}')
            a_path=Path(d)/"x.txt";b_path=Path(d)/"y.txt"
            a_path.write_text("0.0\\n0.1");b_path.write_text("0.0\\n-0.1")
            original = {"model_folder": str(model),
                        "x_path": str(a_path), "y_path": str(b_path),
                        "limit_state":"ULS", "dt_s":0.005,
                        "analysis_intent":"RESEARCH_DIAGNOSTIC",
                        "nonlinear_walls": True,
                        "nbc105_2025_design_evidence": {"t1_x_s": 2.1}}
            before = original.copy()
            paths = generate_isolation_configs(original, Path(d)/"probes")
            self.assertEqual(original, before)
            self.assertEqual(len(paths), 4)
            manifest=json.loads((Path(d)/"probes"/"00_Probe_Evidence_Manifest.json").read_text())
            self.assertEqual(len(manifest["input_fingerprints"]["model_sha256"]),64)
            for file in paths:
                data = json.loads(Path(file).read_text())
                self.assertEqual(data["limit_state"], "ULS")
                self.assertTrue(data["diagnostic_zero_damping"])
                self.assertTrue(data["diagnostic_wall_probe"])
                self.assertNotIn("nbc105_2025_design_evidence", data)
                self.assertEqual(data["orientations"], ["XY"])
                self.assertEqual(data["duration_s"], .005)
            with self.assertRaises(FileExistsError):
                generate_isolation_configs(original, Path(d)/"probes")

    def test_probe_generation_refuses_prior_result_directory_and_dangling_link(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            model = root / "export"
            model.mkdir()
            (model / "OpenSees_Complete_Model_Data_V118.json").write_text("{}")
            a, b = root / "a.txt", root / "b.txt"
            a.write_text("0\n1")
            b.write_text("0\n-1")
            config = dict(model_folder=str(model), x_path=str(a), y_path=str(b),
                          limit_state="ULS", dt_s=.005)
            for label in ("ZERO", "X", "Y", "XY"):
                with self.subTest(label=label):
                    output = root / ("prior_" + label)
                    old = output / label / "XY" / "Case_Summary.json"
                    old.parent.mkdir(parents=True)
                    old.write_bytes(b"historical evidence")
                    with self.assertRaisesRegex(FileExistsError, "existing diagnostic evidence"):
                        generate_isolation_configs(config, output)
                    self.assertEqual(old.read_bytes(), b"historical evidence")
                    self.assertFalse(list(output.glob("Probe_*.json")))
                    self.assertFalse((output / "00_Probe_Evidence_Manifest.json").exists())
            output = root / "linked"
            output.mkdir()
            link, target = output / "Probe_Y.json", root / "absent.json"
            try:
                link.symlink_to(target)
            except (OSError, NotImplementedError):
                return  # Windows without symlink permissions still tests directory collisions.
            with self.assertRaisesRegex(FileExistsError, "existing diagnostic evidence"):
                generate_isolation_configs(config, output)
            self.assertFalse(target.exists())
            self.assertTrue(link.is_symlink())
            self.assertFalse((output / "Probe_ZERO.json").exists())

    def test_missing_probes_are_not_passed(self):
        with tempfile.TemporaryDirectory() as d:
            result = review_isolation_runs(d)
            self.assertEqual(len(result["probe_results"]), 4)
            self.assertTrue(all(x["status"] == "NOT_RUN" for x in result["probe_results"]))

    def test_input_failure_does_not_diagnose_the_native_wall(self):
        with tempfile.TemporaryDirectory() as d:
            failure = Path(d) / "ZERO" / "INCOMPLETE.json"
            failure.parent.mkdir()
            failure.write_text(json.dumps({
                "stage": "reading_records_and_model_inputs", "error": "Incompatible input",
            }))
            result = review_isolation_runs(d)
            self.assertEqual(result["probe_results"][0]["status"], "BLOCKED")
            self.assertIn("preflight", result["interpretation"])
            self.assertNotIn("effective tangent", result["interpretation"])

    def test_x_failure_is_classified_not_solved(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            hashes = {"model_sha256":"a"*64, "record_A_sha256":"b"*64, "record_B_sha256":"c"*64}
            (root/"00_Probe_Evidence_Manifest.json").write_text(json.dumps({
                "probe_duration_s":.005, "limit_state":"ULS", "input_fingerprints":hashes}))
            for label in ("ZERO", "Y", "XY"):
                p = root/label/"XY"/"Case_Summary.json"
                p.parent.mkdir(parents=True)
                p.write_text(json.dumps({
                    "status": "COMPLETED_TRUNCATED_TRIAL", "physical_time_s": .005,
                    "full_record_duration_s": 20.0, "orientation":"XY", "limit_state":"ULS",
                    "diagnostic_excitation":label, "model_sha256":hashes["model_sha256"],
                    "diagnostic_zero_damping":True, "diagnostic_mass_damping":False}))
                (root/label/"NLTHA_Input_Quality.json").write_text(json.dumps({
                    "records":[{"sha256":hashes["record_A_sha256"]},
                               {"sha256":hashes["record_B_sha256"]}]}))
            p = root/"X"/"XY"/"FAILED.json"
            p.parent.mkdir(parents=True)
            p.write_text(json.dumps({"error": "tangent failure", "stage": "transient_analysis"}))
            result = review_isolation_runs(root)
            self.assertIn("X-specific", result["interpretation"])
            self.assertEqual(result["thesis_validation"], "NOT_ESTABLISHED")
            zero = root / "ZERO" / "XY" / "Case_Summary.json"
            data = json.loads(zero.read_text())
            for status in ("COMPLETED_EXPLORATORY_RECORD", "COMPLETED_TRUNCATED_TRIAL"):
                data.update(status=status, full_record_duration_s=.005)
                zero.write_text(json.dumps(data))
                saved_probe = review_isolation_runs(root)["probe_results"][0]
                self.assertEqual(saved_probe["status"], "INCOMPLETE")
                self.assertFalse(saved_probe["full_record_completed"])


if __name__ == "__main__":
    unittest.main()
