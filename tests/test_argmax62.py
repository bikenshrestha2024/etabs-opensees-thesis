"""[REF docs/source/tests/test_argmax62.py.md]
Synthetic column argmax regression checks. No run folders or solvers."""

from pathlib import Path
import runpy
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch


def _module(path):
    # The command-line reports alter sys.path. Stub unused numerical dependencies.
    with patch.object(sys, "path", sys.path.copy()), patch.dict(
        sys.modules, {"brace_test": SimpleNamespace(), "numpy": SimpleNamespace()}
    ):
        return SimpleNamespace(**runpy.run_path(str(Path("docs/validation") / path)))


class ColumnLocations(unittest.TestCase):
    """[REF docs/source/tests/test_argmax62.py.md]"""

    def setUp(self):
        self.reader = _module("20261231_NONLINEAR_STRENGTH/review_runs.py")

    def test_distinct_locations_for_explicit_criterion_metadata(self):
        report = {
            "demo": dict(
                design_use=".88",
                design_use_column="A",
                design_use_storey="1",
                M45_confined_use=".9375",
                M45_confined_use_column="B",
                M45_confined_use_storey="4",
                axial_use=".99",
                axial_use_column="C",
                axial_use_storey="10",
            )
        }
        found = dict(job="demo", name="Demo", rows=[])
        for field, ratio, member, storey in [
            ("design_use", 0.88, "A", "1"),
            ("M45_confined_use", 0.9375, "B", "4"),
            ("axial_use", 0.99, "C", "10"),
        ]:
            result = self.reader.top(found, field, report)
            self.assertEqual(
                (result["use"], result["member"], result["storey"]),
                (ratio, member, storey),
            )
            (line,) = self.reader.table_of([found], [("Columns", field, field)], report)
            self.assertEqual((line["place"], line["storey"]), (member, storey))

    def test_historical_ratios_do_not_borrow_the_confined_location(self):
        legacy = {
            "old": dict(
                axial_use="0.8",
                design_use="0.98",
                M45_confined_use="0.75",
                storey="7",
                column="unrelated",
                M45_confined_use_storey="8",
                M45_confined_use_column="other",
            )
        }
        found = dict(job="old", name="Old", rows=[])
        for check, ratio in (("axial_use", 0.8), ("design_use", 0.98)):
            result = self.reader.top(found, check, legacy)
            self.assertEqual(result["use"], ratio)
            self.assertEqual((result["member"], result["storey"]), ("", ""))
            (line,) = self.reader.table_of([found], [("Columns", check, check)], legacy)
            self.assertEqual((line["place"], line["storey"]), ("", ""))

    def test_noncolumn_location_is_unchanged(self):
        row = dict(check="beam", use=0.89, member="beam-1", storey="3")
        self.assertIs(
            self.reader.top(dict(job="old", rows=[row]), "beam", {"old": {}}), row
        )


if __name__ == "__main__":
    unittest.main()
