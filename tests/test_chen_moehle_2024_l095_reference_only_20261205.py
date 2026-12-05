"""L095 Chen and Moehle 2024, ACI Struct. J. 121(2): REFERENCE_ONLY record with the register values pinned to the printed ones.
[REF docs/source/components/validation/reference_library.py.md]
[REF L095 doi:10.14359/51740250 Eqs. 2, 3, Table A1]
The paper's own worked example gives the hand value. No production module consumes these keys, and the test says so on purpose."""
import csv
import io
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from components.sections import verified_source_values as vsv  # noqa: E402


def _index_row():
    text = (ROOT / "LITERATURE" / "MASTER_LITERATURE_INDEX.csv").read_bytes().decode("utf-8-sig")
    rows = list(csv.reader(io.StringIO(text, newline="")))
    return dict(zip(rows[0], next(r for r in rows if r and r[0] == "L095")))


class ChenMoehleReferenceOnly(unittest.TestCase):
    def test_register_values_are_the_printed_ones(self):
        self.assertEqual(vsv.value("chen_moehle2024.be_c1_coeff"), 2.0)
        self.assertAlmostEqual(vsv.value("chen_moehle2024.be_span_fraction"), 1.0 / 3.0, places=15)
        self.assertAlmostEqual(vsv.value("chen_moehle2024.beta_min_nonprestressed"), 1.0 / 3.0, places=15)
        self.assertEqual(vsv.value("chen_moehle2024.beta_min_posttensioned"), 0.5)
        self.assertEqual(vsv.value("chen_moehle2024.be_over_l2_wall"), 0.88)
        self.assertEqual(vsv.value("chen_moehle2024.be_over_l2_column"), 0.40)

    def test_paper_worked_example(self):
        # 2 x 24 in + 348 in / 3 = 164 in
        self.assertAlmostEqual(vsv.chen_moehle2024_effective_width(24.0, 348.0), 164.0, places=9)
        # DOCUMENTED DISCREPANCY: the paper prints the SI form as 4.27 m, but 164 in = 4.166 m and 2 x 0.61 + 8.84 / 3 = 4.167 m
        self.assertAlmostEqual(vsv.chen_moehle2024_effective_width(0.61, 8.84), 4.1667, places=3)
        self.assertAlmostEqual(164.0 * 0.0254, 4.1656, places=3)
        self.assertNotAlmostEqual(vsv.chen_moehle2024_effective_width(0.61, 8.84), 4.27, places=2)

    def test_no_production_module_reads_these_keys(self):
        hits = []
        for path in (ROOT / "components").rglob("*.py"):
            if path.name == "verified_source_values.py":
                continue
            if re.search(r"chen_moehle2024", path.read_text(encoding="utf-8", errors="ignore")):
                hits.append(path.name)
        self.assertEqual(hits, [], "a consumer appeared: update the REFERENCE_ONLY record and this test")

    def test_guide_and_index_state_reference_only(self):
        doc = (ROOT / "docs" / "source" / "components" / "validation" / "reference_library.py.md").read_text(encoding="utf-8")
        self.assertIn("L095 REFERENCE_ONLY", doc)
        self.assertIn("no consumer is invented", doc)
        self.assertIn("REFERENCE_ONLY", _index_row()["Thesis_relevance"])


if __name__ == "__main__":
    unittest.main()
