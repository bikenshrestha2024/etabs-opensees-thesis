"""Regression checks for exact citation category expansion and ordering."""
import csv
import io
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from LITERATURE.tools import audit_source_citations as audit


class CitationCategoryTests(unittest.TestCase):
    def test_category_matching_agrees_with_original(self):
        for path, line in (
            ("notes.md", "damper BRB concreteCM"),
            ("components/modal/solver.py", "reference"),
            ("notes.md", "unclassified"),
            ("notes.md", "REINFORCING STEEL and ground motion"),
            ("notes.md", "wall damping calibration"),
        ):
            with self.subTest(path=path, line=line):
                expected = [c for c, pattern in audit.CATS.items()
                            if re.search(pattern, path + " " + line, flags=re.I)]
                self.assertEqual(audit._line_categories(path, line),
                                 expected or ["OpenSees_Methods"])

    def test_scan_classifies_once_per_cited_line_and_preserves_rows(self):
        # [REF LITERATURE/README.md] Synthetic fixtures are not literature.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            lib = root / "LITERATURE"
            lib.mkdir()
            doi = "10." + "1000/fixture-category"
            (lib / "MASTER_LITERATURE_INDEX.csv").write_text(
                "ID,DOI,Title\nL999," + doi + ",Fixture\n", encoding="utf-8")
            url_a = "https://" + "example.invalid/a"
            url_b = "https://" + "example.invalid/b.pdf"
            private_session = "https://" + "claude.ai/code/session_" + "fixture"
            copy_details = " supplied-paper.pdf " + "a" * 64
            lines = ["brace damping " + doi + " " + url_a + " " + url_a,
                     "plain " + url_b, "no citations here", doi + copy_details,
                     doi + " " + private_session]
            source = root / "notes.md"
            source.write_text("\n".join(lines), encoding="utf-8")
            with patch.object(audit, "ROOT", root), patch.object(audit, "LIB", lib), \
                 patch.object(audit, "tracked", return_value=([source], "fixture")), \
                 patch.object(audit, "_line_categories", wraps=audit._line_categories) as match:
                outputs, manifest = audit.generate()
            self.assertEqual(match.call_count, 4)
            rows = list(csv.reader(io.StringIO(
                outputs["LITERATURE/CODE_CITATION_OCCURRENCES.csv"])))[1:]
            self.assertEqual(rows, [
                ["FVD", "notes.md", "1", "DOI", doi, "L999", "Fixture", lines[0]],
                ["BRB", "notes.md", "1", "DOI", doi, "L999", "Fixture", lines[0]],
                ["FVD", "notes.md", "1", "URL", url_a, "", "", lines[0]],
                ["BRB", "notes.md", "1", "URL", url_a, "", "", lines[0]],
                ["OpenSees_Methods", "notes.md", "2", "URL", url_b, "", "", lines[1]],
                ["OpenSees_Methods", "notes.md", "4", "DOI", doi, "L999", "Fixture",
                 "[Copy metadata omitted]"],
                ["OpenSees_Methods", "notes.md", "5", "DOI", doi, "L999", "Fixture",
                 "[Copy metadata omitted]"],
            ])
            self.assertEqual(manifest["reference_occurrences_with_category_expansion"], 7)
            self.assertEqual(manifest["distinct_reference_strings"], 3)
            self.assertEqual(manifest["unmatched_doi_count"], 0)
            self.assertEqual(manifest["errors"], [])
