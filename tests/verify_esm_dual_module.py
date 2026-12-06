"""Static regression checks for ETABS-linked ESM GUI integration (no ETABS license required)."""
from pathlib import Path
import ast
import unittest

ROOT=Path(__file__).resolve().parents[1]
GUI=ROOT/"components/equivalent_static/calculation_and_gui.py"
LINK=ROOT/"components/equivalent_static/etabs_linked_excel.py"

class TestESMModules(unittest.TestCase):
    def test_modules_parse(self):
        for path in (GUI,LINK):
            with self.subTest(path=path.name):
                ast.parse(path.read_text(encoding="utf-8"))
    def test_dual_mode_preserved(self):
        source=GUI.read_text(encoding="utf-8")
        self.assertIn("OpenSees Direct Equivalent Static",source)
        self.assertIn("ETABS Linked Equivalent Static",source)
        self.assertIn("def _run_etabs_linked(self):",source)
        gui = next(node for node in ast.parse(source).body
                   if isinstance(node, ast.ClassDef) and node.name == "ESMGui")
        calculate = next(node for node in gui.body
                         if isinstance(node, ast.FunctionDef) and node.name == "_calculate")
        self.assertEqual([arg.arg for arg in calculate.args.args], ["self"])
        self.assertTrue(all(default is not None for default in calculate.args.kw_defaults))
        self.assertIn("def _use_explicit_excel_calculation(self):",source)
    def test_no_rs_scaling_in_adapter(self):
        source=LINK.read_text(encoding="utf-8")
        self.assertIn("eng.update_excel_from_etabs",source)
        self.assertIn("eng.calculate_direction",source)
        self.assertIn("eng.write_results_to_excel",source)
        self.assertIn('"response_spectrum_scale_factors_changed":False',source)
        self.assertNotIn("SetCase",source)
        self.assertNotIn("SetScaleFactor",source)
        self.assertNotIn("sap.Analyze.RunAnalysis()",source)
    def test_coefficients_not_mislabeled(self):
        source=LINK.read_text(encoding="utf-8")
        self.assertIn('"C_elastic":float(r["C"])',source)
        self.assertIn('"Cd_selected":float(',source)
        self.assertNotIn('"C":float(r["Cd_uls"]',source)
        for cell in ("wall_length_mm","wall_thickness_mm","opening_width_mm","opening_count"):
            self.assertIn('"'+cell+'"',source)

    def test_adapter_requires_original_calculator(self):
        source=LINK.read_text(encoding="utf-8")
        self.assertIn("_engine(engine_path)",source)
        self.assertIn("missing=[name for name in names",source)
        self.assertIn("shutil.copy2(workbook,target)",source)
        self.assertIn("comtypes.CoInitialize()",source)

    def test_linked_source_guard_runs_before_picker(self):
        from unittest.mock import Mock, patch
        from components.inputs import project_workbooks
        source=GUI.read_text(encoding="utf-8")
        method=next(n for n in ast.walk(ast.parse(source))
                    if isinstance(n,ast.FunctionDef) and n.name=="_run_etabs_linked")
        env={"messagebox":Mock(),"filedialog":Mock(),"Path":Path}
        env["filedialog"].askopenfilename.return_value=""
        exec(compile(ast.Module(body=[method],type_ignores=[]),str(GUI),"exec"),env)
        gui=Mock()
        gui.state.get.return_value="ULS"
        gui._esm_busy=False
        with patch.object(project_workbooks,"require_source_state",side_effect=ValueError("source mismatch")), \
             patch.object(project_workbooks,"_source_edb_path") as picker:
            env[method.name](gui)
            picker.assert_not_called()
            env["filedialog"].askopenfilename.assert_not_called()
        gui._esm_busy=True
        with patch.object(project_workbooks,"require_source_state") as check, \
             patch.object(project_workbooks,"_source_edb_path") as picker:
            env[method.name](gui)
            check.assert_not_called()
            picker.assert_not_called()
        gui._esm_busy=False
        with patch.object(project_workbooks,"require_source_state") as check, \
             patch.object(project_workbooks,"_source_edb_path",return_value=None) as picker:
            env[method.name](gui)
            check.assert_called_once_with(gui.export_dir,"ULS")
            picker.assert_called_once_with(gui.export_dir)
            env["filedialog"].askopenfilename.assert_called_once()

if __name__=="__main__":
    unittest.main()
