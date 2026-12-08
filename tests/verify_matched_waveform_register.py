"""Waveform audit regressions and byte checks on the tracked checkout."""
import csv
import hashlib
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from tools.verify_matched_waveforms import parse_matched, check_source, read_checked_matched, audit, main

ROOT = Path(__file__).resolve().parents[1]

class WaveformTests(unittest.TestCase):
    def test_parse_declared_g_and_timing(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "test.txt"
            p.write_text("Time Series matched accelerogram: example.AT2\n"
                         "Time Step: 0.005 s\nTime(sec) Acc(g)\n"
                         "0.000 0.0\n0.005 -0.1\n0.010 0.3\n",
                         encoding="utf-8")
            result = parse_matched(p)
            self.assertEqual(result["samples"], 3)
            self.assertAlmostEqual(result["max_abs_acceleration_g"], 0.3)
            row = {
                "matched_sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
                "matched_dt_s": "0.005", "matched_end_time_s": "0.010",
                "matched_pga_g": "0.3", "event": "Example", "component": "A"}
            self.assertEqual(check_source(p, row)["status"], "SOURCE_REGISTER_MATCH")
            from unittest.mock import patch
            raw = p.read_bytes()
            with patch.object(Path, "read_bytes", autospec=True, return_value=raw) as read:
                checked, values = read_checked_matched(p, row)
                read.assert_called_once_with(p)
            self.assertEqual(checked, check_source(p, row))
            self.assertEqual(values, [0., -.1, .3])
            self.assertEqual(checked["sha256"], hashlib.sha256(raw).hexdigest())
            row["matched_sha256"] = "0" * 64
            self.assertIn("SHA256_MISMATCH", check_source(p, row)["errors"])
    def test_reject_wrong_units(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "not_g.txt"
            p.write_text("Time Series matched accelerogram: x\nTime Step: 0.01 s\n"
                         "Time(sec) Acc(m/s2)\n0.00 0\n0.01 1\n0.02 0\n")
            with self.assertRaisesRegex(ValueError, "units"):
                parse_matched(p)
    def test_nonuniform_dt(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "uneven.txt"
            p.write_text("Time Series matched accelerogram: x\nTime Step: 0.01 s\n"
                         "Time(sec) Acc(g)\n0.00 0\n0.01 1\n0.035 0\n")
            with self.assertRaisesRegex(ValueError, "Nonuniform"):
                parse_matched(p)


    def test_malformed_after_header_is_not_silently_skipped(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "bad.txt"
            p.write_text("Time Series matched accelerogram: x\n"
                         "Time Step: 0.005 s\nTime(sec) Acc(g)\n"
                         "0.000 0.0\n0.005 0.1\nINVALID ROW OTHER\n0.010 0.2\n")
            with self.assertRaisesRegex(ValueError, "Malformed data"):
                parse_matched(p)

    def test_no_nonnumeric_data_drop(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "bad.txt"
            p.write_text("Time Series matched accelerogram: x\n"
                         "Time Step: 0.005 s\nTime(sec) Acc(g)\n"
                         "0.000 0.0\n0.005 wrong\n0.010 0.2\n")
            with self.assertRaisesRegex(ValueError, "Non-numeric"):
                parse_matched(p)

    def test_register_path_traversal_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            reg = root / "register.csv"
            with reg.open("w", newline="", encoding="utf-8") as fh:
                writer = csv.DictWriter(fh, fieldnames=(
                    "event", "component", "source_filename", "matched_sha256",
                    "matched_dt_s", "matched_end_time_s", "matched_pga_g"))
                writer.writeheader()
                for i in range(16):
                    writer.writerow(dict(event="E"+str(i//2),component="A" if i%2==0 else "B",
                        source_filename=("../outside.txt" if i==0 else "safe"+str(i)+".txt"),
                        matched_sha256="0"*64,matched_dt_s="0.005",
                        matched_end_time_s="0.01",matched_pga_g="0.2"))
            with self.assertRaisesRegex(ValueError, "Unsafe source filename"):
                audit(root, reg)

    def test_pair_time_mismatch_requires_review_not_approval(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            reg = root / "register.csv"
            with reg.open("w",newline="",encoding="utf-8") as fh:
                writer=csv.DictWriter(fh,fieldnames=("event","component","source_filename",
                     "matched_sha256","matched_dt_s","matched_end_time_s","matched_pga_g"))
                writer.writeheader()
                for i in range(16):
                    n=3 if i != 15 else 4
                    content=("Time Series matched accelerogram: x\nTime Step: 0.005 s\n"
                             "Time(sec) Acc(g)\n" +
                             "".join(f"{j*.005:.3f} {j*.1:.2f}\n" for j in range(n)))
                    filename=f"case_{i}.txt"
                    p=root/filename
                    p.write_text(content,encoding="utf-8")
                    writer.writerow(dict(event=f"E{i//2}",component="A" if i%2==0 else "B",
                        source_filename=filename,matched_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),
                        matched_dt_s="0.005",matched_end_time_s=str((n-1)*.005),
                        matched_pga_g=str((n-1)*.1)))
            result=audit(root,reg)
            self.assertEqual(result["source_discrepancies"],0)
            self.assertEqual(result["pair_synchronization_review_count"],1)
            self.assertEqual(result["status"],"SOURCE_INTEGRITY_PASSED_PAIR_REVIEW_REQUIRED")
            self.assertFalse(result["nbc105_common_lower_factor_verified"])
            self.assertTrue(any("Gorkha" in line and "0.005 s CESMD" in line
                                for line in result["warnings"]))


    def test_tiny_dt_does_not_permit_repeated_times(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"tiny.txt"
            p.write_text("Time Series matched accelerogram: x\nTime Step: 1e-9 s\n"
                         "Time(sec) Acc(g)\n0 0\n0 .1\n0 .2\n")
            with self.assertRaisesRegex(ValueError, "Nonuniform"):
                parse_matched(p)


    def _cli_fixture(self, root):
        register = root / "register.csv"
        names = []
        with register.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=("event","component","source_filename",
                "matched_sha256","matched_dt_s","matched_end_time_s","matched_pga_g"))
            writer.writeheader()
            for i in range(16):
                p = root / f"Matched_{i}.txt"
                p.write_text("Time Series matched accelerogram: x\nTime Step: 0.005 s\n"
                             "Time(sec) Acc(g)\n0 0\n0.005 .1\n0.010 0\n")
                names.append(p)
                writer.writerow(dict(event=f"E{i//2}", component="AB"[i%2], source_filename=p.name,
                    matched_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),
                    matched_dt_s=".005", matched_end_time_s=".010", matched_pga_g=".1"))
        return register, names

    def test_cli_refuses_outputs_aliasing_any_source_or_each_other(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            reg, names=self._cli_fixture(root)
            initial={p:p.read_bytes() for p in [reg,*names]}
            out=root/"report.json"
            base=["--matched-dir",str(root),"--register",str(reg)]
            for dest, md in ((reg,None),(names[-1],None),(out,names[0]),(out,out)):
                with self.subTest(dest=dest,md=md), self.assertRaises(ValueError):
                    main(base+["--output",str(dest)]+(["--markdown",str(md)] if md else []))
                self.assertFalse(out.exists())
            alias=root/"alias.json"
            try:
                os.link(names[0],alias)
            except OSError:
                alias=None
            if alias is not None:
                with self.assertRaisesRegex(ValueError,"overwrite input"):
                    main(base+["--output",str(alias)])
            self.assertEqual({p:p.read_bytes() for p in initial},initial)
            md=root/"report.md"
            self.assertEqual(main(base+["--output",str(out),"--markdown",str(md)]),0)
            self.assertEqual(json.loads(out.read_text())["pair_count"],8)
            self.assertIn("Matched earthquake input audit",md.read_text())
            self.assertEqual({p:p.read_bytes() for p in initial},initial)

    def test_register_rejects_ambiguous_fields_and_incomplete_pairs(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            reg,names=self._cli_fixture(root)
            original=reg.read_text()
            lines=original.splitlines()
            reg.write_text(lines[0]+",event\n"+"\n".join(lines[1:])+"\n")
            with self.assertRaisesRegex(ValueError,"duplicate matched-register columns"):
                audit(root,reg)
            reg.write_text(original.replace("E7,B,","E8,B,"))
            with self.assertRaisesRegex(ValueError,"eight complete A/B pairs"):
                audit(root,reg)
            reg.write_text(original.replace(names[0].name,"outside"+chr(92)+"file.txt"))
            with self.assertRaisesRegex(ValueError,"Unsafe source filename"):
                audit(root,reg)

    def test_tracked_checkout_layout_preserves_pair_review_and_source_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            subprocess.run(["git", "checkout-index", f"--prefix={root.as_posix()}/",
                            "--", *subprocess.check_output(
                                ["git", "ls-files", "Input_Records_V141"], cwd=ROOT, text=True
                            ).splitlines()], cwd=ROOT, check=True)
            checkout = root / "Input_Records_V141"
            result = root / "audit.json"
            summary = root / "audit.md"
            options = ["--matched-dir", str(checkout), "--checkout-layout"]
            for source in (checkout / "RSN1120_KOBE_TAK000" / "X.txt",
                           checkout / "RSN1120_KOBE_TAK000" / "Y.txt"):
                original = source.read_bytes()
                with self.assertRaisesRegex(ValueError, "overwrite input"):
                    main(options + ["--output", str(source)])
                self.assertEqual(source.read_bytes(), original)

            # Protect the repository copy even when the selected checkout is elsewhere.
            repository = root / "repository"
            tracked_source = repository / "Input_Records_V141" / "RSN1120_KOBE_TAK000" / "X.txt"
            tracked_source.parent.mkdir(parents=True)
            archived = (checkout / tracked_source.relative_to(repository / "Input_Records_V141")).read_bytes()
            tracked_source.write_bytes(archived)
            with patch("tools.verify_matched_waveforms.ROOT", repository):
                with self.assertRaisesRegex(ValueError, "overwrite input"):
                    main(options + ["--output", str(result), "--markdown", str(tracked_source)])
            self.assertEqual(tracked_source.read_bytes(), archived)
            self.assertFalse(result.exists())

            code = main(options + ["--output", str(result), "--markdown", str(summary)])
            self.assertEqual(code, 3)
            report = json.loads(result.read_bytes())
            self.assertEqual(report["record_count"], 16)
            self.assertEqual(report["source_integrity_status"], "MATCH")
            self.assertEqual(report["pair_synchronization_review_count"], 1)
            self.assertEqual([p["event"] for p in report["pairs"] if not p["same_end_time"]],
                             ["Loma Prieta"])
            records = {(r["event"], r["component"]): r for r in report["records"]}
            kobe = records["Kobe", "A"]
            self.assertEqual(kobe["source"], "RSN1120_KOBE_TAK000/X.txt")
            self.assertEqual(kobe["sha256"], hashlib.sha256(
                (checkout / kobe["source"]).read_bytes()).hexdigest())
            self.assertIn("| Loma Prieta | Yes | Yes | No/unknown |", summary.read_text(encoding="utf-8"))
            self.assertFalse(report["independent_target_spectrum_pass"])

            # An LF-only copy has the same numerical samples but different bytes.
            source = checkout / kobe["source"]
            source.write_bytes(source.read_bytes().replace(b'\r\n', b'\n'))
            self.assertEqual(main(options + ["--output", str(result)]), 2)
            report = json.loads(result.read_bytes())
            kobe = next(r for r in report["records"] if r["event"] == "Kobe" and r["component"] == "A")
            self.assertEqual(kobe["errors"], ["SHA256_MISMATCH"])

if __name__ == "__main__":
    unittest.main()
