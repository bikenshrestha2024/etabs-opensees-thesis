"""Source handoff tests using actual local bytes; not a native building run."""
import tempfile
import unittest
from pathlib import Path

from components.nonlinear_time_history.source_model_handoff import (
    REQUIRED_SOURCE_FILES, OPTIONAL_SOURCE_FILES, source_sha256,
    source_file_fingerprints, stage_existing_model_sources,
)


class HandoffBindingTests(unittest.TestCase):
    def test_stale_optional_rejected(self):
        for filename in OPTIONAL_SOURCE_FILES:
            with self.subTest(filename=filename), tempfile.TemporaryDirectory() as td:
                root=Path(td);src=root/'source';dst=root/'stage';src.mkdir();dst.mkdir()
                for name in REQUIRED_SOURCE_FILES:(src/name).write_text(name)
                stale=dst/filename;stale.write_text('stale')
                with self.assertRaises(FileExistsError):stage_existing_model_sources(src,dst)
                self.assertEqual(list(dst.iterdir()),[stale]);self.assertEqual(stale.read_text(),'stale')

    def test_changed_bound_sources_rejected(self):
        for filename in (*REQUIRED_SOURCE_FILES, *OPTIONAL_SOURCE_FILES):
            with self.subTest(filename=filename), tempfile.TemporaryDirectory() as td:
                root=Path(td);src=root/'source';dst=root/'stage';src.mkdir()
                for name in REQUIRED_SOURCE_FILES:(src/name).write_text(name)
                expected=source_file_fingerprints(src)
                (src/filename).write_text('changed')
                with self.assertRaises(ValueError):
                    stage_existing_model_sources(src,dst,expected_fingerprints=expected)
                self.assertFalse(dst.exists())

    def test_valid_sources(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);src=root/'source';dst=root/'stage';src.mkdir()
            for name in (*REQUIRED_SOURCE_FILES,*OPTIONAL_SOURCE_FILES):(src/name).write_text(name)
            expected={name:source_sha256(src/name) for name in (*REQUIRED_SOURCE_FILES,*OPTIONAL_SOURCE_FILES)}
            self.assertEqual(source_file_fingerprints(src),expected)
            self.assertEqual(stage_existing_model_sources(src,dst),expected)
            self.assertEqual(stage_existing_model_sources(src,dst,expected_fingerprints=expected),expected)
            (src/OPTIONAL_SOURCE_FILES[0]).unlink()
            with self.assertRaises(ValueError):
                stage_existing_model_sources(src,root/'new',expected_fingerprints=expected)
            self.assertFalse((root/'new').exists())


if __name__=='__main__':
    unittest.main()
