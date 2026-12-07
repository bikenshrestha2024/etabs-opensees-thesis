"""Deterministic tests for local ZIP evidence exports; no Tk/OpenSees needed."""
import json
import os
from unittest.mock import patch
import tempfile
import unittest
from pathlib import Path

from components.ui.history_review_tools import export_review_zip, saved_history_workbook
from zipfile import ZipFile


class HistoryReviewExportTests(unittest.TestCase):
    def test_published_flat_workbook_matches_nested_summary(self):
        from hashlib import sha256
        from components.inputs.output_contract import create_case_run

        with tempfile.TemporaryDirectory() as folder:
            for stage, module, version in (("LTHA", "Linear", "V115"),
                                           ("NLTHA", "Nonlinear", "V116")):
                with self.subTest(stage=stage):
                    run = create_case_run(folder, stage, "history", state="ULS", run_layout="STATE_RUN")
                    flat = run / "manual_export"
                    flat.mkdir()
                    stem = f"NBC105_{module}_Time_History"
                    workbook = flat / f"{stem}_{version}.xlsx"
                    workbook.write_bytes(b"current nested export")
                    (run / "03_EXCEL" / workbook.name).write_bytes(b"earlier owning-run report")
                    summary = flat / f"{stem}_Summary_{version}.json"
                    summary.write_text(json.dumps({"workbook_publication": {
                        "status": "PUBLISHED", "sha256": sha256(workbook.read_bytes()).hexdigest(),
                    }}), encoding="utf-8")
                    self.assertEqual(saved_history_workbook(summary), workbook)

    def test_saved_workbook_prefers_exact_canonical_companion(self):
        from components.inputs.output_contract import create_case_run

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            for stage, module, version, layout in (
                ("LTHA", "Linear", "V115", "STATE_RUN"),
                ("NLTHA", "Nonlinear", "V116", "CASE_RUN"),
            ):
                with self.subTest(stage=stage):
                    run = create_case_run(root, stage, "history", state="ULS", run_layout=layout)
                    stem = f"NBC105_{module}_Time_History"
                    summary = run / "02_RESULTS" / f"{stem}_Summary_{version}.json"
                    summary.write_text("{}", encoding="utf-8")
                    wrong_revision = summary.with_name(f"{stem}_V100.xlsx")
                    wrong_revision.touch()
                    exact_name = f"{stem}_{version}.xlsx"
                    expected = run / "03_EXCEL" / exact_name
                    expected.touch()
                    raw_copy = summary.with_name(exact_name)
                    raw_copy.touch()

                    self.assertEqual(saved_history_workbook(summary), expected)
                    expected.unlink()
                    self.assertEqual(saved_history_workbook(summary), raw_copy)
                    raw_copy.unlink()
                    self.assertIsNone(saved_history_workbook(summary))

    def test_legacy_summary_uses_only_exact_workbook_in_its_folder(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            run = root / "legacy_run"
            run.mkdir()
            summary = run / "NBC105_Linear_Time_History_Summary_V115.json"
            summary.write_text("{}", encoding="utf-8")
            expected_name = "NBC105_Linear_Time_History_V115.xlsx"
            (root / expected_name).touch()
            (run / "NBC105_Linear_Time_History_V114.xlsx").touch()
            (run / "NBC105_Nonlinear_Time_History_V115.xlsx").touch()
            self.assertIsNone(saved_history_workbook(summary))

            exact = run / expected_name
            exact.touch()
            self.assertEqual(saved_history_workbook(summary), exact)

    def test_canonical_history_children_export_the_same_run_evidence(self):
        from components.inputs.output_contract import create_case_run
        from components.ui.history_review_tools import choose_history_run_folder

        for analysis, stage, module in (("linear", "LTHA", "Linear"),
                                        ("nonlinear", "NLTHA", "Nonlinear")):
            with self.subTest(analysis=analysis), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                run = create_case_run(root, stage, "history", state="ULS", run_layout="STATE_RUN")
                config = run / "00_INPUT_SOURCE" / f"NBC105_{module}_Time_History_RunConfig.json"
                log = run / "01_LOGS" / f"NBC105_{module}_Time_History_Run_V115.log"
                result = run / "02_RESULTS" / f"NBC105_{module}_Time_History_Summary.json"
                config.write_text("{}")
                log.write_text("saved run log")
                result.write_text("{}")
                prior = run / "07_EXPORT_ZIP" / result.name
                prior.write_text("older extracted review")
                os.utime(config, (1_699_999_990, 1_699_999_990))
                os.utime(result, (1_700_000_000, 1_700_000_000))
                os.utime(log, (1_700_000_010, 1_700_000_010))
                os.utime(prior, (1_700_000_020, 1_700_000_020))

                self.assertEqual(choose_history_run_folder(root, analysis), run)
                self.assertEqual(choose_history_run_folder(result.parent, analysis), run)
                archive, manifest = export_review_zip(result.parent, analysis)
                repeated, run_manifest = export_review_zip(run, analysis)
                self.assertEqual(manifest, run_manifest)
                self.assertEqual(manifest["source_directory"], str(run))
                self.assertEqual(archive.parent, run / "07_EXPORT_ZIP")
                self.assertNotEqual(archive, repeated)
                for path in (config, log, result):
                    self.assertIn(path.relative_to(run).as_posix(),
                                  {row["path"] for row in manifest["files"]})

    def test_export_never_replaces_an_existing_revision(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "response.csv").write_text("time_s,ux_m\n0,0\n")
            target = root / "07_EXPORT_ZIP" / "Linear_Time_History_20261207_000000_000000.zip"
            target.parent.mkdir()
            with ZipFile(target, "x") as archive:
                archive.writestr("earlier_review.txt", "original evidence")
            previous = target.read_bytes()
            with patch("components.ui.history_review_tools.datetime") as clock:
                clock.now.return_value.strftime.return_value = "20261207_000000_000000"
                with self.assertRaises(FileExistsError):
                    export_review_zip(root, "linear")
            self.assertEqual(target.read_bytes(), previous)
            self.assertEqual(list(target.parent.iterdir()), [target])

    def test_zip_with_unlisted_extra_member_is_never_published(self):
        original_write = ZipFile.write
        for analysis in ("linear", "nonlinear"):
            with self.subTest(analysis=analysis), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                (root / "response.csv").write_text("time_s,ux_m\n0,0\n")

                def add_unlisted_member(archive, source, *args, **kwargs):
                    original_write(archive, source, *args, **kwargs)
                    archive.writestr("unexpected.txt", "unlisted fixture")

                with patch.object(ZipFile, "write", add_unlisted_member):
                    with self.assertRaisesRegex(OSError, "History ZIP members"):
                        export_review_zip(root, analysis)
                self.assertEqual(list((root / "07_EXPORT_ZIP").iterdir()), [])

    def test_zip_staging_fits_within_the_final_path_budget(self):
        original_write = ZipFile.write
        for analysis in ("linear", "nonlinear"):
            with self.subTest(analysis=analysis), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                (root / "response.csv").write_text("time_s,ux_m\n0,0\n")
                staged_archives = []

                def record_staged_path(archive, source, *args, **kwargs):
                    staged_archives.append(Path(archive.filename))
                    original_write(archive, source, *args, **kwargs)

                with patch.object(ZipFile, "write", record_staged_path):
                    final, _ = export_review_zip(root, analysis)
                self.assertTrue(final.is_file())
                self.assertEqual(len(staged_archives), 1)
                self.assertLessEqual(len(str(staged_archives[0])), len(str(final)))
                self.assertFalse(staged_archives[0].exists())

    def test_source_change_during_archive_copy_leaves_no_published_zip(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            response = root / "response.csv"
            response.write_text("time_s,ux_m\n0,0\n")
            write = ZipFile.write

            def change_response(archive, file, *args, **kwargs):
                if Path(file) == response.resolve():
                    self.assertEqual(list((root / "07_EXPORT_ZIP").glob("*.zip")), [])
                    response.write_text("time_s,ux_m\n0,1\n")
                return write(archive, file, *args, **kwargs)

            with patch.object(ZipFile, "write", change_response):
                with self.assertRaisesRegex(OSError, "response.csv"):
                    export_review_zip(root, "linear")
            self.assertEqual(list((root / "07_EXPORT_ZIP").iterdir()), [])

    def test_preserves_originals_and_excludes_archives(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "case").mkdir()
            (root / "case" / "response.csv").write_text("time_s,ux_m\n0,0\n")
            (root / "case" / "run.log").write_text("TRUNCATED_DIAGNOSTIC_NOT_CODE_ACCEPTANCE")
            (root / "private.pem").write_text("not-an-actual-key")
            (root / "old.zip").write_bytes(b"dummy")
            zip_path, manifest = export_review_zip(root, "linear")
            self.assertTrue(zip_path.is_file())
            timing_log = root / "00_PROCESSING_METADATA" / "Processing_Timings_V130.jsonl"
            timing = json.loads(timing_log.read_text())
            self.assertEqual((timing["stage"], timing["status"]), ("History review ZIP export", "completed"))
            self.assertTrue((root / "case" / "response.csv").is_file())
            self.assertEqual(manifest["status"], "REVIEW_EVIDENCE_NOT_ENGINEERING_ACCEPTANCE")
            with ZipFile(zip_path) as z:
                self.assertIn("Linear_Time_History/Tables/case/response.csv", z.namelist())
                self.assertIn("Linear_Time_History/Logs/case/run.log", z.namelist())
                self.assertNotIn("private.pem", z.namelist())
                self.assertNotIn("old.zip", z.namelist())
                details = json.loads(z.read("REVIEW_EVIDENCE_MANIFEST.json"))
                self.assertEqual(len(details["files"]), 2)
                self.assertEqual(len(details["excluded"]), 2)
            newer, _ = export_review_zip(root, "linear")
            self.assertNotEqual(newer, zip_path)
            with ZipFile(newer) as z:
                self.assertNotIn(zip_path.name, z.namelist())

    def test_latest_run_selected_without_unrelated_modules(self):
        from components.ui.history_review_tools import choose_history_run_folder
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            lth = root / "LTH_ULS_Trial_0001"
            esm = root / "ESM"
            lth.mkdir();esm.mkdir()
            (lth / "NBC105_Linear_Time_History_Summary_V115.json").write_text("{}")
            (esm / "NBC105_ESM_Calculation.json").write_text("{}")
            self.assertEqual(choose_history_run_folder(root, "linear"), lth)
            with self.assertRaises(FileNotFoundError):
                choose_history_run_folder(root, "nonlinear")

    def test_history_selection_matches_original_with_ties_and_exclusions(self):
        from components.ui.history_review_tools import choose_history_run_folder

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            for i in range(6):
                run = root / f"run_{i}"
                run.mkdir()
                for j in range(20):
                    (run / f"response_{j}.csv").touch()
                for module in ("Linear", "Nonlinear"):
                    p = run / (module + "_Time_History_RunConfig.json")
                    p.touch()
                    os.utime(p, (1000+i//2, 1000+i//2))
                archive = run / "Review_ZIPs"
                archive.mkdir()
                p = archive / "Linear_Time_History_Summary.json"
                p.touch()
                os.utime(p, (9999, 9999))
            (root / "Linear_Time_History_RunConfig.json").mkdir()
            try:
                (root / "Nonlinear_Time_History_RunConfig.json").symlink_to(
                    root / "run_5" / "Nonlinear_Time_History_RunConfig.json")
            except (OSError, NotImplementedError):
                # Windows may deny symlink creation; other checks still run.
                pass
            for analysis, module in (("linear", "Linear"), ("nonlinear", "Nonlinear")):
                original = [
                    p for p in root.rglob("*")
                    if p.is_file() and not p.is_symlink()
                    and "Review_ZIPs" not in p.parts
                    and module + "_Time_History_" in p.name
                    and (p.name.endswith(".log") or p.name.endswith(".json"))
                    and any(token in p.name for token in ("RunConfig", "Run_V", "Summary"))
                ]
                original.sort(key=lambda p: p.stat().st_mtime, reverse=True)
                self.assertEqual(choose_history_run_folder(root, analysis),
                                 original[0].parent)
                self.assertIn(original[0].parent.name, ("run_4", "run_5"))

    def test_unrelated_file_metadata_not_queried(self):
        from components.ui.history_review_tools import choose_history_run_folder

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "unrelated.csv").touch()
            (root / "Linear_Time_History_Summary.json").touch()
            original_is_file = Path.is_file

            def checked_is_file(path):
                if path.name == "unrelated.csv":
                    raise AssertionError("Unrelated file metadata queried")
                return original_is_file(path)

            with patch.object(Path, "is_file", checked_is_file):
                self.assertEqual(choose_history_run_folder(root, "linear"), root.resolve())

    def test_rejects_unrecognized_module(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(KeyError):
                export_review_zip(folder, "unknown")


if __name__ == "__main__":
    unittest.main()
