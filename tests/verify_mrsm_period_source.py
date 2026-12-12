"""MRSM adopted period uses source-matched Rayleigh and directional wall Aw."""
import json
import tempfile
import unittest
from pathlib import Path
from components.response_spectrum.model_analysis import mrsm_period_defaults


class PeriodDefaults(unittest.TestCase):
    def test_missing_verified_period_stays_empty(self):
        with tempfile.TemporaryDirectory() as directory:
            values,why=mrsm_period_defaults(directory,
                {"awx":3.6779,"awy":0.8019,"workbook_adopted_tx":1.5,
                 "workbook_adopted_ty":3.5})
            self.assertEqual(values,{"T1_X":"","T1_Y":""})
            self.assertIn("rayleigh_tx",why)

    def test_uses_code_lesser_rayleigh_and_amplified_empirical(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            (root/"OpenSees_Complete_Model_Data_V118.json").write_text(json.dumps(
                {"base_z_m":0,"diaphragms":[{"master_xyz":[0,0,90]}]}))
            values,_=mrsm_period_defaults(root,
                {"awx":4.0,"awy":1.0,"rayleigh_tx":2.0,"rayleigh_ty":5.0,
                 "workbook_adopted_tx":100.,"workbook_adopted_ty":100.})
            empirical_x=0.075*90**0.75/(4.0**0.5)
            empirical_y=0.075*90**0.75
            self.assertAlmostEqual(values["T1_X"],min(2.,1.25*empirical_x))
            self.assertAlmostEqual(values["T1_Y"],min(5.,1.25*empirical_y))
            self.assertNotEqual(values["T1_X"],100.)

    def test_missing_model_geometry_never_imports_unverified_reference(self):
        with tempfile.TemporaryDirectory() as directory:
            values,why=mrsm_period_defaults(directory,
                {"awx":4,"awy":1,"rayleigh_tx":2,"rayleigh_ty":5})
            self.assertEqual(values["T1_X"],"")
            self.assertIn("Missing assembled",why)


class PeriodRefreshHandoff(unittest.TestCase):
    """Exercise the actual nested callback without a Tk display or solver."""
    def setUp(self):
        import ast
        from unittest.mock import Mock
        from components.response_spectrum import model_analysis
        from components.nbc105.clause_05_dynamic_characteristics import RC_DUAL_SHEAR_WALL_ROW
        path=Path(model_analysis.__file__)
        tree=ast.parse(path.read_text(encoding="utf-8"))
        launch=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="launch")
        method=next(n for n in launch.body if isinstance(n,ast.FunctionDef) and n.name=="refresh")

        class Var:
            def __init__(self,value): self.value=value
            def get(self): return self.value
            def set(self,value): self.value=value

        self.env=dict(RC_DUAL_SHEAR_WALL_ROW=RC_DUAL_SHEAR_WALL_ROW, fields={k:Var(v) for k,v in
            {"limit_state":"ULS","T1_X":"old","T1_Y":"old","soil":"manual"}.items()},
            folder="source",initial_state="ULS",root="repo",win=object(),
            period_status=Var("stale"),messagebox=Mock(),require_source_state=Mock(),
            import_project_inputs=Mock(return_value={"values":{"soil":"C"}}),
            mrsm_period_defaults=Mock(return_value=({"T1_X":2.,"T1_Y":3.},"current source")))
        exec(compile(ast.Module(body=[method],type_ignores=[]),str(path),"exec"),self.env)

    def test_refresh_updates_period_source_note(self):
        self.env["refresh"]()
        self.assertEqual(self.env["period_status"].get(),"current source")
        self.env["import_project_inputs"].assert_called_once_with(
            "repo", "source", "ULS", structural_system_row=19)

    def test_period_only_refresh_preserves_other_manual_inputs(self):
        self.env["refresh"](periods_only=True)
        self.assertEqual(self.env["fields"]["soil"].get(),"manual")
        self.assertEqual(self.env["fields"]["T1_X"].get(),"2.0")

    def test_failed_source_lookup_clears_stale_periods(self):
        self.env["import_project_inputs"].side_effect=ValueError("bad source")
        self.env["refresh"]()
        self.assertEqual(self.env["fields"]["T1_X"].get(),"")
        self.assertEqual(self.env["fields"]["T1_Y"].get(),"")
        self.assertIn("blocked",self.env["period_status"].get())

    def test_normal_refresh_still_applies_state_defaults(self):
        self.env["refresh"]()
        self.assertEqual(self.env["fields"]["soil"].get(),"C")
        self.assertEqual(self.env["fields"]["T1_Y"].get(),"3.0")

    def test_source_state_mismatch_blocks_period_lookup(self):
        self.env["fields"]["limit_state"].set("SLS")
        self.env["require_source_state"].side_effect=ValueError("source mismatch")
        self.env["refresh"]()
        self.assertEqual(self.env["fields"]["limit_state"].get(),"ULS")
        self.assertEqual(self.env["fields"]["T1_X"].get(),"")
        self.env["import_project_inputs"].assert_not_called()


if __name__=="__main__":
    unittest.main(verbosity=2)
