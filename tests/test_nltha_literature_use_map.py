"""Citation coverage of the NLTHA modules and freshness of the literature use map.

[REF LITERATURE/README.md rules 1-7] A citation is provenance, not validation.
"""
import csv
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import audit_nltha_literature_use as tool  # noqa: E402


class NlthaLiteratureUseMap(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = tool.build()

    def test_located_tags_match_original_prefix_count(self):
        import random

        # Encode the opening bracket in synthetic tags so the repository-wide
        # provenance scanner does not classify test data as literature citations.
        # Python decodes the escape before the NLTHA scanner sees the fixture.
        rng = random.Random(1203)
        fragments = ["plain text\n", "\x5bREF L006]", "\x5bREF\n R01  L043]",
                     "\x5bREF docs/example.py]", "\x5bREF none: a documented reason]",
                     "\x5bREF unknown]", "\r\n", "unicode café", "\x5bREF incomplete"]
        for _ in range(100):
            source = "".join(rng.choices(fragments, k=200))
            expected = [(source.count("\n", 0, m.start()) + 1,
                         tool._norm(m.group(1))) for m in tool.TAG.finditer(source)]
            self.assertEqual(tool._located_tags(source), expected)

    def test_repeat_tags_keep_all_occurrences_and_line_evidence(self):
        import tempfile
        from unittest.mock import patch

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "fixture.py"
            path.write_text('"""\x5bREF L006]"""\n# \x5bREF L006]\n'
                            '# \x5bREF\n# unknown]\n# \x5bREF unknown]\n'
                            '# \x5bREF unknown]\n# \x5bREF docs/example.py]\n'
                            '# \x5bREF docs/example.py]\n', encoding="utf-8")
            with patch.object(tool, "resolve", wraps=tool.resolve) as resolve:
                result = tool.scan_module(path, self.data["keys"])
            self.assertEqual(result["sources"], {"L006": 2})
            self.assertEqual(result["internal_refs"], 2)
            self.assertEqual(result["tags"], 7)
            self.assertEqual(result["unresolved"],
                             ["line 3: # unknown", "line 5: unknown",
                              "line 6: unknown"])
            self.assertEqual(resolve.call_count, 4)

    def test_three_digit_literature_ids_beyond_099_are_resolved(self):
        """Recognize every three-digit source ID, including absent catalog IDs."""
        for label in ("L099", "L100", "L101", "L102", "L103", "L999"):
            labels, internal = tool.resolve(label, self.data["keys"])
            self.assertEqual(labels, [label])
            self.assertFalse(internal)
            self.assertEqual(tool._kind_of(label, self.data["keys"]), ("INDEXED", ""))
        for label in ("L1000", "XL100", "L100X", "L10"):
            self.assertEqual(tool.resolve(label, self.data["keys"]), ([], False))
        self.assertNotIn("L999", self.data["index"])
        self.assertTrue(all(label in self.data["index"]
                            for label in ("L100", "L101", "L102", "L103")))

    def test_every_module_has_a_module_level_tag(self):
        missing = [m["module"] for m in self.data["modules"] if not m["module_tagged"]]
        self.assertEqual(missing, [], "add a module-docstring [REF ...] tag or [REF none: reason]")

    def test_none_tags_give_a_reason(self):
        for m in self.data["modules"]:
            if m["module_none"]:
                self.assertGreaterEqual(len(m["none_reason"]), 20, m["module"])

    def test_no_unresolved_tags(self):
        bad = [(m["module"], u) for m in self.data["modules"] for u in m["unresolved"]]
        self.assertEqual(bad, [], "a [REF] tag names no catalogued source: add a row to LITERATURE/NLTHA_SOURCE_KEYS.csv")

    def test_cited_indexed_ids_exist(self):
        index = self.data["index"]
        register = (ROOT / "docs/00_RESEARCH_REFERENCES.md").read_text(encoding="utf-8")
        for label in self.data["by_source"]:
            if re.fullmatch(r"L\d{3}", label):
                self.assertIn(label, index)
            if re.fullmatch(r"R\d\d", label):
                self.assertIn(f"| {label} |", register)

    def test_key_catalogue_is_well_formed(self):
        index = self.data["index"]
        kinds = {"INDEXED", "REGISTER", "OFFICIAL_DOCUMENTATION", "CITED_NOT_INDEXED"}
        for key in self.data["keys"]:
            self.assertIn(key["Kind"], kinds, key["Key"])
            self.assertTrue(key["Full_citation"].strip(), key["Key"])
            if key["Kind"] == "INDEXED" and re.fullmatch(r"L\d{3}", key["Resolves_to"]):
                self.assertIn(key["Resolves_to"], index, key["Key"])
            if key["Kind"] == "CITED_NOT_INDEXED":
                self.assertEqual(key["Resolves_to"], "NOT_IN_MASTER_INDEX")

    def test_not_indexed_sources_really_are_not_in_the_master_index(self):
        titles = " ".join(self.data["index"].values()).lower()
        for key in self.data["keys"]:
            if key["Kind"] == "CITED_NOT_INDEXED":
                first_words = key["Full_citation"].split("(")[1].split(")")[1].strip().lower()[:40] if "(" in key["Full_citation"] else ""
                if first_words:
                    self.assertNotIn(first_words, titles, key["Key"])

    def test_committed_map_is_current(self):
        self.assertEqual(tool.OUT_MD.read_text(encoding="utf-8").replace("\r\n", "\n"), tool.render_md(self.data))
        self.assertEqual(tool.OUT_CSV.read_text(encoding="utf-8").replace("\r\n", "\n"), tool.render_csv(self.data))

    def test_every_module_file_is_covered(self):
        files = {p.stem for p in tool.MODULE_DIR.glob("*.py") if p.name != "__init__.py"}
        self.assertEqual(files, {m["module"] for m in self.data["modules"]})


if __name__ == "__main__":
    unittest.main()
