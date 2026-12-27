"""Explicit boundary interval mapping and isolated native material/panel checks."""
import hashlib
import json
import math
import tempfile
import unittest
from pathlib import Path

from components.nonlinear_time_history.wall_boundary_mapping import (
    PROFILE, BOUNDARY_TAG, ARCHIVE_V156_SHA256, archived_v156_research_manifest,
    define_peer_boundary, derive_pier_manifest, inventory, load_boundary_plan,
    partition_panel, peer_boundary_materials, wall_panel_geometry)


def source():
    return dict(nodes={"1":[0,0,0],"2":[2,0,0],"3":[2,0,3],"4":[0,0,3],
                       "5":[4,0,0],"6":[4,0,3]},
                shells=[dict(category="SHEAR WALL",object="W1",nodes=[1,2,3,4],
                             properties={"property":"W300","thickness":.3}),
                        dict(category="SHEAR WALL",object="W1",nodes=[2,5,6,3],
                             properties={"property":"W300","thickness":.3})])


class MappingTests(unittest.TestCase):
    def test_design_end_lengths_across_the_actual_mesh(self):
        from components.nonlinear_time_history.wall_boundary_mapping import (
            designed_boundary_manifest, node_derived_manifest, node_derived_pier_layout)
        data = dict(nodes={str(k + 11*j): [.4*k, 0, 3.8*j] for k in range(11) for j in (0, 1)},
                    shells=[dict(category="SHEAR WALL", object="W1", nodes=[i, i+1, i+12, i+11],
                                 properties={"property": "W600", "thickness": .6}) for i in range(10)])
        pier, = node_derived_pier_layout(data, "model")["piers"]
        row = dict(pier=pier["id"], length_mm=4000, end_zone_mm=800)
        old = node_derived_manifest(data, "model")
        self.assertEqual([p["shell_index"] for p in old["panels"]], [0, 9])
        mapped = designed_boundary_manifest(data, "model", [row])
        self.assertEqual([p["shell_index"] for p in mapped["panels"]], [0, 1, 8, 9])
        coverage, = mapped["pier_coverage"]
        self.assertEqual(coverage["each_end_mm"], 800)
        self.assertAlmostEqual(coverage["mapped_boundary_area_m2"], 2*.8*3.8)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "zones.json"
            path.write_text(json.dumps(mapped), encoding="utf8")
            self.assertEqual(load_boundary_plan(data, "model", path, 5)["mapped_count"], 4)
        for wrong in ([], [row, row], [dict(row, pier="stale")],
                      [dict(row, length_mm=2000)], [dict(row, end_zone_mm=400)]):
            with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                designed_boundary_manifest(data, "model", wrong)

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

    def test_partition_ordered_sweep_matches_original_arithmetic(self):
        """[REF docs/source/components/nonlinear_time_history/wall_boundary_mapping.py.md]"""
        import random
        from components.nonlinear_time_history.wall_boundary_mapping import TOL

        def reference(width, fibers, intervals):
            spans = sorted(tuple(pair) for pair in intervals)
            if any(a < 0 or b > width or b-a <= TOL for a,b in spans):
                raise ValueError("Boundary interval is outside panel or too narrow")
            if any(b > c for (_,b),(c,_) in zip(spans,spans[1:])):
                raise ValueError("Overlapping boundary intervals")
            boundaries = [x for pair in spans for x in pair]
            base = [width*i/fibers for i in range(1,fibers)]
            cuts = sorted(set([0.,width]+[x for x in base
                              if all(abs(x-y)>TOL for y in boundaries)]+boundaries))
            widths, regions = [], []
            for a,b in zip(cuts,cuts[1:]):
                if b-a <= TOL:
                    raise ValueError("Boundary creates a near-zero macro-fiber; review exact coordinates or discretization")
                widths.append(b-a)
                mid = (a+b)/2
                regions.append("BOUNDARY" if any(l<=mid<r for l,r in spans) else "WEB")
            if not math.isclose(math.fsum(widths),width,rel_tol=1e-12,abs_tol=1e-12):
                raise ValueError("Macro-fiber width conservation failed")
            return dict(widths_m=widths,regions=regions,
                        boundary_width_m=math.fsum(w for w,r in zip(widths,regions)
                                                  if r=="BOUNDARY"))

        rng = random.Random(20261202)
        for _ in range(3000):
            w = rng.choice([.0001,.6,6.,12.,1e6])
            n = rng.choice([2,5,8,32,100,250])
            pts = sorted(rng.uniform(0,w) for i in range(2*rng.randrange(0,15)))
            intervals = [pts[i:i+2] for i in range(0,len(pts),2)]
            if rng.random()<.2:
                intervals = [[0.,w/2],[w/2,w]]
            if rng.random()<.1:
                intervals = [[0.,w/n+TOL*rng.choice([-1,0,1])]]
            rng.shuffle(intervals)
            try:
                expected = reference(w,n,intervals)
            except ValueError as exc:
                with self.assertRaises(ValueError) as caught:
                    partition_panel(w,n,intervals)
                self.assertEqual(str(caught.exception),str(exc))
            else:
                self.assertEqual(json.dumps(partition_panel(w,n,intervals),allow_nan=False),
                                 json.dumps(expected,allow_nan=False))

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


