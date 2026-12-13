"""[REF docs/source/tools/build_elsevier_reading_list.py.md]"""
import csv, json, tempfile, unittest
from pathlib import Path
from tools import build_elsevier_reading_list as b


class Elsevier(unittest.TestCase):
    def test_rows_are_elsevier_and_unique(self):
        rows = b.build()
        self.assertTrue(rows)
        self.assertEqual(len({r["ID"] for r in rows}), len(rows))
        for r in rows:
            self.assertTrue(r["DOI"].startswith("10.1016"))
            self.assertEqual(r["ScienceDirect_link"], "https://doi.org/" + r["DOI"])
        self.assertTrue({"L005", "L018"} <= {r["ID"] for r in rows if r["Priority"] == "HIGH"})

    def test_committed_outputs_current(self):
        rows = b.build()
        with tempfile.TemporaryDirectory() as d:
            d = Path(d); b.write_csv_json(rows, d)
            for n in ("ELSEVIER_READING_LIST.csv", "ELSEVIER_READING_LIST.json"):
                self.assertEqual((d / n).read_text(encoding="utf-8"), (b.LIT / n).read_text(encoding="utf-8"), n)

    def test_xlsx_roundtrip(self):
        from openpyxl import load_workbook
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.xlsx"; b.write_xlsx(b.build(), p)
            ws = load_workbook(p)["Elsevier papers"]
            self.assertEqual(ws.max_row, len(b.build()) + 1)
