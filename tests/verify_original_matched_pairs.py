"""Unit test for PEER original parser, no access to source earthquake files."""
import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from tools.verify_original_matched_pairs import (
    MATCHED_REGISTER, ORIGINAL_REGISTER, parse_original_at2, verify_original_matched,
)

ROOT = Path(__file__).resolve().parents[1]


class OriginalParserTest(unittest.TestCase):
    def test_declared_npts_peak_and_dt(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"example.AT2"
            p.write_text("PEER NGA STRONG MOTION DATABASE RECORD\n"
                         "Sample event\nACCELERATION TIME SERIES IN UNITS OF G\n"
                         "NPTS= 4, DT= .0200 SEC,\n"
                         "1.0E-03 -2.0E-03 1.0E-02 -4.0E-03\n",encoding="utf-8")
            result=parse_original_at2(p)
            self.assertEqual(result["npts"],4)
            self.assertAlmostEqual(result["peak_acceleration_g"],.01)
            self.assertAlmostEqual(result["duration_s"],.06)
    def test_disallow_npts_mismatch(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"invalid.AT2"
            p.write_text("PEER NGA\nSample\nACCELERATION TIME SERIES IN UNITS OF G\n"
                         "NPTS= 6, DT= .01 SEC,\n1 2 3\n")
            with self.assertRaisesRegex(ValueError,"Declared NPTS"):
                parse_original_at2(p)

    def test_original_register_rejects_ambiguous_columns_rows_and_filenames(self):
        with ORIGINAL_REGISTER.open(newline="", encoding="utf-8-sig") as stream:
            original = list(csv.reader(stream))
        fixtures = (
            ("duplicate header", lambda h, r: (h.append("original_pga_g"), [x.append(".1") for x in r])),
            ("missing header", lambda h, r: h.__setitem__(3, "wrong")),
            ("short row", lambda h, r: r[0].pop()),
            ("long row", lambda h, r: r[0].append("extra")),
            ("duplicate filename", lambda h, r: r[1].__setitem__(2, r[0][2])),
            ("case alias", lambda h, r: r[1].__setitem__(2, r[0][2].lower())),
            ("windows traversal", lambda h, r: r[0].__setitem__(2, r"..\file.AT2")),
            ("drive-relative name", lambda h, r: r[0].__setitem__(2, "C:file.AT2")),
            ("empty name", lambda h, r: r[0].__setitem__(2, "")),
            ("parent name", lambda h, r: r[0].__setitem__(2, "..")),
            ("posix traversal", lambda h, r: r[0].__setitem__(2, "../file.AT2")),
            ("duplicate key", lambda h, r: r[1].__setitem__(1, "A")),
        )
        for label, mutate in fixtures:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as directory:
                local = Path(directory)
                register = local / "original.csv"
                header, rows = original[0][:], [row[:] for row in original[1:]]
                mutate(header, rows)
                with register.open("w", newline="", encoding="utf-8") as stream:
                    writer = csv.writer(stream)
                    writer.writerow(header)
                    writer.writerows(rows)
                before = register.read_bytes()
                with self.assertRaises(ValueError):
                    verify_original_matched(local, local, register, MATCHED_REGISTER,
                                            output=local / "report.json")
                self.assertEqual(register.read_bytes(), before)
                self.assertFalse((local / "report.json").exists())

    def test_matched_register_is_opened_once_for_protection_lineage_and_audit(self):
        with tempfile.TemporaryDirectory() as directory:
            local = Path(directory)
            register = local / "matched.csv"
            register.write_bytes(MATCHED_REGISTER.read_bytes())
            original_open = Path.open
            reads = []

            def track(path, *args, **kwargs):
                if path == register:
                    reads.append(path)
                return original_open(path, *args, **kwargs)

            with patch.object(Path, "open", track):
                result = verify_original_matched(local, local, ORIGINAL_REGISTER, register,
                                                 output=local / "report.json")
            self.assertEqual(len(reads), 1)
            self.assertEqual(result["original_failures"], 16)
            self.assertEqual(result["matched_source_failures"], 16)
            self.assertEqual(result["pair_synchronization_review_count"], 8)
            self.assertFalse(result["applied_SeismoMatch_scale_factor_verified"])
            self.assertFalse((local / "report.json").exists())

    def test_numbered_dispatch_writes_a_source_review_report(self):
        with tempfile.TemporaryDirectory() as directory:
            local = Path(directory)
            report = local / "review.json"
            completed = subprocess.run(
                [sys.executable, str(ROOT / "tools/run_workflow.py"), "ground_motion_provenance",
                 "--original-dir", str(local), "--matched-dir", str(local), "--output", str(report)],
                cwd=local, capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(completed.returncode, 3, completed.stderr)
            result = json.loads(report.read_text(encoding="utf-8"))
            self.assertEqual(result["original_failures"], 16)
            self.assertEqual(result["matched_source_failures"], 16)
            self.assertFalse(result["applied_SeismoMatch_scale_factor_verified"])

    def test_existing_destination_is_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            local = Path(directory)
            destination = local / "preserved.json"
            destination.write_bytes(b"preserved input or review evidence")
            completed = subprocess.run(
                [sys.executable, "-m", "tools.verify_original_matched_pairs",
                 "--original-dir", str(local), "--matched-dir", str(local),
                 "--output", str(destination)],
                cwd=ROOT, capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(completed.returncode, 2, completed.stderr)
            self.assertIn("new output file", completed.stderr)
            self.assertEqual(destination.read_bytes(), b"preserved input or review evidence")

    def test_legacy_script_still_exposes_its_cli(self):
        completed = subprocess.run(
            [sys.executable, str(ROOT / "tools/verify_original_matched_pairs.py"), "--help"],
            cwd=ROOT, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("--original-dir", completed.stdout)

    def test_missing_registered_inputs_cannot_be_report_destinations(self):
        for register, field in (
            (ORIGINAL_REGISTER, "original_filename"),
            (MATCHED_REGISTER, "source_filename"),
        ):
            with self.subTest(register=register.name), tempfile.TemporaryDirectory() as directory:
                local = Path(directory)
                with register.open(newline="", encoding="utf-8-sig") as stream:
                    source = local / next(csv.DictReader(stream))[field]
                completed = subprocess.run(
                    [sys.executable, str(ROOT / "36_GROUND_MOTION_PROVENANCE.py"),
                     "--original-dir", str(local), "--matched-dir", str(local),
                     "--output", str(source)],
                    cwd=ROOT, capture_output=True, text=True, timeout=30,
                )
                self.assertEqual(completed.returncode, 2, completed.stderr)
                self.assertFalse(source.exists())

    def test_missing_input_directory_returns_usage_error(self):
        with tempfile.TemporaryDirectory() as directory:
            local = Path(directory)
            report = local / "review.json"
            completed = subprocess.run(
                [sys.executable, str(ROOT / "36_GROUND_MOTION_PROVENANCE.py"),
                 "--original-dir", str(local), "--matched-dir", str(local / "missing"),
                 "--output", str(report)],
                cwd=ROOT, capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(completed.returncode, 2, completed.stderr)
            self.assertIn("directory", completed.stderr)
            self.assertFalse(report.exists())

if __name__=="__main__":
    unittest.main()
