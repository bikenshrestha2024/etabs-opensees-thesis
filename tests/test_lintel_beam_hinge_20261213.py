"""Optional beam-plus-hinge lintel: default off, plan from ETABS Vu, one-lintel element build, damping exclusion.

[REF docs/source/components/model/lintel_beam_hinge.py.md]
"""
import json, os, sys, unittest
from tempfile import TemporaryDirectory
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
        # Exercise the force law with synthetic loads, keeping the historical identity intact.
        from components.model.input_identity import input_identity
        rows = [dict(story=f"Story{floor}", spandrel=f"S{bay}", vu_kN=1000. + floor + bay)
                for floor in range(1, 26) for bay in range(1, 5)]
        with TemporaryDirectory() as folder:
            path = Path(folder) / "fixture.json"
            path.write_text(json.dumps(dict(input_identity=input_identity(cls.data), lintels=rows,
                                            geometry=dict(fck_mpa=55.8))), encoding="utf-8")
            cls.plan = LB.lintel_beam_hinge_plan(cls.data, "TBI", demand_path=path)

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
            self.assertEqual(r["spandrel_bay_map"], "USER_CONFIRMED")
            review = r["nbc105_5_5"]
            self.assertIsNone(review["diagonals_required"])
            self.assertIsNone(review["tau_ve_mpa"])
            self.assertFalse(review["code_accepted"])
            self.assertGreater(review["candidate_asd_mm2"], 0)
            self.assertAlmostEqual(r["ln_m"], 2.0, places=6)
        self.assertEqual(max(r["vu_kN"] for r in self.plan.values()), 1029.)

    def test_one_lintel_builds_and_deflects(self):
        import openseespy.opensees as ops
        r = self.plan["351"]
        ops.wipe(); ops.model("basic", "-ndm", 3, "-ndf", 6)
        keys = ("left_bottom", "left_top", "right_bottom", "right_top", "mid_bottom", "mid_top")
        for k in keys:
            ops.node(r[k], *self.data["nodes"][str(r[k])])
        emap, labels = LB.build_lintel_beam_hinges(ops, self.data, {"351": r})
        self.assertEqual(len(emap["351"]), 9)
        self.assertEqual(labels[emap["351"][2]]["nbc105_5_5"], r["nbc105_5_5"])
        self.assertEqual(sum(1 for v in labels.values() if v["category"] == "LINTEL_RIGID_LINK"), 6)
        self.assertTrue(all(t >= LB.RIGID_LINK_TAG_BASE for t, v in labels.items() if v["category"] == "LINTEL_RIGID_LINK"))
        for k in ("left_bottom", "left_top"):
            ops.fix(r[k], 1, 1, 1, 1, 1, 1)
        # No wall is built here. Move the right jamb as one block, as the pier would.
        ops.equalDOF(r["right_bottom"], r["right_top"], 3)
        for k in ("right_bottom", "right_top"):
            ops.fix(r[k], 1, 1, 0, 1, 1, 1)
        ops.timeSeries("Linear", 1); ops.pattern("Plain", 1, 1)
        for k in ("right_bottom", "right_top"):
            ops.load(r[k], 0, 0, -100.0, 0, 0, 0)
        ops.system("BandGeneral"); ops.numberer("RCM"); ops.constraints("Transformation")
        ops.test("NormDispIncr", 1e-8, 20); ops.algorithm("Newton"); ops.integrator("LoadControl", 1); ops.analysis("Static")
        self.assertEqual(ops.analyze(1), 0)
        w = ops.nodeDisp(r["right_top"], 3)
        self.assertLess(w, 0.0); self.assertGreater(abs(w), 1e-4); self.assertLess(abs(w), 1e-2)
        ops.wipe()

    def test_floor_tie_leaves_guided_beam_with_zero_midspan_moment(self):
        """A rigid floor holding mid_top along the beam axis must not lock the mid-span section rotation.

        Guided beam (L112 mid-span shear hinge, coupling_beam_hinge.beam_shear_stiffness): ends V ln/2, mid-span 0.
        [REF docs/validation/20261221_LINTEL_TBI_MIDSPAN_RESTRAINT_DIAGNOSIS.md]
        """
        import openseespy.opensees as ops
        r = self.plan["351"]
        ax = r["axis"]
        ops.wipe(); ops.model("basic", "-ndm", 3, "-ndf", 6)
        for k in ("left_bottom", "left_top", "right_bottom", "right_top", "mid_bottom", "mid_top"):
            ops.node(r[k], *self.data["nodes"][str(r[k])])
        # Floor as in the assembly: a rigid diaphragm defined before the lintel (fixed master) holds mid_top in plan.
        master = 10 ** 7
        ops.node(master, *self.data["nodes"][str(r["mid_top"])])
        ops.fix(master, 1, 1, 1, 1, 1, 1)
        ops.rigidDiaphragm(3, master, r["mid_top"])
        emap, labels = LB.build_lintel_beam_hinges(ops, self.data, {"351": r})
        tie = [t for t, v in labels.items() if v["category"] == "LINTEL_RIGID_LINK" and r["mid_top"] in v["nodes"]]
        self.assertEqual(len(tie), 1)
        self.assertIn("in-plane moment released", labels[tie[0]]["property"])
        for k in ("left_bottom", "left_top"):
            ops.fix(r[k], 1, 1, 1, 1, 1, 1)
        for k in ("right_bottom", "right_top"):
            ops.fix(r[k], 1, 1, 0, 1, 1, 1)
        ops.equalDOF(r["right_bottom"], r["right_top"], 3)
        ops.fix(r["mid_top"], *[1 if d == 4 - ax else 0 for d in range(6)])   # slab bending: in-plane rotation
        p = 1000.0
        ops.timeSeries("Linear", 1); ops.pattern("Plain", 1, 1)
        ops.load(r["right_top"], 0, 0, p, 0, 0, 0)
        ops.system("BandGeneral"); ops.numberer("RCM"); ops.constraints("Transformation")
        ops.algorithm("Linear"); ops.integrator("LoadControl", 1); ops.analysis("Static")
        self.assertEqual(ops.analyze(1), 0)
        ops.reactions()
        halves = sorted((t for t, v in labels.items() if v["category"] == "LINTEL_BEAM"),
                        key=lambda t: ops.nodeCoord(ops.eleNodes(t)[0])[ax])
        left, right = (ops.eleResponse(t, "localForce") for t in halves)
        moment_end = p * r["ln_m"] / 2
        self.assertAlmostEqual(abs(left[4]), moment_end, delta=1e-3 * moment_end)
        self.assertLess(abs(left[10]), 1e-3 * moment_end)          # mid-span moment, left half
        self.assertLess(abs(right[4]), 1e-3 * moment_end)          # mid-span moment, right half
        self.assertLess(abs(ops.nodeReaction(master, ax + 1)), 1e-3 * p)   # no along-axis force into the floor
        hinge = next(t for t, v in labels.items() if v["category"] == "LINTEL_SHEAR_HINGE")
        self.assertAlmostEqual(abs(ops.eleResponse(hinge, "force")[2]), p, delta=1e-6 * p)
        ops.wipe()

    def test_gui_choice_and_preview(self):
        from components.nonlinear_time_history import runner_and_gui as G
        ch = G.LINTEL_MODEL_CHOICES
        self.assertEqual(LB.env_value_for_choice(ch[0]), "")
        self.assertEqual(LB.env_value_for_choice(ch[1]), "TBI")
        self.assertEqual(LB.env_value_for_choice(ch[2]), "NAISH")
        self.assertEqual(LB.env_value_for_choice(None), "")
        self.assertIn("Nothing is converted", LB.preview_text(ch[0]))
        with self.assertRaisesRegex(ValueError, r"ETABS.*13.*23"):
            LB.preview_text(ch[1], str(DATA))

    def test_historical_model_cannot_consume_storey13_forces(self):
        with self.assertRaisesRegex(ValueError, r"ETABS.*13.*23"):
            LB.lintel_beam_hinge_plan(self.data, "TBI")
        self.assertEqual(len(LB.lintel_beam_hinge_plan(self.data, "TBI", with_demand=False)), 100)

    def test_rigid_links_excluded_from_rayleigh(self):
        from components.nonlinear_time_history import damping_regions as D
        self.assertEqual(D.RIGID_LINK_TAG_BASE, LB.RIGID_LINK_TAG_BASE)
        self.assertLess(LB.RIGID_LINK_TAG_BASE + 10000, LB.TRANSF_TAG_BASE + 10 ** 6)



