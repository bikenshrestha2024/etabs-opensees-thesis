"""Regression for OpenSees-first NBC105 sync (synthetic data only).

Protects source/limit state, wall opening slice interpretation, workbook
preservation, no ETABS write or analysis, and tagged review status.
"""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from openpyxl import Workbook,load_workbook

from components.inputs import opensees_nbc_sync as sync


def model_files(root):
    (root/'OpenSees_Complete_Model_Data_V118.json').write_text(json.dumps({
        'base_z_m':0,'diaphragms':[{'master_xyz':[0,0,3]},{'master_xyz':[0,0,90]}]}))
    (root/'NBC105_ESM_Story_Weights_Assembled_V118.csv').write_text(
        'story_number,story_name,height_m,dead_load_kN,storage_live_load_kN,other_live_load_kN\n'
        '1,Story1,3,100,0,0\n2,Story2,90,100,0,0\n')


def geometry(uniform):
    a={'X':2.1,'Y':1.7}
    row={'z_bottom_m':0.,'z_top_m':3.,'aw_x_m2':2.1,
         'aw_y_m2':1.7,'x_segment_count':1,'y_segment_count':1,'segments':[
             dict(axis='X',plane_m=0.,start_m=0.,end_m=3.,
                  thickness_m=.3,wall_length_m=3.,
                  Aw_contribution_m2=2.1)]}
    if not uniform:
        a=None
        row2=dict(row,z_bottom_m=1.5,aw_x_m2=1.4,z_top_m=3.,
                  segments=[dict(axis='X',plane_m=0.,start_m=0.,end_m=2.,
                                 thickness_m=.3,wall_length_m=2.,
                                 Aw_contribution_m2=1.4)])
        row=dict(row,z_top_m=1.5)
        return {'uniform_footprint':False,'rows':[row,row2]},a
    return {'uniform_footprint':True,'rows':[row]},a


class FakeSap:
    def __init__(self,edb):self.edb=edb;self.present=3;self.calls=[]
    def GetModelFilename(self):return str(self.edb)
    def GetPresentUnits(self):return self.present
    def SetPresentUnits(self,v):self.calls.append(('units',v));self.present=v;return 0
    @property
    def AreaObj(self):return self
    @property
    def PointObj(self):return self
    @property
    def PropArea(self):return self
    def GetNameList(self):return 2,['A','B'],0
    def GetProperty(self,name):return 'WALL_300',0
    def GetWall(self,prop):return 1,1,'M30',.3,0,'','','',0
    def GetPoints(self,name):
        return 4, ['a1','a2','a3','a4'] if name=='A' else ['b1','b2','b3','b4'],0
    def GetCoordCartesian(self,p):
        points={'a1':(0,0,0),'a2':(3,0,0),'a3':(3,0,3),'a4':(0,0,3),
                'b1':(4,0,0),'b2':(4,3,0),'b3':(4,3,3),'b4':(4,0,3)}
        return (*points[p],0)


