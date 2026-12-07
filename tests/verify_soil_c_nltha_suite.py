"""Solver-free regression for 8x2 Soil C matched earthquake input policy.

Synthetic fixtures are NOT experimental record or nonlinear building approval.
"""
import csv
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from components.nonlinear_time_history.soil_c_nltha_suite import (
    EVENT_ORDER, FIELD_TYPE, REGISTER, register_rows, audit_suite, verify_runner_pair,
    reconcile_loma_runtime_pair, write_suite_report
)

class SoilCPreflightTests(unittest.TestCase):
    def _register(self, folder):
        rows=[]
        for event in EVENT_ORDER:
            for comp in ("A","B"):
                name=event.replace(" ","_")+"_"+comp+".txt"
                content=("Time Series matched accelerogram: "+name+"\n"
                         "Time Step: 0.005 s\nTime(sec) Acc(g)\n"
                         "0.000 0.000\n0.005 0.100\n0.010 -0.200\n")
                if event=="Loma Prieta" and comp=="B":
                    content+="0.015 0.000\n"
                file=Path(folder)/name
                file.write_text(content,encoding="utf-8")
                rows.append(dict(event=event,component=comp,
                    source_filename=name,
                    matched_dt_s="0.005",
                    matched_end_time_s="0.010" if (event!="Loma Prieta" or comp=="A") else "0.015",
                    matched_pga_g="0.2",matched_sha256=hashlib.sha256(file.read_bytes()).hexdigest(),
                    mean_abs_conditional_psa_error_percent="3.0"))
        path=Path(folder)/"register.csv"
        with path.open("w",newline="",encoding="utf-8") as fh:
            writer=csv.DictWriter(fh,fieldnames=rows[0].keys())
            writer.writeheader();writer.writerows(rows)
        return path,rows

    def test_literal_events(self):
        self.assertEqual(len(EVENT_ORDER),8)
        self.assertEqual(sum(v=="Near-field" for v in FIELD_TYPE.values()),6)
        self.assertEqual(sum(v=="Far-field" for v in FIELD_TYPE.values()),2)

    def test_expected_registered_sources(self):
        found=register_rows()
        self.assertEqual(len(found),16)
        self.assertEqual(found["Kobe","A"]["matched_pga_g"],"0.26518")
        self.assertAlmostEqual(float(found["Gorkha","A"]["matched_end_time_s"]),322.940)

    def test_all_sources_and_loma_end_review(self):
        with tempfile.TemporaryDirectory() as d:
            register,rows=self._register(d)
            report=audit_suite(d,register=register)
            self.assertEqual(report["pair_count"],8)
            self.assertEqual(report["component_source_failures"],[])
            self.assertEqual(report["timing_policy_review_required"],["Loma Prieta"])
            self.assertFalse(report["source_and_pair_synchronization_pass"])
            self.assertEqual(report["nbc_105_9_3_3_response_rule_for_eight_pairs"],"AVERAGE")
            self.assertFalse(report["site_and_earthquake_input_design_approval"])

    def test_register_rejects_duplicate_and_invalid_metadata(self):
        with tempfile.TemporaryDirectory() as d:
            reg, rows = self._register(d)
            original = rows[1].copy()
            for field, value in (
                ("source_filename", rows[0]["source_filename"].upper()),
                ("matched_sha256", rows[0]["matched_sha256"]),
                ("matched_dt_s", "nan"),
                ("matched_end_time_s", "-1"),
                ("matched_pga_g", "inf"),
                ("source_filename", ".."),
            ):
                with self.subTest(field=field, value=value):
                    rows[1] = dict(original, **{field: value})
                    with reg.open("w", newline="", encoding="utf-8") as fh:
                        writer = csv.DictWriter(fh, fieldnames=rows[0].keys())
                        writer.writeheader()
                        writer.writerows(rows)
                    with self.assertRaises(ValueError):
                        register_rows(reg)

    def test_register_rejects_malformed_csv_quoting(self):
        with tempfile.TemporaryDirectory() as d:
            register, _ = self._register(d)
            lines = register.read_text(encoding="utf-8").splitlines()
            lines[1] = lines[1].rsplit(",", 1)[0] + ',"3.0" '
            register.write_text("\n".join(lines) + "\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Malformed .*register"):
                register_rows(register)

    def test_modal_and_processing_review_are_explicit(self):
        with tempfile.TemporaryDirectory() as d:
            reg, rows = self._register(d)
            report = audit_suite(d, register=reg, t1_x_s=3.526, t1_y_s=3.2,
                                 tn90_x_s=.13, tn90_y_s=.15, analysis_dt_s=.006)
            self.assertEqual(report["processing_history_review_required"], ["Gorkha"])
            self.assertTrue(report["modal_screen_review_required"])
            self.assertFalse(report["current_modal_period_screen"]["time_step_screen_pass"])
            self.assertFalse(report["current_modal_period_screen"]["record_fit_range_covered"])


    def test_malformed_modal_inputs_fail_before_reading_waveforms(self):
        with tempfile.TemporaryDirectory() as d:
            reg, _ = self._register(d)
            valid = dict(t1_x_s=2.8, t1_y_s=3.1, tn90_x_s=.12,
                         tn90_y_s=.13, analysis_dt_s=.005)
            with patch("tools.verify_matched_waveforms.check_source") as inspect:
                with self.assertRaisesRegex(ValueError, "ALL"):
                    audit_suite(d, register=reg, t1_x_s=2.8)
                for name in valid:
                    for value in (True, False, float("nan"), float("inf"),
                                  0, -1, 10**400, "bad"):
                        with self.subTest(name=name, value=value):
                            with self.assertRaisesRegex(ValueError, name):
                                audit_suite(d, register=reg, **dict(valid, **{name: value}))
                inspect.assert_not_called()
            # Retain existing valid numeric-string compatibility and report values.
            numeric = audit_suite(d, register=reg, **valid)
            strings = audit_suite(d, register=reg,
                                  **{name: str(value) for name, value in valid.items()})
            self.assertEqual(numeric, strings)
            self.assertEqual(numeric["component_source_failures"], [])

    def test_cli_review_and_source_failure_exit_codes(self):
        import runpy
        from contextlib import redirect_stdout
        from io import StringIO
        with tempfile.TemporaryDirectory() as d:
            reg, rows = self._register(d)
            report = audit_suite(d, register=reg)
            cli = runpy.run_path(str(Path(__file__).resolve().parents[1] /
                                     "29_SOIL_C_NLTHA_PREFLIGHT.py"))["main"]
            argv = ["--matched-dir", d, "--output", str(Path(d) / "report.json")]
            with redirect_stdout(StringIO()):
                for changes, code in (
                    ({"timing_policy_review_required": [], "processing_history_review_required": ["Gorkha"]}, 3),
                    ({"timing_policy_review_required": [], "processing_history_review_required": [], "modal_screen_review_required": True}, 3),
                    ({"component_source_failures": ["failure"]}, 2),
                    ({"timing_policy_review_required": [], "processing_history_review_required": [], "modal_screen_review_required": False}, 0),
                ):
                    with self.subTest(code=code, changes=changes):
                        with patch.dict(cli.__globals__, {"write_suite_report": lambda *a, **kw: dict(report, **changes)}):
                            self.assertEqual(cli(argv), code)

    def test_blank_endpoint_reviewer_rejected(self):
        with self.assertRaisesRegex(ValueError, "ONE zero"):
            reconcile_loma_runtime_pair([([0., .1], .005, "g"), ([0., .2, .1], .005, "g")],
                                        policy="append_zero_reviewed", reviewer=" ")

    def test_hash_change_detected(self):
        with tempfile.TemporaryDirectory() as d:
            reg,rows=self._register(d)
            (Path(d)/rows[0]["source_filename"]).write_text("SOURCE MODIFIED")
            report=audit_suite(d,register=reg)
            self.assertTrue(report["component_source_failures"])

    def test_waveform_symlinks_must_resolve_within_selected_directory(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            matched = root / "matched"
            matched.mkdir()
            register, rows = self._register(matched)
            for row, target in zip(rows[:2], (matched / "internal.txt", root / "external.txt")):
                source = matched / row["source_filename"]
                source.rename(target)
                try:
                    source.symlink_to(target)
                except OSError as exc:
                    self.skipTest(f"Cannot create waveform symlink: {exc}")

            report = audit_suite(matched, register=register)
            component_a, component_b = report["records"][0]["components"]
            self.assertEqual(component_a["status"], "SOURCE_REGISTER_MATCH")
            self.assertEqual(component_b["status"], "SOURCE_PARSE_FAILED")
            self.assertEqual(len(report["component_source_failures"]), 1)
            failure = report["component_source_failures"][0]
            self.assertEqual((failure["event"], failure["component"]), ("Gorkha", "B"))
            self.assertIn("outside selected matched directory", failure["reason"][0])

    def test_preflight_report_cannot_replace_input_waveform_or_register(self):
        with tempfile.TemporaryDirectory() as d:
            register,rows=self._register(d)
            for source in (Path(d)/rows[0]["source_filename"],register):
                with self.subTest(source=source):
                    original=source.read_bytes()
                    with self.assertRaisesRegex(ValueError,"overwrite input"):
                        write_suite_report(source,d,register=register)
                    self.assertEqual(source.read_bytes(),original)

    def test_custom_register_report_cannot_replace_canonical_register(self):
        with tempfile.TemporaryDirectory() as d:
            register, _ = self._register(d)
            with patch("components.nonlinear_time_history.soil_c_nltha_suite.atomic_json") as publish:
                with self.assertRaisesRegex(ValueError, "overwrite input"):
                    write_suite_report(REGISTER, d, register=register)
                publish.assert_not_called()

    def test_unknown_modal_periods_not_assumed(self):
        with tempfile.TemporaryDirectory() as d:
            reg,rows=self._register(d)
            report=audit_suite(d,register=reg)
            self.assertEqual(report["current_modal_period_screen"]["status"],
                             "UNKNOWN_NO_VERIFIED_CURRENT_MODAL_INPUTS")
            with self.assertRaisesRegex(ValueError,"ALL"):
                audit_suite(d,register=reg,t1_x_s=3.5)

    def test_out_of_range_6_second_period_marked(self):
        with tempfile.TemporaryDirectory() as d:
            reg,rows=self._register(d)
            report=audit_suite(d,register=reg,t1_x_s=3.526,t1_y_s=3.2,
              tn90_x_s=.13,tn90_y_s=.15,analysis_dt_s=.005)
            self.assertFalse(report["current_modal_period_screen"]["record_fit_range_covered"])
            self.assertGreater(report["current_modal_period_screen"]["fit_window_X_s"][1],6.5)

    def test_no_hidden_source_reuse_or_extra_scale(self):
        with tempfile.TemporaryDirectory() as d:
            reg,rows=self._register(d)
            found=register_rows(reg)
            px=Path(d)/found["Kobe","A"]["source_filename"]
            py=Path(d)/found["Kobe","B"]["source_filename"]
            with patch("components.nonlinear_time_history.soil_c_nltha_suite.register_rows",return_value=found):
                result=verify_runner_pair(px,py,registered_event="Kobe")
                self.assertEqual(result["additional_spectral_scale"],1.)
                self.assertEqual(result["acceleration_source_units"],"g")
                self.assertEqual(result["source_sample_counts"],[3,3])
                self.assertAlmostEqual(result["runtime_duration_s"],.01)
                self.assertAlmostEqual(result["runtime_dt_s"],.005)
                loma=verify_runner_pair(
                    Path(d)/found["Loma Prieta","A"]["source_filename"],
                    Path(d)/found["Loma Prieta","B"]["source_filename"],
                    loma_end_policy="append_zero_reviewed",reviewer="source-reviewer")
                self.assertEqual(loma["source_sample_counts"],[3,4])
                self.assertAlmostEqual(loma["runtime_duration_s"],.015)
                found["Kobe","A"]["matched_end_time_s"]="0.020"
                with self.assertRaisesRegex(ValueError,"metadata differs"):
                    verify_runner_pair(px,py,registered_event="Kobe")
                found["Kobe","A"]["matched_end_time_s"]="0.010"
                with self.assertRaisesRegex(ValueError,"A/B pair"):
                    verify_runner_pair(py,px)
                with self.assertRaisesRegex(ValueError,"Gorkha"):
                    verify_runner_pair(Path(d)/found["Gorkha","A"]["source_filename"],
                       Path(d)/found["Gorkha","B"]["source_filename"])
                with self.assertRaisesRegex(ValueError,"Loma Prieta"):
                    verify_runner_pair(Path(d)/found["Loma Prieta","A"]["source_filename"],
                       Path(d)/found["Loma Prieta","B"]["source_filename"])

    def test_explicit_single_zero_endpoint_only(self):
        pair=[([0.,.1],.005,"g"),([0.,.2,.1],.005,"g")]
        with self.assertRaisesRegex(ValueError,"ONE zero"):
            reconcile_loma_runtime_pair(pair)
        fixed,meta=reconcile_loma_runtime_pair(pair,policy="append_zero_reviewed",
                                               reviewer="source-reviewer")
        self.assertEqual(meta["added_samples"],1)
        self.assertEqual(fixed[0][0], [0.,.1,0.])
        self.assertEqual(pair[0][0], [0.,.1])
        with self.assertRaisesRegex(ValueError,"ONE zero"):
            reconcile_loma_runtime_pair([([0.],.005,"g"),([0.,.1,.2],.005,"g")],
                                        policy="append_zero_reviewed",reviewer="engineer")

    def test_gorkha_runner_requires_explicit_boolean_approval(self):
        with tempfile.TemporaryDirectory() as d:
            register, _ = self._register(d)
            entries = register_rows(register)
            a, b = (Path(d) / entries["Gorkha", component]["source_filename"] for component in "AB")
            with patch("components.nonlinear_time_history.soil_c_nltha_suite.register_rows", return_value=entries):
                for approval in (False, "false", "true", 1):
                    with self.subTest(approval=approval), self.assertRaisesRegex(
                            ValueError, r"Gorkha.*full.*0\.005 s.*CESMD"):
                        verify_runner_pair(a, b, gorkha_processing_approved=approval, reviewer="source-reviewer")
                pair = verify_runner_pair(a, b, gorkha_processing_approved=True, reviewer="source-reviewer")
                self.assertTrue(pair["gorkha_provenance_reviewed"])

if __name__=="__main__":
    unittest.main()
