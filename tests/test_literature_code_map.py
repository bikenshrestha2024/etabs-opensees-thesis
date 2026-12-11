"""Tests for the literature-to-code map generator (offline, stdlib only).

[REF docs/00_RESEARCH_REFERENCES.md R01-R13]
"""
from __future__ import annotations

import ast
import builtins
import csv
import io
import json
import shutil
import socket
import subprocess
import sys
import tempfile
import tokenize
import unittest
from pathlib import Path
from unittest import mock

from components.inputs.output_contract import inspect_case_manifest
from tools import audit_literature_code_map as tool

ROOT = Path(__file__).resolve().parents[1]
REGISTER_IDS = ["R%02d" % n for n in range(1, 14)]
REGISTER_TEXT = (
    "| ID | Bibliographic source | Source URL | Appropriate use | Explicit transfer restriction |\n"
    "|---|---|---|---|---|\n"
    "| R01 | Paper one | [Source](https://peer.berkeley.edu/x) | use | none |\n"
    "| R02 | Paper two | [Source](https://doi.org/10.1000/Abc.2) | use | none |\n"
    "| R03 | Paper three | [Source](https://doi.org/10.1000/abc.3) | use | none |\n"
)
MASTER_TEXT = (
    '"ID","Category","Title","Authors","Journal_or_report","Publication_date_or_status","DOI"\n'
    '"L001","c","Two again","a","j","2020","10.1000/abc.2"\n'
    '"L002","c","No doi","a","j","2020",""\n'
)


def make_fixture(base):
    """Create a tiny repo-shaped tree; returns its root."""
    root = Path(base)
    (root / "docs").mkdir(parents=True)
    (root / "docs" / "00_RESEARCH_REFERENCES.md").write_text(REGISTER_TEXT, encoding="utf-8")
    (root / "LITERATURE").mkdir()
    (root / "LITERATURE" / "MASTER_LITERATURE_INDEX.csv").write_text(MASTER_TEXT, encoding="utf-8")
    (root / "LITERATURE" / "secret.pdf").write_bytes(b"%PDF-1.4 confidential R03")
    (root / "components").mkdir()
    (root / "components" / "wall.py").write_text(
        '"""Wall model.\n\n[REF R01 PEER 2015/12]\n"""\n'
        "# see doi 10.1000/ABC.2 for the formulation\n"
        "DATA = 'R03'  # plain literal below is not a citation\n"
        "X = 'R03'\n", encoding="utf-8")
    (root / "tests").mkdir()
    (root / "tests" / "test_wall.py").write_text(
        'def test_a():\n    assert "R03" in "R03"\n', encoding="utf-8")
    return root


def make_inventory_fixture(base):
    root = make_fixture(base)
    catalogue = root / tool.MASTER
    with catalogue.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        fields = list(reader.fieldnames)
        rows = list(reader)
    rows.extend([dict(rows[1], ID="L003", Title="Explicit full-text note"),
                 dict(rows[1], ID="L004", Title="Scope-only note")])
    notes = {"L001": "READ_IN_FULL", "L003": "Full text read", "L004": "PRIMARY_READ_SCOPE"}
    extra = ["PDF_access_and_license", "PDF_inventory", "Thesis_relevance"]
    with catalogue.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fields + extra)
        writer.writeheader()
        for row in rows:
            row.update(PDF_access_and_license="private",
                       PDF_inventory=notes.get(row["ID"], ""),
                       Thesis_relevance="benchmark only")
            writer.writerow(row)
    directory = root / "LITERATURE" / "Components"
    directory.mkdir()
    (directory / "VERIFIED_SOURCE_VALUES.csv").write_text(
        "Key,Source,Check\na,L001,MATCH\n", encoding="utf-8")
    (root / "LITERATURE" / "REMAINING_VERIFICATION_LIST.csv").write_text(
        "ID,Read_status\nL002,NOT_READ_IN_FULL\nL004,NOT_READ_IN_FULL\n", encoding="utf-8")
    return root