class PierMappingTests(unittest.TestCase):
    def layout(self):
        return dict(profile=PROFILE,model_sha256="source",unlisted_policy="UNCONFINED_WEB",
            piers=[dict(id="P1",source_objects=["W1"],source="Illustrative pier layout",
                        start_xy_m=[0.,0.],end_xy_m=[4.,0.],z_min_m=0.,z_max_m=3.,
                        start_boundary_m=.3,end_boundary_m=.4)])

    def test_physical_ends_not_every_mesh_edge(self):
        plan=derive_pier_manifest(source(),"source",self.layout())
        self.assertEqual(len(plan["panels"]),2)
        a,b=plan["panels"]
        self.assertEqual(a["boundary_intervals_m"],[[0.,.3]])
        self.assertAlmostEqual(b["boundary_intervals_m"][0][0],1.6)
        self.assertEqual(b["boundary_intervals_m"][0][1],2.)
        self.assertAlmostEqual(plan["pier_coverage"][0]["mapped_boundary_area_m2"],2.1)
        self.assertFalse(plan["project_verified"])
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/"map.json"
            path.write_text(json.dumps(plan),encoding="utf-8")
            result=load_boundary_plan(source(),"source",path,5)
            self.assertEqual(result["mapped_count"],2)

    def test_reverse_orientation_and_boundary_across_mesh_edge(self):
        data=source()
        data["shells"][1]["nodes"]=[5,2,3,6]
        layout=self.layout()
        layout["piers"][0].update(start_boundary_m=2.3,end_boundary_m=0.)
        plan=derive_pier_manifest(data,"source",layout)
        self.assertEqual(plan["panels"][0]["boundary_intervals_m"],[[0.,2.]])
        self.assertAlmostEqual(plan["panels"][1]["boundary_intervals_m"][0][0],1.7)
        self.assertEqual(plan["panels"][1]["boundary_intervals_m"][0][1],2.)
        self.assertAlmostEqual(plan["pier_coverage"][0]["mapped_boundary_area_m2"],6.9)

    def test_reject_gap_overlap_partial_elevation_and_wrong_hash(self):
        data=source()
        for mode in ("gap","overlap","partial","hash","duplicate"):
            d=json.loads(json.dumps(data)); layout=self.layout()
            sha="source"
            if mode=="gap":d["shells"].pop()
            if mode=="overlap":d["shells"].append(d["shells"][0])
            if mode=="partial":layout["piers"][0]["z_max_m"]=2.
            if mode=="hash":sha="different"
            if mode=="duplicate":layout["piers"].append(dict(layout["piers"][0],id="P2"))
            with self.subTest(mode=mode),self.assertRaises(ValueError):
                derive_pier_manifest(d,sha,layout)


class ArchivedV156ResearchTests(unittest.TestCase):
    def test_exact_archive_mapping_and_manifest_roundtrip(self):
        path=Path(__file__).resolve().parents[1]/"Saved_Project_V156"/"OpenSees_Complete_Model_Data_V118.json"
        raw=path.read_bytes()
        digest=hashlib.sha256(raw).hexdigest()
        self.assertEqual(digest,ARCHIVE_V156_SHA256)
        data=json.loads(raw.decode("utf-8-sig"))
        from unittest.mock import patch
        from components.nonlinear_time_history import wall_boundary_mapping as mapping

        with patch.object(mapping, "derive_pier_manifest",
                          wraps=mapping.derive_pier_manifest) as derive:
            manifest=archived_v156_research_manifest(data,digest)
        layout=derive.call_args.args[2]
        # Reconstruct the original coordinate-sorting lookup independently.
        planes={(0,6.):((6.,8.),(10.,14.),(16.,18.)),
                (0,12.):((6.,8.),(10.,14.),(16.,18.)),
                (1,6.):((6.,12.),), (1,12.):((6.,12.),),
                (1,18.):((6.,12.),)}
        groups={key:[] for key in planes}
        for index, shell in enumerate(data["shells"]):
            if shell["category"] != "SHEAR WALL":
                continue
            g=wall_panel_geometry(data,index)
            p=g["coordinates_m"]
            for axis, coord in planes:
                if all(abs(v[1-axis]-coord)<=mapping.TOL for v in p):
                    groups[(axis,coord)].append(g)
        expected=[]
        for (axis,coord),spans in planes.items():
            for story in range(25):
                z0,z1=3.8*story,3.8*(story+1)
                for lo,hi in spans:
                    objects=set()
                    for g in groups[(axis,coord)]:
                        p=g["coordinates_m"]
                        a,b=sorted((p[0][axis],p[1][axis]))
                        if (min(hi,b)-max(lo,a)>mapping.TOL
                                and min(z1,p[3][2])-max(z0,p[0][2])>mapping.TOL):
                            objects.add(g["source_object"])
                    expected.append(sorted(objects))
        self.assertEqual([row["source_objects"] for row in layout["piers"]],expected)
        self.assertEqual(len(expected),225)
        s=manifest["summary"]
        for k,v in dict(source_wall_panels=3400,pier_regions=225,pier_covered_panels=3200,
                        opening_header_web_panels=200,mapped_panels=2150,
                        fully_boundary_panels=1600,mixed_panels=550,
                        unmapped_web_panels=1250,added_macro_fibers=750).items():
            self.assertEqual(s[k],v,k)
        self.assertAlmostEqual(s["boundary_elevation_area_m2"],1539.,places=5)
        self.assertAlmostEqual(s["total_wall_elevation_area_m2"],3530.,places=5)
        self.assertFalse(manifest["project_verified"])
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"map.json"
            p.write_text(json.dumps(manifest),encoding="utf-8")
            plan=load_boundary_plan(data,digest,p,5)
            self.assertEqual(plan["mapped_count"],2150)
            self.assertEqual(plan["unlisted_wall_count"],1250)
            self.assertFalse(plan["code_acceptance"])
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),digest)

    def test_preset_refuses_another_export(self):
        with self.assertRaisesRegex(ValueError,"exact historical"):
            archived_v156_research_manifest(source(),"different")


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
