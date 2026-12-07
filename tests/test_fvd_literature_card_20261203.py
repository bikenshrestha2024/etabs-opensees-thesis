"""Opt-in FVD literature card: one source, transferred not calibrated. [REF L058]"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from components.sections import devices  # noqa: E402


class Card(unittest.TestCase):
    def test_saxena_card(self):
        c = devices.fvd_card_from_literature()
        self.assertEqual((c["K"], c["Cd"], c["alpha"]), (50000.0, 8000000.0, 1.0))
        self.assertEqual(c["status"], "TRANSFERRED_NOT_CALIBRATED")

    def test_other_sources_refused(self):
        with self.assertRaises(ValueError):
            devices.fvd_card_from_literature("korkmaz2026")

    def test_ozkaya_link_card_is_one_reference_assembly(self):
        c = devices.fvd_card_from_literature("ozkaya2026")
        self.assertEqual((c["K"], c["Cd"], c["alpha"]), (525378.0, 2639.0, 0.4))
        self.assertTrue(c["reference_only"])
        self.assertEqual(c["source_provenance"]["groups"][0]["parameters"], ["K", "Cd", "alpha"])

    def test_defaults_unchanged(self):
        class Ops:
            def uniaxialMaterial(self, *a): pass
        with self.assertRaises(TypeError):
            devices.define_fvd_material(Ops(), material_tag=1)   # still no implicit K, Cd, alpha


if __name__ == "__main__":
    unittest.main()
