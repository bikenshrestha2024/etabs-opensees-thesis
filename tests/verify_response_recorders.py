import csv
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from components.modal.analysis import (
    export_story_mode_shapes,
    modal_response_nodes,
)
from components.shared.response_recorders import (
    append_base_shear,
    frame_solver_tag_catalog,
    selected_member_response,
    support_resultants,
    write_base_shear_roof_curve,
)
from OpenSees_Analysis_Stack_V110 import run_gravity_stage


class RecorderOps:
    def __init__(self):
        self.time = 0.0
        self.increment = 0.5

    def reactions(self):
        pass

    def nodeReaction(self, node, dof):
        return {1: {1: -10.0, 3: 10.0}}.get(node, {}).get(dof, 0.0) * self.time

    def nodeEigenvector(self, node, mode, dof):
        return float(node * mode * dof)

    def wipeAnalysis(self):
        pass

    def constraints(self, *_):
        pass

    def numberer(self, *_):
        pass

    def system(self, *_):
        pass

    def test(self, *_):
        pass

    def algorithm(self, *_):
        pass

    def integrator(self, _, increment):
        self.increment = float(increment)

    def analysis(self, *_):
        pass

    def analyze(self, _):
        self.time += self.increment
        return 0

    def getTime(self):
        return self.time

    def nodeDisp(self, node, dof=None):
        result = [0.0, 0.0, -0.01 * self.time, 0.0, 0.0, 0.0]
        return result if dof is None else result[dof - 1]

    def nodeCoord(self, node):
        return [float(node), 0.0, 3.0 * node]

    def getNodeTags(self):
        return [1, 2]

    def loadConst(self, *_):
        pass


