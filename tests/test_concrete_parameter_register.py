"""Concrete parameter register stays in step with code, literature index and OpenSees behaviour.

[REF L031 Mander et al. 1988; L065 Popovics 1973]
"""
import csv
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _tool():
    spec = importlib.util.spec_from_file_location("conc_reg", ROOT / "tools" / "build_concrete_parameter_register.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class ConcreteParameterRegisterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tool = _tool()
        with (ROOT / "LITERATURE" / "Concrete" / "NONLINEAR_CONCRETE_PARAMETER_REGISTER.csv").open(encoding="utf-8", newline="") as f:
            cls.rows = list(csv.DictReader(f))
        with (ROOT / "LITERATURE" / "MASTER_LITERATURE_INDEX.csv").open(encoding="utf-8-sig", newline="") as f:
            cls.master = {r["ID"] for r in csv.DictReader(f)}

    def test_generated_files_are_current(self):
        csv_text, md_text = self.tool.render()
        self.assertEqual((ROOT / "LITERATURE/Concrete/NONLINEAR_CONCRETE_PARAMETER_REGISTER.csv").read_text(encoding="utf-8"), csv_text)
        self.assertEqual((ROOT / "LITERATURE/Concrete/NONLINEAR_CONCRETE_PARAMETER_REGISTER.md").read_text(encoding="utf-8"), md_text)

    def test_ids_unique_and_every_row_has_basis_sources_and_status(self):
        ids = [r["ID"] for r in self.rows]
        self.assertEqual(len(ids), len(set(ids)))
        for r in self.rows:
            for key in ("Basis_class", "Sources", "What_was_read", "Status"):
                self.assertTrue(r[key].strip(), (r["ID"], key))

    def test_every_l_number_cited_exists_in_master_index(self):
        import re
        for r in self.rows:
            for ref in re.findall(r"\bL0\d\d\b", r["Sources"]):
                self.assertIn(ref, self.master, (r["ID"], ref))

    def test_no_row_claims_validation_or_acceptance(self):
        for r in self.rows:
            for banned in ("EXPERIMENT_VALIDATED", "CODE_ACCEPTED", "ETABS_OPENSEES_MATCHED"):
                self.assertNotIn(banned, r["Status"])

    def test_register_values_match_source_cards(self):
        cover = json.loads((ROOT / "Material_Catalog/Official_Concrete01.json").read_text(encoding="utf-8-sig"))["parameters"]
        self.assertEqual((cover["epsc0"], cover["fpcu_MPa"], cover["epsU"]), (-0.002, 0.0, -0.006))
        c02 = next(r for r in self.rows if r["ID"] == "C02")
        self.assertIn("epsU -0.006", c02["Value_in_code"])
        c13 = next(r for r in self.rows if r["ID"] == "C13")
        self.assertIn("0.417 to 0.491", c13["Value_in_code"])

    def test_installed_concrete04_returns_zero_beyond_crushing_strain(self):
        """The Concrete04 wiki says the envelope continues beyond eps_cu; this build does not."""
        try:
            import openseespy.opensees as ops
        except ImportError:
            self.skipTest("OpenSeesPy not installed")
        ops.wipe()
        ops.uniaxialMaterial("Concrete04", 1, -35.0, -0.002, -0.006, 35000.0)
        ops.testUniaxialMaterial(1)
        ops.setStrain(-0.004)
        self.assertAlmostEqual(ops.getStress(), -28.0, places=6)   # Popovics, r = 2
        ops.setStrain(-0.0065)
        self.assertEqual(ops.getStress(), 0.0)


if __name__ == "__main__":
    unittest.main()
