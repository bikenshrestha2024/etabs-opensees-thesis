"""Every delegating hash helper returns exactly hashlib's SHA-256 of the file bytes.

[REF none: standard library SHA-256; no literature basis]
"""
import hashlib
import importlib
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from components.shared.file_hashing import DELEGATING_HELPERS, sha256_file


class SharedFileHashingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        root = Path(cls.folder.name)
        cls.cases = {}
        for name, data in (("empty.bin", b""), ("small.bin", b"abc\x00\xff" * 7),
                           ("large.bin", os.urandom(2 * 1024 * 1024 + 123))):
            path = root / name
            path.write_bytes(data)
            cls.cases[path] = hashlib.sha256(data).hexdigest()

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def test_shared_helper_matches_hashlib_across_block_boundaries(self):
        for path, expected in self.cases.items():
            self.assertEqual(sha256_file(path), expected, path.name)
            self.assertEqual(sha256_file(str(path)), expected, path.name)

    def test_small_files_avoid_the_stream_buffer_and_larger_files_continue_after_prefix(self):
        path = Path(self.folder.name) / "prefix-boundary.bin"
        for size, uses_stream_buffer in ((8191, False), (8192, True), (8193, True)):
            with self.subTest(size=size):
                payload = (bytes(range(251)) * 33)[:size]
                path.write_bytes(payload)
                with patch.object(hashlib, "file_digest", wraps=hashlib.file_digest) as file_digest:
                    self.assertEqual(sha256_file(path), hashlib.sha256(payload).hexdigest())
                self.assertEqual(file_digest.called, uses_stream_buffer)

    def test_short_reads_continue_until_eof(self):
        from unittest.mock import MagicMock

        stream = MagicMock()
        stream.__enter__.return_value = stream
        stream.read.side_effect = [b"abc", b"def", b""]
        with patch.object(Path, "open", return_value=stream):
            self.assertEqual(sha256_file("fixture.bin"), hashlib.sha256(b"abcdef").hexdigest())
        self.assertEqual(stream.read.call_count, 3)

    def test_missing_file_raises_oserror(self):
        with self.assertRaises(OSError):
            sha256_file(Path(self.folder.name) / "missing.bin")

    def test_every_delegating_helper_matches_hashlib(self):
        imported = 0
        for module_name, function_name in DELEGATING_HELPERS:
            try:
                module = importlib.import_module(module_name)
            except ImportError as exc:       # a GUI module without tkinter, for example
                self.skipTest_reason = str(exc)
                continue
            imported += 1
            function = getattr(module, function_name)
            for path, expected in self.cases.items():
                self.assertEqual(function(path), expected, f"{module_name}.{function_name} {path.name}")
        self.assertGreaterEqual(imported, len(DELEGATING_HELPERS) - 2)

    def test_listed_helpers_exist_and_no_private_copy_loop_remains(self):
        for module_name, function_name in DELEGATING_HELPERS:
            source = (Path(__file__).resolve().parents[1] / (module_name.replace(".", "/") + ".py")).read_bytes().decode("utf-8-sig")
            start = source.index(f"def {function_name}(")
            body = source[start:start + 700]
            self.assertIn("sha256_file", body, f"{module_name}.{function_name} does not delegate")
            self.assertNotIn("hashlib.sha256(", body.split("\ndef ")[0], module_name)


if __name__ == "__main__":
    unittest.main()