class LiteratureCodeMapTests(unittest.TestCase):
    def test_fixture_mapping_statuses(self):
        with tempfile.TemporaryDirectory() as name:
            rows = {r["reference_id"]: r for r in tool.build_map(make_fixture(name))}
        self.assertEqual(rows["R01"]["status"], "CITED_IN_CODE")
        self.assertIn("REF-tag", rows["R01"]["match_kinds"])
        self.assertEqual(rows["R02"]["status"], "CITED_IN_CODE")  # DOI, case-insensitive
        self.assertEqual(rows["R02"]["also_listed_as"], "L001")
        self.assertEqual(rows["L001"]["status"], "CITED_IN_CODE")
        # plain string literals and assertIn-style test data are not citations
        self.assertEqual(rows["R03"]["status"], "UNIMPLEMENTED")
        self.assertEqual(rows["L002"]["status"], "UNIMPLEMENTED")

    def test_real_repo_output_is_deterministic_and_has_r01_to_r13(self):
        first = tool.build_map(ROOT)
        second = tool.build_map(ROOT)
        self.assertEqual(tool.render_markdown(first), tool.render_markdown(second))
        self.assertEqual(tool.render_csv(first), tool.render_csv(second))
        ids = [r["reference_id"] for r in first]
        md = tool.render_markdown(first)
        for ref in REGISTER_IDS:
            self.assertIn(ref, ids)
            self.assertIn("| %s |" % ref, md)

    def test_cli_writes_identical_bytes_on_two_runs_inside_repo_copy(self):
        with tempfile.TemporaryDirectory() as name:
            root = make_fixture(name)
            tool.write_outputs(root, "docs/validation")
            md1 = (root / "docs/validation" / tool.MD_NAME).read_bytes()
            csv1 = (root / "docs/validation" / tool.CSV_NAME).read_bytes()
            tool.write_outputs(root, "docs/validation")
            self.assertEqual(md1, (root / "docs/validation" / tool.MD_NAME).read_bytes())
            self.assertEqual(csv1, (root / "docs/validation" / tool.CSV_NAME).read_bytes())
            self.assertEqual(tool.main(["--root", str(root), "--check"]), 0)
            (root / "components" / "extra.py").write_text("# R03 [REF R03]\n", encoding="utf-8")
            self.assertEqual(tool.main(["--root", str(root), "--check"]), 1)
            rows = list(csv.DictReader(io.StringIO(csv1.decode("utf-8"))))
            self.assertEqual([r["reference_id"] for r in rows], ["R01", "R02", "R03", "L001", "L002"])

    def test_committed_map_is_current(self):
        self.assertEqual(tool.main(["--root", str(ROOT), "--check"]), 0,
                         "run: python tools/audit_literature_code_map.py")

    def test_no_network_no_pdf_and_stays_inside_repo(self):
        opened = []
        real_open = builtins.open
        real_path_open = Path.open

        def spy_open(file, *args, **kwargs):
            opened.append(str(file))
            return real_open(file, *args, **kwargs)

        def spy_path_open(self, *args, **kwargs):
            opened.append(str(self))
            return real_path_open(self, *args, **kwargs)

        def deny(*args, **kwargs):
            raise AssertionError("network access attempted")

        with tempfile.TemporaryDirectory() as name:
            root = make_fixture(name)
            with mock.patch.object(socket, "socket", deny), \
                    mock.patch.object(socket, "create_connection", deny), \
                    mock.patch.object(socket, "getaddrinfo", deny), \
                    mock.patch.object(builtins, "open", spy_open), \
                    mock.patch.object(Path, "open", spy_path_open):
                tool.write_outputs(root, "docs/validation")
            self.assertFalse([p for p in opened if p.lower().endswith(".pdf")], opened)
            with self.assertRaises(ValueError):
                tool.write_outputs(root, root.parent / "outside_repo_dir")
            self.assertFalse((root.parent / "outside_repo_dir").exists())

    def test_tool_source_has_no_network_imports(self):
        tree = ast.parse((ROOT / "tools" / "audit_literature_code_map.py").read_text(encoding="utf-8"))
        # subprocess is allowed only for `git ls-files` / `git rev-parse` (checked below).
        banned = {"socket", "urllib", "http", "requests", "ftplib", "ssl"}
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(a.name.split(".")[0] for a in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module.split(".")[0])
        self.assertEqual(imported & banned, set())
        git_calls = [n for n in ast.walk(tree) if isinstance(n, ast.List) and n.elts
                     and isinstance(n.elts[0], ast.Constant) and n.elts[0].value == "git"]
        self.assertTrue(git_calls)
        for call in git_calls:
            words = [e.value for e in call.elts if isinstance(e, ast.Constant)]
            self.assertTrue({"ls-files", "rev-parse"} & set(words), words)

    def test_check_accepts_crlf_checkout(self):
        with tempfile.TemporaryDirectory() as name:
            root = make_fixture(name)
            tool.write_outputs(root, "docs/validation")
            for file_name in (tool.MD_NAME, tool.CSV_NAME):
                path = root / "docs/validation" / file_name
                path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
            self.assertEqual(tool.main(["--root", str(root), "--check"]), 0)

    def test_gitattributes_pins_map_to_lf(self):
        text = (ROOT / ".gitattributes").read_text(encoding="utf-8")
        self.assertIn("docs/validation/LITERATURE_CODE_MAP.* text eol=lf", text)

    @unittest.skipUnless(shutil.which("git"), "git not installed")
    def test_scan_uses_git_tracked_files_only(self):
        with tempfile.TemporaryDirectory() as name:
            root = make_fixture(name)
            git = ["git", "-C", str(root)]
            subprocess.run(git + ["init", "-q"], check=True)
            subprocess.run(git + ["add", "-A"], check=True)
            (root / "components" / "scratch.py").write_text("# [REF R03]\n", encoding="utf-8")
            self.assertNotIn("components/scratch.py", tool.scan_files(root))
            rows = {r["reference_id"]: r for r in tool.build_map(root)}
            self.assertEqual(rows["R03"]["status"], "UNIMPLEMENTED")
            tool.write_outputs(root, "docs/validation")
            # untracked scratch file present: --check must still be current
            self.assertEqual(tool.main(["--root", str(root), "--check"]), 0)

    def test_scan_falls_back_to_filesystem_without_git_repo(self):
        with tempfile.TemporaryDirectory() as name:
            root = make_fixture(name)
            self.assertIn("components/wall.py", tool.scan_files(root))

    def test_url_and_author_year_citations_detected(self):
        register = REGISTER_TEXT + (
            "| R04 | Stokley and Lowes (2024), PEER 2024/11, Layered Shell Model | [Source](https://peer.berkeley.edu/) | use | none |\n"
            "| R05 | Cao et al. (2024), BRB eccentricity | [Source](https://example.org/papers/cao-2024) | use | none |\n"
            "| R06 | Ji, Sun and Wang (2023), T walls | [Source](https://doi.org/10.1000/zzz.6) | use | none |\n")
        with tempfile.TemporaryDirectory() as name:
            root = make_fixture(name)
            (root / "docs" / "00_RESEARCH_REFERENCES.md").write_text(register, encoding="utf-8")
            (root / "components" / "val.py").write_text(
                "S={'u':'https://example.org/papers/cao-2024','n':'Stokley and Lowes: flexure walls'}\n",
                encoding="utf-8")
            (root / "components" / "other.py").write_text(
                "X='Ji alone, Sun elsewhere; Cao et al. 2019'\n", encoding="utf-8")
            rows = {r["reference_id"]: r for r in tool.build_map(root)}
        self.assertEqual(rows["R04"]["status"], "CITED_IN_CODE")
        self.assertIn("AUTHOR-YEAR", rows["R04"]["match_kinds"])
        self.assertEqual(rows["R05"]["status"], "CITED_IN_CODE")
        self.assertIn("URL", rows["R05"]["match_kinds"])
        self.assertEqual(rows["R06"]["status"], "UNIMPLEMENTED")  # near misses do not count

    def test_exact_title_year_author_cross_link_between_series(self):
        register = REGISTER_TEXT + (
            "| R04 | Stokley and Lowes (2024), PEER 2024/11, Evaluation of a Layered Shell Model | [Source](https://peer.berkeley.edu/) | use | none |\n"
            "| R05 | Stokley and Lowes (2023), Evaluation of a Layered Shell Model | [Source](https://peer.berkeley.edu/) | use | none |\n")
        master = MASTER_TEXT + (
            '"L003","c","Evaluation of a Layered Shell Model","Stokley; Lowes","j","2024",""\n'
            '"L004","c","Something else entirely different","Stokley; Lowes","j","2024",""\n')
        with tempfile.TemporaryDirectory() as name:
            root = make_fixture(name)
            (root / "docs" / "00_RESEARCH_REFERENCES.md").write_text(register, encoding="utf-8")
            (root / "LITERATURE" / "MASTER_LITERATURE_INDEX.csv").write_text(master, encoding="utf-8")
            (root / "components" / "val.py").write_text("# Stokley and Lowes layered shell\n", encoding="utf-8")
            rows = {r["reference_id"]: r for r in tool.build_map(root)}
        self.assertEqual(rows["L003"]["also_listed_as"], "R04")
        self.assertEqual(rows["R04"]["also_listed_as"], "L003")
        self.assertEqual(rows["L003"]["status"], "CITED_IN_CODE")
        self.assertEqual(rows["L003"]["link_basis"], "TITLE_YEAR_AUTHOR")
        self.assertEqual(rows["L004"]["link_basis"], "UNKNOWN")  # no exact title match
        self.assertEqual(rows["L004"]["status"], "UNIMPLEMENTED")
        self.assertEqual(rows["R05"]["also_listed_as"], "")  # year differs


