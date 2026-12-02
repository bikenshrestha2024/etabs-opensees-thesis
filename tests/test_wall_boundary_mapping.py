"""Explicit boundary interval mapping and isolated native material/panel checks."""
import hashlib
import json
import math
import tempfile
import unittest
from pathlib import Path

from components.nonlinear_time_history.wall_boundary_mapping import (
    PROFILE, BOUNDARY_TAG, define_peer_boundary, inventory, load_boundary_plan,
    partition_panel, peer_boundary_materials, wall_panel_geometry)


def source():
    return dict(nodes={"1":[0,0,0],"2":[2,0,0],"3":[2,0,3],"4":[0,0,3],
                       "5":[4,0,0],"6":[4,0,3]},
                shells=[dict(category="SHEAR WALL",object="W1",nodes=[1,2,3,4],
                             properties={"property":"W300","thickness":.3}),
                        dict(category="SHEAR WALL",object="W1",nodes=[2,5,6,3],
                             properties={"property":"W300","thickness":.3})])


class MappingTests(unittest.TestCase):
    def test_exact_intervals_and_conserved_width(self):
        p=partition_panel(2.,5,[[0.,.3],[1.65,2.]])
        self.assertAlmostEqual(math.fsum(p["widths_m"]),2.)
        self.assertAlmostEqual(p["boundary_width_m"],.65)
        self.assertEqual(p["regions"],["BOUNDARY","WEB","WEB","WEB","WEB","WEB","BOUNDARY"])
        self.assertEqual(partition_panel(2.,5,[[0.,.4]])["regions"],
                         ["BOUNDARY","WEB","WEB","WEB","WEB"])
        self.assertEqual(len(partition_panel(2.,5,[[0.,.40000000000001]])["widths_m"]),5)
        for intervals in ([[0.,.6],[.5,1.]], [[-.1,.2]], [[0.,2.1]], [[0.,0.]], [[0.,float("nan")]]):
            with self.assertRaises(ValueError):
                partition_panel(2.,5,intervals)

    def test_manifest_identity_orientation_hash_and_unlisted_policy(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"source.json"
            path.write_text(json.dumps(source()),encoding="utf-8")
            raw=path.read_bytes()
            draft=inventory(path)
            self.assertEqual(len(draft["panels"]),2)
            self.assertEqual(draft["model_sha256"],hashlib.sha256(raw).hexdigest())
            row=draft["panels"][0]
            row.update(source="Illustrative research interval; not a drawing",boundary_intervals_m=[[0.,.3]])
            draft["panels"]=[row]
            manifest=Path(tmp)/"boundaries.json"
            def save():
                manifest.write_text(json.dumps(draft),encoding="utf-8")
            save()
            plan=load_boundary_plan(source(),draft["model_sha256"],manifest,5)
            self.assertEqual(plan["mapped_count"],1)
            self.assertEqual(plan["unlisted_wall_count"],1)
            self.assertFalse(plan["project_verified"])
            self.assertEqual(plan["mapped_panels"][0]["nodes"],[1,2,3,4])
            with self.assertRaises(ValueError):
                load_boundary_plan(source(),"other model",manifest,5)
            row["nodes"]=[2,1,4,3]
            save()
            with self.assertRaisesRegex(ValueError,"orientation mismatch"):
                load_boundary_plan(source(),draft["model_sha256"],manifest,5)
            with self.assertRaisesRegex(ValueError,"changed after preflight"):
                load_boundary_plan(source(),draft["model_sha256"],manifest,5,expected_sha256=plan["manifest_sha256"])
            row["nodes"]=[1,2,3,4]
            draft["panels"]=[row,row]
            save()
            with self.assertRaisesRegex(ValueError,"Duplicate"):
                load_boundary_plan(source(),draft["model_sha256"],manifest,5)
            self.assertEqual(path.read_bytes(),raw)

    def test_ordered_panel_validation(self):
        data=source()
        self.assertEqual(wall_panel_geometry(data,1)["width_m"],2.)
        data["nodes"]["4"]=[.2,0,3]
        with self.assertRaisesRegex(ValueError,"rectangular"):
            wall_panel_geometry(data,0)

    def test_specimen_card_distinct_vertical_steel_and_units(self):
        card=peer_boundary_materials()
        self.assertAlmostEqual(card["concrete"]["fpcc"]/-6.894757293168361,10.479723)
        self.assertEqual(card["concrete"]["xcrp"],10000.)
        self.assertAlmostEqual(card["steel_vertical"]["fyp"]/6.894757293168361,69.)
        self.assertEqual(card["steel_vertical"]["cR1"],.925)
        self.assertEqual(card["rho_y"],.0587)


class NativeBoundaryTests(unittest.TestCase):
    def test_native_mixed_fsam_panel_small_lateral_load(self):
        try:
            import openseespy.opensees as ops
        except ImportError:
            self.skipTest("OpenSeesPy not installed")
        from components.validation.parameter_studies import CM, MPF
        from components.nonlinear_time_history.material_source_sets import peer_single_source
        peer=peer_single_source()
        ops.wipe()
        try:
            ops.model("basic","-ndm",3,"-ndf",6)
            for n,coords in enumerate(([0,0,0],[2,0,0],[2,0,3],[0,0,3]),1):
                ops.node(n,*coords)
            for n in (1,2):
                ops.fix(n,1,1,1,1,1,1)
            s,c=peer["wall_steel"],peer["wall_concrete"]
            ops.uniaxialMaterial("SteelMPF",961001,*[s[k]*(1000. if k in ("fyp","fyn","E0") else 1.) for k in MPF])
            ops.uniaxialMaterial("ConcreteCM",961002,*[c[k]*(1000. if k in ("fpcc","Ec","ft") else 1.) for k in CM])
            ops.nDMaterial("FSAM",962000,0.,961001,961001,961002,.0074,.0074,.8,.01)
            define_peer_boundary(ops,961001)
            p=partition_panel(2.,5,[[0.,.3],[1.65,2.]])
            widths=p["widths_m"]
            mats=[BOUNDARY_TAG if r=="BOUNDARY" else 962000 for r in p["regions"]]
            ops.element("E_SFI_MVLEM_3D",21,1,2,3,4,len(widths),"-thick",*[.3]*len(widths),"-width",*widths,"-mat",*mats,"-Density",0.)
            ops.timeSeries("Linear",1);ops.pattern("Plain",1,1)
            for n in (3,4):ops.load(n,1.,0.,0.,0.,0.,0.)
            ops.constraints("Transformation");ops.numberer("RCM");ops.system("UmfPack")
            ops.test("NormDispIncr",1e-9,50);ops.algorithm("Newton")
            ops.integrator("LoadControl",.1);ops.analysis("Static")
            for _ in range(10):
                self.assertEqual(ops.analyze(1),0)
                self.assertTrue(math.isfinite(ops.nodeDisp(3,1)))
            self.assertGreater(abs(ops.nodeDisp(3,1)),0.)
        finally:
            ops.wipe()


if __name__=="__main__":
    unittest.main()
