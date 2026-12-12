"""Master review workbook: every decision starts PENDING, no overwrite, nothing approved.

[REF docs/source/tools/build_master_review_workbook.py.md]
"""
import sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import build_master_review_workbook as m


class T(unittest.TestCase):
    def test_build(self):
        import openpyxl
        with tempfile.TemporaryDirectory() as t:
            out = Path(t) / "m.xlsx"
            m.build(out)
            wb = openpyxl.load_workbook(out)
            self.assertEqual(wb.sheetnames[:2], ["Start here", "Review items"])
            ws = wb["Review items"]
            hdr = [c.value for c in ws[1]]
            d, r = hdr.index("Decision") + 1, hdr.index("Reviewer (full name)") + 1
            self.assertGreater(ws.max_row, 20)
            for row in range(2, ws.max_row + 1):
                self.assertEqual(ws.cell(row, d).value, "PENDING")
                self.assertIn(ws.cell(row, r).value, (None, ""))
            with self.assertRaises(FileExistsError):
                m.build(out)


if __name__ == "__main__":
    unittest.main()
