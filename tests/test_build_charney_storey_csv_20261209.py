import csv, tempfile, unittest
from pathlib import Path
from openpyxl import Workbook
from tools import build_charney_storey_csv as tool, charney_pdelta_damping_sensitivity as sens

STORIES = ["Story3", "Story2", "Story1"]


def workbook(path, p=(-1000.0, -2100.0, -3300.0), k=(5e5, 6e5, 7e5), kunit="kN/m"):
    wb = Workbook(); ws = wb.active; ws.title = "Story Stiffness"
    ws.append(["TABLE:  Story Stiffness"])
    ws.append(["Story", "Output Case", "Case Type", "Step Type", "Step Number", "Shear X", "Drift X", "Stiff X", "Shear Y", "Drift Y", "Stiff Y"])
    ws.append([None, None, None, None, None, "kN", "mm", kunit, "kN", "mm", "kN/m"])
    for s, v in zip(STORIES, k): ws.append([s, "EQX", "LinStatic", None, None, 1, 1, v, 1, 1, v])
    f = wb.create_sheet("Story Forces")
    f.append(["TABLE:  Story Forces"])
    f.append(["Story", "Output Case", "Case Type", "Step Type", "Step Number", "Location", "P", "VX", "VY", "T", "MX", "MY"])
    f.append([None] * 6 + ["kN", "kN", "kN", "kN-m", "kN-m", "kN-m"])
    for s, v in zip(STORIES, p):
        f.append([s, "G", "Combination", None, None, "Top", v + 50, 0, 0, 0, 0, 0])
        f.append([s, "G", "Combination", None, None, "Bottom", v, 0, 0, 0, 0, 0])
    wb.save(path)


def heights(path):
    with open(path, "w", newline="") as h:
        w = csv.writer(h); w.writerow(["story_name", "height_m", "elevation_m"])
        for s, e in zip(STORIES, (9.0, 6.0, 3.0)): w.writerow([s, 3.0, e])


class BuildStoreyCsvTests(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory(); self.d = Path(self.t.name)
        self.wb = self.d / "a.xlsx"; self.h = self.d / "h.csv"; heights(self.h)

    def tearDown(self):
        self.t.cleanup()

    def test_weights_are_differences_and_order_top_first(self):
        workbook(self.wb)
        rows, prov = tool.build(self.wb, self.h, "EQX", "G")
        self.assertEqual([r[0] for r in rows], STORIES)
        self.assertEqual([round(r[2], 6) for r in rows], [1000.0, 1100.0, 1200.0])
        self.assertAlmostEqual(prov["total_weight_kN"], 3300.0)
        self.assertEqual(prov["axial_force_sign"], "compression negative")

    def test_output_feeds_sensitivity_tool(self):
        workbook(self.wb)
        out = self.d / "s.csv"
        self.assertEqual(tool.main([str(self.wb), "--heights", str(self.h), "--stiffness-case", "EQX", "--gravity-case", "G", "--out", str(out)]), 0)
        self.assertTrue(out.with_suffix(".provenance.json").exists())
        names, h, w, k = sens.read_storeys(out)
        r = sens.analyse(h, w, k, modes=(1, 3))
        self.assertEqual(r["storeys"], 3)

    def test_no_write_without_out(self):
        workbook(self.wb)
        tool.main([str(self.wb), "--heights", str(self.h), "--stiffness-case", "EQX", "--gravity-case", "G"])
        self.assertEqual(list(self.d.glob("*.csv")), [self.h])

    def test_wrong_unit_rejected(self):
        workbook(self.wb, kunit="N/m")
        with self.assertRaises(ValueError):
            tool.build(self.wb, self.h, "EQX", "G")

    def test_non_monotonic_axial_rejected(self):
        workbook(self.wb, p=(-1000.0, -900.0, -3300.0))
        with self.assertRaises(ValueError):
            tool.build(self.wb, self.h, "EQX", "G")

    def test_missing_case_and_mixed_sign_rejected(self):
        workbook(self.wb)
        with self.assertRaises(ValueError):
            tool.build(self.wb, self.h, "NOPE", "G")
        workbook(self.wb, p=(-1000.0, 2100.0, -3300.0))
        with self.assertRaises(ValueError):
            tool.build(self.wb, self.h, "EQX", "G")

    def test_bad_heights_rejected(self):
        workbook(self.wb)
        self.h.write_text("story,height_m,elevation_m\nStory3,-3,9\n")
        with self.assertRaises(ValueError):
            tool.build(self.wb, self.h, "EQX", "G")


if __name__ == "__main__":
    unittest.main()
