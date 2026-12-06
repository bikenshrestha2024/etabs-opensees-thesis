"""Offline integrity checks for private Studio evidence import.

No solver, ETABS or confidential source model required.
"""
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

from import_verified_runs import EXPECTED, validate_directory


def fixture(folder):
    for case, count in EXPECTED.items():
        analytical = case == "B12"
        r = {
            "case_id": case,
            "status": "ANALYTICAL_PASS" if analytical else "PASS",
            "solver": "NONE_ANALYTICAL_ONLY" if analytical else "OpenSeesPy",
            "solver_version": "NOT_APPLICABLE" if analytical else "3.8.0",
            "etabs_native_equivalence": "NOT_VERIFIED",
            "metrics": [{"metric": "synthetic", "actual": 1.0, "expected": 1.0,
                         "passed": True} for _ in range(count)],
            "source_sha256": {
                "ETABS_OpenSees_Verification_Studio_ALL_IN_ONE.py": "a" * 64
            },
            "software_version": "2.1.0-single-file",
            "tolerance_relative": .01,
        }
        (pathlib.Path(folder) / (case + ".json")).write_text(json.dumps(r))


class TestEvidenceImport(unittest.TestCase):
    def test_cli_routes_run_folder_summary_to_owning_export(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d).resolve()
            cases = root / "run" / "cases"
            cases.mkdir(parents=True)
            fixture(cases)
            selection = root / "export" / "04_MODAL" / "RUNS" / "ULS"
            selection.mkdir(parents=True)
            script = pathlib.Path(__file__).with_name("import_verified_runs.py").resolve()
            imported = subprocess.run(
                [sys.executable, str(script), "--results", str(cases.parent), "--project", str(selection)],
                cwd=root, capture_output=True, text=True, timeout=20,
            )
            self.assertEqual(imported.returncode, 0, imported.stderr)
            summary = (root / "export" / "REVIEW_MAIN" / "VERIFICATION_STUDIO" /
                       "B01_B12_COMPONENT_EVIDENCE_SUMMARY.json")
            report = json.loads(summary.read_text(encoding="utf-8"))
            self.assertEqual(report["metrics_passed"], 58)
            self.assertEqual(report["thesis_model_equivalence"], "NOT_VERIFIED")
            self.assertFalse((selection / "REVIEW_MAIN").exists())

    def test_partial_run_discovers_cases_even_when_b01_is_missing(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            cases = root / "cases"
            cases.mkdir()
            fixture(cases)
            (cases / "B01.json").unlink()

            report = validate_directory(root)

            self.assertEqual(report["status"], "EVIDENCE_REJECTED")
            self.assertEqual(report["native_component_cases_passed"], 10)
            self.assertEqual(report["issues"], ["B01: MISSING_RESULT"])

    def test_case_files_at_both_levels_require_an_explicit_selection(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            cases = root / "cases"
            cases.mkdir()
            fixture(cases)
            (root / "B12.json").write_bytes((cases / "B12.json").read_bytes())
            with self.assertRaisesRegex(ValueError, "both levels"):
                validate_directory(root)
            self.assertEqual(validate_directory(cases)["status"], "EVIDENCE_CONSISTENT")

    def test_linked_case_files_are_refused(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            fixture(root)
            source = root / "B01.json"
            original = source.rename(root / "other.json")
            try:
                source.symlink_to(original)
            except (NotImplementedError, OSError):
                self.skipTest("Host does not support file symlinks")
            report = validate_directory(root)
            self.assertEqual(report["status"], "EVIDENCE_REJECTED")
            self.assertIn("B01: LINKED_RESULT_REFUSED", report["issues"])

    def test_cli_refuses_to_replace_case_files_or_hardlink_aliases(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            fixture(root)
            source = root / "B01.json"
            content = source.read_bytes()
            alias = root / "alias.json"
            targets = [source]
            try:
                os.link(source, alias)
            except (NotImplementedError, OSError):
                pass
            else:
                targets.append(alias)
            script = pathlib.Path(__file__).with_name("import_verified_runs.py").resolve()

            for target in targets:
                with self.subTest(target=target.name):
                    source.write_bytes(content)
                    imported = subprocess.run(
                        [sys.executable, str(script), "--results", str(root), "--out", str(target)],
                        capture_output=True, text=True, timeout=20,
                    )
                    self.assertEqual(imported.returncode, 2, imported.stdout)
                    self.assertEqual(source.read_bytes(), content)
                    self.assertEqual(target.read_bytes(), content)

    def test_cli_only_replaces_its_own_summaries(self):
        with tempfile.TemporaryDirectory() as d:
            run = pathlib.Path(d) / "cases"
            run.mkdir()
            fixture(run)
            target = run.parent / "review.json"
            target.write_bytes(b'{"unrelated": true}')
            script = pathlib.Path(__file__).with_name("import_verified_runs.py").resolve()
            command = [sys.executable, str(script), "--results", str(run), "--out", str(target)]

            blocked = subprocess.run(command, capture_output=True, text=True, timeout=20)
            self.assertEqual(blocked.returncode, 2, blocked.stdout)
            self.assertEqual(target.read_bytes(), b'{"unrelated": true}')
            target.unlink()

            for _ in range(2):
                imported = subprocess.run(command, capture_output=True, text=True, timeout=20)
                self.assertEqual(imported.returncode, 0, imported.stderr)
                self.assertEqual(json.loads(target.read_text())["metrics_passed"], 58)

    def test_rejected_summary_does_not_copy_untrusted_status_or_versions(self):
        with tempfile.TemporaryDirectory() as d:
            fixture(d)
            marker = "C:/private/project/source-model.EDB"
            case = pathlib.Path(d) / "B01.json"
            data = json.loads(case.read_text())
            for field in ("status", "software_version", "solver_version"):
                with self.subTest(field=field):
                    case.write_text(json.dumps({**data, field: marker}))
                    report = validate_directory(d)
                    self.assertEqual(report["status"], "EVIDENCE_REJECTED")
                    self.assertNotIn(marker, json.dumps(report))

    def test_valid_complete_12_case_archive(self):
        with tempfile.TemporaryDirectory() as d:
            fixture(d)
            out = validate_directory(d)
            self.assertEqual(out["status"], "EVIDENCE_CONSISTENT")
            self.assertEqual(out["native_component_cases_passed"], 11)
            self.assertEqual(out["analytical_only_cases_passed"], 1)
            self.assertEqual(out["metrics_passed"], 58)
            self.assertEqual(out["thesis_model_equivalence"], "NOT_VERIFIED")
            self.assertNotIn(d, json.dumps(out))

    def test_missing_case_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            fixture(d)
            (pathlib.Path(d) / "B06.json").unlink()
            self.assertEqual(validate_directory(d)["status"], "EVIDENCE_REJECTED")

    def test_mislabeled_analytical_case_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            fixture(d)
            path = pathlib.Path(d) / "B12.json"
            x = json.loads(path.read_text())
            x["status"] = "PASS"
            path.write_text(json.dumps(x))
            self.assertEqual(validate_directory(d)["status"], "EVIDENCE_REJECTED")

    def test_claim_of_etabs_equivalence_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            fixture(d)
            path = pathlib.Path(d) / "B01.json"
            x = json.loads(path.read_text())
            x["etabs_native_equivalence"] = "VERIFIED"
            path.write_text(json.dumps(x))
            self.assertEqual(validate_directory(d)["status"], "EVIDENCE_REJECTED")

    def test_mixed_source_hashes_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            fixture(d)
            path = pathlib.Path(d) / "B09.json"
            x = json.loads(path.read_text())
            x["source_sha256"]["ETABS_OpenSees_Verification_Studio_ALL_IN_ONE.py"] = "b" * 64
            path.write_text(json.dumps(x))
            self.assertIn("MIXED_OR_MISSING_STUDIO_SOURCE_HASHES",
                          validate_directory(d)["issues"])

    def test_false_pass_metric_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            fixture(d)
            path = pathlib.Path(d) / "B04.json"
            x = json.loads(path.read_text())
            x["metrics"][0]["actual"] = 1.5
            path.write_text(json.dumps(x))
            self.assertEqual(validate_directory(d)["status"], "EVIDENCE_REJECTED")

    def test_nonfinite_metric_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            fixture(d)
            path = pathlib.Path(d) / "B05.json"
            x = json.loads(path.read_text())
            x["metrics"][0]["actual"] = float("nan")
            path.write_text(json.dumps(x))
            self.assertEqual(validate_directory(d)["status"], "EVIDENCE_REJECTED")


if __name__ == "__main__":
    unittest.main()
