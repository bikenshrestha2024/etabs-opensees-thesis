"""Optional beam-plus-hinge lintel: default off, plan from ETABS Vu, one-lintel element build, damping exclusion.

[REF docs/source/components/model/lintel_beam_hinge.py.md]
"""
import json, os, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from components.model import lintel_beam_hinge as LB

DATA = ROOT / "Saved_Project_V156" / "OpenSees_Complete_Model_Data_V118.json"


@unittest.skipUnless(DATA.is_file(), "model data JSON not present")
class T(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(DATA.read_text(encoding="utf-8"))
        cls.plan = LB.lintel_beam_hinge_plan(cls.data, "TBI")

    def test_default_off_and_env_values(self):
        old = os.environ.pop("OPENSEES_LINTEL_BEAM_HINGE", None)
        try:
            self.assertEqual(LB.lintel_beam_hinge_basis(), "")
            os.environ["OPENSEES_LINTEL_BEAM_HINGE"] = "naish"
            self.assertEqual(LB.lintel_beam_hinge_basis(), "NAISH")
            os.environ["OPENSEES_LINTEL_BEAM_HINGE"] = "bogus"
            with self.assertRaises(ValueError):
                LB.lintel_beam_hinge_basis()
        finally:
            os.environ.pop("OPENSEES_LINTEL_BEAM_HINGE", None)
            if old is not None:
                os.environ["OPENSEES_LINTEL_BEAM_HINGE"] = old

    def test_plan_covers_100_lintels_with_vn_from_vu(self):
        self.assertEqual(len(self.plan), 100)
        for r in self.plan.values():
            self.assertAlmostEqual(r["vn_kN"], r["vu_kN"] / 0.87, places=6)
            self.assertEqual(r["spandrel_bay_map"], "ASSUMED_NOT_CONFIRMED")
            self.assertAlmostEqual(r["ln_m"], 2.0, places=6)
        self.assertGreater(max(r["vu_kN"] for r in self.plan.values()), 3300)

    def test_one_lintel_builds_and_deflects(self):
        import openseespy.opensees as ops
        r = self.plan["351"]
        ops.wipe(); ops.model("basic", "-ndm", 3, "-ndf", 6)
        keys = ("left_bottom", "left_top", "right_bottom", "right_top", "mid_bottom", "mid_top")
        for k in keys:
            ops.node(r[k], *self.data["nodes"][str(r[k])])
        emap, labels = LB.build_lintel_beam_hinges(ops, self.data, {"351": r})
        self.assertEqual(len(emap["351"]), 9)
        self.assertEqual(sum(1 for v in labels.values() if v["category"] == "LINTEL_RIGID_LINK"), 6)
        self.assertTrue(all(t >= LB.RIGID_LINK_TAG_BASE for t, v in labels.items() if v["category"] == "LINTEL_RIGID_LINK"))
        for k in ("left_bottom", "left_top"):
            ops.fix(r[k], 1, 1, 1, 1, 1, 1)
        ops.timeSeries("Linear", 1); ops.pattern("Plain", 1, 1)
        for k in ("right_bottom", "right_top"):
            ops.load(r[k], 0, 0, -100.0, 0, 0, 0)
        ops.system("BandGeneral"); ops.numberer("RCM"); ops.constraints("Plain")
        ops.test("NormDispIncr", 1e-8, 20); ops.algorithm("Newton"); ops.integrator("LoadControl", 1); ops.analysis("Static")
        self.assertEqual(ops.analyze(1), 0)
        w = ops.nodeDisp(r["right_top"], 3)
        self.assertLess(w, 0.0); self.assertGreater(abs(w), 1e-4); self.assertLess(abs(w), 1e-2)
        ops.wipe()

    def test_rigid_links_excluded_from_rayleigh(self):
        from components.nonlinear_time_history import damping_regions as D
        self.assertEqual(D.RIGID_LINK_TAG_BASE, LB.RIGID_LINK_TAG_BASE)
        self.assertLess(LB.RIGID_LINK_TAG_BASE + 10000, LB.TRANSF_TAG_BASE + 10 ** 6)


if __name__ == "__main__":
    unittest.main()