class SyncTests(unittest.TestCase):
    def with_snapshot(self,root,uniform):
        model_files(root)
        profile,areas=geometry(uniform)
        values={'soil':'C','Z':.35,'I':1.,'period_factor':1.25,
                'wall_aw_profile':profile,'rayleigh_tx':3.1,'rayleigh_ty':2.8}
        if areas:
            values.update({'geometry_aw_x':areas['X'],'geometry_aw_y':areas['Y'],
                           'awx':areas['X'],'awy':areas['Y']})
        else:
            values.update({'awx':1.9582936,'awy':2.2030803})
        return {'values':values,'notes':['Synthetic mocked source'],
                'audit':[dict(field='awx',source='mocked',cell='B14')]}

    def test_uniform_opensees_candidate_is_primary(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);data=self.with_snapshot(root,True)
            with patch.object(sync,'require_source_state'),patch.object(sync,'import_project_inputs',return_value=data),patch.object(sync,'_source_edb_path',return_value='D:/Models/ULTIMATE MODEL.EDB'):
                report=sync._source_snapshot(root,'ULS')
            self.assertEqual(report['aw_candidate_m2'],{'X':2.1,'Y':1.7})
            self.assertEqual(report['rayleigh_s']['X'],3.1)
            self.assertEqual(len(report['assembled_model_sha256']),64)

    def test_nonuniform_opening_fills_only_traceable_provisional_pier_candidate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);data=self.with_snapshot(root,False)
            with patch.object(sync,'require_source_state'),patch.object(sync,'import_project_inputs',return_value=data),patch.object(sync,'_source_edb_path',return_value='D:/Models/ULTIMATE MODEL.EDB'):
                report=sync._source_snapshot(root,'ULS')
            self.assertIsNotNone(report['aw_candidate_m2']['X'])
            self.assertEqual(report['aw_evidence']['X']['status'],
                             'PROVISIONAL_CONTINUOUS_PIER_DIAGNOSTIC')
            self.assertFalse(report['aw_evidence']['X']['code_accepted'])
            self.assertLess(report['aw_candidate_m2']['X'],2.1)
            self.assertEqual(len(report['continuous_pier_diagnostic']['continuous_segments']),1)

    def test_excel_template_preserved_new_sheet_and_new_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);data=self.with_snapshot(root,True)
            with patch.object(sync,'require_source_state'),patch.object(sync,'import_project_inputs',return_value=data),patch.object(sync,'_source_edb_path',return_value='D:/Models/ULTIMATE MODEL.EDB'):
                report=sync._source_snapshot(root,'ULS')
            template=root/'original.xlsx'
            wb=Workbook();ws=wb.active;ws.title='NBC Calculator'
            ws['B15']=1.25;ws['B14']='ORIGINAL_FORMULA';
            wb.save(template)
            json_file,xlsx_file=sync.export_sync_report(report,root/'audit',template)
            original=load_workbook(template)
            copy=load_workbook(xlsx_file)
            self.assertEqual(original['NBC Calculator']['B14'].value,'ORIGINAL_FORMULA')
            self.assertEqual(copy['NBC Calculator']['B14'].value,'ORIGINAL_FORMULA')
            self.assertIn('OpenSees Source Sync',copy.sheetnames)
            self.assertEqual(copy['OpenSees Source Sync']['B9'].value,2.1)
            self.assertTrue(json_file.is_file())
            with self.assertRaises(FileExistsError):
                sync.export_sync_report(report,root/'audit',template)

    def test_existing_aw_decision_preflights_both_report_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            review=root/"REVIEW_MAIN"/"02_ESM"/"Aw_Validation"
            review.mkdir(parents=True)
            existing=review/"AW_ENGINEERING_DECISION.md"
            existing.write_text("retained",encoding="utf-8")
            with patch.object(sync,"_source_snapshot",return_value={}):
                with patch.object(sync,"export_sync_report") as export:
                    with self.assertRaises(FileExistsError):
                        sync.synchronize(root,output_dir=root)
                    export.assert_not_called()
            with self.assertRaises(FileExistsError):
                sync.write_local_aw_review({},review)
            self.assertFalse((review/"AwX_Node_Geometry_Decision_20261112.json").exists())
            self.assertEqual(existing.read_text(encoding="utf-8"),"retained")

    def test_nonfinite_report_rejected_before_workbook(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            with self.assertRaises(ValueError):
                sync.export_sync_report({"invalid":float("nan")},root)
            self.assertEqual(list(root.iterdir()),[])

    def test_readonly_etabs_fallback_and_restored_units(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);model_files(root)
            edb=root/'ULTIMATE MODEL.EDB';edb.write_bytes(b'only for path verification')
            sap=FakeSap(edb)
            with patch.object(sync,'_source_edb_path',return_value=str(edb)):
                result=sync.read_etabs_wall_profile(root,sap=sap)
            self.assertEqual(result['source'],'READ_ONLY_ETABS_OAPI')
            self.assertEqual(sap.present,3)
            self.assertTrue(result['profile']['uniform_footprint'])
            self.assertEqual(sap.calls,[('units',6),('units',3)])
            self.assertFalse(any('Save' in str(x) for x in sap.calls))

    def test_unknown_original_units_prevents_mutating_live_session(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            edb=root/"ULTIMATE.EDB"
            sap=FakeSap(edb)
            sap.present=None
            with patch.object(sync,"_source_edb_path",return_value=str(edb)):
                with self.assertRaisesRegex(RuntimeError,"original ETABS display units"):
                    sync.read_etabs_wall_profile(root,sap=sap)
            self.assertEqual(sap.calls,[])

    def test_failed_restore_is_not_successful_geometry_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            model_files(root)
            edb=root/"ULTIMATE.EDB"
            edb.write_bytes(b"synthetic")
            sap=FakeSap(edb)
            setter=sap.SetPresentUnits
            sap.SetPresentUnits=lambda value: 7 if value==3 else setter(value)
            with patch.object(sync,"_source_edb_path",return_value=str(edb)):
                with self.assertRaisesRegex(RuntimeError,"restore original ETABS"):
                    sync.read_etabs_wall_profile(root,sap=sap)

    def test_other_edb_rejected_before_geometry_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);model_files(root)
            edb=root/'SERVICE.EDB';edb.write_bytes(b'other')
            sap=FakeSap(edb)
            with patch.object(sync,'_source_edb_path',return_value=str(root/'ULTIMATE.EDB')):
                with self.assertRaisesRegex(ValueError,'differs'):
                    sync.read_etabs_wall_profile(root,sap=sap)
            self.assertEqual(sap.calls,[])

    def test_edb_replacement_during_optional_read_is_rejected_and_units_restored(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            model_files(root)
            edb = root / "ULTIMATE.EDB"
            edb.write_bytes(b"initial")
            sap = FakeSap(edb)
            original_get_points = sap.GetPoints

            def replace_source(name):
                edb.write_bytes(b"different source")
                return original_get_points(name)

            sap.GetPoints = replace_source
            with patch.object(sync, "_source_edb_path", return_value=str(edb)):
                with self.assertRaisesRegex(ValueError, "EDB bytes changed"):
                    sync.read_etabs_wall_profile(root, sap=sap)
            self.assertEqual(sap.present, 3)

    def test_fallback_with_different_edb_digest_cannot_report_geometry_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = self.with_snapshot(root, True)
            edb = root / "ULTIMATE.EDB"
            edb.write_bytes(b"original")
            fallback = {
                "source": "READ_ONLY_ETABS_OAPI",
                "source_edb": str(edb),
                "source_edb_sha256": "a" * 64,
                "profile": data["values"]["wall_aw_profile"],
                "skipped_nonorthogonal": 0,
                "errors": [],
            }
            with patch.object(sync, "_source_edb_path", return_value=str(edb)), \
                 patch.object(sync, "import_project_inputs", return_value=data), \
                 patch.object(sync, "read_etabs_wall_profile", return_value=fallback):
                report, paths = sync.synchronize(
                    root, output_dir=root / "audit", etabs_fallback=True)
            self.assertEqual(report["geometry_crosscheck"]["status"], "SOURCE_IDENTITY_MISMATCH")
            self.assertEqual(report["etabs_fallback"]["source_edb_sha256"], "a" * 64)
            self.assertEqual(report["aw_candidate_m2"], {"X": 2.1, "Y": 1.7})
            stored = json.loads(paths[0].read_text(encoding="utf-8"))
            self.assertEqual(stored["geometry_crosscheck"], report["geometry_crosscheck"])




class SyncIntegrityTests(unittest.TestCase):
    def test_source_edb_replaced_before_sync_cannot_relabel_assembled_geometry(self):
        from components.inputs.project_output_layout import create_project_layout

        with tempfile.TemporaryDirectory() as tmp:
            parent = Path(tmp)
            root = parent / "export"
            edb = parent / "ULTIMATE.EDB"
            edb.write_bytes(b"original")
            create_project_layout(edb, root, create_analysis_directories=False)
            data = SyncTests().with_snapshot(root, True)
            edb.write_bytes(b"replacement at same path")
            with patch.object(sync, "_source_edb_path", return_value=str(edb)), \
                 patch.object(sync, "import_project_inputs", return_value=data) as import_inputs:
                with self.assertRaisesRegex(ValueError, "recorded export EDB SHA256"):
                    sync.synchronize(root, output_dir=parent / "reports")
            import_inputs.assert_not_called()
            self.assertFalse((parent / "reports").exists())

    def test_model_or_ledger_change_during_import_refused(self):
        for filename in ("OpenSees_Complete_Model_Data_V118.json",
                         "NBC105_ESM_Story_Weights_Assembled_V118.csv"):
            with self.subTest(filename=filename), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                data = SyncTests().with_snapshot(root, True)

                def mutate(*args, **kwargs):
                    self.assertEqual(kwargs["structural_system_row"], 19)
                    path = root / filename
                    path.write_bytes(path.read_bytes() + b"\n")
                    return data

                with patch.object(sync, "require_source_state"), \
                     patch.object(sync, "_source_edb_path", return_value=None), \
                     patch.object(sync, "import_project_inputs", side_effect=mutate):
                    with self.assertRaisesRegex(ValueError, "changed during sync"):
                        sync._source_snapshot(root, "ULS")

    def test_geometry_sidecar_change_during_import_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            data=SyncTests().with_snapshot(root,True)
            path=root/"OpenSees_Element_Connectivity.json"
            path.write_text("{}")

            def mutate(*args, **kwargs):
                path.write_text('{"changed": true}')
                return data

            with patch.object(sync,"require_source_state"), \
                 patch.object(sync,"_source_edb_path",return_value=None), \
                 patch.object(sync,"import_project_inputs",side_effect=mutate):
                with self.assertRaisesRegex(ValueError,"geometry/configuration changed"):
                    sync._source_snapshot(root,"ULS")


    def test_changed_native_edb_blocks_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            data=SyncTests().with_snapshot(root,True)
            edb=root/"ULTIMATE.EDB"
            edb.write_bytes(b"initial")

            def mutate(*args, **kwargs):
                edb.write_bytes(b"changed")
                return data

            with patch.object(sync,"require_source_state"), \
                 patch.object(sync,"_source_edb_path",return_value=str(edb)), \
                 patch.object(sync,"import_project_inputs",side_effect=mutate):
                with self.assertRaisesRegex(ValueError,"EDB bytes changed"):
                    sync._source_snapshot(root,"ULS")

    def test_edb_fingerprint_failure_prevents_grouped_candidate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            data=SyncTests().with_snapshot(root,True)
            edb=root/"ULTIMATE.EDB"
            edb.write_bytes(b"synthetic")
            real_hash=sync._hash

            def digest(path):
                if Path(path)==edb:
                    raise PermissionError("synthetic fingerprint failure")
                return real_hash(path)

            with patch.object(sync,"require_source_state"), \
                 patch.object(sync,"_source_edb_path",return_value=str(edb)), \
                 patch.object(sync,"import_project_inputs",return_value=data), \
                 patch.object(sync,"_hash",side_effect=digest), \
                 patch("components.inputs.grouped_wall_aw.verify_thesis_two_12m_wall_geometry") as verify:
                report=sync._source_snapshot(root,"ULS")
                verify.assert_not_called()
            self.assertIsNone(report["grouped_wall_aw_review"])
            self.assertIsNone(report["source_edb_sha256"])
            self.assertIn("Fingerprint failed",report["grouped_wall_aw_error"])
            self.assertEqual(report["aw_evidence"]["X"]["status"],
                             "OPEN_SEES_GEOMETRY_CANDIDATE_REVIEW_REQUIRED")

    def test_linked_output_ancestor_refused_before_writes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            outside = root / "outside"
            outside.mkdir()
            alias = root / "alias"
            try:
                alias.symlink_to(outside, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("Directory symlinks unavailable")
            for writer in (sync.export_sync_report, sync.write_local_aw_review):
                with self.assertRaisesRegex(ValueError, "linked"):
                    writer({}, alias / "nested")
            self.assertEqual(list(outside.iterdir()), [])

    def test_coordinate_failure_status_not_geometry(self):
        with self.assertRaisesRegex(ValueError, "failure status"):
            sync._etabs_numeric_triplet((1.0, 2.0, 3.0, 7))
        self.assertEqual(sync._etabs_numeric_triplet((1.0, 2.0, 3.0, 0)),
                         [1.0, 2.0, 3.0])

    def test_no_workbook_reuses_single_source_snapshot(self):
        from components.inputs import aw_sources
        snapshot = {
            "aw_candidate_m2": {"X": 2.1, "Y": 1.7},
            "aw_evidence": {axis: {"status": "OPEN_SEES_GEOMETRY_CANDIDATE_REVIEW_REQUIRED"}
                            for axis in ("X", "Y")},
            "assembled_model_sha256": "a" * 64,
        }
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(sync, "_source_snapshot", return_value=snapshot) as reader, \
                 patch.object(aw_sources, "latest_linked_reference", return_value=(None, "missing")):
                result = aw_sources.resolve_aw(tmp, "ULS")
                reader.assert_called_once_with(tmp, "ULS")
            self.assertEqual((result["X"], result["Y"]), (2.1, 1.7))
            self.assertEqual(result["assembled_model_sha256"], "a" * 64)


if __name__=='__main__':
    unittest.main(verbosity=2)
