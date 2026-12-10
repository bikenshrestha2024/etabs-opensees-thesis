"""NLTHA preflight names every missing required source file at once. [REF source_model_handoff.required_source_files]"""
import tempfile
import unittest
from pathlib import Path

from components.nonlinear_time_history.source_model_handoff import REQUIRED_SOURCE_FILES, missing_source_files, required_source_files


class MissingSourceReport(unittest.TestCase):
    def test_all_missing_files_listed_in_one_error(self):
        with tempfile.TemporaryDirectory() as d:
            for name in REQUIRED_SOURCE_FILES[:3]:
                (Path(d) / name).write_text("{}")
            with self.assertRaises(FileNotFoundError) as cm:
                required_source_files(d)
            msg = str(cm.exception)
            self.assertIn("3 required", msg)
            for name in REQUIRED_SOURCE_FILES[3:]:
                self.assertIn(name, msg)
            for name in REQUIRED_SOURCE_FILES[:3]:
                self.assertNotIn(name, msg)
            self.assertIn("Windows", msg)   # says where the files come from; never fabricated

    def test_missing_source_files_helper_and_complete_folder_passes(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(missing_source_files(d), list(REQUIRED_SOURCE_FILES))
            for name in REQUIRED_SOURCE_FILES:
                (Path(d) / name).write_text("{}")
            self.assertEqual(missing_source_files(d), [])
            self.assertEqual(required_source_files(d), Path(d).resolve())


if __name__ == "__main__":
    unittest.main()
