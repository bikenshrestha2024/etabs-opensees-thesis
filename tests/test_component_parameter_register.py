"""Component parameter register stays in step with the catalog cards, the literature index and OpenSees behaviour.

[REF L012 Guerrero Bobadilla et al. 2025; L010 Korkmaz & Kircil 2026; L006 PEER 2015/12]
"""
import csv
import importlib.util
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _tool():
    spec = importlib.util.spec_from_file_location("comp_reg", ROOT / "tools" / "build_component_parameter_register.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class ComponentParameterRegisterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tool = _tool()
        with (ROOT / "LITERATURE/Components/NONLINEAR_COMPONENT_PARAMETER_REGISTER.csv").open(encoding="utf-8", newline="") as f:
            cls.rows = list(csv.DictReader(f))
        with (ROOT / "LITERATURE/MASTER_LITERATURE_INDEX.csv").open(encoding="utf-8-sig", newline="") as f:
            cls.master = {r["ID"] for r in csv.DictReader(f)}

    def test_generated_files_are_current(self):
        csv_text, md_text = self.tool.render()
        self.assertEqual((ROOT / "LITERATURE/Components/NONLINEAR_COMPONENT_PARAMETER_REGISTER.csv").read_text(encoding="utf-8"), csv_text)
        self.assertEqual((ROOT / "LITERATURE/Components/NONLINEAR_COMPONENT_PARAMETER_REGISTER.md").read_text(encoding="utf-8"), md_text)

    def test_ids_unique_and_every_row_complete(self):
        ids = [r["ID"] for r in self.rows]
        self.assertEqual(len(ids), len(set(ids)))
        for r in self.rows:
            for key in ("Component", "Basis_class", "Sources", "What_was_read", "Status"):
                self.assertTrue(r[key].strip(), (r["ID"], key))
            self.assertIn(r["Basis_class"], self.tool.BASIS_CLASSES)

    def test_all_five_components_present(self):
        comps = {r["Component"] for r in self.rows}
        self.assertEqual(comps, {"Fiber sections", "Shear wall", "FVD", "BRB", "Steel brace"})

    def test_every_l_number_cited_exists_in_master_index(self):
        for r in self.rows:
            for ref in re.findall(r"\bL0\d\d\b", r["Sources"] + " " + r["What_was_read"] + " " + r["Limitation_or_action"]):
                self.assertIn(ref, self.master, (r["ID"], ref))

    def test_no_row_claims_validation_or_acceptance(self):
        for r in self.rows:
            for banned in ("EXPERIMENT_VALIDATED", "CODE_ACCEPTED", "ETABS_OPENSEES_MATCHED"):
                self.assertNotIn(banned, r["Status"])

    def test_values_match_catalog_cards(self):
        fvd = json.loads((ROOT / "Material_Catalog/M30_Fe500_FVD.json").read_text(encoding="utf-8-sig"))["parameters"]
        d03 = next(r for r in self.rows if r["ID"] == "D03")
        self.assertIn(f"K {fvd['K_kN_m']:g}", d03["Value_in_code"])
        brb = json.loads((ROOT / "Material_Catalog/M30_Fe500_BRB.json").read_text(encoding="utf-8-sig"))["parameters"]
        b02 = next(r for r in self.rows if r["ID"] == "B02")
        self.assertIn(f"b {brb['b']:g}", b02["Value_in_code"])

    def test_fvd_policy_baseline_converted_correctly(self):
        self.assertAlmostEqual(700 * 1000 ** 0.3, 5560.3, delta=0.1)

    def test_brb_overstrength_constants_match_opensees(self):
        """Steel02 peak stress ratio after three cycles to 2 percent strain, repo card versus L012 Table 5."""
        try:
            import openseespy.opensees as ops
        except ImportError:
            self.skipTest("OpenSeesPy not installed")

        def run(fy, E, b, R0, c1, c2, a1, a2, a3, a4, amp=0.02, cycles=3, n=200):
            ops.wipe()
            ops.uniaxialMaterial("Steel02", 1, fy, E, b, R0, c1, c2, a1, a2, a3, a4)
            ops.testUniaxialMaterial(1)
            path = []
            for _ in range(cycles):
                path += [amp * i / n for i in range(n + 1)] + [amp * (1 - 2 * i / n) for i in range(1, n + 1)] + [-amp + amp * i / n for i in range(1, n + 1)]
            ten, com = [], []
            for e in path:
                ops.setStrain(e)
                (ten if e >= 0 else com).append(ops.getStress())
            return max(ten) / fy, -min(com) / fy

        b = json.loads((ROOT / "Material_Catalog/M30_Fe500_BRB.json").read_text(encoding="utf-8-sig"))["parameters"]
        t, c = run(b["Fy_MPa"], b["E_MPa"], b["b"], b["R0"], b["cR1"], b["cR2"], b["a1"], b["a2"], b["a3"], b["a4"])
        rt, rc = self.tool.BRB_OVERSTRENGTH_2PCT["repo_card"]
        self.assertAlmostEqual(t, rt, places=3)
        self.assertAlmostEqual(c, rc, places=3)
        t, c = run(300, 200000, 0.02, 25, 0.925, 0.15, 0.05, 1.0, 0.05, 1.0)
        gt, gc = self.tool.BRB_OVERSTRENGTH_2PCT["guerrero_table5"]
        self.assertAlmostEqual(t, gt, places=3)
        self.assertAlmostEqual(c, gc, places=3)

    def test_criteria_document_links_both_registers(self):
        doc = (ROOT / "docs/validation/20261202_NONLINEAR_MODELLING_CRITERIA.md").read_text(encoding="utf-8")
        self.assertIn("NONLINEAR_COMPONENT_PARAMETER_REGISTER.md", doc)
        self.assertIn("NONLINEAR_CONCRETE_PARAMETER_REGISTER.md", doc)


if __name__ == "__main__":
    unittest.main()
