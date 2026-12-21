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


class DoiNormalisationTests(unittest.TestCase):
    """Phase 3 DOI catalogue clean-up (2026-12-21)."""

    def _uncatalogued(self, files, register_doi):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            lib = root / "LITERATURE"
            lib.mkdir()
            (lib / "MASTER_LITERATURE_INDEX.csv").write_text(
                "ID,DOI,Title\nL999," + register_doi + ",Fixture\n", encoding="utf-8")
            sources = []
            for rel, text in files.items():
                path = root / rel
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding="utf-8")
                sources.append(path)
            with patch.object(audit, "ROOT", root), patch.object(audit, "LIB", lib), \
                 patch.object(audit, "tracked", return_value=(sources, "fixture")):
                outputs, _ = audit.generate()
        rows = list(csv.DictReader(io.StringIO(outputs["LITERATURE/UNCATALOGUED_DOIS.csv"])))
        return [r["DOI"] for r in rows]

    def test_percent_encoded_doi_matches_plain_register_entry(self):
        self.assertEqual(audit.canonical("10." + "1061/%28ASCE%29ST.1943-541X.0001083"),
                         "10." + "1061/(asce)st.1943-541x.0001083")
        self.assertEqual(self._uncatalogued(
            {"notes.md": "see https://doi.org/10." + "1061/%28ASCE%29ST.1943-541X.0001083"},
            "10." + "1061/(ASCE)ST.1943-541X.0001083"), [])

    def test_placeholder_dois_ignored_only_under_tests(self):
        placeholder = "10." + "1234/paper"
        found = self._uncatalogued({"tests/test_x.py": placeholder,
                                    "notes.md": placeholder}, "10." + "9999/other")
        self.assertEqual(found, [placeholder])

    def test_text_doi_cut_at_angle_bracket_yields_to_encoded_link(self):
        sici = "10." + "1002/1099-1794(200009)9:4"
        line = ("[" + sici + "<295::AID-TAL153>3.0.CO;2-9](https://doi.org/" + sici
                + "%3C295::AID-TAL153%3E3.0.CO;2-9)")
        self.assertEqual(self._uncatalogued({"notes.md": line}, "10." + "9999/other"),
                         [sici.lower() + "<295::aid-tal153>3.0.co;2-9"])

    def test_plain_text_sici_doi_is_read_whole_and_html_breaks_are_not(self):
        sici = "10." + "1002/1099-1794(200009)9:4<295::aid-tal153>3.0.co;2-9"
        self.assertEqual(self._uncatalogued({"notes.md": "| L1 | " + sici + " |"}, "10." + "9999/other"),
                         [sici])
        broken = "10." + "5555/abc<br>next"
        self.assertEqual(self._uncatalogued({"notes.md": broken}, "10." + "9999/other"),
                         ["10." + "5555/abc"])
