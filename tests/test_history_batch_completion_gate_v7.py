"""Regression tests for recorded LTHA/NLTHA completion, no native solver."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from queue import Queue
from unittest.mock import Mock, patch

from components.shared.case_status import (
    CaseLedger,update_history_case,history_batch_exit_gate,
)


class HistoryBatchGateTests(unittest.TestCase):
    def test_interruption_publishes_all_pending_rows_in_one_snapshot(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'case-status.json'
            ledger = CaseLedger(path, ['done', 'running', 'queued'], provenance={'run': 'test'})
            ledger.set('done', 'COMPLETED', 'Result saved')
            ledger.set('running', 'RUNNING', 'Analysis started')
            with patch('components.inputs.output_contract.os.replace', wraps=os.replace) as replace:
                ledger.finish_pending('Interrupted')
                ledger.finish_pending('Repeated notification')
                replace.assert_called_once()
            report = json.loads(path.read_text(encoding='utf-8'))
            self.assertEqual(report['provenance'], {'run': 'test'})
            self.assertEqual([row['status'] for row in report['cases']],
                             ['COMPLETED', 'NOT COMPLETED', 'NOT COMPLETED'])
            self.assertEqual([row['stage'] for row in report['cases']],
                             ['Result saved', 'Interrupted', 'Interrupted'])
            self.assertGreaterEqual(report['cases'][1]['elapsed_s'], 0)
            self.assertEqual(set(report['cases'][1]), {'case', 'status', 'stage', 'elapsed_s'})

    def test_interruption_can_retry_after_replacement_fails(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'case-status.json'
            ledger = CaseLedger(path, ['ULS', 'SLS'])
            ledger.set('ULS', 'RUNNING', 'Eigenanalysis')
            original = path.read_bytes()
            with patch('components.inputs.output_contract.os.replace', side_effect=OSError('Busy')):
                with self.assertRaisesRegex(OSError, 'Busy'):
                    ledger.finish_pending('Interrupted')
            self.assertEqual(path.read_bytes(), original)
            self.assertEqual([row['status'] for row in ledger.snapshot()], ['RUNNING', 'QUEUED'])
            self.assertEqual(list(Path(folder).iterdir()), [path])
            ledger.finish_pending('Interrupted')
            self.assertEqual([row['status'] for row in ledger.snapshot()], ['NOT COMPLETED'] * 2)

    def test_ordinary_stdout_skips_status_regexes(self):
        from components.shared import case_status

        ledger = Mock()
        ledger.rows = {"A_XY": {"status": "RUNNING"}}
        with (
            patch.object(case_status, "_CASE_START") as start,
            patch.object(case_status, "_CASE_PROGRESS") as progress,
            patch.object(case_status, "_CASE_TRUNCATED") as truncated,
            patch.object(case_status, "_CASE_COMPLETE") as complete,
        ):
            for regex in (start, progress, truncated, complete):
                regex.search.return_value = None
            for line in ("", "[INFO] loading", "WARNING: diagnostic",
                         " [OK] A_XY: indented", "[OKAY] A_XY: invalid",
                         "\n[OK] A_XY: embedded"):
                self.assertEqual(case_status.update_history_case(
                    ledger, line, "A_XY"), "A_XY")
            for regex in (start, progress, truncated, complete):
                regex.search.assert_not_called()
        ledger.set.assert_not_called()

    def test_status_prefixes_keep_validation_and_failure_guard(self):
        ledger = Mock()
        ledger.rows = {"A_XY": {"status": "TRUNCATED"}}
        for line in ("[OK]A_XY: malformed", "[OK] UNKNOWN: finished",
                     "[PROGRESS] A_XY: malformed"):
            self.assertEqual(update_history_case(ledger, line, "A_XY"), "A_XY")
        self.assertIsNone(update_history_case(ledger, "[OK] A_XY: complete", "A_XY"))
        ledger.set.assert_not_called()

    def test_no_per_case_ok_is_incomplete_even_if_subprocess_exits_zero(self):
        with tempfile.TemporaryDirectory() as td:
            ledger=CaseLedger(Path(td)/"cases.json",["Kobe_XY","Kobe_YX"])
            update_history_case(ledger,"[START] Kobe_XY: building model")
            update_history_case(ledger,"[OK] Kobe_XY: complete")
            ledger.finish_pending("No [OK] before child process ended")
            result=history_batch_exit_gate(ledger,0)
            self.assertEqual(result["status"],"INCOMPLETE")
            self.assertEqual(result["completed_cases"],1)
            self.assertIn("Kobe_YX",result["reason"])

    def test_history_metadata_hashes_every_byte_without_whole_file_read(self):
        import hashlib
        from components.shared.transient_runtime import history_metadata

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            script = root / "model.py"
            payload = root / "OpenSees_Complete_Model_Data_V118.json"
            csv_path = root / "history.csv"
            csv_path.write_bytes(b"time_s,UX_m\n0.01,0.001\n")
            stories = [{"node": 100, "name": "Story1"}]
            metadata = Path(str(csv_path) + ".metadata.json")
            with patch.object(Path, "read_bytes", side_effect=AssertionError("whole-file read")):
                history_metadata(csv_path, script, stories, "ULS", "running")
                self.assertIsNone(json.loads(metadata.read_text())["model_data_sha256"])
                for status, content in (
                    ("running", b""),
                    ("completed", b"\xef\xbb\xbf" + b"0123456789\r\n" * 100000),
                    ("incomplete / inspect failure log", b"changed"),
                ):
                    with self.subTest(status=status):
                        payload.write_bytes(content)
                        history_metadata(csv_path, script, stories, "ULS", status)
                        report = json.loads(metadata.read_text())
                        self.assertEqual(report["model_data_sha256"],
                                         hashlib.sha256(content).hexdigest())
                        self.assertEqual(report["status"], status)
                        self.assertEqual(report["stories"], stories)
                        self.assertEqual(report["limit_state"], "ULS")
                        self.assertEqual(report["model_script"], str(script.resolve()))
                        self.assertEqual(report["units"],
                                         {"translation": "m", "rotation": "rad", "time": "s"})
            self.assertEqual(csv_path.read_bytes(), b"time_s,UX_m\n0.01,0.001\n")
            self.assertEqual(payload.read_bytes(), b"changed")

    def test_truncated_diagnostic_cannot_pass_full_batch(self):
        with tempfile.TemporaryDirectory() as td:
            ledger=CaseLedger(Path(td)/"cases.json",["Gorkha_XY"])
            update_history_case(ledger,"[START] Gorkha_XY: transient")
            update_history_case(ledger,"[TRUNCATED] Gorkha_XY: analyzed 0.1s of 45.29s")
            result=history_batch_exit_gate(ledger,0)
            self.assertEqual(result["status"],"INCOMPLETE")
            self.assertFalse(result["complete"])

    def test_shared_runner_message_cannot_promote_truncated_history(self):
        from components.shared.transient_runtime import history_completion_message
        for full,declared,expected in ((False,False,"INCOMPLETE"),
                                       (True,True,"INCOMPLETE"),
                                       (True,False,"COMPLETED_SOLVER_ONLY")):
            with self.subTest(full=full,declared=declared), tempfile.TemporaryDirectory() as td:
                ledger=CaseLedger(Path(td)/"cases.json",["A_XY"])
                gate={"full_record_completed":full,"achieved_time_s":1.,
                      "full_record_duration_s":1. if full else 2.}
                update_history_case(ledger,history_completion_message(
                    "A_XY",gate,"case complete",declared_truncated=declared))
                self.assertEqual(history_batch_exit_gate(ledger,0)["status"],expected)

    def test_all_structured_ok_is_solver_only_not_engineering_acceptance(self):
        with tempfile.TemporaryDirectory() as td:
            ledger=CaseLedger(Path(td)/"cases.json",["A_XY","A_YX"])
            for case in ("A_XY","A_YX"):
                update_history_case(ledger,f"[START] {case}: started")
                update_history_case(ledger,f"[OK] {case}: completed")
            result=history_batch_exit_gate(ledger,0)
            self.assertEqual(result["status"],"COMPLETED_SOLVER_ONLY")
            self.assertTrue(result["complete"])
            self.assertEqual(result["completed_cases"],2)
            self.assertIn("native review",result["reason"])

    def test_cancel_and_nonzero_exit_are_not_completed(self):
        with tempfile.TemporaryDirectory() as td:
            ledger=CaseLedger(Path(td)/"cases.json",["A_XY"])
            ledger.set("A_XY","COMPLETED","Completed")
            self.assertEqual(history_batch_exit_gate(ledger,1)["status"],"FAILED")
            self.assertEqual(history_batch_exit_gate(ledger,0,cancelled=True)["status"],
                             "INTERRUPTED")
            self.assertEqual(history_batch_exit_gate(None,0)["status"],"INCOMPLETE")

    def test_cancel_before_child_attachment_terminates_new_process(self):
        from components.shared.case_status import attach_history_process, cancel_history_batch

        holder = {"ledger": None, "process": None, "cancelled": False}
        cancel_history_batch(holder)
        process = Mock()
        process.poll.return_value = None
        attach_history_process(holder, process)
        process.terminate.assert_called_once_with()

    def test_presentation_errors_preserve_both_workers_solver_outcome(self):
        from components.inputs.output_contract import create_case_run, inspect_case_manifest
        from components.linear_time_history.runner_and_gui import LinearTimeHistoryGUI
        from components.nonlinear_time_history.runner_and_gui import NonlinearTimeHistoryGUI

        cases = (("LTHA", LinearTimeHistoryGUI), ("NLTHA", NonlinearTimeHistoryGUI))
        for stage, gui_class in cases:
            for failure in ("copy", "window"):
                with self.subTest(stage=stage, failure=failure):
                    self._check_presentation_failure(create_case_run, inspect_case_manifest,
                                                     stage, gui_class, failure)

    def _check_presentation_failure(self, create_case_run, inspect_case_manifest,
                                    stage, gui_class, failure):
        from shutil import copy2

        with tempfile.TemporaryDirectory() as td:
            run = create_case_run(td, stage, "KOBE", state="ULS")
            config = run / "00_INPUT_SOURCE" / "config.json"
            config.write_text(json.dumps({"output_dir": str(run / "02_RESULTS")}), encoding="utf-8")
            module, version = ("Linear", "V115") if stage == "LTHA" else ("Nonlinear", "V116")
            name = f"NBC105_{module}_Time_History_{version}.xlsx"
            (run / "02_RESULTS" / name).write_bytes(b"older flat workbook")
            workbook = run / "03_EXCEL" / name
            workbook.write_bytes(b"new canonical workbook")
            gui = object.__new__(gui_class)
            gui._run_contract_root = run
            gui.case_board = {"ledger": CaseLedger(run / "ledger.json", ["Kobe_XY"])}
            gui._log_queue = Queue()
            gui.win = Mock()
            if failure == "window":
                gui.win.after.side_effect = [None] * (0 if stage == "LTHA" else 3) + [
                    RuntimeError("result window closed")]
            gui.running = True
            process = Mock()
            process.stdout = iter(("[START] Kobe_XY: preparing\n", "[OK] Kobe_XY: complete\n"))
            process.wait.return_value = 0
            copy_error = PermissionError("presentation destination locked")
            with patch("subprocess.Popen", return_value=process), \
                 patch("shutil.copy2", side_effect=copy_error if failure == "copy" else copy2):
                gui._worker("python", config)

            self.assertEqual(inspect_case_manifest(run)["solver_status"], "COMPLETED_SOLVER_ONLY")
            self.assertEqual(workbook.read_bytes(), b"new canonical workbook")
            log, = (run / "01_LOGS").glob("*.log")
            self.assertIn("[SUCCESS]", log.read_text(encoding="utf-8"))
            detail = "presentation destination locked" if failure == "copy" else "result window closed"
            self.assertIn(detail, log.read_text(encoding="utf-8"))


if __name__=="__main__":
    unittest.main()
