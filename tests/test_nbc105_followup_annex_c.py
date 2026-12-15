"""Owner ruling 10: Annex C Table C-1 project rows (printed p.106) and hash discipline."""
import csv
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from components.nbc105 import annex_c_zoning as C
from components.nbc105.clause_04_seismic_hazard import validate_zoning_factor


class AnnexC(unittest.TestCase):
    def test_project_value_reproduces_z_0_35(self):
        r = C.project_zoning_factor()
        self.assertEqual((r["z"], r["sn"], r["printed_page"]), (0.35, 346, 106))
        self.assertFalse(r["figure_4_3_used"])
        self.assertEqual(validate_zoning_factor(r["z"]), 0.35)

    def test_column_alignment_rows(self):
        data = C.load_table_c1_project_rows()
        rows = data["rows"]
        self.assertEqual(data["header"]["source_text"], "SN District Local Units PGA")
        self.assertEqual(float(rows[335]["value"]), 0.3)      # Kaski Annapurna
        self.assertEqual(float(rows[326]["value"]), 0.4)      # Kapilbastu Bijayanagar
        for sn in range(340, 351):                            # complete Kathmandu district block
            self.assertEqual(rows[sn]["district"], "Kathmandu")
            self.assertEqual(float(rows[sn]["value"]), 0.35)
        self.assertEqual(rows[346]["local_unit"], "Kirtipur Nagarpalika")
        self.assertEqual(len([r for r in data["scope"] if r["role"] == "EXTERNAL_DATA_REQUIRED"]), 1)
        self.assertEqual(data["figure_usage"][0]["role"], "FIGURE_4_3_NOT_USED_BY_PROJECT")

    def test_national_table_and_missing_local_units(self):
        rows = C.load_table_c1_rows()
        self.assertEqual(list(rows), list(range(1, 754)))
        self.assertEqual(len({row["district"] for row in rows.values()}), 77)
        self.assertEqual(C.table_c1_value("Achham", "Mangalsen Nagarpalika")["sn"], 5)
        self.assertEqual(C.table_c1_value("Dolpa", "Dolpo Buddha Gaunpalika")["z"], .25)
        self.assertEqual(C.table_c1_value("Udayapur", "Udayapurgadhi Gaunpalika")["printed_page"], 114)
        with self.assertRaises(C.TableC1DataRequired):
            C.table_c1_value("Achham", "Unlisted Municipality")
        self.assertEqual(C.table_c1_value("kathmandu", "  Kirtipur   Nagarpalika ")["z"], 0.35)

    def test_full_table_hash_rejects_edits(self):
        with tempfile.TemporaryDirectory() as temp:
            local = Path(temp) / "table.csv"
            source = C.FULL_TABLE_C1_CSV.read_bytes()
            local.write_bytes(source.replace(b"Mangalsen Nagarpalika,0.35", b"Mangalsen Nagarpalika,0.40", 1))
            with self.assertRaises(C.TableC1IntegrityError):
                C.load_table_c1_rows(local)

    def test_hash_discipline_detects_tampering(self):
        tmp = Path(tempfile.mkdtemp()) / "t.csv"
        shutil.copy(C.TABLE_C1_CSV, tmp)
        text = tmp.read_text(encoding="utf-8").replace("346,Kathmandu,Kirtipur Nagarpalika,PGA,0.35", "346,Kathmandu,Kirtipur Nagarpalika,PGA,0.30")
        tmp.write_text(text, encoding="utf-8")
        with self.assertRaises(C.TableC1IntegrityError):
            C.load_table_c1_project_rows(tmp)

    def test_value_outside_printed_set_rejected(self):
        tmp = Path(tempfile.mkdtemp()) / "t.csv"
        rows = list(csv.DictReader(open(C.TABLE_C1_CSV, encoding="utf-8", newline="")))
        import hashlib
        for r in rows:
            if r["sn"] == "346":
                r["value"] = "0.33"
                r["source_text"] = "346 Kathmandu Kirtipur Nagarpalika 0.33"
                r["sha256"] = hashlib.sha256(r["source_text"].encode()).hexdigest()
        with open(tmp, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()), lineterminator="\n")
            w.writeheader(); w.writerows(rows)
        with self.assertRaises(C.TableC1IntegrityError):
            C.load_table_c1_project_rows(tmp)

    def test_explicit_pdf_selection_and_extraction_contract(self):
        import glob
        import subprocess
        from types import SimpleNamespace
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d:
            pdf = Path(d) / "mock.pdf"
            pdf.touch()
            with patch.dict(os.environ, {"NBC105_PDF": str(pdf)}), \
                 patch.object(glob, "glob", return_value=[]), \
                 patch.object(shutil, "which", return_value="pdftotext"), \
                 patch.object(subprocess, "run", return_value=SimpleNamespace(
                     stdout="346 Kathmandu Kirtipur Nagarpalika 0.35")) as run:
                self.test_page_text_cross_check_when_pdf_text_available()
                self.assertEqual(run.call_args.args[0], [
                    "pdftotext", "-enc", "UTF-8", "-layout", "-f", "129", "-l",
                    "129", str(pdf), "-"])
                self.assertTrue(run.call_args.kwargs["check"])
                self.assertEqual(run.call_args.kwargs["encoding"], "utf-8")
        with patch.dict(os.environ, {"NBC105_PDF": ""}), \
             patch.object(glob, "glob", return_value=[]), \
             patch.object(subprocess, "run") as run:
            with self.assertRaises(unittest.SkipTest):
                self.test_page_text_cross_check_when_pdf_text_available()
            run.assert_not_called()

    def test_page_text_cross_check_when_pdf_text_available(self):
        # printed row text must equal what the PDF text layer shows (optional, skipped without the PDF)
        import glob, subprocess
        pdf = os.environ.get("NBC105_PDF") or next(iter(sorted(glob.glob("/mnt/user-data/uploads/*NBC_105_2025*.pdf"))), "")
        if not pdf or not Path(pdf).is_file() or not shutil.which("pdftotext"):
            self.skipTest("NBC 105 PDF or pdftotext not available")
        text = subprocess.run(["pdftotext", "-enc", "UTF-8", "-layout", "-f", "129", "-l", "129", pdf, "-"], check=True, capture_output=True, encoding="utf-8").stdout
        import re
        flat = re.sub(r"\s+", " ", text)
        self.assertIn("346 Kathmandu Kirtipur Nagarpalika 0.35", flat)


if __name__ == "__main__":
    unittest.main()
