"""No native solver needed: isolated 02 Model 4/8/16 mesh stage evidence."""
import importlib.util
from pathlib import Path
import tempfile
import json
import unittest

SOURCE=Path(__file__).resolve().parents[1]/"components/gravity/mesh_cases.py"
SPEC=importlib.util.spec_from_file_location("mesh_cases_tested",SOURCE)
mesh=importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(mesh)


class MeshCasesTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)
        self.original={
            "gravity_factors":{"Self Weight":1.0,"Live":0.3},
            "mass_factors":{"Self Weight":1.0,"Live":0.3},
            "floor_subdivisions":4,
            "slab_bending_factor":0.25,
        }
        for filename in mesh.REQUIRED_SOURCE:
            contents=self.original if filename.endswith("Config_V118.json") else {"source":filename}
            (self.root/filename).write_text(json.dumps(contents),encoding="utf-8")
        (self.root/"ETABS_Materials.csv").write_text("name,isotropic,weight_mass\n",encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_build_forwards_internal_assembly_progress_to_gui_callback(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        def assemble(folder,*,runtime_dir,progress):
            progress('Frame segment connectivity')
            folder=Path(folder)
            (folder/'OpenSees_Complete_Model_Data_V118.json').write_text(json.dumps(
                {'config_sha256':mesh.digest(folder/mesh.REQUIRED_SOURCE[3])}))
            return {'elastic_assembled':True},{
                'assembly_errors':[], 'frame_segments': 40, 'shell_mesh_cells': 200,
                'wall_base_support_count': 4, 'total_downward_load_kN': 150.0,
                'active_horizontal_seismic_weight_kN': 140.0,
            }
        def export(folder,*,output_root,progress):
            return output_root/'synthetic.xlsx'
        received=[]
        with patch.dict('sys.modules',{
            'OpenSees_Complete_Export_V118':SimpleNamespace(prepare_complete_export=assemble),
            'OpenSees_Load_Path_V141':SimpleNamespace(export=export)}):
            result=mesh.build_case(self.root,8,runtime_dir=self.root,
                                   progress=lambda message,elapsed:received.append((message,elapsed)))
        self.assertTrue(any(message=='Frame segment connectivity' and elapsed>=0
                            for message,elapsed in received))
        self.assertEqual(result['status'],'FORMULA_WORKBOOK_CREATED_NOT_GRAVITY_VERIFIED')
        self.assertEqual(result['assembly_metrics']['applied_gravity_kN'], 150.0)
        self.assertEqual(result['assembly_metrics']['active_horizontal_seismic_weight_kN'], 140.0)
        run=Path(result['run_directory'])
        self.assertIn('Frame segment connectivity',(run/'MESH_RUN.log').read_text())
        identity=json.loads((run/'MESH_RUNTIME_IDENTITY.json').read_text())
        import sys
        self.assertEqual(identity['python_executable'],sys.executable)
        self.assertTrue(identity['mesh_cases_disk_sha256'])

    def test_three_configurations_are_not_assembled_models(self):
        files=mesh.prepared_configs(self.root)
        self.assertEqual([p.name for p in files],
                         ["Model_Config_MESH_04.json","Model_Config_MESH_08.json","Model_Config_MESH_16.json"])
        self.assertEqual([json.loads(p.read_text())["floor_subdivisions"] for p in files],[4,8,16])
        self.assertFalse((self.root/"OpenSees_Complete_Model_Data_V118.json").exists())

    def test_regular_grid_keeps_its_own_workbook_and_separate_panel_cases(self):
        config = self.root / mesh.REQUIRED_SOURCE[3]
        root = dict(self.original, regular_grid_m=[.5, 1., .8])
        config.write_text(json.dumps(root), encoding="utf-8")
        self.assertEqual(mesh.mesh_identity(root), ("MESH_REGULAR", None))
        mesh.prepared_configs(self.root)
        child = mesh.stage_case(self.root, 8)
        trial = json.loads((child / mesh.REQUIRED_SOURCE[3]).read_bytes())
        self.assertNotIn("regular_grid_m", trial)
        self.assertEqual(mesh.mesh_identity(trial), ("MESH_08", 8))
        self.assertEqual(json.loads(config.read_bytes()), root)

    def test_stage_uses_three_distinct_runs_without_changing_root(self):
        before={p:mesh.digest(self.root/p) for p in mesh.REQUIRED_SOURCE}
        mesh.prepared_configs(self.root)
        dirs=[mesh.stage_case(self.root,n) for n in (4,8,16)]
        self.assertEqual(len(set(dirs)),3)
        for n,path in zip((4,8,16),dirs):
            self.assertEqual(n,json.loads((path/mesh.REQUIRED_SOURCE[3]).read_text())["floor_subdivisions"])
            self.assertEqual(json.loads((path/"MESH_CASE_PROVENANCE.json").read_text())["status"],"STAGED_NOT_ASSEMBLED")
            self.assertEqual(mesh.digest(self.root/"ETABS_Materials.csv"),mesh.digest(path/"ETABS_Materials.csv"))
        self.assertEqual(before,{p:mesh.digest(self.root/p) for p in mesh.REQUIRED_SOURCE})
        self.assertEqual(json.loads((self.root/mesh.REQUIRED_SOURCE[3]).read_text()),self.original)

    def test_source_and_derived_config_have_separate_digest_evidence(self):
        original_sha={p:mesh.digest(self.root/p) for p in mesh.REQUIRED_SOURCE}
        optional_sha={"ETABS_Materials.csv":mesh.digest(self.root/"ETABS_Materials.csv")}
        path=mesh.stage_case(self.root,8)
        manifest=json.loads((path/"MESH_CASE_PROVENANCE.json").read_text())
        self.assertEqual(manifest["original_source_file_sha256"],
                         {**original_sha, **optional_sha})
        name=mesh.REQUIRED_SOURCE[3]
        self.assertEqual(manifest["original_source_file_sha256"][name],
                         mesh.digest(self.root/name))
        self.assertEqual(manifest["source_file_sha256"][name],
                         mesh.digest(path/name))
        self.assertNotEqual(manifest["source_file_sha256"][name],
                            manifest["original_source_file_sha256"][name])
        self.assertEqual(json.loads((self.root/name).read_text()),self.original)

    def test_symlinked_source_is_refused_before_run_creation(self):
        outside=self.root.parent/f"linked-source-{self.root.name}.json"
        outside.write_text('{"private":"do not copy"}')
        source=self.root/mesh.REQUIRED_SOURCE[0]
        source.unlink()
        try:
            source.symlink_to(outside)
        except (OSError,NotImplementedError):
            outside.unlink()
            self.skipTest("Host cannot create source symlinks")
        try:
            with self.assertRaisesRegex(ValueError,"linked mesh"):
                mesh.stage_case(self.root,4)
            self.assertFalse((self.root/"02_MODEL").exists())
            self.assertEqual(outside.read_text(),'{"private":"do not copy"}')
        finally:
            outside.unlink()

    def test_symlinked_output_parent_is_refused_and_external_target_untouched(self):
        with tempfile.TemporaryDirectory() as td:
            external=Path(td)/"external"
            external.mkdir()
            alias=self.root/"02_MODEL"
            try:
                alias.symlink_to(external,target_is_directory=True)
            except (OSError,NotImplementedError):
                self.skipTest("Host cannot create directory symlinks")
            with self.assertRaisesRegex(ValueError,"linked mesh"):
                mesh.stage_case(self.root,8)
            self.assertEqual(list(external.iterdir()),[])
            with self.assertRaisesRegex(ValueError,"linked mesh"):
                mesh.prepared_configs(self.root)
            self.assertEqual(list(external.iterdir()),[])

    def test_prepared_configs_preflight_rejects_linked_8_before_writing_4(self):
        with tempfile.TemporaryDirectory() as td:
            outside=Path(td)/"external.json"
            outside.write_text('{"private":true}')
            target=self.root/"02_MODEL"/"SLAB_LOAD_PATH"/"PREPARED_CONFIGS"
            target.mkdir(parents=True)
            try:
                (target/"Model_Config_MESH_08.json").symlink_to(outside)
            except (OSError,NotImplementedError):
                self.skipTest("Host cannot create file symlinks")
            with self.assertRaisesRegex(ValueError,"linked mesh"):
                mesh.prepared_configs(self.root)
            self.assertFalse((target/"Model_Config_MESH_04.json").exists())
            self.assertEqual(outside.read_text(),'{"private":true}')

    def test_reject_prepared_config_with_changed_source_settings(self):
        mesh.prepared_configs(self.root)
        root_config=self.root/mesh.REQUIRED_SOURCE[3]
        x=json.loads(root_config.read_text());x["gravity_factors"]["Live"]=1.0
        root_config.write_text(json.dumps(x))
        with self.assertRaisesRegex(ValueError,"stale"):
            mesh.stage_case(self.root,8)

    def test_source_assembly_refuses_fractional_and_boolean_mesh_resolution(self):
        from components.model.assembly import _mesh_areas
        source_nodes={1:[0.0,0.0,0.0]}
        for bad in (8.9,4.1,8.0,True,False,"8.0",None):
            with self.subTest(value=repr(bad)):
                with self.assertRaisesRegex(ValueError,"exact integer"):
                    _mesh_areas(source_nodes,[],{},{},floor_subdivisions=bad)
        for good in (2,4,8,16,"8"):
            with self.subTest(good=repr(good)):
                nodes,shells,objects=_mesh_areas(
                    source_nodes,[],{},{},floor_subdivisions=good)
                self.assertEqual(nodes,source_nodes)
                self.assertEqual(shells,[])
                self.assertEqual(objects,{})

    def test_mesh_diagnostic_zip_is_separate_and_hash_verified(self):
        import zipfile
        for n in (4,8,16):
            folder=mesh.case_base(self.root,n)
            run=folder/"RUNS"/"RUN_TEST"
            run.mkdir(parents=True)
            (run/"MESH_BUILD_STATUS.json").write_text(
                json.dumps({"status":"STAGED_NOT_ASSEMBLED"}))
            (folder/"EXCEL").mkdir()
            (folder/"EXCEL"/"sample.xlsx").write_bytes(b"synthetic-only")
            cache = run/"__pycache__"
            cache.mkdir()
            (cache/"runtime.cpython-312.pyc").write_bytes(b"synthetic-cache")
            zip_path=mesh.package_mesh_case(self.root,n)
            self.assertEqual(zip_path.name,f"MESH_{n:02d}.zip")
            self.assertEqual(zip_path.parent.name,"07_EXPORT_ZIP")
            with zipfile.ZipFile(zip_path) as z:
                self.assertIsNone(z.testzip())
                names=z.namelist()
                self.assertIn(f"MESH_{n:02d}/RUNS/RUN_TEST/MESH_BUILD_STATUS.json",names)
                self.assertIn(f"MESH_{n:02d}/EXCEL/sample.xlsx",names)
                self.assertFalse(any(name.endswith(".pyc") for name in names))
                manifest=json.loads(z.read(f"MESH_{n:02d}/ZIP_SHA256_MANIFEST.json"))
                self.assertEqual(manifest["mesh_subdivisions"],n)
                self.assertEqual(manifest["status"],
                                 "DIAGNOSTIC_PACKAGE_NOT_SOLVER_ACCEPTANCE")
                self.assertEqual(
                    manifest["files"]["RUNS/RUN_TEST/MESH_BUILD_STATUS.json"],
                    mesh.digest(run/"MESH_BUILD_STATUS.json"))
            self.assertTrue((folder/"EXCEL"/"sample.xlsx").is_file())

    def test_recover_excel_only_from_hash_verified_assembled_mesh(self):
        from unittest.mock import patch
        from types import SimpleNamespace
        import hashlib
        run=mesh.stage_case(self.root,16)
        cfg=run/mesh.REQUIRED_SOURCE[3]
        (run/"OpenSees_Complete_Model_Data_V118.json").write_text(
            json.dumps({"config_sha256":mesh.digest(cfg),
                        "shells":[{"category":"FLOOR"}]}),encoding="utf-8")
        seen=[]
        def fake_export(folder,*,output_root,progress=None):
            seen.append((folder,output_root))
            excel=output_root/"EXCEL"/"test.xlsx"
            excel.parent.mkdir(parents=True,exist_ok=True)
            excel.write_text("mock formula workbook")
            return excel
        with patch.dict("sys.modules",{"OpenSees_Load_Path_V141":
                                      SimpleNamespace(export=fake_export)}):
            evidence=mesh.recover_assembled_mesh_workbook(self.root,16)
        self.assertEqual(evidence["status"],
                         "FORMULA_WORKBOOK_REEXPORTED_NOT_GRAVITY_VERIFIED")
        self.assertEqual(seen,[(run,mesh.case_base(self.root,16))])
        self.assertTrue(Path(evidence["workbook"]).exists())
        self.assertEqual(
            json.loads((run/"MESH_BUILD_STATUS.json").read_text())["status"],
            "FORMULA_WORKBOOK_REEXPORTED_NOT_GRAVITY_VERIFIED")
        from contextlib import redirect_stdout
        import io
        with patch.dict("sys.modules",{"OpenSees_Load_Path_V141":
                                      SimpleNamespace(export=fake_export)}), redirect_stdout(io.StringIO()):
            recovered=mesh.main([str(self.root),'--mesh','16'])
        self.assertEqual(recovered['assembled_model'],str(run/'OpenSees_Complete_Model_Data_V118.json'))
        # Changing a source file must block reuse of the older run.
        (self.root/"OpenSees_Element_Connectivity.json").write_text(
            '{"changed":true}')
        with self.assertRaisesRegex(ValueError,"source audit changed"):
            mesh.recover_assembled_mesh_workbook(self.root,16)

    def test_reject_missing_audit_and_invalid_mesh(self):
        with self.assertRaises(ValueError):
            mesh.case_base(self.root,2)
        (self.root/"OpenSees_Element_Connectivity.json").unlink()
        with self.assertRaises(FileNotFoundError):
            mesh.stage_case(self.root,4)

if __name__=="__main__":
    unittest.main()
