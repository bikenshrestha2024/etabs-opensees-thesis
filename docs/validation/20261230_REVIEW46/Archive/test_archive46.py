"""Synthetic inputs and a memory-only fake release. No project imports or network."""
import hashlib
import json
from pathlib import Path
import re
import tempfile
import unittest
import zipfile

import archive46 as mod

ID = "L5R40_M5_Kocaeli_XY_ULS_1"
NAME = "trial_" + ID + "_0123456789ab.zip"


class Example:
    SCOPE = "Synthetic test only"
    PRIVATE = re.compile("sensitive")
    dump = staticmethod(mod.canonical)
    url = staticmethod(lambda name: f"https://github.com/{mod.REPO}/releases/download/{mod.TAG}/{name}")

    def __init__(self, root):
        self.HERE = root / "previous"
        self.HERE.mkdir()
        self.data = root / "sample.f64"
        self.data.write_bytes(b"finite synthetic records" * 4000)
        self.pin = mod.digest(self.data)
        self.stages = 0
        self.defer = False
        self.ra = self

    def resources(self, extra=0):
        if extra and self.defer:
            raise RuntimeError("reserve")

    def evidence(self, key):
        assert key == ID
        meta = dict(job=key, name=NAME[:-4], run=key[6:], model_sha256="b"*64, finished_sha256="a"*64)
        return meta, [("SignedCuts/Actions.f64", self.data)], self.pin

    def write_asset(self, z, name, source):
        self.stages += 1
        with source.open("rb") as src, z.open(zipfile.ZipInfo(name), "w", force_zip64=True) as dst:
            for block in iter(lambda: src.read(1024), b""):
                dst.write(block)
        return dict(file=name, sha256=mod.digest(source), source_sha256=mod.digest(source))

    def inspect(self, src, meta, files, pin):
        with zipfile.ZipFile(src) as z:
            assert z.testzip() is None
            assert hashlib.sha256(z.read(files[0][0])).hexdigest() == pin
            assert json.loads(z.read("Archive.json"))["job"] == ID


class Fake:
    def __init__(self):
        self.listings = self.pushes = self.checks = 0
        self.remote = None
        self.mode = ""

    def existing(self, name):
        self.listings += 1
        assert name == NAME
        return self.remote

    def upload(self, name, stream, size):
        assert self.remote is None
        self.pushes += 1
        if self.mode == "before":
            raise ConnectionError
        self.body = stream.read()
        assert len(self.body) == size
        self.remote = dict(name=name, size=size, digest="sha256:" + hashlib.sha256(self.body).hexdigest(),
                           state="uploaded", browser_download_url=Example.url(name))
        if self.mode == "after":
            raise ConnectionError
        return self.remote

    def readback(self, name):
        self.checks += 1
        assert name == NAME
        yield self.body[:21]
        if self.mode == "corrupt":
            yield b"?" * (len(self.body)-21)
        elif self.mode != "short":
            yield self.body[21:]


