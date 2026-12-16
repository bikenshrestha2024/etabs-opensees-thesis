"""Pure fake-CSI tests for native quantity table extraction and fail closed."""
import csv
import json
import tempfile
import unittest
from pathlib import Path
from components.validation.etabs_native_quantity_tables import (
    export_native_quantity_tables, extract_analytical_mesh, compare_analytical_mesh, _mesh_coverage)


class FakeDatabase:
    def GetAvailableTables(self):
        return (2, ["Material List by Object Type", "Unrelated"],
                ["Material List by Object Type", "Other"], [0, 0], 0)

    def GetTableForDisplayArray(self, key, field_keys, group, version,
                                fields, count, data):
        if key != "Material List by Object Type":
            raise RuntimeError("Unexpected table requested")
        # Exact six-element OUT tuple captured from user's ETABS v23 OAPI:
        # FieldKeyList, TableVersion, FieldsKeysIncluded,
        # NumberRecords, TableData, retcode.
        return ((), 1, ("Object", "Weight"), 2,
                ("B1", "50.0", "S1", "30.0"), 0)


class FakeSap:
    DatabaseTables=FakeDatabase()


class EtabsNativeQuantityTests(unittest.TestCase):
    def test_rc_source_evidence_keeps_design_inputs_and_results_distinct(self):
        from components.validation.etabs_native_quantity_tables import extract_rc_reinforcement_evidence

        roles = {
            "Area Assignments - Pier Labels": "SOURCE_GEOMETRY",
            "Shear Wall Pier Design Overwrites - IS 456-2000": "DESIGN_INPUT",
            "Shear Wall Spandrel Design Summary - IS 456 2000": "DESIGN_DEMAND",
            "Area Assignments - Wall Hinge Reinforcement": "DETAIL_FOR_REVIEW",
            "Section Designer Shapes - Reinforcing - Line Bar": "DETAIL_FOR_REVIEW",
        }

        class Database:
            def GetAvailableTables(self):
                keys = list(roles)[:3]
                return len(keys), keys, keys, [0] * len(keys), 0

            def GetAllTables(self):
                keys = list(roles)
                return len(keys), keys, keys, [0] * len(keys), [False] * 3 + [True, False], 0

            def GetTableForDisplayArray(self, key, *args):
                if key == "Shear Wall Spandrel Design Summary - IS 456 2000":
                    return (), 1, (), 0, (), 1
                return (), 1, ("Story", "Name"), 1, ("Story13", "P1"), 0

        class Sap:
            DatabaseTables = Database()

            def GetPresentUnits(self):
                return 6

        report = extract_rc_reinforcement_evidence(Sap(), source_edb_sha256="a" * 64)
        self.assertEqual(report["source_edb_sha256"], "a" * 64)
        self.assertEqual(report["etabs_present_units"], 6)
        self.assertEqual(report["calibration_status"], "REQUIRES_REVIEWED_PROJECT_DETAILING")
        tables = {table["key"]: table for table in report["tables"]}
        self.assertEqual({key: row["role"] for key, row in tables.items()}, roles)
        self.assertEqual(tables["Area Assignments - Pier Labels"]["records"], [["Story13", "P1"]])
        self.assertEqual(tables["Area Assignments - Wall Hinge Reinforcement"]["status"], "EMPTY")
        self.assertEqual(tables["Section Designer Shapes - Reinforcing - Line Bar"]["status"], "NOT_AVAILABLE")
        self.assertEqual(tables["Shear Wall Spandrel Design Summary - IS 456 2000"]["status"], "READ_FAILED")

    def test_native_analytical_points_elements_and_named_constraints(self):
        class Points:
            def GetNameList(self):return (4,["p1","p2","p3","p4"],0)
            def GetCoordCartesian(self,n):
                return (*{"p1":(0,0,0),"p2":(2,0,0),"p3":(2,0,3),"p4":(0,0,3)}[n],0)
            def GetRestraint(self,n):return ([n in ("p1","p2")]*6,0)
            def GetConstraint(self,n):
                return (1,[n],["edge1"],0) if n in ("p1","p2") else (0,[],[],0)
            def GetObj(self,n):return (n,1,0)
            def GetTransformationMatrix(self,n):return ([1,0,0,0,1,0,0,0,1],0)
        class Areas:
            def GetNameList(self):return (1,["a1"],0)
            def GetPoints(self,n):return (4,["p1","p2","p3","p4"],0)
            def GetObj(self,n):return ("Wall-A",0)
        class Lines:
            def GetNameList(self):return (1,["l1"],0)
            def GetPoints(self,n):return ("p1","p4",0)
            def GetObj(self,n):return ("Column-A",2,0.,1.,0)
            def GetTransformationMatrix(self,n):
                self.calls=getattr(self,"calls",[])+[n]
                return ([0,0,1,1,0,0,0,1,0],0)
        sap=FakeSap()
        sap.GetPresentUnits=lambda:6
        sap.PointElm=Points();sap.AreaElm=Areas();sap.LineElm=Lines()
        report=extract_analytical_mesh(sap)
        self.assertEqual(report["point_count"],4)
        self.assertEqual(report["base_analytical_point_ids"],["p1","p2"])
        self.assertEqual(report["named_constraint_membership"],{"edge1":["p1","p2"]})
        self.assertEqual(report["elements"][0]["source_object"]["name"],"Wall-A")
        self.assertEqual(report["engineering_acceptance"],"NOT_VERIFIED")
        self.assertEqual(report["internal_mpc_coefficients"],"NOT_RECOVERED_BY_NAMED_CONSTRAINT_QUERY")
        self.assertFalse(report["errors"])
        self.assertEqual(sap.LineElm.calls,["l1"])
        self.assertEqual(report["elements"][1]["transformation_matrix_raw"],
                         [0.,0.,1.,1.,0.,0.,0.,1.,0.])
        self.assertEqual(report["line_axis_capture"]["captured_count"],1)
        self.assertEqual(report["line_axis_capture"]["missing_count"],0)
        self.assertNotIn("transformation_matrix_raw",report["elements"][0])
        for response in (([1]*8,0),([1]*9,1),([float("nan")]*9,0),
                         ([True]*9,0),(["1"]*9,0),([1]*9,0)):
            original=sap.LineElm.GetTransformationMatrix
            sap.LineElm.GetTransformationMatrix=lambda n:response
            bad=extract_analytical_mesh(sap)
            self.assertIsNone(bad["elements"][1]["transformation_matrix_raw"])
            self.assertEqual(bad["line_axis_capture"]["missing_count"],1)
            self.assertEqual(bad["line_axis_capture"]["errors"][0]["id"],"l1")
            self.assertEqual(bad["engineering_acceptance"],"NOT_VERIFIED")
            sap.LineElm.GetTransformationMatrix=original
        sap.LineElm.GetPoints=lambda n:("p1","absent",0)
        sap.PointElm.GetConstraint=lambda n:(1,[],[],0)
        report=extract_analytical_mesh(sap)
        self.assertEqual(report["status"],"PARTIAL_NATIVE_API_EVIDENCE")
        self.assertEqual(len(report["errors"]),5)
        self.assertIsNone(report["elements"][1]["points"])
        sap.LineElm.GetNameList=lambda:(2,["l1","l1"],0)
        report=extract_analytical_mesh(sap)
        self.assertEqual(report["status"],"PARTIAL_NATIVE_API_EVIDENCE")
        self.assertEqual(report["incomplete_element_families"],["LINE_ELM"])
        self.assertEqual(report["point_count"],4)
        self.assertEqual(report["area_element_count"],1)
        self.assertEqual(report["line_element_count"],0)
        with self.assertRaisesRegex(ValueError, "Native analytical element enumeration incomplete"):
            compare_analytical_mesh(report,{"ok":True},{})
        sap.GetPresentUnits=lambda:5
        with self.assertRaisesRegex(ValueError,"kN-m-C"):
            extract_analytical_mesh(sap)

    def test_mesh_comparison_connectivity_and_ambiguity(self):
        coords=[(0,0,0),(2,0,0),(2,0,3),(0,0,3)]
        native=dict(schema="etabs-analytical-mesh-native-v1",units="kN,m,C",
            points=[dict(id=str(i),xyz_m=p) for i,p in enumerate(coords,1)],
            elements=[dict(kind="AREA_ELM",id="a",points=["3","4","1","2"],
                           source_object=dict(name="W"))])
        solved=dict(ok=True,nodes=[dict(tag=i,x_m=p[0],y_m=p[1],z_m=p[2])
                                  for i,p in enumerate(coords,1)],
                    elements=[dict(tag=100001,nodes=[1,2,3,4])])
        domain=dict(frames=[],shells=[dict(object="W",nodes=[1,2,3,4])])
        report=compare_analytical_mesh(native,solved,domain)
        self.assertEqual(report["status"],"CONNECTIVITY_MATCHED_DIAGNOSTIC")
        self.assertEqual(report["matched_points"],4)
        self.assertEqual(report["engineering_acceptance"],"NOT_VERIFIED")
        native["elements"][0]["points"]=["4","3","2","1"]
        self.assertEqual(len(compare_analytical_mesh(native,solved,domain)["reversed_area_cycles"]),1)
        native["elements"][0]["points"]=["1","3","2","4"]
        self.assertEqual(compare_analytical_mesh(native,solved,domain)["matched_elements"],0)
        native["elements"][0]["points"]=["1","2","3","4"]
        solved["nodes"][1].update(x_m=0.)
        report=compare_analytical_mesh(native,solved,domain)
        self.assertEqual(report["matched_elements"],0)
        self.assertEqual(len(report["ambiguous_native_points"]),1)
        domain["shells"][0]["nodes"]=[1,3,2,4]
        with self.assertRaisesRegex(ValueError,"crosswalk"):
            compare_analytical_mesh(native,solved,domain)

    def test_refinement_coverage_and_missing_wall_area(self):
        def quad(a,b):
            return [(a,0,0),(b,0,0),(b,0,3),(a,0,3)]
        base=[quad(0,2)]
        refined=[quad(0,1),quad(1,2)]
        report=_mesh_coverage("AREA_ELM",base,refined,1e-6)
        self.assertEqual(report["status"],"GEOMETRIC_COVERAGE_MATCHED_DIAGNOSTIC")
        self.assertAlmostEqual(report["native_measure"],6.)
        self.assertAlmostEqual(report["pair_intersection_measure"],6.)
        shifted=_mesh_coverage("AREA_ELM",base,[quad(.5,2.5)],1e-6)
        self.assertEqual(shifted["status"],"GEOMETRIC_COVERAGE_MISMATCH")
        self.assertAlmostEqual(shifted["native_uncovered_measure"],1.5)
        self.assertAlmostEqual(shifted["opensees_extra_measure"],1.5)
        overlap=_mesh_coverage("AREA_ELM",base,[quad(0,1.5),quad(.5,2)],1e-6)
        self.assertEqual(overlap["status"],"INTERNAL_CELL_OVERLAP_NO_COVERAGE_ACCEPTANCE")
        self.assertAlmostEqual(overlap["opensees_internal_pair_overlap"],3.)
        self.assertEqual(_mesh_coverage("AREA_ELM",base,
            [[(x,y+1,z) for x,y,z in base[0]]],1e-6)["status"],
            "UNSUPPORTED_OR_INVALID_GEOMETRY")
        self.assertEqual(_mesh_coverage("AREA_ELM",base,
            [[base[0][i] for i in (0,2,1,3)]],1e-6)["status"],
            "UNSUPPORTED_OR_INVALID_GEOMETRY")

    def test_ordered_line_end_crosswalk_retains_reversal_and_shared_nodes(self):
        native=dict(schema="etabs-analytical-mesh-native-v1",units="kN,m,C",
            points=[dict(id=str(i),xyz_m=[float(i),0.,0.]) for i in (1,2,3)],
            elements=[dict(kind="LINE_ELM",id="a",points=["1","2"],
                           source_object=dict(name="A")),
                      dict(kind="LINE_ELM",id="b",points=["2","3"],
                           source_object=dict(name="B"))])
        solved=dict(ok=True,nodes=[dict(tag=i+10,x_m=float(i),y_m=0.,z_m=0.)
                                  for i in (1,2,3)],
                    elements=[dict(tag=100001,nodes=[11,12]),
                              dict(tag=100002,nodes=[13,12])])
        domain=dict(frames=[dict(object="A",nodes=[11,12]),
                            dict(object="B",nodes=[13,12])],shells=[])
        report=compare_analytical_mesh(native,solved,domain)
        self.assertEqual(report["matched_points"],3)
        self.assertEqual(report["matched_elements"],2)
        rows=report["line_end_pairs"]
        self.assertEqual([row["native_id"] for row in rows],["a","b"])
        self.assertEqual([row["orientation"] for row in rows],["SAME","REVERSED"])
        self.assertEqual(rows[1]["source_object"],"B")
        self.assertEqual(rows[1]["opensees_tag"],100002)
        self.assertEqual(rows[1]["ends"],[
            dict(native_end="I",opensees_end="J",native_point_id="2",
                 opensees_node_tag=12,native_xyz_m=[2.,0.,0.],
                 opensees_xyz_m=[2.,0.,0.]),
            dict(native_end="J",opensees_end="I",native_point_id="3",
                 opensees_node_tag=13,native_xyz_m=[3.,0.,0.],
                 opensees_xyz_m=[3.,0.,0.])])
        self.assertEqual(rows[1]["reference_point_kind"],"ANALYTICAL_NODE_NOT_FORCE_SECTION")
        self.assertEqual(rows[1]["section_equivalence"],"NOT_VERIFIED")
        self.assertEqual(report["engineering_acceptance"],"NOT_VERIFIED")
        solved["nodes"][2]["x_m"]=2.
        ambiguous=compare_analytical_mesh(native,solved,domain)
        self.assertEqual(ambiguous["line_end_pairs"],[])

    def test_line_refinement_coverage(self):
        def line(a,b):return [(a,0,0),(b,0,0)]
        report=_mesh_coverage("LINE_ELM",[line(0,6)],[line(0,3),line(3,6)],1e-6)
        self.assertEqual(report["status"],"GEOMETRIC_COVERAGE_MATCHED_DIAGNOSTIC")
        self.assertAlmostEqual(report["pair_intersection_measure"],6.)
        gap=_mesh_coverage("LINE_ELM",[line(0,6)],[line(0,2),line(3,7)],1e-6)
        self.assertEqual(gap["status"],"GEOMETRIC_COVERAGE_MISMATCH")
        self.assertAlmostEqual(gap["native_uncovered_measure"],1.)
        self.assertAlmostEqual(gap["opensees_extra_measure"],1.)
        self.assertEqual(_mesh_coverage("LINE_ELM",[line(0,6)],[line(0,4),line(2,6)],1e-6)["status"],
                         "INTERNAL_CELL_OVERLAP_NO_COVERAGE_ACCEPTANCE")

    def test_capture_actual_fields_and_data(self):
        with tempfile.TemporaryDirectory() as root:
            result=export_native_quantity_tables(FakeSap(),root)
            self.assertEqual(result["available_table_count"],2)
            self.assertEqual(result["selected_table_count"],1)
            row=result["table_exports"][0]
            self.assertEqual(row["status"],"EXPORTED_RAW_NOT_NORMALIZED")
            path=Path(root)/row["file"]
            with path.open(encoding="utf-8-sig",newline="") as stream:
                records=list(csv.reader(stream))
            self.assertEqual(records,
                             [["Object","Weight"],["B1","50.0"],["S1","30.0"]])
            self.assertTrue((Path(root)/"ETABS_NATIVE_QUANTITY_MANIFEST.json").is_file())

    def test_raw_table_fingerprint_streams_without_full_csv_allocation(self):
        """[REF docs/source/components/validation/etabs_native_quantity_tables.py.md]"""
        import hashlib
        from unittest.mock import patch
        original = Path.read_bytes

        def reject_whole_csv(path):
            if path.suffix == ".csv":
                raise AssertionError("Native CSV digest must stream file bytes")
            return original(path)

        with tempfile.TemporaryDirectory() as root:
            with patch.object(Path, "read_bytes", reject_whole_csv):
                result = export_native_quantity_tables(FakeSap(), root)
            row = result["table_exports"][0]
            self.assertEqual(row["status"], "EXPORTED_RAW_NOT_NORMALIZED")
            self.assertEqual(row["records"], 2)
            path = Path(root) / row["file"]
            self.assertEqual(row["sha256"], hashlib.sha256(original(path)).hexdigest())
            self.assertEqual(original(path), b"\xef\xbb\xbfObject,Weight\r\nB1,50.0\r\nS1,30.0\r\n")

    def test_gravity_selection_and_all_evidence_families(self):
        class Native(FakeDatabase):
            cases=["EQX"]
            combos=["Old"]
            def GetLoadCasesSelectedForDisplay(self):
                return (len(self.cases),self.cases,0)
            def GetLoadCombinationsSelectedForDisplay(self):
                return (len(self.combos),self.combos,0)
            def SetLoadCasesSelectedForDisplay(self,values):
                self.cases=list(values);return 0
            def SetLoadCombinationsSelectedForDisplay(self,values):
                self.combos=list(values);return 0
            def GetAvailableTables(self):
                names=["Element Connectivity - Shells","Objects and Elements - Areas",
                       "Objects and Elements - Frames","Objects and Elements - Joints",
                       "Joint Assignments - Constraints",
                       "Section Cut Forces","Element Joint Forces - Frames",
                       "Joint Reactions","Other"]
                return (len(names),names,names,[0]*len(names),0)
            def GetTableForDisplayArray(self,key,*args):
                if self.cases or self.combos!=["1. DL + LL"]:
                    raise AssertionError("wrong display selection")
                if key=="Section Cut Forces":
                    return ((),1,("OutputCase",),0,(),0)
                return ((),1,("OutputCase",),1,("1. DL + LL",),0)
        sap=FakeSap();sap.DatabaseTables=Native()
        with tempfile.TemporaryDirectory() as root:
            result=export_native_quantity_tables(sap,root,gravity_combo="1. DL + LL")
            self.assertEqual(result["selected_table_count"],8)
            self.assertEqual(result["analytical_mesh_api"]["status"],"NATIVE_ANALYTICAL_MESH_UNAVAILABLE")
            self.assertTrue((Path(root)/"ETABS_NATIVE_ANALYTICAL_MESH.json").is_file())
            self.assertEqual(result["display_selection_status"],"GRAVITY_COMBO_READBACK_VERIFIED")
            self.assertEqual(result["engineering_evidence_coverage"]["analytical_mesh"]["status"],
                             "RAW_NONEMPTY_CANDIDATES_REQUIRE_REVIEW")
            self.assertIn("Objects and Elements - Frames",
                          result["engineering_evidence_coverage"]["analytical_mesh"]["nonempty_tables"])
            self.assertEqual(result["engineering_evidence_coverage"]["beam_end_offsets"]["status"],
                             "NO_CATALOG_CANDIDATES")
            cut=next(row for row in result["table_exports"] if row["table_key"]=="Section Cut Forces")
            self.assertEqual(cut["records"],0)
            self.assertNotIn("Section Cut Forces",result["engineering_evidence_coverage"]["foundation_section_cuts"]["nonempty_tables"])
            self.assertEqual(sap.DatabaseTables.cases,["EQX"])
            self.assertEqual(sap.DatabaseTables.combos,["Old"])

    def test_failed_gravity_selection_retains_independent_mesh_evidence(self):
        class SelectorFailure(FakeDatabase):
            def GetLoadCasesSelectedForDisplay(self):
                return (0, (None, None), 1)

            def GetAvailableTables(self):
                raise AssertionError("Do not query scoped response tables")

        from unittest.mock import patch

        sap = FakeSap()
        sap.DatabaseTables = SelectorFailure()
        mesh = {"status": "PARTIAL_NATIVE_API_EVIDENCE", "point_count": 1,
                "engineering_acceptance": "NOT_VERIFIED", "points": [{"id": "P1"}],
                "elements": [], "errors": []}
        module = "components.validation.etabs_native_quantity_tables"
        with tempfile.TemporaryDirectory() as root, \
             patch(f"{module}.extract_analytical_mesh", return_value=mesh):
            manifest = export_native_quantity_tables(sap, root, gravity_combo="1. DL + LL")
            self.assertEqual(manifest["display_selection_status"], "GRAVITY_SCOPED_TABLES_UNAVAILABLE")
            self.assertIsNone(manifest["display_selection"])
            self.assertEqual(manifest["table_exports"], [])
            self.assertIn("selector mismatch", manifest["table_error"])
            analytical = manifest["analytical_mesh_api"]
            self.assertEqual(analytical["point_count"], 1)
            self.assertEqual(analytical["engineering_acceptance"], "NOT_VERIFIED")
            path = Path(root) / analytical["file"]
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), mesh)

    def test_gravity_selection_unavailable_does_not_claim_scope(self):
        with tempfile.TemporaryDirectory() as root:
            result = export_native_quantity_tables(FakeSap(), root, gravity_combo="1. DL + LL")
            self.assertEqual(result["display_selection_status"], "GRAVITY_SCOPED_TABLES_UNAVAILABLE")
            self.assertEqual(result["analytical_mesh_api"]["status"], "NATIVE_ANALYTICAL_MESH_UNAVAILABLE")
            self.assertTrue((Path(root)/"ETABS_NATIVE_QUANTITY_MANIFEST.json").exists())

    def test_private_gravity_copy_pins_explicit_cases_with_padded_native_readback(self):
        class Native(FakeDatabase):
            cases = []
            combos = []

            def GetLoadCasesSelectedForDisplay(self):
                if not self.cases:
                    return (0, (None, None), 1)
                return (len(self.cases), self.cases, 0)

            def GetLoadCombinationsSelectedForDisplay(self):
                return (len(self.combos), [*self.combos, None, None], 0)

            def SetLoadCasesSelectedForDisplay(self, values):
                self.cases = list(values)
                return (values, 0)

            def SetLoadCombinationsSelectedForDisplay(self, values):
                self.combos = list(values)
                return (values, 0)

        sap = FakeSap()
        sap.DatabaseTables = Native()
        with tempfile.TemporaryDirectory() as root:
            manifest = export_native_quantity_tables(
                sap, root, gravity_combo="1. DL + LL", private_gravity_case_names=("Dead", "Live"))
            self.assertEqual(manifest["display_selection_status"],
                             "GRAVITY_COMBO_AND_CONSTITUENT_CASES_READBACK_VERIFIED")
            self.assertEqual(manifest["display_selection"]["cases"], ["Dead", "Live"])
            self.assertEqual(manifest["display_selection"]["combos"], ["1. DL + LL"])
            self.assertEqual(manifest["selected_table_count"], 1)
            self.assertIsNone(manifest["table_error"])

    def test_frame_table_recovers_unique_frames_without_merging_duplicate_shell_lines(self):
        from hashlib import sha256
        from components.validation.etabs_native_quantity_tables import _recover_frame_lines

        with tempfile.TemporaryDirectory() as root:
            out = Path(root)
            table = out / ("etabs_table_" + "1" * 16 + ".csv")
            table.write_text(
                "ElmName,ObjType,ObjName,ElmJtI,ElmJtJ\n"
                "F1,Frame,C1,J1,J2\n"
                "S1,Shell,A1,J1,J2\n"
                "S1,Shell,A1,J2,J1\n", encoding="utf-8")
            mesh = {"points": [{"id": "J1"}, {"id": "J2"}], "elements": [],
                    "line_element_count": 0, "incomplete_element_families": ["LINE_ELM"],
                    "engineering_acceptance": "NOT_VERIFIED"}
            path = out / "ETABS_NATIVE_ANALYTICAL_MESH.json"
            path.write_text(json.dumps(mesh), encoding="utf-8")
            digest = lambda item: sha256(item.read_bytes()).hexdigest()
            manifest = {"analytical_mesh_api": {"file": path.name, "sha256": digest(path),
                            "incomplete_element_families": ["LINE_ELM"]},
                        "table_exports": [{"file": table.name, "sha256": digest(table),
                            "table_key": "Objects and Elements - Frames", "records": 3,
                            "status": "EXPORTED_RAW_NOT_NORMALIZED"}]}
            sap = FakeSap()
            sap.LineElm = type("LineElm", (), {"Count": lambda self: 1})()
            sap.FrameObj = type("FrameObj", (), {"GetNameList": lambda self: (1, ["C1"], 0)})()
            _recover_frame_lines(sap, out, manifest)
            recovered = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(recovered["line_element_count"], 1)
            self.assertEqual(recovered["incomplete_element_families"], [])
            self.assertEqual(recovered["elements"][0]["source_object"]["name"], "C1")
            self.assertEqual(recovered["elements"][0]["points"], ["J1", "J2"])
            self.assertIsNone(recovered["elements"][0]["transformation_matrix_raw"])
            self.assertEqual(recovered["line_axis_capture"]["missing_count"], 1)
            self.assertEqual(recovered["line_axis_capture"]["errors"][0]["id"], "F1")
            self.assertEqual(manifest["analytical_mesh_api"]["line_axis_capture"]["missing_count"], 1)
            self.assertEqual(recovered["frame_line_recovery"]["excluded_shell_rows"], 2)
            self.assertEqual(recovered["engineering_acceptance"], "NOT_VERIFIED")

    def test_rejects_nonzero_native_return(self):
        class Failed(FakeDatabase):
            def GetTableForDisplayArray(self,*args):
                return ((),1,("Object","Weight"),1,("B1","50"),1)
        sap=FakeSap();sap.DatabaseTables=Failed()
        with tempfile.TemporaryDirectory() as root:
            result=export_native_quantity_tables(sap,root)
            self.assertEqual(result["table_exports"][0]["status"],
                             "UNAVAILABLE_OR_API_ERROR")
            self.assertIn("retcode=1",result["table_exports"][0]["error"])

    def test_malformed_native_data_is_reported_not_fabricated(self):
        class Broken(FakeDatabase):
            def GetTableForDisplayArray(self,*args):
                return ((),1,("Object","Weight"),2,("B1","50"),0)
        instance=FakeSap()
        instance.DatabaseTables=Broken()
        with tempfile.TemporaryDirectory() as root:
            result=export_native_quantity_tables(instance,root)
            self.assertEqual(result["table_exports"][0]["status"],
                             "UNAVAILABLE_OR_API_ERROR")
            self.assertEqual(result["table_exports"][0].get("records"),None)


if __name__=="__main__":
    unittest.main()
