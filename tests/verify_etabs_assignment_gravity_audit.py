"""Native ETABS assignment workbook and beam policy gates; synthetic only."""
import json
import tempfile
import unittest
from pathlib import Path

from openpyxl import Workbook
from components.validation.etabs_assignment_gravity_audit import (
    audit_native_assignment_workbook)


class NativeBeamQuantityTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        book=Workbook()
        book.remove(book.active)
        tables={
            "Material List by Object Type":(
                ["Object Type","Material","Weight","Number Pieces"],
                [["Beam","M45",100.,1],["Column","M45",200.,1],
                 ["Wall","M45",300.,1],["Floor","M45",400.,1],
                 ["Brace","Fe345",20.,1]]),
            "Material List by Section Prop":(
                ["Section","Object Type","Weight"],
                [["Beam 1","Beam",100.]]),
            "Frame Assigns - Summary":(
                ["UniqueName","Design Type","Length"],
                [["B1","Beam",5.]]),
            "Frame Assigns - End Len Offsets":(
                ["UniqueName","Offset I","Offset J","Self Weight Option"],
                [["B1",500.,500.,"Auto"]]),
            "Frame Assigns - Insertion Point":(
                ["UniqueName","Cardinal Point"],
                [["B1","8 (Top Center)"]]),
            "Area Assigns - Insertion Point":(
                ["UniqueName","Cardinal Point"],
                [["F1","Top"]]),
            "Load Pattern Definitions":(
                ["Name","Self Weight Multiplier"],
                [["Self Weight",1.],["Live",0.]]),
            "Shell Uniform Load Sets":(
                ["Load Pattern","Load Value"],[["Live",4.]]),
        }
        for name,(header,rows) in tables.items():
            ws=book.create_sheet(name)
            ws.append(["TABLE: "+name])
            ws.append(header)
            ws.append([""]*len(header))
            for row in rows:ws.append(row)
        self.path=self.root/"source.xlsx"
        book.save(self.path)
        self.beam=self.root/"beam.json"
        self.beam.write_text(json.dumps({
            "schema":"beam-self-weight-end-offset-v1",
            "rows":[{"etabs_object":"B1","full_length_m":5.,
                     "end_i_m":.5,"end_j_m":.5}],
            "gross_beam_weight_kN":125.,
            "potential_offset_reduction_kN":25.,
            "selected_beam_weight_kN":125.,
        }),encoding="utf-8")

    def test_geometric_edge_candidate_is_not_native_mpc(self):
        from components.validation.etabs_assignment_gravity_audit import audit_base_wall_edges
        book=Workbook();book.remove(book.active)
        tables={
            "Point Object Connectivity":(["UniqueName","X","Y","Z"],
                ["","m","m","m"],[["A",0,0,0],["B",4,0,0],["C",4,0,3],
                ["D",0,0,3],["P",1,0,0]]),
            "Wall Object Connectivity":(["UniqueName","UniquePt1","UniquePt2","UniquePt3","UniquePt4"],
                [""]*5,[["W","A","B","C","D"]]),
            "Joint Assigns - Restraints":(["UniqueName","UX","UY","UZ","RX","RY","RZ"],
                [""]*7,[[k]+["Yes"]*6 for k in ("A","B","P")]),
            "Area Assigns - Edge Constraints":(["UniqueName","Constraint"],["",""],[["W","Yes"]]),
        }
        for name in ("Beam","Column","Brace","Null Line"):
            tables[name+" Object Connectivity"]=(["Unique Name","UniquePtI","UniquePtJ"],
                [""]*3,[["L1","A","P"],["L2","P","B"]] if name=="Null Line" else [])
        for name,(fields,units,rows) in tables.items():
            ws=book.create_sheet(name);ws.append([name]);ws.append(fields);ws.append(units)
            for row in rows:ws.append(row)
        result=audit_base_wall_edges(book)
        self.assertEqual(result["role_counts"],{"PHYSICAL_LOCATION_CANDIDATE":2,
                         "UNIQUE_WALL_EDGE_GEOMETRIC_CANDIDATE":1})
        point=next(r for r in result["rows"] if r["point_id"]=="P")
        candidate=point["edge_candidates"][0]
        self.assertEqual(candidate["weight_i"],.75)
        self.assertEqual(candidate["weight_j"],.25)
        self.assertEqual(result["engineering_acceptance"],"NOT_VERIFIED")
        from components.validation.etabs_assignment_gravity_audit import audit_analysis_edge_constraints
        joints=[{"Element Name":k,"Story":"Base" if z==0 else "Story1",
                 "Global X":x,"Global Y":y,"Global Z":z} for k,x,y,z in
                (("A",0,0,0),("B",4,0,0),("C",4,0,3),("D",0,0,3),("P",1,0,0))]
        area={"Story":"Story1","Element Name":"99","Object Name":"W","Object Type":"Wall",
              "Object Label":"W1",**{f"Elm Jt{i}":k for i,k in enumerate("ABCD",1)}}
        frames=[{"Story":"Story1","Object Name":"W","Object Type":"Shell","Object Label":"W1",
                 "Element Name":f"@LC-12-1-{role}","Elm JtI":a,"Elm JtJ":b}
                for role,a,b in ((1,"A","P"),(2,"P","B"),(3,"A","B"))]
        result=audit_analysis_edge_constraints(book,joints,frames,[area])
        self.assertEqual(result["base_mesh_points_matched"],1)
        self.assertEqual(result["base_mesh_points_unmatched"],[])
        self.assertEqual(result["groups"][0]["intermediate"][0]["weight_j"],.25)
        self.assertEqual(result["native_mpc_equivalence"],"NOT_VERIFIED")
        self.assertEqual(result["thin_shell_edge_reference"]["scope"], "PATCH_VERIFIED")
        self.assertEqual(result["groups"][0]["parent_start_m"], (0., 0., 0.))
        self.assertEqual(result["groups"][0]["parent_end_m"], (4., 0., 0.))
        for bad in (frames[:2],frames+frames[:1], [dict(frames[0],**{"Elm JtJ":"D"}),*frames[1:]]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                audit_analysis_edge_constraints(book,joints,bad,[area])

        # Native ETABS writes one identical parent row per intermediate point.
        book["Point Object Connectivity"].append(["Q", 3, 0, 0])
        null_lines = book["Null Line Object Connectivity"]
        null_lines["C5"] = "Q"
        null_lines.append(["L3", "Q", "B"])
        joints.append({"Element Name": "Q", "Story": "Base", "Global X": 3,
                       "Global Y": 0, "Global Z": 0})
        repeated_parent = [*frames, dict(frames[0], **{"Elm JtJ": "Q"}),
                           dict(frames[1], **{"Elm JtI": "Q"}), dict(frames[2])]
        result = audit_analysis_edge_constraints(book, joints, repeated_parent, [area])
        self.assertEqual(result["generated_rows"], 6)
        self.assertEqual(result["repeated_parent_rows"], 1)
        self.assertEqual(result["base_mesh_points_matched"], 2)
        self.assertEqual([r["weight_j"] for r in result["groups"][0]["intermediate"]],
                         [.25, .75])
        with self.assertRaisesRegex(ValueError, "parent edge"):
            audit_analysis_edge_constraints(book, joints, repeated_parent + [frames[2]], [area])
        book["Area Assigns - Edge Constraints"]["B4"]="No"
        result=audit_base_wall_edges(book)
        self.assertEqual(result["role_counts"]["UNRESOLVED_BASE_POINT"],2)

    def test_thin_shell_edge_transfer_native_patch_and_rigid_motion(self):
        import numpy as np

        from components.validation.etabs_assignment_gravity_audit import (
            thin_shell_edge_operators,
        )

        start, end, interior = (0., 0., 0.), (6., 0., 0.), (1.2, 0., 0.)
        left, right = thin_shell_edge_operators(start, end, .2)
        vertical = np.array([0., 0., 100., 0., 0., 0.])
        np.testing.assert_allclose(left.T @ vertical, [0., 0., 89.6, 0., -76.8, 0.])
        np.testing.assert_allclose(right.T @ vertical, [0., 0., 10.4, 0., 19.2, 0.])
        bending = np.array([0., 0., 0., 0., 100., 0.])
        np.testing.assert_allclose(left.T @ bending, [0., 0., 16., 0., 32., 0.])
        np.testing.assert_allclose(right.T @ bending, [0., 0., -16., 0., -28., 0.])

        rotation, translation = np.array([.1, .2, .3]), np.array([2., 3., 4.])
        def rigid_dofs(x):
            return np.r_[translation + np.cross(rotation, x), rotation]

        np.testing.assert_allclose(left @ rigid_dofs(start) + right @ rigid_dofs(end),
                                   rigid_dofs(interior))
        reverse_left, reverse_right = thin_shell_edge_operators(end, start, .8)
        np.testing.assert_allclose(reverse_left, right, atol=1e-14)
        np.testing.assert_allclose(reverse_right, left, atol=1e-14)

        with self.assertRaises(ValueError):
            thin_shell_edge_operators(start, start, .2)
        with self.assertRaises(ValueError):
            thin_shell_edge_operators(start, end, 1.)

    def test_exact_native_beam_match_without_weight_change(self):
        r=audit_native_assignment_workbook(
            self.path,self.root/"out",self.beam)
        self.assertEqual(r["opensees_beam_crosswalk_status"],
                         "SOURCE_IDS_OFFSETS_AND_TOTAL_MATCH")
        self.assertTrue(r["clear_candidate_matches_native_quantity"])
        self.assertEqual(r["native_beam_objects"],1)
        self.assertFalse(r["physical_correction_activated"])

    def test_wrong_native_beam_offset_blocks(self):
        data=json.loads(self.beam.read_text())
        data["rows"][0]["end_j_m"]=.3
        self.beam.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError,"offset disagrees"):
            audit_native_assignment_workbook(
                self.path,self.root/"out",self.beam)

    def test_unmatched_native_beam_length_blocks(self):
        data=json.loads(self.beam.read_text())
        data["rows"][0]["full_length_m"]=6.
        self.beam.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError,"length disagrees"):
            audit_native_assignment_workbook(
                self.path,self.root/"out",self.beam)


if __name__=="__main__":
    unittest.main()