def reference_docstring_and_comment_text(text):
    """Retained straightforward implementation: full ``ast.walk`` plus full tokenise."""
    pieces = []
    try:
        tree = ast.parse(text)
        for node in ast.walk(tree):
            if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                doc = ast.get_docstring(node, clean=False)
                if doc:
                    pieces.append(doc)
        for token in tokenize.generate_tokens(io.StringIO(text).readline):
            if token.type == tokenize.COMMENT:
                pieces.append(token.string)
    except (SyntaxError, tokenize.TokenError, ValueError):
        pieces = [ln for ln in text.splitlines() if ln.lstrip().startswith("#")]
    return "\n".join(pieces)


def reference_file_ids(text):
    """Retained straightforward ``file_ids`` built on the reference extractor."""
    found = {}
    for tag in tool.TAG_RE.findall(text):
        for ident in tool.ID_RE.findall(tag):
            found.setdefault(ident, set()).add("REF-tag")
    for ident in tool.ID_RE.findall(reference_docstring_and_comment_text(text)):
        found.setdefault(ident, set()).add("ID")
    return found


SYNTHETIC_SOURCES = {
    "module_class_func": '"""Mod R01."""\nclass A:\n    """Cls R02."""\n    def f(self):\n        """Fn L003."""\n',
    "nested_in_compound": (
        "import sys\n"
        "if sys.argv:\n    def a():\n        '''in-if R04'''\n"
        "else:\n    async def b():\n        '''in-else R05'''\n"
        "try:\n    pass\nexcept ValueError:\n    class C:\n        '''in-handler R06'''\n"
        "finally:\n    def d():\n        '''in-finally R07'''\n"
        "with open('x') as h:\n    def e():\n        '''in-with R08'''\n"
        "match sys.argv:\n    case []:\n        def g():\n            '''in-case R09'''\n"
        "x = lambda: 1  # lambda has no docstring R10\n"),
    "escaped_docstring": '"""\\x52\\x30\\x31 decoded"""\n',
    "implicit_concat_docstring": 'def f():\n    "R" "11"\n    "R12 tail"\n',
    "comment_only_ids": "# R01 in comment\nx = 1  # and R13 here\n",
    "hash_in_string_not_comment": "s = '# R01 not a comment'\nt = 'R02'\n",
    "no_ids_with_comments": "# nothing here\nx = 1  # still nothing\n",
    "id_in_ref_tag_only": "x = 1\nY = '[REF docs/a.md R03]'\n",
    "boundary_word_chars": "# xR01 R011 R01y L0034 L004\n",
    "syntax_error_fallback": "def broken(:\n    # R05 survives fallback\n    '''R06 not a doc in fallback'''\n",
    "empty": "",
    "no_trailing_newline": "def f():\n    pass  # R07",
}


