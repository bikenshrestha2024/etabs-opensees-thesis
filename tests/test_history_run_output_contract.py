"""Native-free, source-preserving time-history stage output regression."""
import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from components.inputs.output_contract import (
    prepare_history_run, publish_history_workbook, record_case_status, stage_history_figures,
)


class HistoryOutputContractTests(unittest.TestCase):
    def test_unique_ltha_nltha_runs_and_declared_units(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td).resolve()
            model=root/"OpenSees_Complete_Linear_Model.py"
            model.write_bytes(b"assert True\n")
            for method,stage in (("LTHA","06_LINEAR_TIME_HISTORY"),
                                 ("NLTHA","07_NONLINEAR_TIME_HISTORY")):
                for unit,basis in (("m","kN-m-s"),("mm","kN-mm-s")):
                    run=prepare_history_run(model,method,"ULS","Trial",
                                             model_length_unit=unit)
                    self.assertEqual(run.parent,root/stage/"RUNS"/"ULS")
                    manifest=json.loads((run/"00_INPUT_SOURCE"/"CASE_MANIFEST.json").read_text())
                    self.assertEqual(manifest["units"],basis)
                    self.assertEqual(manifest["solver_status"],"CREATED")
                    provenance=json.loads((run/"00_INPUT_SOURCE"/"HISTORY_INPUT_PROVENANCE.json").read_text())
                    self.assertIsNone(provenance["assembled_model_sha256"])
                    self.assertEqual(provenance["method"],method)
                    self.assertEqual(provenance["model_length_unit"],unit)
                    record_case_status(run,"INCOMPLETE")
                    updated=json.loads((run/"00_INPUT_SOURCE"/"CASE_MANIFEST.json").read_text())
                    self.assertEqual(updated["structural_acceptance"],"NOT_VERIFIED")
            self.assertEqual(model.read_bytes(),b"assert True\n")

    def test_history_run_compact_case_name_is_source_bound(self):
        import hashlib
        with tempfile.TemporaryDirectory() as td:
            root=Path(td).resolve()
            stem="OpenSees_Complete_Linear_Model_"+"LONG_NAME_"*8
            model=root/(stem+".py")
            model.write_text("print('source A')\\n",encoding="utf-8")
            run=prepare_history_run(model,"LTHA","ULS","Trial",
                                    model_length_unit="m")
            manifest=json.loads((run/"00_INPUT_SOURCE"/"CASE_MANIFEST.json").read_text())
            case=manifest["case_id"]
            expected=hashlib.sha256(model.read_bytes()).hexdigest()[:12]
            self.assertLessEqual(len(case),48)
            self.assertIn(expected,case)
            self.assertNotIn("LONG_NAME",case)
            evidence=json.loads((run/"00_INPUT_SOURCE"/"HISTORY_INPUT_PROVENANCE.json").read_text())
            self.assertEqual(evidence["model_script_sha256"],hashlib.sha256(model.read_bytes()).hexdigest())
            model.write_text("print('source B')\\n",encoding="utf-8")
            second=prepare_history_run(model,"LTHA","ULS","Trial",
                                       model_length_unit="m")
            revised=json.loads((second/"00_INPUT_SOURCE"/"CASE_MANIFEST.json").read_text())
            self.assertNotEqual(case,revised["case_id"])
            self.assertEqual(second.parent,run.parent)
            self.assertTrue(run.exists())

    def test_compact_case_id_is_shared_across_stage_keys(self):
        from components.inputs.output_contract import compact_case_id
        from components.inputs.output_layout import STAGE_FOLDERS
        digest="a"*64
        for method in ("MODEL","GRAVITY","ESM","MODAL","MRSM","LTHA","NLTHA"):
            with self.subTest(method=method):
                value=compact_case_id(method,"Test scope",digest)
                self.assertLessEqual(len(value),48)
                self.assertTrue(value.endswith(digest[:12]))
                self.assertNotIn(" ",value)

    def test_bad_configuration_does_not_create_spurious_run(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            model=root/"Source.py"
            model.write_text("pass")
            for args in (("LTHA","BOTH","Trial","m"),
                         ("LTHA","ULS","../hack","m"),
                         ("NLTHA","ULS","Suite","cm"),
                         ("ESM","ULS","Suite","m")):
                with self.assertRaises(ValueError):
                    prepare_history_run(model,*args[:3],model_length_unit=args[3])
            self.assertFalse((root/"06_LINEAR_TIME_HISTORY").exists())
            self.assertFalse((root/"07_NONLINEAR_TIME_HISTORY").exists())

    def test_history_workbooks_use_own_excel_section_and_refuse_junctions(self):
        try:
            from openpyxl import Workbook, load_workbook
        except ImportError:
            self.skipTest("openpyxl not installed")

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            model = root / "OpenSees_Complete_Linear_Model.py"
            model.write_text("pass\n", encoding="utf-8")
            for method in ("LTHA", "NLTHA"):
                with self.subTest(method=method):
                    run = prepare_history_run(model, method, "ULS", "Trial", model_length_unit="m")
                    excel = run / "03_EXCEL"
                    results = run / "02_RESULTS"
                    workbook = Workbook()
                    workbook.active["A1"] = method
                    filename = "History.xlsx"
                    publication = dict(stage=method, filename=filename)
                    junction_visible = False
                    save = workbook.save

                    def serialize(staged):
                        nonlocal junction_visible
                        save(staged)
                        junction_visible = True

                    def is_junction(path):
                        return junction_visible and path == excel

                    with patch.object(Path, "is_junction", is_junction, create=True), \
                            patch.object(workbook, "save", side_effect=serialize):
                        with self.assertRaisesRegex(ValueError, "linked XLSX"):
                            publish_history_workbook(workbook, results, **publication)
                    self.assertEqual(list(excel.iterdir()), [])

                    digest = publish_history_workbook(workbook, results, **publication)
                    published = excel / filename
                    self.assertEqual(digest, hashlib.sha256(published.read_bytes()).hexdigest())
                    self.assertFalse((results / filename).exists())
                    reopened = load_workbook(published, read_only=True)
                    try:
                        self.assertEqual(reopened.active["A1"].value, method)
                    finally:
                        reopened.close()

    def test_history_figure_render_failure_preserves_both_prior_figures(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            model = root / "Source.py"
            model.write_text("pass\n")
            run = prepare_history_run(model, "LTHA", "ULS", "Trial", model_length_unit="m")
            figures = run / "04_FIGURES"
            names = ("overview.png", "history.png")
            for name in names:
                (figures / name).write_bytes(b"prior figure")

            with self.assertRaisesRegex(ValueError, "history.png"):
                with stage_history_figures(run / "02_RESULTS", stage="LTHA", filenames=names) as staged:
                    (staged / names[0]).write_bytes(b"new overview")
                    (staged / names[1]).touch()
            self.assertEqual({path.name: path.read_bytes() for path in figures.iterdir()},
                             {name: b"prior figure" for name in names})

            with self.assertRaisesRegex(ValueError, "WRONG_STAGE"):
                with stage_history_figures(run / "02_RESULTS", stage="NLTHA", filenames=names):
                    self.fail("Invalid stage reached figure rendering")

    def test_relative_workbook_target_stays_bound_during_serialization(self):
        try:
            from openpyxl import Workbook
        except ImportError:
            self.skipTest("openpyxl not installed")
        from components.gravity.workbook_publishing import publish_workbook

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            first, second = root / "selected", root / "unrelated"
            first.mkdir()
            second.mkdir()
            initial = Path.cwd()
            workbook = Workbook()
            save = workbook.save

            def serialize(staged):
                save(staged)
                os.chdir(second)

            try:
                os.chdir(first)
                with patch.object(workbook, "save", side_effect=serialize):
                    digest = publish_workbook(workbook, Path("History.xlsx"))
            finally:
                os.chdir(initial)
            self.assertEqual(digest, hashlib.sha256((first / "History.xlsx").read_bytes()).hexdigest())
            self.assertEqual(list(second.iterdir()), [])


    def test_post_start_history_endpoint_and_remainder(self):
        from components.shared.transient_runtime import verify_post_start_history
        rows=[{"time_s":.005,"roof_ux_m":.001},
              {"time_s":.01,"roof_ux_m":.002},
              {"time_s":.012,"roof_ux_m":.003}]
        result=verify_post_start_history(rows,0.,.012,.012,.005,.012)
        self.assertEqual(result["accepted_states"],3)
        self.assertAlmostEqual(result["achieved_time_s"],.012)
        self.assertAlmostEqual(result["min_accepted_step_s"],.002)
        self.assertTrue(result["full_record_completed"])
        self.assertEqual(len(rows),3)

    def test_post_start_history_streams_with_exact_sequence_equivalence(self):
        from components.shared.transient_runtime import verify_post_start_history
        for times in ((.005,.01,.012),(.0025,.005,.0075,.01),(.005,)):
            with self.subTest(times=times):
                rows=[{"time_s":t,"roof_ux_m":.001} for t in times]
                args=(0.,times[-1],times[-1],.005,times[-1])
                expected=verify_post_start_history(rows,*args)
                self.assertEqual(verify_post_start_history(iter(rows),*args),expected)
        with self.assertRaisesRegex(ValueError,"No accepted"):
            verify_post_start_history(iter(()),0.,.01,.01,.005,.01)

    def test_post_start_history_rejects_incomplete_and_invalid_samples(self):
        from components.shared.transient_runtime import verify_post_start_history
        rows=[{"time_s":.005,"roof_ux_m":.001},
              {"time_s":.01,"roof_ux_m":.002}]
        for history,start,requested,record,dt,clock in (
            (rows,0.,.015,.015,.005,.01),
            (rows,.001,.01,.01,.005,.01),
            (rows,0.,.01,.01,.004,.01),
            (rows,0.,.01,.01,.005,.005),
            (rows,0.,.01,.005,.005,.01),
            (rows,0.,.01,.01,float("nan"),.01),
            ([],0.,.01,.01,.005,.01),
            ([rows[0],dict(rows[1],roof_ux_m=float("nan"))],0.,.01,.01,.005,.01),
            ([rows[0],dict(rows[1],time_s=.005)],0.,.01,.01,.005,.01),
            ([rows[0],{"time_s":.01,"roof_uy_m":.002}],0.,.01,.01,.005,.01),
        ):
            with self.subTest(history=history,start=start,requested=requested,dt=dt,clock=clock):
                with self.assertRaises((ValueError,RuntimeError)):
                    verify_post_start_history(history,start,requested,record,dt,clock)

    def test_post_start_history_truncated_and_adaptive(self):
        from components.shared.transient_runtime import verify_post_start_history
        rows=[{"time_s":t,"roof_ux_m":.001} for t in (.0025,.005,.0075,.01)]
        result=verify_post_start_history(rows,0.,.01,.03,.005,.01)
        self.assertFalse(result["full_record_completed"])
        self.assertAlmostEqual(result["max_accepted_step_s"],.0025)


if __name__=="__main__":
    unittest.main()
