"""Cross-stage output-path ownership regression without ETABS/OpenSees runtime."""
import tempfile
import unittest
from pathlib import Path

from components.inputs.output_contract import create_case_run
from tools.audit_stage_output_migration import audit_stage_migration
from tools.audit_uniform_output_structure import audit_export_layout


class UniformOutputStructureTests(unittest.TestCase):
    def test_project_audits_count_compact_and_historical_runs_once(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            expected_runs = {}
            for stage in ("MODAL", "MRSM", "LTHA", "NLTHA"):
                historical = create_case_run(
                    root, stage, "20261205T120000Z_0123abcd", state="ULS",
                )
                compact = create_case_run(root, stage, "M0", state="ULS",
                                          run_layout="STATE_RUN")
                expected_runs[stage] = {historical, compact}

            # A review copy of a manifest in a result artifact is not a run.
            copied = compact / "02_RESULTS" / "snapshot" / "00_INPUT_SOURCE" / "CASE_MANIFEST.json"
            copied.parent.mkdir(parents=True)
            manifest = compact / "00_INPUT_SOURCE" / "CASE_MANIFEST.json"
            copied.write_bytes(manifest.read_bytes())

            structure = audit_export_layout(root)
            migration = audit_stage_migration(root)
            self.assertEqual(structure["issues"], [])
            self.assertEqual(migration["summary"]["invalid_case_contract_count"], 0)
            for stage, expected in expected_runs.items():
                with self.subTest(stage=stage):
                    layout = next(row for row in structure["stages"] if row["stage"] == stage)
                    audit = next(row for row in migration["stages"] if row["stage"] == stage)
                    self.assertCountEqual([root / row["relative_run"] for row in layout["cases"]],
                                          expected)
                    self.assertCountEqual([Path(row["run"]) for row in audit["cases"]], expected)

    def test_project_audits_report_one_missing_manifest_per_compact_run(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            partial = create_case_run(root, "MODAL", "PARTIAL", state="ULS",
                                      run_layout="STATE_RUN")
            manifest = partial / "00_INPUT_SOURCE" / "CASE_MANIFEST.json"
            manifest.unlink()
            empty_run = partial.parent / "20261205T120000Z_0123abcd"
            empty_run.mkdir()

            structure = audit_export_layout(root)
            self.assertEqual(structure["case_counts"]["MODAL"], 2)
            self.assertCountEqual(
                [(row["run"], row["details"]) for row in structure["issues"]],
                [(run.relative_to(root).as_posix(), ["MISSING_CASE_MANIFEST"])
                 for run in (partial, empty_run)],
            )
            migration = audit_stage_migration(root)
            self.assertEqual(migration["summary"]["missing_run_manifest_count"], 2)
            self.assertEqual(migration["summary"]["run_manifest_count"], 0)
            self.assertFalse(manifest.exists())

    def test_misplaced_manifest_does_not_hide_a_historical_run(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            run = create_case_run(root, "MODAL", "LEGACY_CASE", state="ULS")
            misplaced = run.parent / "00_INPUT_SOURCE" / "CASE_MANIFEST.json"
            misplaced.parent.mkdir()
            misplaced.write_text("{", encoding="utf-8")

            structure = audit_export_layout(root)
            modal = next(row for row in structure["stages"] if row["stage"] == "MODAL")
            self.assertIn(run.relative_to(root).as_posix(),
                          [row["relative_run"] for row in modal["cases"] if row["manifest_valid"]])
            migration = audit_stage_migration(root)
            self.assertEqual(migration["summary"]["run_manifest_count"], 1)
            self.assertEqual(migration["summary"]["invalid_case_contract_count"], 1)

    def test_historical_case_with_compact_name_keeps_its_missing_run_path(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            run = root / "04_MODAL" / "RUNS" / "ULS" / "20261205T120000Z_0123abcd" / "run001"
            (run / "00_INPUT_SOURCE").mkdir(parents=True)

            self.assertEqual(audit_export_layout(root)["issues"][0]["run"],
                             run.relative_to(root).as_posix())
            migration = audit_stage_migration(root)
            modal = next(row for row in migration["stages"] if row["stage"] == "MODAL")
            self.assertEqual(modal["unreadable_or_invalid_manifests"], [{
                "manifest": (run / "00_INPUT_SOURCE" / "CASE_MANIFEST.json").relative_to(root).as_posix(),
                "problem": "MISSING_CASE_MANIFEST",
            }])

    def test_every_active_stage_uses_same_run_folder_contract(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/"export";root.mkdir()
            for stage in ("ETABS_EXPORT","GRAVITY","ESM","MODAL","MRSM","LTHA","NLTHA"):
                run=create_case_run(root,stage,"TEST_CASE",state="ULS",
                                    units="kN-m-s")
                self.assertEqual(run.parent.parent.parent.name,"RUNS")
                self.assertTrue((run/"00_INPUT_SOURCE"/"CASE_MANIFEST.json").is_file())
                self.assertTrue((run/"02_RESULTS").is_dir())
            report=audit_export_layout(root)
            self.assertFalse(report["issues"],report["issues"])
            for name in ("ETABS_EXPORT","GRAVITY","ESM","MODAL","MRSM","LTHA","NLTHA"):
                self.assertEqual(report["case_counts"][name],1)

    def test_missing_or_corrupted_manifest_is_flagged_without_changes(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);run=create_case_run(root,"GRAVITY","REVIEW",
                                             state="ULS",units="kN-m-s")
            manifest=run/"00_INPUT_SOURCE"/"CASE_MANIFEST.json"
            original=manifest.read_bytes()
            self.assertFalse(audit_export_layout(root)["issues"])
            manifest.unlink()
            report=audit_export_layout(root)
            self.assertTrue(report["issues"])
            self.assertFalse(manifest.exists())
            manifest.write_bytes(original)
            self.assertFalse(audit_export_layout(root)["issues"])

    def test_unclassified_root_artifacts_reported_without_migration(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            artifact=root/"old_scaling_output.xlsx"
            artifact.write_bytes(b"private legacy workbook placeholder")
            report=audit_export_layout(root)
            self.assertEqual(len(report["loose_root_artifacts"]),1)
            self.assertEqual(report["loose_root_artifacts"][0]["relative_path"],
                             artifact.name)
            self.assertIn("ROOT_LEVEL_ARTIFACTS_NEED_OWNER_REVIEW",
                          report["review_flags"])
            self.assertEqual(artifact.read_bytes(),
                             b"private legacy workbook placeholder")
            self.assertFalse(report["issues"])

    def test_flat_stage_artifacts_are_listed_without_relocation(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            folder=root/"05_MRSM";folder.mkdir()
            old=folder/"MRSM_legacy_results.json"
            old.write_text('{"legacy":true}',encoding="utf-8")
            report=audit_export_layout(root)
            row=next(x for x in report["stages"] if x["stage"]=="MRSM")
            self.assertEqual(row["loose_stage_artifacts"][0]["filename"],
                             old.name)
            self.assertEqual(old.read_text(encoding="utf-8"),
                             '{"legacy":true}')
            self.assertFalse(report["issues"])

    def test_historical_dirs_are_visible_but_never_relocated(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            legacy=root/"OpenSees_Analysis_Results"
            beam=root/"01_ETABS_EXPORT"/"03_BEAM_FORCES"
            legacy.mkdir();beam.mkdir(parents=True)
            report=audit_export_layout(root)
            by_stage={row["stage"]:row for row in report["stages"]}
            self.assertIn("OpenSees_Analysis_Results",
                          by_stage["GRAVITY"]["historical_locations"])
            self.assertIn("01_ETABS_EXPORT/03_BEAM_FORCES",
                          by_stage["ETABS_EXPORT"]["historical_locations"])
            self.assertTrue(legacy.is_dir())
            self.assertTrue(beam.is_dir())


if __name__=="__main__":
    unittest.main()
