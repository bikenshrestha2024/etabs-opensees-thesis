import csv
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class RemainingLiteratureListTests(unittest.TestCase):
    def test_list_is_current_and_has_no_title_mismatch(self):
        from tools import build_remaining_literature_list as b
        rows = list(csv.DictReader((ROOT / "LITERATURE" / "REMAINING_VERIFICATION_LIST.csv").open(encoding="utf-8")))
        self.assertTrue(rows)
        self.assertFalse([r["ID"] for r in rows if r["DOI_check"].startswith("TITLE_DIFFERS")])
        index = list(csv.DictReader(b.INDEX.open(encoding="utf-8", newline="")))
        self.assertEqual({r["ID"] for r in index if not b.is_read(r)}, {r["ID"] for r in rows})

    def test_read_papers_not_listed(self):
        ids = {r["ID"] for r in csv.DictReader((ROOT / "LITERATURE" / "REMAINING_VERIFICATION_LIST.csv").open(encoding="utf-8"))}
        for done in ("L074", "L075", "L095"):
            self.assertNotIn(done, ids)


if __name__ == "__main__":
    unittest.main()
