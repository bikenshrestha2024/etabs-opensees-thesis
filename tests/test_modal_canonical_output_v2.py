"""Canonical modal producer/consumer file-contract regression (no solver)."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from components.modal.gui_and_reports import prepare_canonical_modal_run
from components.ui.results import saved_modal_result
from components.inputs.output_contract import record_case_status


class ModalLiveMigrationTests(unittest.TestCase):
    def test_completed_modal_result_digest_is_checked_by_saved_consumers(self):
        from components.inputs.analysis_autofill import matching_modal_reference
        from components.modal.gui_and_reports import package_modal_evidence
        from components.shared.file_hashing import sha256_file
        from components.validation.etabs_comparison import collect

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            export = root / "export"
            export.mkdir()
            edb = root / "Ultimate source.edb"
            edb.write_bytes(b"synthetic")
            (export / "OpenSees_Element_Connectivity.json").write_text(json.dumps({
                "source_edb": str(edb)}))
            model_data = export / "OpenSees_Complete_Model_Data_V118.json"
            model_data.write_text("{}")
            model_sha = sha256_file(model_data)
            run = prepare_canonical_modal_run(export, "ULS", self._model(export))
            result = run / "02_RESULTS" / "NBC105_Modal_V111.json"
            data = {"limit_state": "ULS", "model_sha256": model_sha,
                    "returned_modes": 1, "rows": [{"mode": 1, "period_s": 1.5}]}
            result.write_text(json.dumps(data), encoding="utf-8")
            manifest_path = run / "00_INPUT_SOURCE" / "CASE_MANIFEST.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["modal_result_sha256"] = sha256_file(result)
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            record_case_status(run, "COMPLETED_SOLVER_ONLY")

            self.assertEqual(saved_modal_result(export, "ULS"), result)
            self.assertEqual(matching_modal_reference(export, "ULS", model_sha), result)
            self.assertTrue(collect(export, results_root=run))
            archive = package_modal_evidence(run, "ULS")
            locator = archive.parent / "LATEST_MODAL_ULS.json"
            previous = locator.read_bytes()
            original = result.read_bytes()
            result.write_bytes(original.replace(b"1.5", b"2.5"))

            with self.subTest(consumer="viewer"):
                self.assertIsNone(saved_modal_result(export, "ULS"))
            with self.subTest(consumer="autofill"):
                self.assertIsNone(matching_modal_reference(export, "ULS", model_sha))
            with self.subTest(consumer="ETABS comparison"):
                issues = []
                self.assertEqual(collect(export, issues, results_root=run), [])
                self.assertTrue(any("result SHA-256" in issue for issue in issues))
            with self.subTest(consumer="ZIP"):
                with self.assertRaisesRegex(ValueError, "result SHA-256"):
                    package_modal_evidence(run, "ULS")
                self.assertEqual(locator.read_bytes(), previous)
                self.assertEqual(list(archive.parent.glob("*.zip")), [archive])

    def test_incomplete_modal_output_cannot_replace_the_latest_archive(self):
        from components.modal.gui_and_reports import package_modal_evidence

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            model = self._model(root)
            complete = prepare_canonical_modal_run(root, 'ULS', model)
            output = '02_RESULTS/NBC105_Modal_V111.json'
            (complete / output).write_text('{"returned_modes":40,"limit_state":"ULS"}')
            record_case_status(complete, 'COMPLETED_SOLVER_ONLY')
            archive = package_modal_evidence(complete, 'ULS')
            locator = archive.parent / 'LATEST_MODAL_ULS.json'
            prior = locator.read_bytes()
            incomplete = prepare_canonical_modal_run(root, 'ULS', model)
            (incomplete / output).write_text('{"returned_modes":40,"limit_state":"ULS"}')
            for status in ('CREATED', 'RUNNING', 'FAILED', 'INTERRUPTED', 'INCOMPLETE'):
                with self.subTest(status=status):
                    record_case_status(incomplete, status)
                    with self.assertRaisesRegex(ValueError, 'COMPLETED_SOLVER_ONLY'):
                        package_modal_evidence(incomplete, 'ULS')
                    self.assertEqual(locator.read_bytes(), prior)
                    self.assertEqual(list(archive.parent.glob('*.zip')), [archive])

    def test_incomplete_modal_case_is_not_the_saved_view_or_period_reference(self):
        import os
        from components.inputs.analysis_autofill import matching_modal_reference

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            model = self._model(root)
            complete = prepare_canonical_modal_run(root, 'ULS', model)
            incomplete = prepare_canonical_modal_run(root, 'ULS', model)
            result_name = '02_RESULTS/NBC105_Modal_V111.json'
            completed_result = complete / result_name
            incomplete_result = incomplete / result_name
            model_sha = '1' * 64
            payload = {'limit_state': 'ULS', 'model_sha256': model_sha,
                       'returned_modes': 1, 'rows': [{'mode': 1, 'period_s': 2.4}]}
            for result in (completed_result, incomplete_result):
                result.write_text(json.dumps(payload), encoding='utf-8')
            os.utime(completed_result, (1_700_000_000, 1_700_000_000))
            os.utime(incomplete_result, (1_700_000_001, 1_700_000_001))
            record_case_status(complete, 'COMPLETED_SOLVER_ONLY')
            record_case_status(incomplete, 'FAILED')
            with self.subTest(status='FAILED'):
                self.assertEqual(saved_modal_result(root, 'ULS'), completed_result)
            (incomplete / '00_INPUT_SOURCE/CASE_MANIFEST.json').unlink()
            with self.subTest(reader='saved view'):
                self.assertEqual(saved_modal_result(root, 'ULS'), completed_result)
            with self.subTest(reader='period reference'):
                self.assertEqual(matching_modal_reference(root, 'ULS', model_sha), completed_result)

    def test_modal_run_with_missing_manifest_cannot_fall_back_to_legacy_archive(self):
        from components.modal.gui_and_reports import package_modal_evidence

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            run = prepare_canonical_modal_run(root, 'SLS', self._model(root))
            (run / '02_RESULTS/NBC105_Modal_V111.json').write_text('{"returned_modes":40}')
            (run / '00_INPUT_SOURCE/CASE_MANIFEST.json').unlink()
            with self.assertRaisesRegex(ValueError, 'MISSING_CASE_MANIFEST'):
                package_modal_evidence(run, 'SLS')
            self.assertFalse((run / '07_EXPORT_ZIP').exists())

    def test_modal_archive_rejects_a_manifest_changed_during_collection(self):
        from components.modal.gui_and_reports import package_modal_evidence
        from components.shared.file_hashing import sha256_file

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            run = prepare_canonical_modal_run(root, 'ULS', self._model(root))
            result = run / '02_RESULTS/NBC105_Modal_V111.json'
            result.write_text('{"returned_modes":40,"limit_state":"ULS"}')
            record_case_status(run, 'COMPLETED_SOLVER_ONLY')
            case = run / '00_INPUT_SOURCE/CASE_MANIFEST.json'
            changed = False

            def change_status(path):
                nonlocal changed
                if Path(path) == case and not changed:
                    completed = b'"COMPLETED_SOLVER_ONLY"'
                    failed = b'"FAILED"'.ljust(len(completed))
                    case.write_bytes(case.read_bytes().replace(completed, failed, 1))
                    changed = True
                return sha256_file(path)

            with patch('components.shared.file_hashing.sha256_file', side_effect=change_status):
                with self.assertRaisesRegex(ValueError, 'changed during collection'):
                    package_modal_evidence(run, 'ULS')
            self.assertEqual(list((root / '04_MODAL/07_EXPORT_ZIP').glob('*')), [])

    def test_modal_stage_zip_reuses_same_evidence_and_preserves_revisions(self):
        from zipfile import ZipFile
        from components.modal.gui_and_reports import package_modal_evidence
        from components.shared.file_hashing import sha256_file

        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            model=root/'OpenSees_Complete_Linear_Model.py'
            model.write_text('pass\n',encoding='utf-8')
            run=prepare_canonical_modal_run(root,'ULS',model)
            (run/'02_RESULTS'/'NBC105_Modal_V111.json').write_text('{"returned_modes":40,"limit_state":"ULS"}')
            record_case_status(run,'COMPLETED_SOLVER_ONLY')
            for section in ('02_RESULTS','03_EXCEL'):
                (run/section/'modes.csv').write_text('mode,period\n1,2.4\n')
            original=package_modal_evidence(run,'ULS')
            revised=package_modal_evidence(run,'ULS')
            self.assertEqual(original, revised)
            self.assertEqual(original.parent, root/'04_MODAL'/'07_EXPORT_ZIP')
            self.assertEqual(original.name, f'Modal_ULS_{run.name}.zip')
            self.assertFalse((run/'07_EXPORT_ZIP').exists())
            (run/'03_EXCEL'/'modes.csv').write_text('mode,period\n1,2.5\n')
            revised=package_modal_evidence(run,'ULS')
            self.assertNotEqual(original,revised)
            self.assertTrue(original.is_file())
            with ZipFile(revised) as archive:
                self.assertIn('03_EXCEL/modes.csv',archive.namelist())
                self.assertIn('02_RESULTS/modes.csv',archive.namelist())
            with ZipFile(original) as archive:
                self.assertIn('03_EXCEL/modes.csv',archive.namelist())
                self.assertNotIn('02_RESULTS/modes.csv',archive.namelist())
            locator=json.loads((original.parent/'LATEST_MODAL_ULS.json').read_text())
            stage=root/'04_MODAL'
            self.assertEqual(stage/locator['run_dir'],run)
            self.assertEqual(stage/locator['zip'],revised)
            self.assertEqual(locator['zip_sha256'],sha256_file(revised))
            self.assertEqual(package_modal_evidence(run,'ULS'),revised)

    def test_new_modal_case_is_independent_and_discoverable(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            model=root/"OpenSees_Complete_Linear_Model.py"
            model.write_text("MODEL_READY=True\n",encoding="utf-8")
            a=prepare_canonical_modal_run(root,"ULS",model)
            b=prepare_canonical_modal_run(root,"ULS",model)
            self.assertNotEqual(a,b)
            self.assertEqual(a.parent, root/"04_MODAL"/"RUNS"/"ULS")
            self.assertRegex(a.name, r'^\d{8}T\d{6}Z_[a-f0-9]{8}$')
            for run in (a,b):
                evidence=json.loads((run/"00_INPUT_SOURCE"/"MODAL_INPUT_PROVENANCE.json").read_text())
                self.assertEqual(evidence["limit_state"],"ULS")
                self.assertIsNone(evidence["assembled_model_sha256"])
                self.assertFalse((run/"02_RESULTS"/"NBC105_Modal_V111.json").exists())
            record_case_status(a,"COMPLETED_SOLVER_ONLY")
            (a/"02_RESULTS"/"NBC105_Modal_V111.json").write_text(json.dumps({
                "limit_state":"ULS","rows":[{"mode":1,"period_s":1.2}]
            }))
            self.assertEqual(saved_modal_result(root,"ULS"),
                             a/"02_RESULTS"/"NBC105_Modal_V111.json")
            self.assertIsNone(saved_modal_result(root,"SLS"))
            self.assertEqual(model.read_text(),"MODEL_READY=True\n")
            with self.assertRaises(ValueError):
                prepare_canonical_modal_run(root,"BOTH",model)

    def test_old_nested_modal_run_keeps_existing_zip_and_saved_discovery(self):
        from components.inputs.output_contract import create_case_run
        from components.modal.gui_and_reports import package_modal_evidence
        from tools.audit_output_layout import audit_run_layout

        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            old=create_case_run(root,'MODAL','MODAL_OLD',state='ULS')
            new=prepare_canonical_modal_run(root,'ULS',self._model(root))
            self.assertTrue(audit_run_layout(old)['ok'])
            self.assertTrue(audit_run_layout(new)['ok'])
            record_case_status(old,'COMPLETED_SOLVER_ONLY')
            saved=old/'02_RESULTS'/'NBC105_Modal_V111.json'
            saved.write_text('{"returned_modes":40,"limit_state":"ULS","rows":[{"mode":1}]}')
            self.assertEqual(saved_modal_result(root,'ULS'),saved)
            first=package_modal_evidence(old,'ULS')
            second=package_modal_evidence(old,'ULS')
            self.assertEqual(first.parent,old/'07_EXPORT_ZIP')
            self.assertTrue(first.is_file())
            self.assertNotEqual(first,second)

    def _model(self, root):
        model=root/'Model.py'
        model.write_text('pass\n',encoding='utf-8')
        return model

    def test_legacy_modal_and_unrelated_review_copies_not_selected(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            old=root/"OpenSees_Analysis_Results"/"ULS_case"/"Modal_ULS"
            old.mkdir(parents=True)
            oldfile=old/"NBC105_Modal_V111.json"
            oldfile.write_text(json.dumps({"limit_state":"ULS","rows":[{"mode":1,"period_s":3.8}]}))
            copy=root/"04_MODAL"/"REVIEW_SNAPSHOTS"/"ULS"
            copy.mkdir(parents=True)
            (copy/oldfile.name).write_bytes(oldfile.read_bytes())
            self.assertEqual(saved_modal_result(root,"ULS"),oldfile)
            self.assertIsNone(saved_modal_result(root,"SLS"))


    def test_mode_shape_stream_exact_bytes_and_failed_query_preserves_report(self):
        """[REF docs/source/components/modal/analysis.py.md]"""
        import csv
        import io
        from components.modal.analysis import export_story_mode_shapes

        class Ops:
            def __init__(self, fail=False):
                self.calls = []
                self.fail = fail

            def nodeEigenvector(self, node, mode, dof):
                self.calls.append((node, mode, dof))
                if self.fail and mode == 2:
                    raise RuntimeError("injected native query failure")
                return 0.0 if mode == 2 else (-1)**dof * node * mode * dof * .00001

        nodes = [
            dict(node_tag=n, story_name="Storey_1", role="master" if n == 1 else "x_min",
                 x_m=n*.1, y_m=n*.2, z_m=3.8)
            for n in (1, 2)]
        eigenvalues, periods = [1., 4., 9.], [6.28, 3.14, 2.09]
        reference = []
        for mode, (eigenvalue, period) in enumerate(zip(eigenvalues, periods), 1):
            mode_rows = []
            for n in nodes:
                v = [0.0 if mode == 2 else (-1)**d * n["node_tag"] * mode * d * .00001
                     for d in range(1, 7)]
                mode_rows.append(dict(mode=mode, eigenvalue_s_2=eigenvalue,
                    period_s=period, story_name=n["story_name"], node_tag=n["node_tag"],
                    node_role=n["role"], x_m=n["x_m"], y_m=n["y_m"], z_m=n["z_m"],
                    ux_raw=v[0], uy_raw=v[1], uz_raw=v[2], rx_raw=v[3], ry_raw=v[4], rz_raw=v[5]))
            norm = max(max(abs(r["ux_raw"]), abs(r["uy_raw"]), abs(r["uz_raw"])) for r in mode_rows)
            for row in mode_rows:
                row["translation_normalization"] = norm
                for axis in ("ux", "uy", "uz"):
                    row[axis + "_normalized"] = row[axis + "_raw"] / norm if norm else 0.0
            reference.extend(mode_rows)
        buffer = io.StringIO(newline="")
        writer = csv.DictWriter(buffer, fieldnames=list(reference[0]))
        writer.writeheader()
        writer.writerows(reference)
        expected = buffer.getvalue().encode("utf-8-sig")
        with tempfile.TemporaryDirectory() as td:
            ops = Ops()
            target = export_story_mode_shapes(ops, eigenvalues, periods, nodes, td)
            self.assertEqual(target.read_bytes(), expected)
            self.assertEqual(ops.calls, [(n["node_tag"], m, d) for m in (1,2,3)
                                        for n in nodes for d in range(1,7)])
            with self.assertRaisesRegex(RuntimeError, "injected native query failure"):
                export_story_mode_shapes(Ops(fail=True), eigenvalues, periods, nodes, td)
            self.assertEqual(target.read_bytes(), expected)
            self.assertEqual(list(Path(td).glob(".modal_shapes_*.tmp")), [])
            self.assertEqual(export_story_mode_shapes(Ops(), [], [], nodes, td), target)
            self.assertEqual(target.read_bytes(), expected)




    def test_invalid_mode_shape_evidence_preserves_existing_csv(self):
        import math
        from components.modal.analysis import export_story_mode_shapes

        class Ops:
            def __init__(self, invalid):
                self.invalid = invalid

            def nodeEigenvector(self, node, mode, dof):
                if mode == 2 and dof == 6 and self.invalid is not None:
                    return self.invalid
                return (-1)**dof * node * mode * dof * .00001

        nodes = [dict(node_tag=n, story_name="Storey_1", role="master",
                      x_m=n*.1, y_m=n*.2, z_m=3.8) for n in (1, 2)]
        cases = [
            ([1., 4.], [6.28], None),
            ([1.], [6.28, 3.14], None),
            ([1., 4.], [6.28, 3.14], math.nan),
            ([1., 4.], [6.28, 3.14], math.inf),
            ([1., math.nan], [6.28, 3.14], None),
            ([1., 4.], [6.28, 0.], None),
        ]
        for eigenvalues, periods, invalid in cases:
            with self.subTest(eigenvalues=eigenvalues, periods=periods, invalid=invalid):
                with tempfile.TemporaryDirectory() as td:
                    target = Path(td) / "Modal_Story_Mode_Shapes.csv"
                    target.write_bytes(b"previous")
                    with self.assertRaises(ValueError):
                        export_story_mode_shapes(Ops(invalid), eigenvalues, periods, nodes, td)
                    self.assertEqual(target.read_bytes(), b"previous")
                    self.assertEqual(list(Path(td).glob(".modal_shapes_*.tmp")), [])


if __name__=="__main__":
    unittest.main()