class ResponseRecorderTests(unittest.TestCase):
    def test_support_resultants_and_base_shear_are_signed_and_incremental(self):
        ops = RecorderOps()
        ops.time = 1.0
        baseline = support_resultants(ops, [1])
        ops.time = 2.0
        row = {"time_s": 0.1, "Storey_1_UX_m": 0.02,
               "Storey_1_UY_m": 0.0}
        append_base_shear(row, ops, [1], baseline)
        self.assertEqual(row["base_shear_X_kN"], 10.0)
        self.assertEqual(row["base_shear_Y_kN"], 0.0)
        self.assertEqual(row["support_reaction_Fz_kN"], 10.0)
        with tempfile.TemporaryDirectory() as folder:
            path = write_base_shear_roof_curve(
                Path(folder) / "curve.csv", [row], "Storey_1")
            with path.open(encoding="utf-8-sig", newline="") as stream:
                saved = next(csv.DictReader(stream))
            self.assertEqual(float(saved["roof_UX_m"]), 0.02)
            self.assertEqual(float(saved["base_shear_X_kN"]), 10.0)

    def test_fixed_curve_schema_matches_generic_writer_bytes(self):
        from components.shared.response_recorders import write_rows

        rows = [
            {"time_s": 0.005, "Roof_UX_m": -0.123456789012345,
             "Roof_UY_m": 1e-15, "base_shear_X_kN": -1e20,
             "base_shear_Y_kN": 0.0},
            {"time_s": 0.010, "base_shear_X_kN": 7.0},
            {"time_s": 0.015, "Roof_UX_m": 0.0,
             "Roof_UY_m": -0.0, "base_shear_X_kN": 5.5,
             "base_shear_Y_kN": -6.5},
        ]
        expected = [
            {"time_s": row["time_s"], "roof_UX_m": row["Roof_UX_m"],
             "roof_UY_m": row["Roof_UY_m"],
             "base_shear_X_kN": row["base_shear_X_kN"],
             "base_shear_Y_kN": row["base_shear_Y_kN"]}
            for row in rows if "base_shear_X_kN" in row and "base_shear_Y_kN" in row
        ]
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            legacy = write_rows(root / "legacy.csv", expected)
            curve = write_base_shear_roof_curve(root / "nested" / "curve.csv",
                                                iter(rows), "Roof")
            self.assertEqual(curve.read_bytes(), legacy.read_bytes())
            self.assertEqual(len(list(csv.DictReader(
                curve.read_text(encoding="utf-8-sig").splitlines()))), 2)

    def test_curve_invalid_selection_does_not_modify_destination(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "curve.csv"
            target.write_bytes(b"unchanged")
            good = {"time_s": 0.005, "Roof_UX_m": 0.1, "Roof_UY_m": -0.2,
                    "base_shear_X_kN": 3.0, "base_shear_Y_kN": -4.0}
            bad = {"time_s": 0.01, "base_shear_X_kN": 1.0,
                   "base_shear_Y_kN": 2.0}
            with self.assertRaises(KeyError):
                write_base_shear_roof_curve(target, [good, bad], "Roof")
            self.assertEqual(target.read_bytes(), b"unchanged")
            with self.assertRaisesRegex(ValueError, "No synchronized"):
                write_base_shear_roof_curve(target, [{"time_s": 0.02}], "Roof")
            self.assertEqual(target.read_bytes(), b"unchanged")

    def test_modal_nodes_include_master_and_floor_extremes(self):
        data = {
            "nodes": {
                "1": [0.0, 0.0, 0.0],
                "2": [5.0, 0.0, 3.0],
                "3": [-5.0, 0.0, 3.0],
                "4": [0.0, -2.0, 3.0],
                "5": [0.0, 2.0, 3.0],
                "6": [0.0, 0.0, 3.0],
            },
            "diaphragms": [{
                "storey_number": 1, "master_tag": 6,
                "master_xyz": [0.0, 0.0, 3.0],
                "slave_node_tags": [2, 3, 4, 5],
            }],
        }
        selected = modal_response_nodes(data)
        self.assertEqual({row["role"] for row in selected},
                         {"master", "x_min", "x_max", "y_min", "y_max"})
        with tempfile.TemporaryDirectory() as folder:
            path = export_story_mode_shapes(
                RecorderOps(), [4.0], [3.14159], selected, folder)
            with path.open(encoding="utf-8-sig", newline="") as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual(len(rows), len(selected))
            self.assertEqual({row["mode"] for row in rows}, {"1"})
            self.assertTrue(all(float(row["translation_normalization"]) > 0
                                for row in rows))

    def test_modal_node_selection_preserves_key_precedence_ties_and_order(self):
        data = {
            "nodes": {2: [-5., 0., 3.8], "3": [-5., 0., 3.8],
                      "4": [5., 0., 3.8], 4: [-99., 0., 3.8],
                      "5": [0., -2., 3.8], 6: [0., 2., 3.8],
                      "7": None, 7: [-100., -100., 3.8]},
            "diaphragms": [
                {"storey_number": 2, "master_tag": 101,
                 "master_xyz": [0., 0., 7.6], "slave_node_tags": [2, 4]},
                {"storey_number": 1, "master_tag": 100,
                 "master_xyz": [0., 0., 3.8],
                 "slave_node_tags": [2, "3", 4, 5, 6, 7, 999]},
            ],
        }
        selected = modal_response_nodes(data)
        self.assertEqual([(r["story_name"], r["node_tag"], r["role"]) for r in selected],
                         [("Storey_1", 100, "master"), ("Storey_1", 2, "x_min"),
                          ("Storey_1", 4, "x_max"), ("Storey_1", 5, "y_min"),
                          ("Storey_1", 6, "y_max"), ("Storey_2", 101, "master")])
        self.assertEqual(selected[2]["x_m"], 5.)
        self.assertEqual(selected[-1]["z_m"], 7.6)

    def test_gravity_writes_converged_step_and_response_recorders(self):
        ops = RecorderOps()
        with tempfile.TemporaryDirectory() as folder:
            result = run_gravity_stage(
                ops, [1], 10.0, model_nodes=[1, 2], nsteps=2,
                response_output_dir=folder,
                story_masters=[{"story_name": "Storey_1", "node": 2}],
            )
            self.assertTrue(result["gravity_frozen"])
            with (Path(folder) / "Gravity_Load_Settlement.csv").open(
                    encoding="utf-8-sig", newline="") as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual(len(rows), 2)
            self.assertAlmostEqual(float(rows[-1]["load_factor"]), 1.0)
            self.assertAlmostEqual(float(rows[-1]["min_Uz_m"]),
                                   result["max_downward_vertical_displacement_m"])
            self.assertIn(int(rows[-1]["min_Uz_node_tag"]), (1, 2))
            self.assertTrue((Path(folder) / "Gravity_Support_Reactions.csv").is_file())
            self.assertTrue((Path(folder) / "Gravity_Node_Displacements.csv").is_file())
            self.assertTrue((Path(folder) / "Response_Recorder_Index.json").is_file())

    def test_selected_member_force_and_gravity_relative_axial_extension(self):
        class MemberOps:
            def nodeDisp(self, node):
                return {1: [0.1, 0., 0., 0., 0., 0.],
                        2: [0.3, 0., 0., 0., 0., 0.]}[node]

            def eleResponse(self, tag, response):
                self.assertion = (tag, response)
                return [125., -125.]

        ops = MemberOps()
        response = selected_member_response(
            ops, 42, [1, 2],
            {"1": [0., 0., 0.], "2": [2., 0., 0.]},
            {1: [0., 0., 0., 0., 0., 0.],
             2: [0.05, 0., 0., 0., 0., 0.]},
        )
        self.assertAlmostEqual(response["axial_extension_m"], .15)
        self.assertEqual(response["local_end_forces_kN_kNm"], [125., -125.])
        self.assertEqual(ops.assertion, (42, "localForce"))

    def test_prepared_member_recorder_preserves_samples_and_native_queries(self):
        from components.shared.response_recorders import prepare_member_sampler
        class CountingCoordinates(dict):
            reads=0
            def get(self,*args):
                self.reads+=1
                return super().get(*args)
        class MemberOps:
            def __init__(self):
                self.time=0.
                self.calls=[]
            def nodeDisp(self,node):
                self.calls.append(("disp",node))
                return [node*self.time, -node*self.time*.3, .1*node,0.,0.,0.]
            def eleResponse(self,tag,response):
                self.calls.append((tag,response))
                return [] if response=="localForce" else self.time*100.
        coords=CountingCoordinates({"1":[.2,.3,.4],"2":[2.,3.,4.]})
        base={1:[.01,.02,.03],2:[.03,.02,.01]}
        a,b=MemberOps(),MemberOps()
        sample=prepare_member_sampler(b,42,[1,2],coords,base)
        prepared_reads=coords.reads
        for t in (0.,.005,.01,.015,.02):
            a.time=b.time=t
            expected=selected_member_response(a,42,[1,2],coords,base)
            self.assertEqual(sample(),expected)
        self.assertEqual(a.calls,b.calls)
        self.assertEqual(coords.reads,prepared_reads*6)
        # A prepared sample must not use changed geometry; a fresh case does.
        coords["2"]=[1.,0.,0.]
        self.assertNotEqual(sample()["axial_extension_m"],
                            selected_member_response(a,42,[1,2],coords,base)["axial_extension_m"])

    def test_selected_truss_can_use_axial_force_response(self):
        class TrussOps:
            def nodeDisp(self, node):
                return [0., 0., 0., 0., 0., 0.]

            def eleResponse(self, tag, response):
                return [] if response == "localForce" else 85.

        response = selected_member_response(
            TrussOps(), 7, [1, 2], {1: [0., 0., 0.], 2: [0., 3., 0.]},
            {1: [0., 0., 0., 0., 0., 0.],
             2: [0., 0., 0., 0., 0., 0.]},
        )
        self.assertEqual(response["local_end_forces_kN_kNm"], [85., -85.])
        self.assertEqual(response["axial_extension_m"], 0.)

    def test_frame_solver_tag_catalog_maps_to_source_objects(self):
        catalog = frame_solver_tag_catalog([
            {"object": "ETABS-1", "category": "BRACE",
             "properties": {"section": "SHS"}, "nodes": [10, 11],
             "release_i": True, "release_j": True},
            {"object": "ETABS-2", "category": "BEAM",
             "properties": {"section": "RC"}, "nodes": [11, 12]},
        ])
        self.assertEqual(catalog[0]["solver_tag"], 100001)
        self.assertEqual(catalog[0]["source_object"], "ETABS-1")
        self.assertEqual(catalog[1]["solver_tag"], 100002)
        self.assertEqual(catalog[1]["release_i"], False)


if __name__ == "__main__":
    unittest.main()
