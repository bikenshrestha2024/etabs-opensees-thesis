"""L043 Kolozvari, Orakcal and Wallace 2018 (Tables 1-2): specimen accessor reads the register; transcription control by recomputing N/(Ag f'c).
[REF docs/source/components/sections/kolozvari_validation_specimens.py.md]
[REF L043 doi:10.1016/j.compstruc.2017.10.010 Tables 1 and 2]
Expected numbers are the printed table entries (checked on the page image) and hand arithmetic. Validation data only; no model default changes."""
import math
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from components.sections import kolozvari_validation_specimens as kv  # noqa: E402
from components.sections import verified_source_values as vsv  # noqa: E402


class Kolozvari2018(unittest.TestCase):
    def test_printed_rows(self):
        rw2 = kv.kolozvari2018_specimen("RW2")
        self.assertEqual((rw2["L_mm"], rw2["H_mm"], rw2["t_mm"], rw2["fc_mpa"], rw2["fy_mpa"], rw2["N_kN"]), (1219.0, 3658.0, 102.0, 42.81, 430.0, 381.6))
        self.assertEqual((rw2["rho_h"], rw2["rho_v"], rw2["kind"]), (0.0033, 0.0293, "wall"))
        a15 = kv.kolozvari2018_specimen("RW_A15_P10_S78")
        self.assertEqual((a15["H_mm"], a15["t_mm"], a15["fc_mpa"], a15["N_kN"], a15["rho_v"]), (1829.0, 152.0, 55.78, 663.2, 0.0711))
        col2 = kv.kolozvari2018_specimen("col2")
        self.assertEqual((col2["kind"], col2["L_mm"], col2["H_mm"], col2["rho_h"]), ("column", 457.0, 2946.0, 0.0007))
        self.assertNotIn("t_mm", col2)
        self.assertEqual(kv.kolozvari2018_specimen("B8")["t_mm"], 102.0)      # web thickness

    def test_shear_span_ratio_matches_the_printed_H_over_L(self):
        for name, hl in (("RW2", 3.00), ("RW_A20_P10_S63", 2.00), ("RW_A15_P10_S78", 1.50), ("B8", 2.34)):
            sp = kv.kolozvari2018_specimen(name)
            self.assertAlmostEqual(sp["H_mm"] / sp["L_mm"], hl, delta=0.01, msg=name)

    def test_axial_ratio_recomputed(self):
        # RW2: 381.6e3 / (1219 x 102 x 42.81) = 0.0717 against printed 0.072
        self.assertAlmostEqual(kv.kolozvari2018_axial_ratio_check("RW2")["recomputed"], 381600.0 / (1219.0 * 102.0 * 42.81), places=12)
        for name in ("RW2", "RW_A20_P10_S63", "RW_A15_P10_S78", "col2"):
            self.assertLess(abs(kv.kolozvari2018_axial_ratio_check(name)["relative_difference"]), 0.01, name)

    def test_documented_discrepancy_for_the_circular_column(self):
        # Table 1 prints phi 635 mm together with phi 24 in (= 609.6 mm); neither reproduces the printed 0.070
        r = kv.kolozvari2018_axial_ratio_check("col1")
        self.assertAlmostEqual(r["recomputed"], 592000.0 / (math.pi / 4.0 * 635.0 ** 2 * 25.78), places=12)
        self.assertGreater(r["relative_difference"], 0.03)
        r610 = 592000.0 / (math.pi / 4.0 * 609.6 ** 2 * 25.78)
        self.assertGreater(r610 / 0.070 - 1.0, 0.10)

    def test_refusals_and_key_reads(self):
        with self.assertRaises(ValueError):
            kv.kolozvari2018_specimen("RW3")
        with self.assertRaises(ValueError):
            kv.kolozvari2018_axial_ratio_check("B8")
        seen = []
        real = vsv.get
        with mock.patch.object(vsv, "get", lambda k: (seen.append(k), real(k))[1]):
            for name in kv.SPECIMENS_2018:
                kv.kolozvari2018_specimen(name)
        self.assertEqual(sorted(set(seen)), sorted(vsv.keys("kolozvari2018.")))


if __name__ == "__main__":
    unittest.main()
