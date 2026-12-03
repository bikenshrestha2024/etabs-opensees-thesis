"""Steel brace options from L053/L089 (Uriz & Mahin) and L090 (Karamanci & Lignos).

Native checks: the Uriz fibre brace buckles in compression below tension yield, and yields in
tension. Not engineering acceptance. [REF components/sections/steel_brace_models.py]
"""
import math
import unittest

from components.sections import steel_brace_models as sbm
from components.sections import verified_source_values as vsv


class SourceValueTests(unittest.TestCase):
    def test_uriz_recommendations_match_the_paper(self):
        d = sbm.discretisation()
        self.assertEqual((d["n_elements"], d["integration_points"], d["flange_layers_each"]), (2, 3, 5))
        self.assertAlmostEqual(d["camber_ratio"], 0.0005)
        self.assertEqual(sbm.discretisation(asymmetric_buckling=True)["n_elements"], 4)
        self.assertFalse(d["captures_local_buckling"] or d["captures_fracture"])

    def test_discretisation_rejects_out_of_range(self):
        for kw in ({"camber_ratio": 0.0002}, {"camber_ratio": 0.002}, {"total_layers": 9}, {"total_layers": 16}):
            with self.assertRaises(ValueError):
                sbm.discretisation(**kw)

    def test_fatigue_matches_hand_calculation(self):
        e0 = 0.291 * 60 ** -0.484 * 12 ** -0.613 * (200000 / 345) ** 0.303
        got = sbm.fatigue_parameters(60, 12, 345, 200000)
        self.assertAlmostEqual(got["E0"], e0, places=12)
        self.assertEqual(got["m"], -0.3)

    def test_fatigue_refuses_outside_domain_unless_allowed(self):
        for args in ((100, 12, 345), (60, 40, 345), (60, 12, 600)):
            with self.assertRaises(ValueError):
                sbm.fatigue_parameters(*args, 200000)
        r = sbm.fatigue_parameters(100, 12, 345, 200000, allow_outside_domain=True)
        self.assertTrue(r["outside_domain"])

    def test_options_never_mix_material_sets(self):
        mp = sbm.menegotto_pinto_parameters()
        s2 = sbm.steel02_parameters(345, 200000)
        self.assertEqual((mp["R0"], mp["cR2"]), (22.0, 0.25))
        self.assertEqual((s2["R0"], s2["cR2"]), (20.0, 0.15))
        self.assertNotEqual(mp["source"], s2["source"])
        self.assertTrue(vsv.get("karamanci2014.mp.R0").source == "L090")
        self.assertTrue(vsv.get("uriz2008.brace.camber_min").source == "L053")


class NativeBraceTests(unittest.TestCase):
    """Pin-ended HSS 100x100x5, L = 4 m, Fy 345 MPa, E 200 GPa (a test member, not a building brace)."""

    H = B = 0.1
    T = 0.005
    L = 4.0

    @classmethod
    def setUpClass(cls):
        try:
            import openseespy.opensees as ops
        except Exception as exc:  # pragma: no cover
            raise unittest.SkipTest(f"openseespy unavailable: {exc}")
        cls.ops = ops

    def _run(self, camber, targets):
        """Return [(axial displacement, axial force at node j)] along the displacement path (kN, m)."""
        ops = self.ops
        ops.wipe()
        ops.model("basic", "-ndm", 2, "-ndf", 3)
        ops.node(1, 0.0, 0.0)
        ops.node(2, self.L, 0.0)
        ops.fix(1, 1, 1, 0)
        ops.fix(2, 0, 1, 0)
        ops.geomTransf("Corotational", 1)
        info = sbm.define_uriz_fiber_brace(
            ops, node_i=1, node_j=2, element_tag_start=1, section_tag=1, material_tag=1, transf_tag=1,
            depth_m=self.H, width_m=self.B, wall_m=self.T, fy_mpa=345.0, e_mpa=200000.0,
            camber_ratio=camber, mid_node_tags=[3])
        ops.timeSeries("Linear", 1)
        ops.pattern("Plain", 1, 1)
        ops.load(2, 1.0, 0.0, 0.0)
        ops.constraints("Transformation")
        ops.numberer("RCM")
        ops.system("BandGeneral")
        ops.test("NormDispIncr", 1e-8, 100)
        ops.algorithm("Newton")
        path, disp = [], 0.0
        for target in targets:
            step = 2e-4 * (1 if target > disp else -1)
            ops.integrator("DisplacementControl", 2, 1, step)
            ops.analysis("Static")
            for _ in range(int(round(abs(target - disp) / 2e-4))):
                self.assertEqual(ops.analyze(1), 0, "analysis failed")
                path.append((ops.nodeDisp(2, 1), ops.eleForce(2)[0]))
            disp = target
        return info, path

    @property
    def area(self):
        return self.H * self.B - (self.H - 2 * self.T) * (self.B - 2 * self.T)

    def test_buckles_in_compression_and_yields_in_tension(self):
        info, path = self._run(0.0005, [-0.02, 0.02])
        self.assertEqual(len(info["elements"]), 2)
        py = 345e3 * self.area
        # element end-j force is positive while the brace is shortened (compression) in this model
        peak_compression = max(f for _, f in path)
        peak_tension = -min(f for _, f in path)
        inertia = (self.H ** 4 - (self.H - 2 * self.T) ** 4) / 12.0
        euler = math.pi ** 2 * 200e6 * inertia / self.L ** 2
        self.assertGreater(peak_compression, 0.5 * euler)
        # two elements with a 0.05 percent camber gave 1.08 x Euler here; allow 15 percent
        self.assertLess(peak_compression, 1.15 * euler)
        self.assertLess(peak_compression, 0.8 * py)      # well below the squash load
        self.assertGreater(peak_tension, 0.98 * py)      # yields in tension
        self.assertLess(peak_tension, 1.08 * py)

    def test_post_buckling_strength_degrades(self):
        _, path = self._run(0.0005, [-0.02])
        forces = [f for _, f in path]
        peak = max(forces)
        self.assertLess(forces[-1], 0.7 * peak)


class PurityLedgerTests(unittest.TestCase):
    def test_brace_option_is_named_in_the_ledger(self):
        from components.nonlinear_time_history import source_purity as sp
        base = sp.assess("PEER_2015_12_SINGLE_SOURCE")
        row = [r for r in base["components"] if r["component"].startswith("brace")] if "components" in base else None
        self.assertIsNotNone(row)
        for opt in sbm.OPTIONS:
            led = sp.assess("PEER_2015_12_SINGLE_SOURCE", brace_option=opt)
            r = [x for x in led["components"] if x["component"].startswith("brace")][0]
            self.assertEqual(len(r["sources"]), 1)
            self.assertIn("L053" if opt == sbm.URIZ else "L090", r["sources"][0])
            self.assertFalse(r["mixed"])
        with self.assertRaises(ValueError):
            sp.assess("PEER_2015_12_SINGLE_SOURCE", brace_option="MIXED")


if __name__ == "__main__":
    unittest.main()
