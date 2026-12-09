"""ESM paths must remain under the single source export's 03_ESM owner.

Tests are temporary-file source only. Never copy or read user EDB/Excel.
[REF docs/source/components/equivalent_static/calculation_and_gui.py.md]
"""
import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path

from components.equivalent_static.calculation_and_gui import verify_generated_esm_result
from components.equivalent_static.etabs_linked_excel import publish_route_comparison
from components.equivalent_static.organized_exports import (
    esm_batch_status_root, _latest_batch_status)
from components.inputs.project_workbooks import (
    analysis_output_folder, esm_case_output_directory)

RUNNER="OpenSees_Direct_NBC105_ESM_Load_And_Static_Analysis_ULS_X+_E0_V111.py"


class ESMOneOutputOwnerTests(unittest.TestCase):
    def test_case_selection_never_writes_into_another_export_stage(self):
        with tempfile.TemporaryDirectory() as tmp:
            export=Path(tmp)/"export"
            export.mkdir()
            expected=analysis_output_folder(export,"ULS",stage="ESM")
            selections=(export, export/"02_MODEL"/"AREA_INTEGRATION",
                        export/"OpenSees_Analysis_Results"/"old",
                        export/"03_ESM", export/"03_ESM"/"RUNS",
                        export/"03_ESM"/"RUNS"/"SLS"/"another",
                        expected)
            for selected in selections:
                with self.subTest(selected=str(selected)):
                    self.assertEqual(esm_case_output_directory(export,"ULS",selected),expected)
            self.assertFalse(expected.exists())

    def test_external_override_is_explicit_and_unmodified(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            export=root/"export"
            external=root/"custom"
            export.mkdir()
            self.assertEqual(esm_case_output_directory(export,"ULS",external),external.resolve())
            self.assertEqual(esm_batch_status_root(export,external),external.resolve()/"ESM_Runner_Status")
            self.assertFalse(external.exists())

    def test_batch_status_is_canonical_and_idempotent_for_all_states(self):
        with tempfile.TemporaryDirectory() as tmp:
            export=Path(tmp)/"export"
            export.mkdir()
            expected=export/"03_ESM"/"STATUS"
            for selected in (export, export/"03_ESM",export/"02_MODEL",
                             analysis_output_folder(export,"ULS",stage="ESM"),
                             analysis_output_folder(export,"SLS",stage="ESM")):
                self.assertEqual(esm_batch_status_root(export,selected),expected)
            self.assertFalse(expected.exists())

    def test_export_reader_finds_canonical_status_and_keeps_legacy(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            selected=analysis_output_folder(root,"ULS",stage="ESM")
            selected.mkdir(parents=True)
            runner=selected/RUNNER
            runner.write_text("# synthetic runner\n",encoding="utf-8")
            status=esm_batch_status_root(root,selected)/"20261123_100000"/"CASE_STATUS.json"
            status.parent.mkdir(parents=True)
            status.write_text(json.dumps([{
                "case":RUNNER,"runner_path":str(runner),
                "runner_sha256":hashlib.sha256(runner.read_bytes()).hexdigest(),
                "status":"SUCCESS","return_code":0
            }]),encoding="utf-8")
            found=_latest_batch_status(selected)
            self.assertEqual(found["status"],"COMPLETE_SOLVER_ONLY")
            self.assertEqual(Path(found["status_file"]),status)
            # A second unexecuted case cannot be covered by the first status.
            (selected/RUNNER.replace("X+","Y+")).write_text("# unsolved\n")
            incomplete=_latest_batch_status(selected)
            self.assertEqual(incomplete["status"],"PARTIAL_OR_FAILED")

    def test_gui_writes_only_resolved_case_and_status_destinations(self):
        import inspect
        from components.equivalent_static.calculation_and_gui import ESMGui
        source=inspect.getsource(ESMGui)
        self.assertIn("esm_case_output_directory(self.export_dir,state,",source)
        self.assertIn("esm_batch_status_root(self.export_dir, output)",source)


class ESMRouteBatchReadbackTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name).resolve()
        self.export = self.root / "export"
        self.selected = analysis_output_folder(self.export, "ULS", stage="ESM")
        self.selected.mkdir(parents=True)
        self.runner = self.selected / RUNNER
        self.runner.write_text("# Synthetic runner, never executed.\n", encoding="utf-8")

    def write_batch(self, folder, *, status="SUCCESS", modified=1_800_000_000, runners=None):
        folder.mkdir(parents=True)
        path = folder / "CASE_STATUS.json"
        path.write_text(json.dumps([{
            "case": runner.name,
            "runner_path": str(runner),
            "runner_sha256": hashlib.sha256(runner.read_bytes()).hexdigest(),
            "status": status,
            "return_code": 0 if status == "SUCCESS" else 1,
        } for runner in (runners or (self.runner,))]), encoding="utf-8")
        os.utime(path, (modified, modified))
        return path

    def make_service_runner(self):
        service = analysis_output_folder(self.export, "SLS", stage="ESM")
        service.mkdir(parents=True)
        runner = service / RUNNER.replace("ULS", "SLS")
        runner.write_text("# Synthetic runner, never executed.\n", encoding="utf-8")
        return runner

    def assert_runs_saved_evidence_check(self, selected):
        with self.assertRaisesRegex(
            ValueError, r"ESM saved evidence is missing/empty: NBC105_ESM_OpenSees_Response_META_"
        ):
            publish_route_comparison(selected, self.export, verify_generated_esm_result)

    def test_route_comparison_discovers_the_canonical_batch_receipt(self):
        canonical = esm_batch_status_root(self.export, self.selected)
        self.write_batch(canonical / "batch")
        self.assert_runs_saved_evidence_check(self.selected)

    def test_route_comparison_ignores_newer_batch_for_another_limit_state(self):
        canonical = esm_batch_status_root(self.export, self.selected)
        self.write_batch(canonical / "older_ultimate")
        service_runner = self.make_service_runner()
        self.write_batch(
            canonical / "newer_service", modified=1_800_000_001, runners=(service_runner,)
        )

        with self.assertRaisesRegex(ValueError, r"Response_META_ULS_X\+_E0"):
            publish_route_comparison(self.selected, self.export, verify_generated_esm_result)

    def test_route_comparison_preserves_mixed_state_batch_completion(self):
        canonical = esm_batch_status_root(self.export, self.selected)
        self.write_batch(canonical / "older_ultimate")
        service_runner = self.make_service_runner()
        both = self.write_batch(
            canonical / "newer_both", modified=1_800_000_001,
            runners=(self.runner, service_runner)
        )
        rows = json.loads(both.read_text(encoding="utf-8"))
        rows[1].update(status="NOT_RUN", return_code=None)
        rows[1].pop("runner_path")
        both.write_text(json.dumps(rows), encoding="utf-8")
        os.utime(both, (1_800_000_001, 1_800_000_001))

        with self.assertRaisesRegex(ValueError, "latest OpenSees Direct batch is incomplete"):
            publish_route_comparison(self.selected, self.export, verify_generated_esm_result)

    def test_route_comparison_blocks_a_shared_receipt_without_case_identity(self):
        canonical = esm_batch_status_root(self.export, self.selected)
        self.write_batch(canonical / "older_bound")
        newest = self.write_batch(canonical / "newer_unbound", modified=1_800_000_001)
        rows = json.loads(newest.read_text(encoding="utf-8"))
        rows[0].pop("runner_path")
        newest.write_text(json.dumps(rows), encoding="utf-8")
        os.utime(newest, (1_800_000_001, 1_800_000_001))

        with self.assertRaisesRegex(ValueError, "latest OpenSees Direct batch is incomplete"):
            publish_route_comparison(self.selected, self.export, verify_generated_esm_result)

    def test_route_comparison_rejects_latest_incomplete_batch(self):
        self.write_batch(self.selected / "ESM_Runner_Status" / "older")
        canonical = esm_batch_status_root(self.export, self.selected)
        self.write_batch(canonical / "newer", status="FAILED", modified=1_800_000_001)
        with self.assertRaisesRegex(ValueError, "latest OpenSees Direct batch is incomplete"):
            publish_route_comparison(self.selected, self.export, verify_generated_esm_result)

    def test_route_comparison_discovers_selected_legacy_and_external_receipts(self):
        for selected in (self.selected, self.root / "external"):
            with self.subTest(selected=selected):
                self.write_batch(selected / "ESM_Runner_Status" / "batch")
                self.assert_runs_saved_evidence_check(selected)

    def test_route_comparison_does_not_substitute_project_status_for_external_selection(self):
        canonical = esm_batch_status_root(self.export, self.selected)
        self.write_batch(canonical / "batch")
        with self.assertRaisesRegex(ValueError, "waiting for completed OpenSees Direct cases"):
            publish_route_comparison(
                self.root / "external", self.export, verify_generated_esm_result
            )


if __name__=="__main__":
    unittest.main()
