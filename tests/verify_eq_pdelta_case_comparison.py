"""Synthetic, independent earthquake response and source-case semantics tests."""
import csv
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from components.validation.eq_pdelta_case_contract import (
    check_etabs_case_contract,initial_pattern_factors)
from components.validation.eq_pdelta_comparison import compare_saved_case
from tools.verify_eq_pdelta_4case_matrix import execute_matrix
from tools.audit_output_layout import audit_run_layout


TEMPLATE = Path(__file__).resolve().parents[1] / "examples/EQ_PDelta_4Case_Input_TEMPLATE.json"

class EQTests(unittest.TestCase):
    def test_managed_template_keeps_blocked_rows_and_allocates_fresh_runs(self):
        with tempfile.TemporaryDirectory() as tmp:
            export = Path(tmp)
            first = execute_matrix(TEMPLATE, output_root=export)
            run = Path(first["managed_run"])
            self.assertEqual(run.parent, export / "08_ETABS_COMPARISONS/RUNS/AS_CONFIGURED/EQ_PDELTA_MATRIX")
            self.assertTrue(audit_run_layout(run)["ok"])
            case = json.loads((run / "00_INPUT_SOURCE/CASE_MANIFEST.json").read_bytes())
            self.assertEqual(case["solver_status"], "PREFLIGHT_ONLY_NO_SOLVER_RUN")
            self.assertEqual(case["structural_acceptance"], "NOT_VERIFIED")
            raw = (run / "00_INPUT_SOURCE/Matrix_Input.json").read_bytes()
            self.assertEqual(raw, TEMPLATE.read_bytes())
            self.assertEqual(first["index_sha256"], hashlib.sha256(raw).hexdigest())
            report = run / "02_RESULTS/EQ_PDelta_4Case_Matrix.json"
            before = report.read_bytes()
            self.assertEqual(json.loads(before), first)
            self.assertEqual([row["status"] for row in first["matrix"]],
                             ["BLOCKED_MISSING_SAVED_RESPONSE"] * 4)
            self.assertEqual(first["missing_required_cases"], [])
            self.assertEqual(list((run / "05_COMPARISONS").iterdir()), [])
            second = execute_matrix(TEMPLATE, output_root=export)
            self.assertNotEqual(second["managed_run"], first["managed_run"])
            self.assertEqual(report.read_bytes(), before)

    def test_managed_matrix_reopens_workbook_and_keeps_case_evidence_together(self):
        try:
            from openpyxl import load_workbook
        except ImportError:
            self.skipTest("openpyxl is required for workbook readback")
        with tempfile.TemporaryDirectory() as tmp:
            export = Path(tmp)
            story = export / "story.csv"
            self._write(story, [["Story1", 4, 200, 0.003, 0.00075]])
            source = json.loads(TEMPLATE.read_bytes())
            source["cases"][0].update(etabs_story_csv=str(story), opensees_story_csv=str(story))
            index_path = export / "index.json"
            index_path.write_text(json.dumps(source), encoding="utf-8")

            result = execute_matrix(index_path, output_root=export)
            run = Path(result["managed_run"])
            workbook = load_workbook(run / "03_EXCEL/EQ_PDelta_4Case_Matrix.xlsx", read_only=True)
            try:
                saved = [(row[0], row[1], row[4]) for row in list(workbook["Case matrix"].values)[1:5]]
                self.assertEqual(saved, [(row["axis"], row["role"], row["status"]) for row in result["matrix"]])
            finally:
                workbook.close()
            case = run / "05_COMPARISONS/X_plain"
            self.assertTrue((case / "EQ_Comparison_X.csv").is_file())
            self.assertTrue((case / "EQ_Comparison_X.xlsx").is_file())
            details = json.loads((case / "EQ_Comparison_X.json").read_bytes())
            self.assertEqual(details["status"], "BLOCKED_NOT_COMPARABLE")

    def test_managed_workbook_error_keeps_failed_run_without_completion_json(self):
        try:
            from openpyxl import Workbook
        except ImportError:
            self.skipTest("openpyxl is required to inject a workbook write error")
        with tempfile.TemporaryDirectory() as tmp:
            export = Path(tmp)
            with patch.object(Workbook, "save", side_effect=OSError("workbook write failed")):
                with self.assertRaisesRegex(OSError, "workbook write failed"):
                    execute_matrix(TEMPLATE, output_root=export)
            case_path, = export.glob("08_ETABS_COMPARISONS/RUNS/*/*/*/00_INPUT_SOURCE/CASE_MANIFEST.json")
            run = case_path.parent.parent
            self.assertEqual(json.loads(case_path.read_bytes())["solver_status"], "FAILED")
            self.assertFalse((run / "02_RESULTS/EQ_PDelta_4Case_Matrix.json").exists())
            self.assertFalse((run / "03_EXCEL/EQ_PDelta_4Case_Matrix.xlsx").exists())

    def test_matrix_refuses_prior_case_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            old_case = out / "X_plain"
            old_case.mkdir()
            old_report = old_case / "EQ_Comparison_X.json"
            old_report.write_text("prior case evidence", encoding="utf-8")
            with self.assertRaisesRegex(FileExistsError, "fresh output"):
                execute_matrix(TEMPLATE, out)
            self.assertEqual(old_report.read_text(encoding="utf-8"), "prior case evidence")
            self.assertFalse((out / "EQ_PDelta_4Case_Matrix.json").exists())

    def test_matrix_workbook_failure_does_not_publish_completion_json(self):
        try:
            from openpyxl import Workbook
        except ImportError:
            self.skipTest("openpyxl is required to inject a workbook write error")
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            with patch.object(Workbook, "save", side_effect=OSError("workbook write failed")):
                with self.assertRaisesRegex(OSError, "workbook write failed"):
                    execute_matrix(TEMPLATE, out)
            self.assertFalse((out / "EQ_PDelta_4Case_Matrix.json").exists())
            self.assertFalse((out / "EQ_PDelta_4Case_Matrix.xlsx").exists())
            with self.assertRaisesRegex(FileExistsError, "fresh output"):
                execute_matrix(TEMPLATE, out)

    def test_matrix_without_excel_dependency_publishes_json_only(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict("sys.modules", {"openpyxl": None}):
            out = Path(tmp)
            result = execute_matrix(TEMPLATE, out)
            self.assertEqual(len(result["matrix"]), 4)
            self.assertEqual(json.loads((out / "EQ_PDelta_4Case_Matrix.json").read_text(
                encoding="utf-8")), result)
            self.assertFalse((out / "EQ_PDelta_4Case_Matrix.xlsx").exists())

    def test_shipped_template_publishes_four_blocked_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            result = execute_matrix(TEMPLATE, out)
            json_path = out / "EQ_PDelta_4Case_Matrix.json"
            rows = result["matrix"]
            self.assertEqual(len(rows), 4)
            self.assertEqual(result["missing_required_cases"], [])
            self.assertEqual({row["status"] for row in rows}, {"BLOCKED_MISSING_SAVED_RESPONSE"})
            self.assertEqual(json.loads(json_path.read_text(encoding="utf-8")), result)
            workbook_path = out / "EQ_PDelta_4Case_Matrix.xlsx"
            try:
                from openpyxl import load_workbook
            except ImportError:
                self.assertFalse(workbook_path.exists())
                return
            workbook = load_workbook(workbook_path, read_only=True)
            try:
                saved = list(workbook["Case matrix"].values)[1:5]
                self.assertEqual([(row[0], row[1], row[4]) for row in saved],
                                 [(row["axis"], row["role"], row["status"]) for row in rows])
            finally:
                workbook.close()

    def test_initial_factor_and_dependent_reference(self):
        factor=initial_pattern_factors("X")
        self.assertEqual(factor["Self Weight"],1.2)
        self.assertEqual(factor["Floor Finish"],1.2)
        self.assertEqual(factor["Partition"],1.2)
        self.assertEqual(factor["Wall"],1.2)
        self.assertEqual(factor["Live"],0.5)
        self.assertEqual(factor["EQX"],1.5)
        init=dict(analysis_type="Nonlinear Static",starts_unstressed=True,
                  geometric_nonlinearity="P-Delta",load_pattern_factors=factor)
        self.assertEqual(check_etabs_case_contract(init,axis="X",
                         role="initial_positive"),[])
        dependent=dict(analysis_type="Linear Static",
                       use_nonlinear_case_stiffness=True,
                       initial_case_loads_included=False,
                       stiffness_source_case="EQX+ P Delta Initial",
                       load_pattern_factors={"EQX":1.0})
        self.assertEqual(check_etabs_case_contract(
            dependent,axis="X",role="dependent_positive",
            initial_case="EQX+ P Delta Initial"),[])
        dependent["initial_case_loads_included"]=True
        self.assertIn("DEPENDENT_MUST_EXCLUDE_INITIAL_LOADS",
                      check_etabs_case_contract(
                        dependent,axis="X",role="dependent_positive",
                        initial_case="EQX+ P Delta Initial"))

    def test_comparison_hash_identifies_rows_even_if_the_source_is_replaced(self):
        from components.validation import eq_pdelta_comparison as comparator

        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            native, rebuilt = folder / "etabs.csv", folder / "opensees.csv"
            for path in (native, rebuilt):
                self._write(path, [["Story1", 4, 200, 0.003, 0.00075]])
            native_snapshot = native.read_bytes()
            read_rows = comparator._read_rows

            def replace_after_read(path):
                answer = read_rows(path)
                if path == native:
                    self._write(native, [["Story1", 4, 900, 0.003, 0.00075]])
                return answer

            output = folder / "comparison"
            with patch.object(comparator, "_read_rows", side_effect=replace_after_read):
                report = compare_saved_case(etabs_csv=native, opensees_csv=rebuilt, output_dir=output,
                                            axis="X", etabs_case="EQX", opensees_case="EQX")
            self.assertNotEqual(native.read_bytes(), native_snapshot)
            self.assertEqual(report["etabs_source"]["sha256"], hashlib.sha256(native_snapshot).hexdigest())
            with (output / "EQ_Comparison_X.csv").open(encoding="utf-8-sig", newline="") as handle:
                self.assertEqual(float(next(csv.DictReader(handle))["etabs_value"]), 200)

    def _write(self,path,values):
        with path.open("w",newline="",encoding="utf-8") as f:
            w=csv.writer(f)
            w.writerow(["story_name","elevation_m","story_shear_kN",
                        "displacement_m","drift_ratio"])
            w.writerows(values)
    def test_raw_comparison_and_blocked_design_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)
            self._write(path/"etabs.csv",[
                ["Story1",4,200,0.003,0.00075],
                ["Story2",8,100,0.006,0.00075]])
            self._write(path/"open.csv",[
                ["Story1",4,200,0.003,0.00075],
                ["Story2",8,100,0.006,0.00075]])
            md=dict(source_model_sha256="a"*64,units="kN_m",
                    support_strategy="ETABS_NONZERO_REACTION_DIAGNOSTIC",
                    response_scope="RAW_SIGNED_ANALYSIS",
                    eccentricity_branch="+E5",gravity_preload="source model",
                    pdelta_stiffness_source="EQX+ P Delta Initial",
                    load_pattern_factors={"EQX":1.0},limit_state="ULS",
                    model_equivalence_verified=True,
                    force_case_equivalence_verified=True,
                    preload_equivalence_verified=True,
                    coordinate_system="GLOBAL_XY",
                    etabs_eccentricity_branch="+E5",
                    opensees_eccentricity_branch="+E5",
                    opensees_story_shear_basis="RECOVERED_SECTION_CUT",
                    etabs_drift_basis="MASTER_CENTRE",
                    opensees_drift_basis="MASTER_CENTRE",
                    etabs_response_step="FINAL",
                    opensees_response_step="FINAL",
                    etabs_case_definition_verified=True,
                    opensees_case_definition_verified=True,
                    etabs_base_shear_kN=200.,opensees_base_shear_kN=200.,
                    opensees_tangent_from_matching_initial_state_verified=True,
                    etabs_original_edb_sha256="a"*64,
                    opensees_export_source_edb_sha256="a"*64,
                    etabs_mass_source="MsSrc1",
                    opensees_mass_source_reference="MsSrc1")
            result=compare_saved_case(
                etabs_csv=path/"etabs.csv",opensees_csv=path/"open.csv",
                output_dir=path/"out",axis="X",etabs_case="EQX+ P-Delta",
                opensees_case="X tangent",metadata=md)
            self.assertEqual(result["status"],"COMPATIBLE_NUMERIC_SCREEN_ONLY")
            self.assertEqual(result["checked_rows"],7)
            self.assertEqual(result["scanned_failures"],0)
            md["response_scope"]="CODE_AMPLIFIED_DESIGN"
            other=compare_saved_case(
                etabs_csv=path/"etabs.csv",opensees_csv=path/"open.csv",
                output_dir=path/"out2",axis="X",etabs_case="EQX+ P-Delta",
                opensees_case="X tangent",metadata=md)
            self.assertEqual(other["status"],"BLOCKED_NOT_COMPARABLE")
            self.assertIn("RESPONSE_MUST_BE_RAW_NOT_DESIGN_AMPLIFIED",
                          other["blockers"])
    def test_missing_story_blocks(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)
            self._write(path/"etabs.csv",[["Story1",4,200,.003,.00075]])
            self._write(path/"open.csv",[["Story2",8,200,.003,.00075]])
            result=compare_saved_case(
                etabs_csv=path/"etabs.csv",opensees_csv=path/"open.csv",
                output_dir=path/"out",axis="X",etabs_case="EQX",
                opensees_case="EQX",metadata={})
            self.assertEqual(result["status"],"BLOCKED_NOT_COMPARABLE")
            self.assertIn("STORY_ID_SET_MISMATCH",result["blockers"])

    def test_negative_dependent_earthquake_requires_own_axis_sign_and_stiffness(self):
        for axis in ("X", "Y"):
            name = f"EQ{axis}- P Delta Initial"
            case = dict(analysis_type="Linear Static", use_nonlinear_case_stiffness=True,
                        initial_case_loads_included=False, stiffness_source_case=name,
                        load_pattern_factors={"EQ"+axis: -1.0})
            def issues(**overrides):
                return check_etabs_case_contract(dict(case, **overrides), axis=axis,
                                                 role="dependent_negative", initial_case=name)
            self.assertEqual(issues(), [])
            assert "DEPENDENT_EQ_UNIT_FACTOR_MISMATCH" in issues(load_pattern_factors={"EQ"+axis: 1.0})
            assert "DEPENDENCY_CASE_MISMATCH" in issues(stiffness_source_case=name.replace("-", "+"))
            assert "DEPENDENT_MUST_EXCLUDE_INITIAL_LOADS" in issues(initial_case_loads_included=True)


if __name__=="__main__":
    unittest.main()
