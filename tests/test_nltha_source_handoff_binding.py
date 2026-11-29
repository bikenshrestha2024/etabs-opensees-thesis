"""Source handoff tests using actual local bytes; not a native building run."""
import hashlib
import tempfile
import unittest
from pathlib import Path

from components.inputs.project_output_layout import sha256_file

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


    def test_selected_destination_symlink_rejected(self):
        for name in (REQUIRED_SOURCE_FILES[0], OPTIONAL_SOURCE_FILES[0]):
            for existing in (True, False):
                with self.subTest(name=name, existing=existing), tempfile.TemporaryDirectory() as td:
                    root=Path(td);src=root/'source';dst=root/'stage';src.mkdir();dst.mkdir()
                    for filename in (*REQUIRED_SOURCE_FILES, name):
                        (src/filename).write_text(filename)
                    target=src/name if existing else root/'outside.json'
                    try:
                        (dst/name).symlink_to(target)
                    except (OSError, NotImplementedError) as exc:
                        self.skipTest(f'Symlink unavailable: {exc}')
                    before=list(dst.iterdir())
                    with self.assertRaisesRegex(FileExistsError, 'symlink'):
                        stage_existing_model_sources(src,dst,expected_fingerprints=source_file_fingerprints(src))
                    self.assertEqual(list(dst.iterdir()),before)
                    self.assertTrue((dst/name).is_symlink())
                    if not existing:self.assertFalse(target.exists())
                    self.assertEqual((src/name).read_text(),name)

    def test_regular_staging_still_idempotent(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);src=root/'source';dst=root/'stage';src.mkdir()
            for name in (*REQUIRED_SOURCE_FILES,*OPTIONAL_SOURCE_FILES):(src/name).write_text(name)
            expected=source_file_fingerprints(src)
            self.assertEqual(stage_existing_model_sources(src,dst,expected_fingerprints=expected),expected)
            self.assertEqual(stage_existing_model_sources(src,dst,expected_fingerprints=expected),expected)
            self.assertTrue(all((dst/name).is_file() and not (dst/name).is_symlink() for name in expected))

    def test_shared_digest_owner(self):
        self.assertIs(source_sha256, sha256_file)

    def test_digest_bytes_and_missing_file(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / 'source.bin'
            for data in (b'', b'\x00\xff\r\n', b'x' * 1048576 + b'\x00\xff'):
                with self.subTest(size=len(data)):
                    path.write_bytes(data)
                    self.assertEqual(source_sha256(path), hashlib.sha256(data).hexdigest())
                    self.assertEqual(source_sha256(str(path)), sha256_file(path))
            path.unlink()
            with self.assertRaises(FileNotFoundError):
                source_sha256(path)

    def test_source_set_and_stage_bytes(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td); src = root / 'source'; src.mkdir(); dst = root / 'stage'
            expected = {}
            for name in (*REQUIRED_SOURCE_FILES, *OPTIONAL_SOURCE_FILES):
                data = name.encode() + b'\x00\xff' * 524289
                (src / name).write_bytes(data)
                expected[name] = hashlib.sha256(data).hexdigest()
            self.assertEqual(source_file_fingerprints(src), expected)
            self.assertEqual(stage_existing_model_sources(src, dst, expected_fingerprints=expected), expected)
            self.assertEqual(stage_existing_model_sources(src, dst, expected_fingerprints=expected), expected)
            self.assertEqual({n: sha256_file(dst / n) for n in expected}, expected)


if __name__=='__main__':
    unittest.main()
