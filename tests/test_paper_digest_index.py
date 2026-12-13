"""[REF docs/source/tools/build_paper_digest_index.py.md]"""
import tempfile, unittest
from pathlib import Path
from tools import build_paper_digest_index as b


class Digests(unittest.TestCase):
    def test_digests_match_master(self):
        rows = b.build()
        self.assertGreaterEqual(len(rows), 9)
        self.assertEqual(len({r["ID"] for r in rows}), len(rows))
        for r in rows:
            self.assertIn(r["Read_status"], ("NOT_READ_IN_FULL", "ERRATUM_READ_IN_FULL_ORIGINAL_NOT_SUPPLIED"))
            self.assertEqual(len(r["SHA256"]), 64)

    def test_committed_index_current(self):
        rows = b.build()
        with tempfile.TemporaryDirectory() as d:
            d = Path(d); b.write(rows, d)
            for n in ("INDEX.csv", "INDEX.json"):
                self.assertEqual((d / n).read_text(encoding="utf-8"), (b.ROOT / "LITERATURE" / "PAPER_DIGESTS" / n).read_text(encoding="utf-8"), n)
