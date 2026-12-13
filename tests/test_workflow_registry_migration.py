"""Launcher registry and reference inventory regression tests, solver-free."""
import tempfile
import unittest
from pathlib import Path

from tools import audit_active_repository as audit


class WorkflowRegistryMigrationTests(unittest.TestCase):
    def test_registry_has_unique_semantic_ids_and_contiguous_display_order(self):
        from components.shared.workflow_registry import OPERATIONS, LEGACY_CANONICAL, resolve_launcher

        self.assertEqual(len(OPERATIONS), 37)
        self.assertEqual(len({op.module_id for op in OPERATIONS}), len(OPERATIONS))
        self.assertEqual([op.display_number for op in OPERATIONS], list(range(1, 38)))
        self.assertEqual(audit.CANONICAL, {op.display_number: op.launcher for op in OPERATIONS})
        self.assertEqual(LEGACY_CANONICAL[17], "17_BUILDING_FULL_NONLINEAR.py")
        self.assertEqual(resolve_launcher("17_BUILDING_FULL_NONLINEAR.py"), "27_BUILDING_NONLINEAR_TRIAL.py")
        self.assertEqual(resolve_launcher("18_BUILDING_FULL_NONLINEAR.py"), "27_BUILDING_NONLINEAR_TRIAL.py")
        self.assertEqual(resolve_launcher("38_DIRECT_EXISTING_NLTHA.py"), "31_DIRECT_EXISTING_NLTHA.py")
        self.assertEqual(resolve_launcher("gravity"), "17_GRAVITY.py")
        self.assertEqual(resolve_launcher("verification_studio"), "35_VERIFICATION_STUDIO.py")
        self.assertEqual(resolve_launcher("ground_motion_provenance"), "36_GROUND_MOTION_PROVENANCE.py")
        self.assertEqual(resolve_launcher("opensees_studio"), "37_OPENSEES_STUDIO.py")
        self.assertEqual(resolve_launcher("35_SOIL_C_NLTHA_PREFLIGHT.py"), "29_SOIL_C_NLTHA_PREFLIGHT.py")
        self.assertEqual(resolve_launcher("36_SOIL_C_NLTHA_RUN_MATRIX.py"), "30_SOIL_C_NLTHA_RUN_MATRIX.py")
        with self.assertRaises(KeyError):
            resolve_launcher("17")  # Historical numbers alone are ambiguous.

    def test_reference_inventory_distinguishes_exact_stems_and_short_aliases(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "consumer.py"
            path.write_text('import importlib\nimportlib.import_module("10_GRAVITY")\n'
                            'target = "01.py"\nother = "X10_GRAVITY.py"\n'
                            'number = 1\n', encoding="utf-8")
            result = audit.inspect_one_python(path, root)
            self.assertEqual(result["launcher_references"], [
                {"launcher": "10_GRAVITY.py", "line": 2},
                {"launcher": "01.py", "line": 3},
            ])
            report = audit.inventory(root)
            self.assertEqual(report["launcher_reverse_references"]["10_GRAVITY.py"],
                             [{"path": "consumer.py", "line": 2}])

    def test_readiness_gui_routes_use_registry_without_changing_evidence_rows(self):
        from components.shared.workflow_registry import resolve_launcher
        from OpenSees_Workflow_V144 import STEPS, _RESULT_SEARCH, _EXPLORATORY_ROW

        self.assertEqual(len(STEPS), len(_RESULT_SEARCH))
        self.assertEqual(STEPS[_EXPLORATORY_ROW][1], resolve_launcher("building_nonlinear_trial"))
        self.assertEqual(STEPS[2][1], resolve_launcher("gravity"))
        self.assertEqual(STEPS[-1][1], resolve_launcher("nonlinear_reviewed_model"))

    def test_readiness_launcher_index_shows_all_live_paths_and_not_retired_aliases(self):
        from OpenSees_Workflow_V144 import launcher_index_text
        from components.shared.workflow_registry import CANONICAL

        rendered = launcher_index_text()
        filenames = [line for line in rendered.splitlines() if line.endswith('.py')]
        self.assertEqual(filenames, list(CANONICAL.values()))
        self.assertIn('17_GRAVITY.py', filenames)
        self.assertIn('31_DIRECT_EXISTING_NLTHA.py', filenames)
        self.assertNotIn('38_DIRECT_EXISTING_NLTHA.py', filenames)
        self.assertIn('Production nonlinear analysis', rendered)
        self.assertIn('Independent verification and provenance', rendered)
        self.assertIn('OpenSees Studio', rendered)

    def test_all_live_launchers_have_registry_bound_module_documentation(self):
        import ast
        from components.shared.workflow_registry import OPERATIONS

        root = Path(__file__).resolve().parents[1]
        defects = []
        for op in OPERATIONS:
            doc = ast.get_docstring(ast.parse((root / op.launcher).read_text(encoding='utf-8-sig'))) or ''
            if f'Workflow ID: {op.module_id}' not in doc or '[REF docs/' not in doc:
                defects.append(op.launcher)
        self.assertEqual(defects, [])


    def test_first_nine_numbered_cli_and_lab_owners(self):
        from components.shared.workflow_registry import numbered_input_command, OPERATIONS
        from components.inputs.output_layout import existing_export_root, material_lab_destination
        from components.inputs.output_contract import reserve_fresh_calibration_directory
        with tempfile.TemporaryDirectory() as td:
            root=Path(td).resolve()
            nested=root/'04_MODAL'/'RUNS'/'ULS'
            nested.mkdir(parents=True)
            self.assertEqual(existing_export_root(nested),root)
            self.assertEqual(numbered_input_command('organize_etabs_export',root),('03_ORGANIZE_ETABS_EXPORT.py',str(root)))
            self.assertEqual(numbered_input_command('audit_export_folders',root),('04_AUDIT_EXPORT_FOLDERS.py',str(root)))
            self.assertEqual(numbered_input_command('nbc105_input_sync',root,state='SLS'),('05_NBC105_INPUT_SYNC.py','--export',str(root),'--state','SLS'))
            paths=[material_lab_destination(nested,op.module_id,repository_root=root) for op in OPERATIONS[5:9]]
            self.assertEqual(len(set(paths)),4)
            for p in paths:
                self.assertEqual(p.parent,root/'09_SOFTWARE_DIAGNOSTICS'/'RUNS'/'MATERIAL_LAB')
                self.assertFalse(p.exists())
            self.assertEqual(numbered_input_command('calibrate_fvd_from_test',root,measured_csv=root/'test.csv',output=paths[-1]/'run'),('09_CALIBRATE_FVD_FROM_TEST.py',str(root/'test.csv'),'--output',str(paths[-1]/'run')))
            with self.assertRaises(ValueError):
                numbered_input_command('nbc105_input_sync',root)
            with self.assertRaises(ValueError):
                numbered_input_command('calibrate_fvd_from_test',root)
            with self.assertRaises(ValueError):
                material_lab_destination(root,'gravity',repository_root=root)
            run=paths[2]/'run'
            run.mkdir(parents=True)
            log=run/'Calibration_Run.log'
            log.write_text('prior log')
            self.assertEqual(reserve_fresh_calibration_directory(run,allowed_logs=('Calibration_Run.log',)),run)
            with self.assertRaises(FileExistsError):
                reserve_fresh_calibration_directory(run,allowed_logs=('Calibration_Run.log',))
            self.assertEqual(log.read_text(),'prior log')

    def test_main_workbench_routes_first_nine_to_existing_owners(self):
        root=Path(__file__).resolve().parents[1]
        text=(root/'components/ui/application.py').read_text(encoding='utf-8-sig')
        for module in ('organize_etabs_export','audit_export_folders','nbc105_input_sync','calibrate_fvd_from_test'):
            self.assertEqual(text.count("self._open_numbered_input_tool('"+module+"')"),1)
        for owner in ('OpenSees_Workflow_V144','components.validation.parameter_gui','components.validation.material_catalog','components.validation.steel_calibration_gui'):
            self.assertEqual(text.count("self._launch_selected_tool('"+owner+"')"),1)
