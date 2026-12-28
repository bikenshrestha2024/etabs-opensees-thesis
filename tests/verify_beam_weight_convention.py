"""Beam clear-length weight correction does not double-count joints."""
import json
import math
import tempfile
import unittest
from pathlib import Path
from components.model.beam_weight_convention import (
    GROSS,CLEAR,build_beam_weight_audit,export_beam_weight_audit
)


class BeamWeightTests(unittest.TestCase):
    def setUp(self):
        self.frames={
            "1183":[
                dict(object="1183",category="BEAM",length=3.,
                     start=0.,end=3.,properties=dict(A=.48,weight=24.992618)),
                dict(object="1183",category="BEAM",length=3.,
                     start=3.,end=6.,properties=dict(A=.48,weight=24.992618))],
            "1172":[dict(object="1172",category="COLUMN",length=3.8,
                start=0.,end=3.8,properties=dict(A=1.21,weight=24.992618))]}
        self.meta={"1183":{"GetEndLengthOffset":[True,.55,.55,1.,0]},
                   "1172":{"GetEndLengthOffset":[True,0.,.8,1.,0]}}
    def test_default_does_not_change_source_weight(self):
        audit,windows=build_beam_weight_audit(self.frames,self.meta)
        self.assertEqual(audit["policy"],GROSS)
        self.assertEqual(windows["1183"],(0.,6.))
        self.assertAlmostEqual(audit["gross_beam_weight_kN"],6*.48*24.992618)
        self.assertAlmostEqual(audit["selected_beam_weight_kN"],
                               audit["gross_beam_weight_kN"])
        self.assertEqual(audit["beam_count"],1)
    def test_approved_clear_span_applied_only_to_beams(self):
        audit,windows=build_beam_weight_audit(
            self.frames,self.meta,policy=CLEAR,etabs_clear_weight_confirmed=True)
        self.assertEqual(windows["1183"],(.55,5.45))
        self.assertAlmostEqual(audit["selected_beam_weight_kN"],4.9*.48*24.992618)
        self.assertAlmostEqual(audit["potential_offset_reduction_kN"],
                               1.1*.48*24.992618)
        self.assertEqual(len(audit["rows"]),1)
        with tempfile.TemporaryDirectory() as d:
            export_beam_weight_audit(d,audit)
            self.assertTrue((Path(d)/"ETABS_OpenSees_Beam_Weight_Reconciliation.csv").exists())
    def test_changed_section_is_proved_with_the_etabs_area_and_loaded_with_its_own(self):
        for row in self.frames["1183"]:
            row["properties"]["A"]=.405
        proof,_=build_beam_weight_audit(self.frames,self.meta,source_areas={"1183":.48})
        self.assertAlmostEqual(proof["gross_beam_weight_kN"]-proof["potential_offset_reduction_kN"],4.9*.48*24.992618)
        applied,windows=build_beam_weight_audit(self.frames,self.meta,policy=CLEAR,etabs_clear_weight_confirmed=True)
        self.assertAlmostEqual(applied["selected_beam_weight_kN"],4.9*.405*24.992618)
        self.assertEqual(windows["1183"],(.55,5.45))
    def test_no_unverified_silent_load_correction(self):
        with self.assertRaisesRegex(ValueError,"explicit verification"):
            build_beam_weight_audit(self.frames,self.meta,policy=CLEAR)
    def test_missing_offset_blocks_verified_mode(self):
        with self.assertRaisesRegex(ValueError,"Missing/invalid"):
            build_beam_weight_audit(self.frames,{},policy=CLEAR,
                                    etabs_clear_weight_confirmed=True)
    def test_oversized_offset_blocks_verified_mode(self):
        self.meta["1183"]["GetEndLengthOffset"]=[True,3.5,3.5,1.,0]
        with self.assertRaisesRegex(ValueError,"Missing/invalid"):
            build_beam_weight_audit(self.frames,self.meta,policy=CLEAR,
                                    etabs_clear_weight_confirmed=True)
    def test_config_rejects_double_weight_subtraction(self):
        src=(Path(__file__).resolve().parents[1]/
             'components/model/assembly.py').read_text('utf8')
        self.assertIn("Do not combine beam clear-length weight with single-owner",src)
        self.assertIn("start=max(start,seg['start'])",src)
        self.assertIn("end=min(end,seg['end'])",src)

    def test_trial_faces_use_outer_nodes_and_preserve_wall_and_source(self):
        from components.model.beam_weight_convention import trial_beam_faces
        beam=self.frames["1183"]
        for f,nodes in zip(beam,[(1,2),(2,3)]):
            f.update(nodes=nodes)
        self.frames["1172"][0].update(nodes=(0,1), physical_width_m=1.2, physical_depth_m=1.2)
        for offset,i,j in [([True,.55,0.,1.,0],1,3),([True,0.,.625,1.,0],3,1)]:
            beam[0]["nodes"],beam[1]["nodes"]=(i,2),(2,j)
            self.meta["1183"]["GetEndLengthOffset"]=offset.copy()
            meta=trial_beam_faces(self.frames,self.meta)
            audit,windows=build_beam_weight_audit(self.frames,meta,policy=CLEAR,
                                                   etabs_clear_weight_confirmed=True)
            self.assertEqual(windows["1183"],(.6,6.) if i==1 else (0.,5.4))
            self.assertAlmostEqual(audit["selected_beam_weight_kN"],5.4*.48*24.992618)
            self.assertEqual(self.meta["1183"]["GetEndLengthOffset"],offset)
            self.assertEqual(meta["1172"],self.meta["1172"])

    def test_trial_faces_reject_unproved_offsets_and_mixed_geometry(self):
        from components.model.beam_weight_convention import trial_beam_faces
        self.frames["1183"][0]["nodes"]=(1,2)
        self.frames["1183"][1]["nodes"]=(2,3)
        column=self.frames["1172"][0]
        column.update(nodes=(0,1), physical_width_m=1.2, physical_depth_m=1.2)
        with self.assertRaisesRegex(ValueError,"non-column"):
            trial_beam_faces(self.frames,self.meta)
        self.frames["col2"]=[dict(column,nodes=(4,3))]
        actual=trial_beam_faces(self.frames,self.meta)
        self.assertEqual(actual["1183"]["GetEndLengthOffset"][1:3],[.6,.6])
        self.meta["1183"]["GetEndLengthOffset"][0]=False
        with self.assertRaisesRegex(ValueError,"automatic"):
            trial_beam_faces(self.frames,self.meta)
        for width,depth in ((1.1,1.2),(1.1,1.1),(0.,0.)):
            self.frames["col2"][0].update(physical_width_m=width, physical_depth_m=depth)
            with self.assertRaisesRegex(ValueError,"square"):
                trial_beam_faces(self.frames,self.meta)

if __name__=="__main__":
    unittest.main()
