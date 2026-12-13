"""Chopra and McKenna 2016, Earthquake Eng. Struct. Dyn. 45(2), 193-211 (L035): the paper is registered as a qualitative record only.
[REF docs/source/components/validation/reference_library.py.md]
[REF L035 doi:10.1002/eqe.2622 Sections 4-8 and 11]
The test checks that no numeric value was registered for it, that the citation and the guide record exist, and that the index row carries the complete-read note.
No model default is changed and no NLTHA or native acceptance is implied."""
import csv
import io
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from components.sections import verified_source_values as vsv  # noqa: E402
from components.validation import reference_library as lib  # noqa: E402


def _index_row():
    text = (ROOT / "LITERATURE" / "MASTER_LITERATURE_INDEX.csv").read_bytes().decode("utf-8-sig")
    rows = list(csv.reader(io.StringIO(text, newline="")))
    return dict(zip(rows[0], next(r for r in rows if r and r[0] == "L035")))


class QualitativeOnly(unittest.TestCase):
    def test_no_register_key_comes_from_this_paper(self):
        self.assertEqual([k for k in vsv.keys() if vsv.get(k).source == "L035"], [])
        self.assertEqual([k for k in vsv.keys() if "chopra" in k.lower() or "mckenna" in k.lower()], [])

    def test_citation_with_a_limit_is_kept_in_the_reference_library(self):
        entries = [e for group in lib.REFERENCE_CATEGORIES.values() for e in group]
        hit = [e for e in entries if e.get("id") == "Chopra-McKenna-2016-Rayleigh"]
        self.assertEqual(len(hit), 1)
        self.assertEqual(hit[0]["url"], "https://doi.org/10.1002/eqe.2622")
        self.assertIn("double-counting", hit[0]["limit"])

    def test_guide_record_states_the_qualitative_findings_and_the_limits(self):
        doc = (ROOT / "docs" / "source" / "components" / "validation" / "reference_library.py.md").read_text(encoding="utf-8")
        self.assertIn("L035 complete read", doc)
        for phrase in ("spurious damping forces", "superposition of modal damping matrices", "tangent stiffness", "distributed-plasticity",
                       "no numeric value is registered", "does not set any damping value"):
            self.assertIn(phrase, doc, phrase)

    def test_index_row_records_the_complete_read(self):
        row = _index_row()
        note = row["PDF_inventory"]
        self.assertIn("READ_IN_FULL 2026-12-04", note)
        self.assertIn("all 19 pages", note)
        self.assertIn("QUALITATIVE_ONLY", note)
        self.assertNotRegex(note, r"(?i)\b[0-9a-f]{12,64}\b|\.pdf\b")
        self.assertEqual(row["DOI"], "10.1002/eqe.2622")


if __name__ == "__main__":
    unittest.main()
