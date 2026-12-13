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


@unittest.skipUnless(os.environ.get("RUN_V156_LINK_SWEEP") == "1", "opt-in 3D V156 eigen checks")
def test_rebuilt_v156_link_sensitivity(tmp_path, monkeypatch):
    """Compare axial energy and finite differences on the same rebuilt mass operator.

    [REF docs/source/components/model/lintel_demand_opensees.py.md]
    """
    import math
    import shutil
    from collections import Counter
    from unittest.mock import patch

    import numpy as np
    import openseespy.opensees as ops
    from components.model.assembly import build_complete_model, prepare_complete_export
    from components.model.load_case_purpose import require_seismic_build_report
    from components.shared.eigen_solver import solve_eigen

    # Reassemble from source audits. Never copy old data, generated code or results.
    for stem in ("Complete_Model_Config_V118", "Load_Conversion_Audit", "Source_Model_Metadata_V118",
                 "Element_Connectivity", "Section_Assignment_Audit", "Area_Model_Config_V116",
                 "Area_Section_Assignment_Audit"):
        shutil.copyfile(DATA.parent / f"OpenSees_{stem}.json", tmp_path / f"OpenSees_{stem}.json")
    _, export = prepare_complete_export(tmp_path, runtime_dir=ROOT)
    assert not export["assembly_errors"]
    monkeypatch.setenv("OPENSEES_SUPPORT_CASE", "PHYSICAL_32")
    monkeypatch.setenv("OPENSEES_GRAVITY_PROFILE", "SEISMIC_SOURCE")
    monkeypatch.setenv("OPENSEES_SEISMIC_MASS_POLICY", "SOURCE_DISTRIBUTED")
    original = LB.build_lintel_beam_hinges
    reference = {}
    periods = {}

    def evaluate(name, edge, middle, count):
        links = []

        def build(native, data, plan):
            mid = {row[k] for row in plan.values() for k in ("mid_top", "mid_bottom")}
            ends = {row[k] for row in plan.values()
                    for k in ("left_top", "left_bottom", "right_top", "right_bottom")}
            assert mid.isdisjoint(ends)

            class LinkProbe:
                def __getattr__(self, key):
                    return getattr(native, key)

                def element(self, kind, tag, i, j, *args):
                    if kind == "elasticBeamColumn" and LB.RIGID_LINK_TAG_BASE <= tag < LB.RIGID_LINK_TAG_END:
                        dx, dy, length = np.subtract(native.nodeCoord(j), native.nodeCoord(i))
                        assert abs(dx) + abs(dy) < 1e-8 and length > 0
                        assert len({i, j} & (mid | ends)) == 1
                        at_edge = bool({i, j} & ends)
                        area = args[0] * (edge if at_edge else middle)
                        args = (area, *args[1:])
                        links.append((at_edge, i, j, area * args[1] / length))
                    return native.element(kind, tag, i, j, *args)

            return original(LinkProbe(), data, plan)

        shell = name == "shell"
        monkeypatch.setenv("OPENSEES_LINTEL_BEAM_HINGE", "" if shell else "TBI")
        with patch.object(LB, "build_lintel_beam_hinges", build):
            report = build_complete_model(tmp_path, mode="elastic", preload=False, limit_state="ULS")
        require_seismic_build_report(report)
        assert len(report["gravity_base_support_tags"]) == 32
        assert report["elements"] == (14262 if shell else 14962)
        if not shell:
            assert Counter(link[0] for link in links) == {True: 400, False: 200}
        eigen = solve_eigen(ops, count)
        nodes = sorted(n for n in ops.getNodeTags() if any(ops.nodeMass(n)))
        mass = np.array([ops.nodeMass(n) for n in nodes])
        phi = np.array([[ops.nodeEigenvector(n, k) for n in nodes] for k in range(1, count + 1)])
        weighted = phi * np.sqrt(mass)
        norm2 = np.sum(weighted ** 2, axis=(1, 2))
        weighted /= np.sqrt(norm2)[:, None, None]
        if shell:
            reference.update(nodes=nodes, mass=mass, modes=weighted[:3].copy())
        assert nodes == reference["nodes"]
        np.testing.assert_array_equal(mass, reference["mass"])
        mac = np.sum(reference["modes"] * weighted[:3], axis=(1, 2)) ** 2
        assert np.all(mac > .99), "Check mode identity before comparing periods"
        periods[name] = 2 * np.pi / np.sqrt(eigen[:3])
        print(name, "T1–T3 (s)", periods[name], "MAC", mac)
        if count == 30:
            effective = np.sum(weighted * np.sqrt(mass), axis=1)[:, :2] ** 2
            coverage = effective.sum(axis=0) / mass.sum(axis=0)[:2]
            print(name, "X/Y effective mass fraction", coverage)
            from components.nbc105.clause_07_modal_response_spectrum import MODAL_MASS_THRESHOLD_PERCENT
            assert np.all(coverage >= MODAL_MASS_THRESHOLD_PERCENT / 100)
            props = ops.modalProperties("-return")
            for direction in ("MX", "MY", "RMZ"):
                print(name, direction, "first three ratios (%)", props["partiMassRatios" + direction][:3])
            native = [props["partiMassRatiosCumu" + axis][-1] for axis in ("MX", "MY")]
            np.testing.assert_allclose(coverage * 100, native, rtol=1e-6)
        if name == "TBI":
            # d ln T / d ln A = -1/2 times the pier-link axial energy fraction.
            def axial(k):
                return math.fsum(stiffness * (ops.nodeEigenvector(i, k, 3) - ops.nodeEigenvector(j, k, 3)) ** 2
                                 for at_edge, i, j, stiffness in links if at_edge)
            reference["gradient"] = -.5 * np.array([axial(k) for k in (1, 2, 3)]) / (eigen[:3] * norm2[:3])

    for name, edge, mid in (("shell", 1, 1), ("TBI", 1, 1), ("edge_low", .01, 1), ("mid_low", 1, .01),
                            ("both_low", .01, .01), ("both_4x", 4, 4), ("both_10x", 10, 10),
                            ("minus", .95, 1), ("plus", 1.05, 1)):
        try:
            evaluate(name, edge, mid, 30 if name in ("shell", "TBI") else 3)
        finally:
            ops.wipe()
    finite = np.log(periods["plus"] / periods["minus"]) / math.log(1.05 / .95)
    print("log sensitivities by perturbation and axial energy", finite, reference["gradient"])
    np.testing.assert_allclose(finite, reference["gradient"], rtol=.01)
    assert periods["TBI"][0] < periods["shell"][0] < periods["edge_low"][0]
    assert abs(periods["mid_low"][0] - periods["TBI"][0]) < 1e-5


if __name__ == "__main__":
    unittest.main()
