"""Lintel shear envelope from an ETABS spandrel table (synthetic workbook).

[REF docs/source/tools/lintel_shear_demand_from_etabs.py.md]
"""
import json, sys, tempfile, unittest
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
    def test_extracted_schedule_and_units(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "s.xlsx"
            output = Path(d) / "demand.json"
            make(path)
            self.assertEqual(m.main([str(path), "--out-json", str(output)]), 0)
            result = json.loads(output.read_text())
            self.assertEqual(result["schedule_basis"]["min_bars_per_group"], 4)
            self.assertEqual(result["schedule_basis"]["max_confinement_spacing_mm"], 100)
            self.assertEqual(len(result["source_workbook_sha256"]), 64)
            self.assertIsNone(result["lintels"][0]["tau_ve_mpa"])
            wb = openpyxl.load_workbook(path)
            wb.active["I3"] = "N"
            wb.save(path)
            wb.close()
            with self.assertRaisesRegex(ValueError, "kN"):
                m.read_envelope(path)

    def test_envelope_and_trigger(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "s.xlsx"; make(p)
            env, n = m.read_envelope(p)
            self.assertEqual(n, 3)
            self.assertEqual(env[("Story1", "S1")][0], 2000.0)
            res = m.build(env, fck_mpa=55.8, ln_m=2.0, depth_m=1.5, tw_m=0.6)
            by = {(r["story"], r["spandrel"]): r for r in res["lintels"]}
            self.assertIsNone(by[("Story1", "S1")]["diagonals_required"])
            self.assertIsNone(by[("Story2", "S1")]["tau_ve_mpa"])
            self.assertAlmostEqual(by[("Story1", "S1")]["vn_nominal_kN"], 2000 / 0.87, delta=0.1)
            self.assertIsNone(res["n_above_trigger"])
            self.assertEqual(res["n_combination_above_threshold"], 1)


if __name__ == "__main__":
    unittest.main()


def test_published_storey13_screens_use_proposed_bars_only():
    path = ROOT / "engineering/model_candidates/lintel_shear_demand_etabs_storey13_case.json"
    report = json.loads(path.read_bytes())
    assert report["n_above_trigger"] is None
    assert report["schedule_basis"]["design_confinement_spacing_mm"] == 100
    assert len(report["lintels"]) == 100
    for row in report["lintels"]:
        assert row["tau_ve_mpa"] is row["diagonals_required"] is None
        assert row["proposed_shear_resistance_kN"] >= row["vu_kN"]
        assert row["installed_shear_resistance_kN"] is None