class Test(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=mod.HERE, prefix="synthetic-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.out = self.root / "next"
        self.out.mkdir()
        self.old = Example(self.root)
        self.remote = Fake()
        self.receipt = self.out / ID / (NAME + ".verified.json")

    def write(self):
        return mod.publish(ID, old=self.old, out=self.out, remote=self.remote)

    def tearDown(self):
        self.assertEqual(list(self.out.rglob("*.zip")), [])
        self.assertEqual(list(self.out.rglob("*.stage")), [])
        self.assertTrue(self.old.data.exists())

    def test_preflight(self):
        self.assertEqual(mod.publish(ID, old=self.old, out=self.out)[0], "offline preflight")
        self.assertEqual(list(self.out.iterdir()), [])
        self.assertEqual(self.old.stages, 0)

    def test_publish_once(self):
        proof = self.write()[1]
        self.assertEqual(proof, self.write()[1])
        self.assertEqual((self.remote.pushes, self.remote.checks, self.old.stages, self.remote.listings), (1, 1, 1, 1))
        self.assertEqual(self.old.pin, mod.digest(self.old.data))

    def test_lost_upload_response(self):
        self.remote.mode = "after"
        with self.assertRaises(ConnectionError):
            self.write()
        self.assertFalse(self.receipt.exists())
        self.write()
        self.assertEqual((self.remote.pushes, self.remote.checks, self.old.stages), (1, 1, 1))

    def test_no_upload_rebuilds_temporary_only(self):
        self.remote.mode = "before"
        with self.assertRaises(ConnectionError):
            self.write()
        initial = (self.out / ID / "Prepared.json").read_bytes()
        self.remote.mode = ""
        self.write()
        self.assertEqual(initial, (self.out / ID / "Prepared.json").read_bytes())
        self.assertEqual(self.remote.checks, 1)

    def test_change_after_upload(self):
        self.remote.mode = "after"
        with self.assertRaises(ConnectionError):
            self.write()
        self.old.data.write_bytes(b"changed records")
        with self.assertRaisesRegex(ValueError, "Local sources changed"):
            self.write()
        self.assertEqual((self.remote.pushes, self.remote.checks), (1, 0))
        self.assertFalse(self.receipt.exists())

    def test_remote_already_exists_without_local_proof(self):
        self.remote.mode = "after"
        with self.assertRaises(ConnectionError):
            self.write()
        (self.out / ID / "Prepared.json").rename(self.root / "saved-prep.json")
        self.assertEqual(self.write()[0], "verified release")
        self.assertEqual((self.remote.pushes, self.remote.checks), (1, 1))

    @unittest.skipUnless(mod.os.name == "nt", "Windows file locks")
    def test_readonly_previous_lock(self):
        import msvcrt
        path = self.old.HERE / "Archive.lock"
        path.touch(exist_ok=False)
        with path.open("rb") as hold, path.open("a+b") as rival:
            msvcrt.locking(hold.fileno(), msvcrt.LK_NBLCK, 1)
            with self.assertRaises(OSError):
                msvcrt.locking(rival.fileno(), msvcrt.LK_NBLCK, 1)
        self.assertEqual(path.stat().st_size, 0)

    def test_short_read_then_retry(self):
        self.remote.mode = "short"
        with self.assertRaisesRegex(ValueError, "Readback"):
            self.write()
        self.assertFalse(self.receipt.exists())
        self.remote.mode = ""
        self.write()
        self.assertEqual((self.remote.pushes, self.old.stages), (1, 1))

    def test_bad_digest(self):
        self.remote.mode = "corrupt"
        with self.assertRaisesRegex(ValueError, "Readback"):
            self.write()
        self.assertFalse(self.receipt.exists())

    def test_name_conflict(self):
        self.remote.remote = dict(name=NAME, size=34, state="uploaded")
        with self.assertRaisesRegex(ValueError, "Remote asset"):
            self.write()
        self.assertEqual((self.remote.pushes, self.remote.checks), (0, 0))

    def test_legacy(self):
        proof = self.write()[1]
        prior = self.old.HERE / ID
        prior.mkdir()
        self.receipt.rename(prior / self.receipt.name)
        package = prior / NAME
        package.write_bytes(self.remote.body)
        self.assertEqual(proof, self.write()[1])
        self.assertEqual(package.read_bytes(), self.remote.body)
        self.assertEqual((self.remote.pushes, self.remote.checks, self.remote.listings), (1, 1, 1))
        self.assertFalse(self.receipt.exists())

    def test_historical_unverified_zip_reused(self):
        proof = self.write()[1]
        prior = self.old.HERE / ID
        prior.mkdir()
        package = prior / NAME
        package.write_bytes(self.remote.body)
        self.receipt.rename(self.root / "saved-for-comparison.json")
        self.remote = Fake()
        self.assertEqual(proof["sha256"], self.write()[1]["sha256"])
        self.assertEqual((self.remote.pushes, self.remote.checks, self.old.stages), (1, 1, 1))
        self.assertTrue(package.exists())

    def test_pending_receipt_resume(self):
        proof = self.write()[1]
        self.receipt.rename(self.receipt.with_name(self.receipt.name + ".staging"))
        self.assertEqual(self.write()[1], proof)
        self.assertEqual(self.remote.checks, 1)
        self.assertTrue(self.receipt.exists())

    def test_low_space(self):
        self.old.defer = True
        with self.assertRaisesRegex(RuntimeError, "reserve"):
            self.write()
        self.assertEqual((self.old.stages, self.remote.pushes, self.remote.checks), (0, 0, 0))

    def test_source_mismatch(self):
        self.old.data.write_bytes(b"changed")
        with self.assertRaises(AssertionError):
            self.write()
        self.assertEqual((self.remote.pushes, self.remote.checks), (0, 0))

    def test_legacy_conflict(self):
        d = self.old.HERE / ID
        d.mkdir()
        (d / (NAME + ".verified.json")).write_text('{"job":"unrelated"}')
        with self.assertRaisesRegex(ValueError, "identity"):
            self.write()
        self.assertEqual(self.remote.listings, 0)

    def test_bad_job(self):
        for key in ("../escape", "P36_M5_Kocaeli_XY_ULS_1", "L5R40_M7_Kocaeli_YX_ULS_1"):
            with self.assertRaisesRegex(ValueError, "Invalid trial key"):
                mod.publish(key, old=self.old, out=self.out, remote=self.remote)
        self.assertEqual(self.remote.listings, 0)


if __name__ == "__main__":
    unittest.main()
