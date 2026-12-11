import csv
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class RemainingLiteratureListTests(unittest.TestCase):
    def test_list_is_current_and_has_no_title_mismatch(self):
        from tools import build_remaining_literature_list as b
        rows = list(csv.DictReader((ROOT / "LITERATURE" / "REMAINING_VERIFICATION_LIST.csv").open(encoding="utf-8")))
        self.assertTrue(rows)
        self.assertFalse([r["ID"] for r in rows if r["DOI_check"].startswith("TITLE_DIFFERS")])
        index = list(csv.DictReader(b.INDEX.open(encoding="utf-8", newline="")))
        self.assertEqual({r["ID"] for r in b.pending_sources(index)}, {r["ID"] for r in rows})

    def test_pending_list_uses_canonical_entry_for_alias(self):
        from tools import build_remaining_literature_list as b

        fields = {"Thesis_relevance": "", "Journal_or_report": "", "PDF_access_and_license": ""}
        canonical = dict(fields, ID="L078", PDF_inventory="Full review pending.")
        alias = dict(fields, ID="L104", PDF_inventory="Alias of L078")
        unresolved = dict(fields, ID="L105", PDF_inventory="Alias of L999")

        self.assertEqual(list(b.pending_sources([alias, canonical, unresolved])),
                         [canonical, unresolved])

    def test_full_read_access_notes_and_partial_scope(self):
        from tools import build_remaining_literature_list as b

        def row(relevance="", access=""):
            return dict(Thesis_relevance=relevance, PDF_inventory="",
                        Journal_or_report="", PDF_access_and_license=access)

        self.assertTrue(b.is_read(row(access="private upload; full text read 2026-12-02")))
        self.assertTrue(b.is_read(row(access="read in full text 2026-12-02; rights unknown")))
        self.assertFalse(b.is_read(row(access="not read in full")))
        self.assertFalse(b.is_read(row(access="publisher HTML reviewed; no PDF copied")))
        self.assertFalse(b.is_read(row("PRIMARY_READ_SCOPE_AND_CONCLUSIONS")))
        self.assertFalse(b.is_read(row("PRIMARY_READ_PARTIAL")))
        self.assertFalse(b.is_read(row("PRIMARY_READ", "read 2026-12-02 for Eq. 2")))
        self.assertTrue(b.is_read(row("PRIMARY_READ")))

    def test_reading_evidence_does_not_promote_negation_or_table_locator(self):
        from tools import build_remaining_literature_list as b

        def row(**kwargs):
            return dict({"Thesis_relevance": "", "PDF_inventory": "",
                         "Journal_or_report": "", "PDF_access_and_license": ""},
                        **kwargs)

        for field in ("Thesis_relevance", "PDF_inventory", "Journal_or_report",
                      "PDF_access_and_license"):
            for wording in ("not read in full", "never full text read",
                            "not yet read in full", "not re-read in full",
                            "Table 1 equations", "not PRIMARY_READ",
                            "NOT_PRIMARY_READ"):
                with self.subTest(field=field, wording=wording):
                    record = row(**{field: wording})
                    self.assertEqual(b.recorded_reading_evidence(record),
                                     "PENDING_NO_FULL_READ")
                    self.assertFalse(b.is_read(record))
            self.assertEqual(b.recorded_reading_evidence(
                row(**{field: "read in full 2026-12-03"})), "RECORDED_FULL_TEXT")
        self.assertEqual(b.recorded_reading_evidence(
            row(Thesis_relevance="MATERIAL_PRIMARY_READ")),
            "RECORDED_LEGACY_MARKER")
        self.assertEqual(b.recorded_reading_evidence(
            row(Thesis_relevance="PRIMARY_READ_PARTIAL",
                PDF_inventory="read in full")), "PENDING_SCOPE")
        self.assertEqual(b.recorded_reading_evidence(
            row(Thesis_relevance="PRIMARY_READ",
                PDF_access_and_license="read 2026-12-03 for Eq. 2")),
            "PENDING_SCOPE")
        self.assertEqual(b.recorded_reading_evidence(
            row(PDF_inventory="not read in full in 2025; read in full 2026")),
            "RECORDED_FULL_TEXT")

    def test_offline_projection_preserves_full_source_fields_and_cache(self):
        from unittest.mock import patch
        from tools import build_remaining_literature_list as b

        before = b.CACHE.read_bytes()
        with patch.object(b.urllib.request, "urlopen",
                          side_effect=AssertionError("offline network access")):
            rows = b.build(offline=True)
        self.assertEqual(b.CACHE.read_bytes(), before)
        with b.INDEX.open(encoding="utf-8", newline="") as stream:
            index = {row["ID"]: row for row in csv.DictReader(stream)}
        for row in rows:
            original = index[row["ID"]]
            for destination, source in (("Authors", "Authors"), ("Title", "Title"),
                                        ("Needed_for", "Thesis_relevance")):
                self.assertEqual(row[destination], original[source])
            if not original["DOI"].strip():
                self.assertEqual(row["DOI_check"], "NO_DOI_IN_INDEX")
        csv_text, md_text = b.render(rows)
        for name, expected in (("csv", csv_text), ("md", md_text)):
            path = ROOT / "LITERATURE" / f"REMAINING_VERIFICATION_LIST.{name}"
            self.assertEqual(path.read_text(encoding="utf-8"), expected)

    def test_read_papers_not_listed(self):
        ids = {r["ID"] for r in csv.DictReader((ROOT / "LITERATURE" / "REMAINING_VERIFICATION_LIST.csv").open(encoding="utf-8"))}
        for done in ("L074", "L075", "L095"):
            self.assertNotIn(done, ids)


if __name__ == "__main__":
    unittest.main()
