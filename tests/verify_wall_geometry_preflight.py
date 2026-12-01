"""Solver-free geometric regression checks, not physical wall-model validation."""
import json
import tempfile
import unittest
from pathlib import Path
from components.nonlinear_time_history.wall_diagnostics import inspect_wall_geometry, write_wall_audit

def quad(nodes, obj="354", thickness=0.4):
    return {"frames":[], "nodes":{str(i+1):list(p) for i,p in enumerate(nodes)},
            "shells":[{"object":obj,"category":"SHEAR WALL",
                       "nodes":[1,2,3,4],"properties":{"thickness":thickness}}]}

class WallGeometryAuditTests(unittest.TestCase):
    def test_vertical_panel(self):
        model=quad([(0,0,0),(2,0,0),(2,0,3),(0,0,3)])
        report=inspect_wall_geometry(model)
        self.assertEqual(report["panels"][0]["status"],"GEOMETRY_SCREEN_PASSED")
        self.assertEqual(report["panels"][0]["estimated_solver_tag"],100001)
        self.assertTrue(report["panels"][0]["suspected_from_v168"])
    def test_degenerate_panel(self):
        model=quad([(0,0,0),(0,0,0),(2,0,3),(0,0,3)])
        self.assertEqual(inspect_wall_geometry(model)["status"],"INVALID")
    def test_nonfinite_thickness(self):
        model=quad([(0,0,0),(2,0,0),(2,0,3),(0,0,3)],thickness=float("nan"))
        self.assertEqual(inspect_wall_geometry(model)["status"],"INVALID")
    def test_vertical_panel_with_wrong_esfi_node_orientation_is_blocked(self):
        # Geometrically valid vertical quad, but i-j represents panel HEIGHT,
        # causing wrong macrofiber widths if accepted by the solver mapping.
        model=quad([(0,0,0),(0,0,3),(2,0,3),(2,0,0)])
        report=inspect_wall_geometry(model)
        self.assertEqual(report["status"],"INVALID")
        self.assertIn("bottom width edge must be horizontal",
                      report["panels"][0]["errors"][0])

    def test_upside_down_esfi_panel_is_blocked(self):
        model=quad([(0,0,3),(2,0,3),(2,0,0),(0,0,0)])
        report=inspect_wall_geometry(model)
        self.assertEqual(report["status"],"INVALID")
        self.assertIn("must rise vertically",report["panels"][0]["errors"][0])

    def test_source_assembly_normalizes_rotated_wall_to_bottom_first(self):
        from components.model.assembly import _wall_panel_nodes
        source=[(0,0,0),(0,0,3),(2,0,3),(2,0,0)]
        nodes=_wall_panel_nodes(source, "Wall-A")
        self.assertAlmostEqual(nodes[0][2],0)
        self.assertAlmostEqual(nodes[1][2],0)
        self.assertAlmostEqual(nodes[3][2],3)
        self.assertAlmostEqual(abs(nodes[1][0]-nodes[0][0]),2)
        self.assertEqual(inspect_wall_geometry(quad(nodes))["status"],"REVIEW_REQUIRED")

    def test_assembly_rejects_inclined_wall_and_invalid_opposite_bases(self):
        from components.model.assembly import _wall_panel_nodes
        tilted=[(0,0,0),(2,0,0),(2,1,3),(0,1,3)]
        with self.assertRaisesRegex(ValueError,"horizontal i-j width"):
            _wall_panel_nodes(tilted, "Wall-slope")
        bowtie=[(0,0,0),(0,0,3),(2,0,0),(2,0,3)]
        with self.assertRaisesRegex(ValueError,"bottom nodes"):
            _wall_panel_nodes(bowtie, "Wall-cross")

    def test_no_walls_is_not_a_pass(self):
        self.assertEqual(inspect_wall_geometry({"frames":[],"nodes":{},"shells":[]})["status"],"MISSING_WALLS")

    def test_invalid_tolerance_rejected(self):
        model=quad([(0,0,0),(2,0,1),(2,0,4),(0,0,3)])
        for tolerance in (float('nan'), float('inf'), 0., -1., True):
            with self.subTest(tolerance=tolerance):
                with self.assertRaisesRegex(ValueError, 'tolerance_m'):
                    inspect_wall_geometry(model,tolerance_m=tolerance)

    def test_nonfinite_derived_geometry_records_invalid_panel(self):
        model=quad([(0,0,0),(1e200,0,0),(1e200,0,1e200),(0,0,1e200)])
        report=inspect_wall_geometry(model)
        self.assertEqual(report['status'],'INVALID')
        self.assertEqual(report['panels'][0]['status'],'INVALID_GEOMETRY')
        json.dumps(report,allow_nan=False)
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'audit.json'
            with self.assertRaisesRegex(ValueError,'Wall preflight INVALID'):
                write_wall_audit(model,path)
            self.assertEqual(json.loads(path.read_text())['status'],'INVALID')

    def test_normal_geometry_preserved(self):
        panel=inspect_wall_geometry(quad([(0,0,0),(2,0,0),(2,0,3),(0,0,3)]))['panels'][0]
        self.assertEqual(panel['status'],'GEOMETRY_SCREEN_PASSED')
        self.assertEqual((panel['area_m2'],panel['edge01_m'],panel['edge03_m']),(6.,2.,3.))

    def test_shared_vertices_keep_panel_order_and_fresh_geometry(self):
        model = quad([(0,0,0),(2,0,0),(2,0,3),(0,0,3)])
        model["nodes"].update({"5": [4,0,0], "6": [4,0,3]})
        model["shells"].append({"object":"482","category":"SHEAR WALL",
                               "nodes":[2,5,6,3],"properties":{"thickness":0.4}})
        model["shells"].insert(1, {"category":"SLAB"})
        full = inspect_wall_geometry(model)["panels"]
        self.assertEqual([r["estimated_solver_tag"] for r in full], [100001,100003])
        for i, index in enumerate((0,2)):
            independent = inspect_wall_geometry(
                {**model,"shells":[model["shells"][index]]})["panels"][0]
            independent["estimated_solver_tag"] = full[i]["estimated_solver_tag"]
            self.assertEqual(full[i], independent)
        model["nodes"]["2"] = [2,0,1]
        self.assertEqual([r["status"] for r in inspect_wall_geometry(model)["panels"]],
                         ["INVALID_GEOMETRY","INVALID_GEOMETRY"])
        for bad in ([1,2], ["bad",0,0], [0,float("nan"),0], [0,float("inf"),0]):
            model["nodes"]["2"] = bad
            self.assertEqual([r["status"] for r in inspect_wall_geometry(model)["panels"]],
                             ["INVALID_GEOMETRY","INVALID_GEOMETRY"])
        del model["nodes"]["2"]
        self.assertEqual([r["status"] for r in inspect_wall_geometry(model)["panels"]],
                         ["INVALID_GEOMETRY","INVALID_GEOMETRY"])

if __name__=="__main__":
    unittest.main()
