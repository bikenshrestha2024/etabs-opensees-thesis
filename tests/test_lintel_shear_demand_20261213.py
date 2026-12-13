"""Lintel shear envelope from an ETABS spandrel table (synthetic workbook).

[REF docs/source/tools/lintel_shear_demand_from_etabs.py.md]
"""
import sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import openpyxl
from tools import lintel_shear_demand_from_etabs as m


def make(path):
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "Spandrel Forces"
    ws.append(["TABLE:  Spandrel Forces"])
    ws.append(["Story", "Spandrel", "Output Case", "Case Type", "Step Type", "Step Number", "Location", "P", "V2", "V3", "T", "M2", "M3"])
    ws.append(["", "", "", "", "", None, "", "kN", "kN", "kN", "kN-m", "kN-m", "kN-m"])
    for story, sp, case, ct, loc, v in (("Story1", "S1", "C1", "Combination", "Left", -2000.0), ("Story1", "S1", "C2", "Combination", "Right", 1500.0),
                                        ("Story1", "S1", "EQX", "LinStatic", "Left", 9999.0), ("Story2", "S1", "C1", "Combination", "Left", 500.0)):
        ws.append([story, sp, case, ct, "Max", 1, loc, 0, v, 0, 0, 0, 0])
    wb.save(path)


class T(unittest.TestCase):
    def test_envelope_and_trigger(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "s.xlsx"; make(p)
            env, n = m.read_envelope(p)
            self.assertEqual(n, 3)
            self.assertEqual(env[("Story1", "S1")][0], 2000.0)
            res = m.build(env, fck_mpa=55.8, ln_m=2.0, depth_m=1.5, tw_m=0.6)
            by = {(r["story"], r["spandrel"]): r for r in res["lintels"]}
            self.assertTrue(by[("Story1", "S1")]["diagonals_required"])
            self.assertFalse(by[("Story2", "S1")]["diagonals_required"])
            self.assertAlmostEqual(by[("Story1", "S1")]["vn_nominal_kN"], 2000 / 0.87, delta=0.1)
            self.assertEqual(res["n_above_trigger"], 1)


if __name__ == "__main__":
    unittest.main()