class FastPathEquivalenceTests(unittest.TestCase):
    """Pin the optimised extraction against the retained reference on synthetic input."""

    def test_extraction_matches_reference_on_synthetic_sources(self):
        for name, text in SYNTHETIC_SOURCES.items():
            with self.subTest(name):
                self.assertEqual(tool.file_ids(text), reference_file_ids(text))
                self.assertEqual(tool._docstring_and_comment_text(text),
                                 reference_docstring_and_comment_text(text))
                self.assertEqual(tool.file_ids(text), reference_file_ids(text))  # memoised repeat

    def test_decoded_docstring_edge_case_is_counted(self):
        self.assertEqual(tool.file_ids(SYNTHETIC_SOURCES["escaped_docstring"]), {"R01": {"ID"}})
        self.assertEqual(tool.file_ids(SYNTHETIC_SOURCES["hash_in_string_not_comment"]), {})

    def test_memo_is_content_keyed_returns_fresh_dicts_and_is_never_stale(self):
        first = tool.file_ids("# R01\n")
        first["R99"] = {"mutated"}
        first["R01"].add("mutated")
        self.assertEqual(tool.file_ids("# R01\n"), {"R01": {"ID"}})
        self.assertEqual(tool.file_ids("# R02\n"), {"R02": {"ID"}})  # changed content, new answer

    def test_build_map_matches_reference_path_and_does_not_leak_between_roots(self):
        with tempfile.TemporaryDirectory() as one, tempfile.TemporaryDirectory() as two:
            root_one = make_fixture(Path(one) / "r")
            root_two = make_fixture(Path(two) / "r")
            (root_two / "components" / "wall.py").write_text("# nothing cited\n", encoding="utf-8")
            fast_one = tool.build_map(root_one)
            fast_two = tool.build_map(root_two)
            with mock.patch.object(tool, "file_ids", reference_file_ids), \
                    mock.patch.object(tool, "_required_literal", lambda pattern: ""):
                self.assertEqual(fast_one, tool.build_map(root_one))
                self.assertEqual(fast_two, tool.build_map(root_two))
        self.assertNotEqual(fast_one, fast_two)

    def test_year_candidates_preserve_exact_pair_order_and_map(self):
        import random

        rng = random.Random(1203)
        register = {
            str(i): {"id": str(i), "title":
                     f"Author{i}, Other ({1990+i*2}), Evaluation of nonlinear structural walls {i}"}
            for i in range(13)
        }
        register["unknown"] = {"id": "unknown", "title": "No parsed year"}
        master = {
            str(i): {"id": str(i), "title": f"Evaluation of nonlinear structural walls {i%13}",
                     "authors": f"Author{i%13}; Other", "year": str(1990+(i%13)*2)}
            for i in range(103)
        }

        def all_pairs(reg, mas):
            return ((r, m) for r in reg.values() for m in mas.values())

        def matches(pairs):
            return [(r["id"], m["id"]) for r, m in pairs
                    if tool.title_year_author_link(r, m)]

        for _ in range(200):
            for row in master.values():
                row["year"] = rng.choice([None, "", str(rng.randrange(1980, 2027))])
            pairs = list(tool._title_year_candidates(register, master))
            self.assertEqual(matches(pairs), matches(all_pairs(register, master)))
            self.assertTrue(all(tool.register_author_year(r)[1] == m["year"]
                                for r, m in pairs))

        # Actual tracked repository, with original full Cartesian traversal
        # restored independently. Compare complete rows and both renderings.
        optimized = tool.build_map(ROOT)
        with mock.patch.object(tool, "_title_year_candidates", all_pairs):
            reference = tool.build_map(ROOT)
        self.assertEqual(optimized, reference)
        self.assertEqual(tool.render_markdown(optimized), tool.render_markdown(reference))
        self.assertEqual(tool.render_csv(optimized), tool.render_csv(reference))

    def test_required_literal_is_a_true_prefilter(self):
        import re
        cases = {r"(?<![a-z0-9])ab\.c(?![a-z0-9])": "ab.c", r"\bKol(?:,|\s+and)\s+Ora\b": "Kol",
                 "foo|bar": "", "ab*": "a", "(?i)abc": ""}
        for source, needle in cases.items():
            with self.subTest(source):
                self.assertEqual(tool._required_literal(re.compile(source)), needle)



