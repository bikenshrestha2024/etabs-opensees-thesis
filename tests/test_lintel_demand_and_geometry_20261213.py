"""CQC helper, demand-JSON selection, elastic-stage plan, diagonal geometry.

[REF docs/source/components/model/lintel_demand_opensees.py.md]
[REF docs/source/components/sections/lintel_diagonal_geometry.py.md]
"""
import json, os, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from components.model import lintel_demand_opensees as D, lintel_beam_hinge as LB
from components.sections import lintel_diagonal_geometry as G

DATA = ROOT / "Saved_Project_V156" / "OpenSees_Complete_Model_Data_V118.json"


class T(unittest.TestCase):
    def test_cqc_single_mode_and_well_separated(self):
        rho = D.cqc_matrix([1.0, 10.0])
        self.assertAlmostEqual(D.cqc_combine([5.0, 0.0], rho), 5.0)
        self.assertAlmostEqual(D.cqc_combine([3.0, 4.0], rho), 5.0, delta=0.05)   # SRSS limit
        close = D.cqc_matrix([1.0, 1.0001])
        self.assertAlmostEqual(D.cqc_combine([3.0, 4.0], close), 7.0, delta=0.05)  # fully correlated: absolute sum

    def test_demand_json_choice(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(LB.demand_json_for_choice("Vu: ETABS spandrel envelope (default)", d), "")
            with self.assertRaises(FileNotFoundError):
                LB.demand_json_for_choice("Vu: OpenSees elastic analysis of the converted model", d)
            (Path(d) / "Lintel_Vu_OpenSees_Elastic.json").write_text("{}")
            self.assertTrue(LB.demand_json_for_choice("Vu: OpenSees elastic analysis", d).endswith("Lintel_Vu_OpenSees_Elastic.json"))

    def test_geometry_fits_and_angle_near_assumed(self):
        a, g = G.diagonal_angle_deg(10, 32, 2.0, 1.5, 0.6)
        self.assertTrue(g["fits_across_thickness"])
        self.assertAlmostEqual(a, 33.0, delta=2.0)
        self.assertFalse(G.group_layout(10, 32, 300.0)["rows"] == 1)

    @unittest.skipUnless(DATA.is_file(), "model data JSON not present")
    def test_plan_from_opensees_rows_and_elastic_stage(self):
        data = json.loads(DATA.read_text(encoding="utf-8"))
        objs = json.loads((ROOT / "engineering/model_candidates/lintel_wall_objects.json").read_text())["objects"]
        rows = [dict(object=o["id"], story=o["story"], bay=o["bay"], vu_kN=1000.0 + i) for i, o in enumerate(objs)]
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "v.json"; p.write_text(json.dumps(dict(source="OpenSees elastic analysis", geometry=dict(fck_mpa=55.8), lintels=rows)))
            os.environ["OPENSEES_LINTEL_DEMAND_JSON"] = str(p)
            try:
                plan = LB.lintel_beam_hinge_plan(data, "TBI")
            finally:
                os.environ.pop("OPENSEES_LINTEL_DEMAND_JSON", None)
        r = plan[objs[7]["id"]]
        self.assertAlmostEqual(r["vu_kN"], 1007.0)
        self.assertEqual(r["demand_source"], "OpenSees elastic analysis")
        e = LB.lintel_beam_hinge_plan(data, "TBI", with_demand=False)
        self.assertIsNone(next(iter(e.values()))["backbone"])
        self.assertIn("NO_HINGE", next(iter(e.values()))["status"])


if __name__ == "__main__":
    unittest.main()
