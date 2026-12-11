"""[REF docs/source/components/ui/opensees_studio_fvd.py.md]"""
import json, shutil, tempfile, unittest
from pathlib import Path
from components.ui import opensees_studio_fvd as f

ROOT = Path(__file__).resolve().parents[1]
LOT = ROOT / "engineering/proposals/fvd_tan2014_lot2_storey3_runperiod_SIGNED_TESTRUN/lot2_fvd_runperiod_SIGNED_TESTRUN_ONLY.json"


def _payload(ids):
    return {"frames": [{"object": str(i), "category": "BRACE", "nodes": [1, 2]} for i in ids]
            + [{"object": "7", "category": "COLUMN", "nodes": [1, 2]}]}


class StudioFvd(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_no_file_is_empty(self):
        self.assertEqual(f.load_fvd_overrides(self.tmp), {})

    def test_signed_lot_loads_and_checks(self):
        shutil.copy(LOT, self.tmp / f.OVERRIDES_FILE)
        ov = f.load_fvd_overrides(self.tmp)
        self.assertEqual(len(ov), 20)
        report = f.check_fvd_integration(_payload(ov), ov)
        self.assertTrue(report["ok"], report["problems"])
        block = f.describe_fvd({"object": "1370"}, ov)
        self.assertEqual(block["alpha"], 1.0)
        self.assertTrue(block["weight_reviewed"])
        self.assertIsNone(f.describe_fvd({"object": "7"}, ov))

    def test_problems_are_reported(self):
        shutil.copy(LOT, self.tmp / f.OVERRIDES_FILE)
        ov = f.load_fvd_overrides(self.tmp)
        r = f.check_fvd_integration(_payload([]), ov)
        self.assertFalse(r["ok"])
        ov["1370"]["Cd"] = -1
        ov["1371"]["alpha"] = 1.4
        ov["1372"]["weight_reviewed"] = False
        r = f.check_fvd_integration(_payload(ov), ov)
        text = " ".join(r["problems"])
        self.assertIn("Cd", text); self.assertIn("above the literature bracket", text); self.assertIn("weight_reviewed", text)


if __name__ == "__main__":
    unittest.main()