class IntegrationCoverageTests(unittest.TestCase):
    def test_master_sources_count_once_and_zero_rows_stay_visible(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_fixture(tmp)
            directory = root / "LITERATURE" / "Components"
            directory.mkdir()
            file = directory / "VERIFIED_SOURCE_VALUES.csv"
            file.write_text("Key,Source,Check\na,L001,MATCH\nb,L001,NOT_APPLIED_TO_MODEL\n",
                            encoding="utf-8")
            report = tool.integration_coverage(root)
            self.assertEqual(report["source_count"], 2)
            self.assertEqual(report["numerical_row_count"], 2)
            a, b = report["sources"]
            self.assertEqual(a["aliases"], "R02")
            self.assertEqual(a["numerical_status_counts"]["MATCH"], 1)
            self.assertEqual(b["numerical_rows"], 0)
            self.assertEqual(b["disposition"], "NO_NUMERICAL_ROWS_REVIEW_APPLICABILITY")
            self.assertEqual(report["project_acceptance"], "NOT_ASSESSED_BY_THIS_AUDIT")
            for invalid in ("a,L001,MATCH", "c,L999,MATCH", "c,L001,APPROVED"):
                file.write_text("Key,Source,Check\na,L001,MATCH\n" + invalid + "\n",
                                encoding="utf-8")
                with self.subTest(row=invalid), self.assertRaises(ValueError):
                    tool.integration_coverage(root)

    def test_real_registry_row_reconciliation(self):
        result = tool.integration_coverage(ROOT)
        with (ROOT / result["value_register"]).open(encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(result["numerical_row_count"], len(rows))
        self.assertEqual(sum(result["numerical_status_counts"].values()), len(rows))
        self.assertEqual(sum(s["numerical_rows"] for s in result["sources"]), len(rows))
        self.assertEqual(len({s["source"] for s in result["sources"]}), result["source_count"])

    def test_inventory_reconciles_reading_and_rejects_stale_pending(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_inventory_fixture(tmp)
            pending = root / "LITERATURE" / "REMAINING_VERIFICATION_LIST.csv"
            result = tool.inventory_coverage(root)
            self.assertEqual(result["source_count"], 4)
            self.assertEqual(result["recorded_full_text_count"], 2)
            self.assertEqual(result["pending_source_ids"], ["L002", "L004"])
            self.assertEqual(result["reading_evidence_counts"], {
                "RECORDED_FULL_TEXT": 1, "RECORDED_LEGACY_MARKER": 1,
                "PENDING_SCOPE": 1, "PENDING_NO_FULL_READ": 1,
            })
            self.assertEqual(result["sources"][0]["inventory"]["recorded_read_status"],
                             "RECORDED_READ_IN_FULL")
            self.assertTrue(result["sources"][0]["inventory"]["pdf_inventory_note_present"])
            self.assertNotIn("PDF_inventory", result["sources"][0]["inventory"])
            self.assertEqual(len(result["input_sha256"]), 3)
            self.assertEqual(result["project_acceptance"], "NOT_ASSESSED_BY_THIS_AUDIT")
            pending.write_text("ID,Read_status\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "stale"):
                tool.inventory_coverage(root)

    def test_project_inventory_preserves_outputs_and_acceptance(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp).resolve()
            root = make_inventory_fixture(workspace / "checkout")
            export = workspace / "export"
            nested = export / "05_MRSM" / "RUNS" / "ULS"
            nested.mkdir(parents=True)
            command = [sys.executable, str(ROOT / "tools/audit_literature_code_map.py"),
                       "--root", str(root)]
            for selected in (export, nested):
                result = subprocess.run([*command, "--project", str(selected)], cwd=workspace,
                                        capture_output=True, text=True, timeout=35)
                self.assertEqual(result.returncode, 0, result.stderr)

            parent = export / "09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/LITERATURE_INVENTORY_AUDIT"
            runs = sorted(parent.iterdir())
            self.assertEqual(len(runs), 2)
            expected = tool.inventory_coverage(root)
            for run in runs:
                manifest = inspect_case_manifest(run, expected_stage="SOFTWARE_DIAGNOSTICS")
                self.assertTrue(manifest["valid"], manifest["issues"])
                self.assertEqual(manifest["solver_status"], "INCOMPLETE")
                self.assertEqual(manifest["engineering_acceptance"], "NOT_VERIFIED")
                output = run / "02_RESULTS"
                self.assertEqual({p.name for p in output.iterdir()},
                                 {"LITERATURE_INVENTORY.json", "LITERATURE_COVERAGE.csv", "READ_FIRST.md"})
                self.assertEqual(json.loads((output / "LITERATURE_INVENTORY.json").read_text(encoding="utf-8")),
                                 expected)
                table = output / "LITERATURE_COVERAGE.csv"
                self.assertTrue(table.read_bytes().startswith(b"\xef\xbb\xbf"))
                with table.open(encoding="utf-8-sig", newline="") as stream:
                    rows = list(csv.DictReader(stream))
                self.assertEqual([(row["source_id"], row["recorded_read_status"], row["numerical_rows"],
                                   row["reading_evidence"]) for row in rows], [
                    ("L001", "RECORDED_READ_IN_FULL", "1", "RECORDED_LEGACY_MARKER"),
                    ("L002", "NOT_READ_IN_FULL", "0", "PENDING_NO_FULL_READ"),
                    ("L003", "RECORDED_READ_IN_FULL", "0", "RECORDED_FULL_TEXT"),
                    ("L004", "NOT_READ_IN_FULL", "0", "PENDING_SCOPE"),
                ])
                self.assertEqual([row["reading_evidence"] for row in rows],
                                 [source["inventory"]["reading_evidence"] for source in expected["sources"]])
                guide = (output / "READ_FIRST.md").read_text(encoding="utf-8")
                self.assertIn("Explicit full-text notes (1)", guide)
                self.assertIn("Inherited reading markers (1)", guide)
                self.assertIn("Scope-limited reading (1)", guide)
                self.assertIn("No full-text reading recorded (1)", guide)
            self.assertFalse((root / "docs/validation").exists())

    def test_stale_project_inventory_leaves_export_untouched(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp).resolve()
            root = make_inventory_fixture(workspace / "checkout")
            (root / "LITERATURE/REMAINING_VERIFICATION_LIST.csv").write_text("ID,Read_status\n", encoding="utf-8")
            export = workspace / "export"
            export.mkdir()
            result = subprocess.run([sys.executable, str(ROOT / "tools/audit_literature_code_map.py"),
                                     "--root", str(root), "--project", str(export)],
                                    capture_output=True, text=True, timeout=35)
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertIn("Remaining-verification register is stale", result.stderr)
            self.assertEqual(list(export.iterdir()), [])

    def test_uploaded_pdf_inventory_keeps_file_and_source_status_separate(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "inventory.csv"
            f.write_text("file,sha12,matched_ID,duplicate_of,candidate_ID_UNVERIFIED\n"
                         "a.pdf,111111111111,L001,,\n"
                         "b.pdf,111111111111,,a.pdf,L001\n"
                         "c.pdf,222222222222,,,L002\n"
                         "d.pdf,333333333333,L002,,\n", encoding="utf-8")
            result = tool.uploaded_pdf_coverage(f, {"L001", "L002"}, {"L002"})
            self.assertEqual(result["file_row_count"], 4)
            self.assertEqual(result["reported_hash_prefix_group_count"], 3)
            self.assertEqual(result["unmapped_file_rows"], 2)
            self.assertEqual(result["wholly_unmapped_prefix_groups"], 1)
            self.assertEqual(result["mapped_source_count"], 2)
            self.assertIsNone(result["rows"][1]["matched_source_id"])
            self.assertEqual(result["rows"][1]["candidate_source_id_unverified"], "L001")
            self.assertEqual(result["rows"][3]["recorded_source_read_status"], "NOT_READ_IN_FULL")
            self.assertEqual(result["rows"][0]["recorded_source_read_status"], "RECORDED_READ_IN_FULL")
            self.assertEqual(result["reported_hash_prefix_conflicts"], [])

    def test_uploaded_pdf_inventory_invalid_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "inventory.csv"
            for rows in (
                "a.pdf,bad,L001,,\n",
                "a.pdf,111111111111,L999,,\n",
                "a.pdf,111111111111,L001,b.pdf,\n",
                "a.pdf,111111111111,L001,,\na.pdf,222222222222,L002,,\n",
                "a.pdf,111111111111,L001,a.pdf,\n",
            ):
                with self.subTest(rows=rows):
                    f.write_text("file,sha12,matched_ID,duplicate_of,candidate_ID_UNVERIFIED\n" + rows,
                                 encoding="utf-8")
                    with self.assertRaises(ValueError):
                        tool.uploaded_pdf_coverage(f, {"L001", "L002"}, set())

    def test_uploaded_pdf_inventory_conflict_does_not_auto_resolve(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "inventory.csv"
            f.write_text("file,sha12,matched_ID,duplicate_of,candidate_ID_UNVERIFIED\n"
                         "a.pdf,111111111111,L001,,\n"
                         "b.pdf,111111111111,L002,a.pdf,\n", encoding="utf-8")
            result = tool.uploaded_pdf_coverage(f, {"L001", "L002"}, set())
            self.assertEqual(result["reported_hash_prefix_conflicts"],
                             [{"sha12": "111111111111", "source_ids": ["L001", "L002"]}])
            self.assertEqual(result["rows"][0]["matched_source_id"], "L001")
            self.assertEqual(result["rows"][1]["matched_source_id"], "L002")

    def test_real_uploaded_inventory_reconciles_file_counts(self):
        report = tool.inventory_coverage(ROOT)
        result = report["uploaded_pdf_inventory"]
        with (ROOT / "LITERATURE" / "UPLOADED_PDF_INVENTORY_20261203.csv").open(
                encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(result["file_row_count"], len(rows))
        self.assertEqual(result["reported_hash_prefix_group_count"],
                         len({r["sha12"].lower() for r in rows}))
        self.assertEqual(result["unmapped_file_rows"], sum(not r["matched_ID"] for r in rows))
        self.assertEqual(len(result["rows"]), len(rows))

    def test_real_inventory_covers_every_master_row(self):
        report = tool.inventory_coverage(ROOT)
        sources = {row["source"]: row["inventory"] for row in report["sources"]}
        aliases = report["reading_aliases"]
        canonical = [inventory for sid, inventory in sources.items() if sid not in aliases]
        self.assertEqual(aliases.get("L104"), "L078")
        self.assertEqual(report["recorded_full_text_count"] + report["pending_full_text_count"]
                         + len(aliases), report["source_count"])
        self.assertEqual(sources["L104"]["canonical_source_id"], "L078")
        self.assertEqual(sources["L104"]["recorded_read_status"], sources["L078"]["recorded_read_status"])
        self.assertEqual(len(report["pending_source_ids"]), report["pending_full_text_count"])
        self.assertEqual(sum(row["recorded_read_status"] == "NOT_READ_IN_FULL" for row in canonical),
                         report["pending_full_text_count"])
        counts = report["reading_evidence_counts"]
        self.assertEqual(sum(counts.values()), len(canonical))
        for status, count in counts.items():
            with self.subTest(status=status):
                self.assertEqual(count, sum(row["reading_evidence"] == status for row in canonical))


if __name__ == "__main__":
    unittest.main()
