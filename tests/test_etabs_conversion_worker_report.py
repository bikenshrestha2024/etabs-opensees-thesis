"""Native-independent completion-contract checks for the ETABS conversion worker."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from types import ModuleType
import unittest
from unittest import mock

from tools.etabs_conversion_worker import _report_signature, run, validate_converter_report
from components.validation.gravity_etabs_direct import make_edb_working_copy


class TestWorkerReport(unittest.TestCase):
    def test_terminated_writer_releases_the_lock_file_for_retry(self):
        from components.inputs.output_contract import exclusive_output_lock

        # Exercise process exit rather than Python exception unwinding.
        holder = (
            "import sys\n"
            "from components.inputs.output_contract import exclusive_output_lock\n"
            "with exclusive_output_lock(sys.argv[1], purpose='ETABS import'):\n"
            "    print('LOCKED', flush=True)\n"
            "    sys.stdin.read()\n"
        )
        with tempfile.TemporaryDirectory() as td:
            lock = Path(td) / ".etabs-import.lock"
            with subprocess.Popen([sys.executable, "-c", holder, str(lock)],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
                                  cwd=Path(__file__).resolve().parents[1]) as child:
                try:
                    self.assertEqual(child.stdout.readline().strip(), "LOCKED")
                    with self.assertRaisesRegex(OSError, "ETABS import lock"):
                        with exclusive_output_lock(lock, purpose="ETABS import"):
                            self.fail("A second process acquired the active import lock")
                finally:
                    child.terminate()
                    child.wait(timeout=10)
            self.assertTrue(lock.is_file())
            with exclusive_output_lock(lock, purpose="ETABS import"):
                self.assertTrue(lock.is_file())

    def test_same_export_refuses_overlapping_worker_and_can_retry(self):
        from components.inputs.project_output_layout import IMPORT_COMPLETION, IMPORT_INCOMPLETE

        application = ModuleType("components.ui.application")
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            edb = root / "source.EDB"
            edb.write_bytes(b"synthetic retry source")
            export = root / "export"
            marker = export / IMPORT_INCOMPLETE
            report = export / "OpenSees_Complete_Export_Report_V118.json"

            def interrupted_conversion(*args, **kwargs):
                before = marker.read_bytes()
                application.convert_model = mock.Mock(side_effect=AssertionError("Second writer entered assembly"))
                with self.assertRaisesRegex(OSError, "ETABS import lock"):
                    run(edb, export, False, False)
                application.convert_model.assert_not_called()
                self.assertEqual(marker.read_bytes(), before)
                raise RuntimeError("simulated interruption")

            application.convert_model = interrupted_conversion
            with (
                mock.patch.dict(sys.modules, {application.__name__: application}),
                mock.patch("components.inputs.lfs_workbook_recovery.audit_optional_gui_workbooks", return_value={}),
            ):
                with self.assertRaisesRegex(RuntimeError, "simulated interruption"):
                    run(edb, export, False, False)
                self.assertTrue(marker.is_file())
                self.assertFalse((export / IMPORT_COMPLETION).exists())

                def successful_conversion(*args, **kwargs):
                    report.write_text('{"elastic_assembled":true,"assembly_errors":[]}', encoding="utf-8")

                application.convert_model = successful_conversion
                run(edb, export, False, False)
                self.assertFalse(marker.exists())
                receipt = json.loads((export / IMPORT_COMPLETION).read_text(encoding="utf-8"))
                self.assertEqual(receipt["assembly_report_sha256"], hashlib.sha256(report.read_bytes()).hexdigest())

    def test_edb_replacement_after_source_binding_is_rejected_at_copy(self):
        application = ModuleType("components.ui.application")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            edb = root / "source.EDB"
            edb.write_bytes(b"old")

            def replace_source(*args, **kwargs):
                edb.write_bytes(b"new")
                return {}

            def conversion(source, folder, log, include_live, **kwargs):
                make_edb_working_copy(source, root=root, **kwargs)
                self.fail("Changed EDB bytes passed the copy gate")

            application.convert_model = conversion
            with (
                mock.patch.dict(sys.modules, {application.__name__: application}),
                mock.patch("components.inputs.lfs_workbook_recovery.audit_optional_gui_workbooks",
                           side_effect=replace_source),
                self.assertRaisesRegex(OSError, "EDB working copy SHA256 mismatch"),
            ):
                run(edb, root / "export", False, False)

    def test_failed_in_place_import_leaves_marker_until_successful_retry(self):
        application = ModuleType("components.ui.application")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            edb = root / "source.EDB"
            edb.write_bytes(b"synthetic source")
            output = root / "export"
            output.mkdir()
            report = output / "OpenSees_Complete_Export_Report_V118.json"
            report.write_text('{"assembly_errors": [], "revision": "previous"}')
            topology = output / "OpenSees_Element_Connectivity.json"
            topology.write_text('{"revision": "previous"}')
            legacy_marker = output / "00_SOURCE_MANIFEST" / "IMPORT_INCOMPLETE.json"
            legacy_marker.parent.mkdir()
            legacy_marker.write_text('{}', encoding="utf-8")
            marker = output / "01_ETABS_EXPORT/00_MANIFEST/IMPORT_INCOMPLETE.json"
            completion = marker.with_name("IMPORT_COMPLETION.json")

            def failing_conversion(_edb, folder, _log, _live, **kwargs):
                topology.write_text('{"revision": "partial"}')
                raise RuntimeError("interrupted before assembly finished")

            def successful_conversion(_edb, folder, _log, _live, **kwargs):
                topology.write_text('{"revision": "retry complete"}')
                report.write_text('{"assembly_errors": [], "elastic_assembled": true, "revision": "retry complete"}')

            with (
                mock.patch.dict(sys.modules, {application.__name__: application}),
                mock.patch("components.inputs.lfs_workbook_recovery.audit_optional_gui_workbooks",
                           return_value={}),
            ):
                application.convert_model = failing_conversion
                with self.assertRaisesRegex(RuntimeError, "interrupted before assembly"):
                    run(edb, output, False, False)
                self.assertEqual(json.loads(topology.read_text())["revision"], "partial")
                self.assertEqual(json.loads(report.read_text())["revision"], "previous")
                self.assertTrue(marker.is_file())
                self.assertTrue(legacy_marker.is_file())
                self.assertFalse(completion.exists())

                application.convert_model = successful_conversion
                result = run(edb, output, False, False)
                self.assertEqual(result["status"], "EXPORT_COMPLETED_REVIEW_REQUIRED")
                self.assertFalse(marker.exists())
                self.assertFalse(legacy_marker.exists())
                self.assertEqual(Path(result["completion_manifest"]), completion)
                receipt = json.loads(completion.read_text(encoding="utf-8"))
                self.assertEqual(receipt["assembly_report"], report.name)
                self.assertEqual(receipt["assembly_report_sha256"], hashlib.sha256(report.read_bytes()).hexdigest())
                self.assertEqual(receipt["source_edb_sha256"], hashlib.sha256(edb.read_bytes()).hexdigest())
                self.assertEqual(receipt["model_equivalence"], "NOT_VERIFIED")
            log = output / "00_PROCESSING_METADATA" / "Processing_Timings_V130.jsonl"
            phases = [json.loads(line) for line in log.read_text().splitlines()]
            outcomes = [(row["stage"], row["status"]) for row in phases]
            self.assertIn(("ETABS import and model assembly", "failed"), outcomes)
            self.assertIn(("ETABS import and model assembly", "completed"), outcomes)

    def test_categorizing_keeps_the_active_log_and_reports_mirror_conflicts(self):
        def fake_conversion(_edb, output, _log, _live, **kwargs):
            folder = Path(output)
            (folder / "OpenSees_Complete_Export_Report_V118.json").write_text(
                '{"assembly_errors": [], "elastic_assembled": true}', encoding="utf-8")
            (folder / "ETABS_OpenSees_Conversion_Log.txt").write_text("active", encoding="utf-8")

        application = ModuleType("components.ui.application")
        application.convert_model = fake_conversion
        with (
            tempfile.TemporaryDirectory() as tmp,
            mock.patch.dict(sys.modules, {application.__name__: application}),
            mock.patch("components.inputs.project_output_layout.create_project_layout",
                       return_value={"source_edb_sha256": "synthetic", "output_root": tmp}),
            mock.patch("components.inputs.lfs_workbook_recovery.audit_optional_gui_workbooks",
                       return_value={}),
            mock.patch("components.inputs.output_layout.write_stage_index"),
        ):
            result = run(Path(tmp) / "source.EDB", Path(tmp), False, True)
            mirror = result["categorized_mirror"]
            self.assertEqual(mirror["status"], "completed")
            manifest = json.loads(Path(mirror["manifest"]).read_text(encoding="utf-8"))
            self.assertEqual(len(manifest["excluded_live_logs"]), 1)
            self.assertEqual(len(manifest["files"]), 1)

            with (
                mock.patch("components.inputs.export_mirror.export_mirror",
                           side_effect=ValueError("existing categorized copy differs")),
                mock.patch("tools.etabs_conversion_worker._report_signature",
                           side_effect=[(1, 1), (2, 1)]),
            ):
                result = run(Path(tmp) / "source.EDB", Path(tmp), False, True)
            self.assertEqual(result["categorized_mirror"]["status"], "needs_review")
            self.assertEqual(result["model_equivalence"], "NOT_VERIFIED")

    def test_missing_report_never_counts_as_complete(self):
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaisesRegex(RuntimeError, "fresh"):
                validate_converter_report(Path(td) / "report.json")

    def test_existing_unchanged_report_is_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"report.json"
            p.write_text(json.dumps({"assembly_errors":[]}))
            before=_report_signature(p)
            with self.assertRaisesRegex(RuntimeError, "old report"):
                validate_converter_report(p, old_signature=before)

    def test_failed_assembly_is_rejected_even_with_new_report(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"report.json"
            p.write_text(json.dumps({"assembly_errors":["No source shell material"]}))
            with self.assertRaisesRegex(RuntimeError, "assembly error count: 1"):
                validate_converter_report(p)

    def test_missing_or_malformed_error_status_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"report.json"
            for data in ({"warnings":[]}, {"assembly_errors":"none"},
                         {"assembly_errors":None}):
                p.write_text(json.dumps(data))
                with self.assertRaisesRegex(ValueError, "assembly_errors list"):
                    validate_converter_report(p)

    def test_empty_errors_do_not_prove_elastic_assembly(self):
        with tempfile.TemporaryDirectory() as td:
            report = Path(td) / "report.json"
            for fields in ({}, {"elastic_assembled": False}, {"elastic_assembled": "true"}):
                report.write_text(json.dumps({"assembly_errors": [], **fields}), encoding="utf-8")
                with self.subTest(fields=fields), self.assertRaisesRegex(RuntimeError, "elastic_assembled"):
                    validate_converter_report(report)

    def test_invalid_fresh_report_keeps_incomplete_marker(self):
        application = ModuleType("components.ui.application")
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            edb = root / "source.EDB"
            edb.write_bytes(b"synthetic source")
            export = root / "export"
            marker = export / "01_ETABS_EXPORT/00_MANIFEST/IMPORT_INCOMPLETE.json"
            def report_without_assembly(*args, **kwargs):
                (export / "OpenSees_Complete_Export_Report_V118.json").write_text(
                    '{"assembly_errors": [], "elastic_assembled": false}', encoding="utf-8")

            application.convert_model = report_without_assembly
            with (
                mock.patch.dict(sys.modules, {application.__name__: application}),
                self.assertRaisesRegex(RuntimeError, "elastic_assembled"),
            ):
                run(edb, export, False, False)
            self.assertTrue(marker.is_file())
            self.assertFalse(marker.with_name("IMPORT_COMPLETION.json").exists())

    def test_linked_report_cannot_pass_completion(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            original = root / "other-report.json"
            original.write_text('{"assembly_errors": [], "elastic_assembled": true}', encoding="utf-8")
            link = root / "report.json"
            try:
                link.symlink_to(original)
            except (OSError, NotImplementedError):
                self.skipTest("File symlinks unavailable")
            with self.assertRaisesRegex(ValueError, "linked"):
                validate_converter_report(link)

    def test_fresh_completed_assembly_is_reported_but_not_engineering_approved(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"report.json"
            p.write_text(json.dumps({
                "assembly_errors":[],
                "elastic_assembled":True,
                "analysis_ready":False,
                "nonlinear_ready":False
            }))
            data=validate_converter_report(p)
            self.assertEqual(data["assembly_errors"],[])
            self.assertFalse(data["analysis_ready"])

    def test_new_report_overwrites_old_with_fresh_signature(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"report.json"
            p.write_text(json.dumps({"assembly_errors":["old"]}))
            previous=_report_signature(p)
            p.write_text(json.dumps({"assembly_errors":[],"elastic_assembled":True,"revision":"new"}))
            # Explicitly make mtime unique, independent of host timestamp granularity.
            stat=p.stat()
            os.utime(p,ns=(stat.st_atime_ns,stat.st_mtime_ns+1_000_000))
            self.assertEqual(validate_converter_report(p,old_signature=previous)["revision"],"new")


if __name__=="__main__":
    unittest.main(verbosity=2)


def test_storey_13_export_rejects_stale_storey_23_before_completion(tmp_path):
    from tools.etabs_conversion_worker import _check_model_identity
    from components.model.input_identity import geometry_sha256, input_identity
    def geometry(storey):
        nodes = {str(i): [0, 0, i*3.8] for i in range(26)}
        nodes["100"] = [4, 0, storey*3.8]
        nodes["101"] = [4, 0, 25*3.8]
        frames = [dict(object=str(i), category="COLUMN", nodes=[i-1, i]) for i in range(1,26)]
        frames.extend([dict(object="outrigger", category="BRACE", nodes=[storey-1,100]),
                       dict(object="cap", category="BRACE", nodes=[24,101])])
        return dict(nodes=nodes, frames=frames, shells=[dict(category="SHEAR WALL", nodes=[storey-1])])
    model = tmp_path/"OpenSees_Complete_Model_Data_V118.json"
    data = geometry(13)
    model.write_text(json.dumps(data))
    report = dict(model_geometry_sha256=geometry_sha256(data),
                  input_identity=input_identity(data))
    assert _check_model_identity(tmp_path, report, [13], [25])["outrigger_storeys"] == [13]
    model.write_text(json.dumps(geometry(23)))
    import pytest
    with pytest.raises(ValueError, match="SHA-256"):
        _check_model_identity(tmp_path, report, [13], [25])
    report["model_geometry_sha256"] = geometry_sha256(geometry(23))
    report["input_identity"] = input_identity(geometry(23))
    with pytest.raises(ValueError, match=r'13.*23'):
        _check_model_identity(tmp_path, report, [13], [25])
    with pytest.raises(ValueError, match=r'cap.*24.*25'):
        _check_model_identity(tmp_path, report, [23], [24])
