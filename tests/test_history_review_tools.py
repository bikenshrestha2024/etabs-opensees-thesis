"""Deterministic tests for local ZIP evidence exports; no Tk/OpenSees needed."""
import json
import os
from unittest.mock import patch
import tempfile
import unittest
from pathlib import Path

from components.ui.history_review_tools import export_review_zip
from zipfile import ZipFile


class HistoryReviewExportTests(unittest.TestCase):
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