class RigidLinkSectionTests(unittest.TestCase):
    """Lintel rigid links are sized from the lintel's own gross section.

    [REF docs/validation/20261221_TBI_RIGID_LINK_STIFFNESS.md]
    """

    def test_section_is_factor_times_gross_lintel_section(self):
        s = LB.rigid_link_section(0.6, 1.5, factor=10.0)
        self.assertAlmostEqual(s["area"], 10.0 * 0.6 * 1.5)
        self.assertAlmostEqual(s["iy"], 10.0 * 0.6 * 1.5 ** 3 / 12.0)   # in-plane (local y of the vertical link)
        self.assertAlmostEqual(s["iz"], 10.0 * 1.5 * 0.6 ** 3 / 12.0)   # out-of-plane
        self.assertAlmostEqual(s["j"], s["iy"] + s["iz"])
        self.assertEqual(LB.rigid_link_section(0.6, 1.5), LB.rigid_link_section(0.6, 1.5, LB.RIGID_LINK_SECTION_FACTOR))

    def test_rejects_non_positive_factor(self):
        for bad in (0.0, -1.0, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                LB.rigid_link_section(0.6, 1.5, factor=bad)

    @unittest.skipUnless(DATA.is_file(), "model data JSON not present")
    def test_builder_links_carry_the_scaled_section(self):
        import openseespy.opensees as ops
        data = json.loads(DATA.read_text(encoding="utf-8"))
        r = LB.lintel_beam_hinge_plan(data, "TBI", with_demand=False)["351"]
        ops.wipe(); ops.model("basic", "-ndm", 3, "-ndf", 6)
        for k in ("left_bottom", "left_top", "right_bottom", "right_top", "mid_bottom", "mid_top"):
            ops.node(r[k], *data["nodes"][str(r[k])])
        _, labels = LB.build_lintel_beam_hinges(ops, data, {"351": r})
        links = [v for v in labels.values() if v["category"] == "LINTEL_RIGID_LINK"]
        self.assertEqual(len(links), 6)
        expected = LB.rigid_link_section(r["tw_m"], r["depth_m"])
        jamb = {n for side in ("left", "right") for n in (r[side + "_bottom"], r[side + "_top"])}
        free = [v for v in links if v["section"] != expected]
        self.assertEqual(len(free), 2)      # the upper jamb links must not brace the wall edge
        for v in free:
            self.assertTrue(jamb & set(v["nodes"]))
            self.assertAlmostEqual(v["section"]["area"], expected["area"] * LB.JAMB_LINK_FREE_FACTOR)
            self.assertEqual((v["section"]["iy"], v["section"]["iz"]), (expected["iy"], expected["iz"]))
        ops.wipe()


if __name__ == "__main__":
    unittest.main()
