"""Pin the single-parse import-edge and writer-scan fast paths to references.

[REF docs/source/tools/audit_output_writer_reader_pairs.py.md]
Static audit-tool regression only; no ETABS or OpenSees run.
"""
from __future__ import annotations

import ast
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools import audit_live_output_writers as writers
from tools import audit_output_writer_reader_pairs as pairs
from tools import module_import_edges as edges

SOURCE = '''"""Doc mentions opensees_analysis_results."""
import os, components.model.assembly
try:
    from . import reader
except ImportError:
    import json as _json
def f():
    from ..inputs import workbook
    class Inner:
        import tools.helper
    return lambda: 1
async def g():
    async with x as y:
        from .reader import symbol
match value:
    case 1:
        import re
if True:
    from . import missing_symbol
'''


def _reference_import_targets(tree, source, root=None):
    """Retained straightforward implementation: full ``ast.walk`` traversal."""
    package = tuple(Path(source).parent.parts)
    targets = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            targets.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                if node.level > len(package):
                    continue
                parts = package[:len(package) - node.level + 1]
                if node.module:
                    parts += tuple(node.module.split("."))
                base = ".".join(parts)
            else:
                base = node.module or ""
            if base:
                targets.add(base)
            if root is not None:
                for alias in node.names:
                    if alias.name == "*":
                        continue
                    candidate = ".".join(filter(None, (base, alias.name)))
                    if edges._has_module(Path(root), candidate):
                        targets.add(candidate)
    return sorted(targets)


def _make_repo(root: Path):
    (root / "components" / "gravity").mkdir(parents=True)
    (root / "components" / "inputs").mkdir(parents=True)
    (root / "components" / "inputs" / "workbook.py").write_text("", encoding="utf-8")
    (root / "components" / "gravity" / "reader.py").write_text(
        "from pathlib import Path\ndef r(p):\n    return Path(p).read_text()\n",
        encoding="utf-8")
    (root / "components" / "gravity" / "flow.py").write_text(SOURCE, encoding="utf-8")
    (root / "components" / "gravity" / "bad.py").write_text("def (:\n", encoding="utf-8")
    (root / "top.py").write_text("VALUE = 1\n", encoding="utf-8")


class ImportEdgeFastPathTests(unittest.TestCase):
    def test_statement_only_walk_matches_ast_walk_reference(self):
        tree = ast.parse(SOURCE)
        for rel in ("components/gravity/flow.py", "flow.py"):
            for root in (None, Path(tempfile.gettempdir())):
                self.assertEqual(edges.import_targets(tree, rel, root=root),
                                 _reference_import_targets(tree, rel, root))
        self.assertEqual(edges.import_targets(ast.parse(""), "a.py"), [])

    def test_walk_nodes_matches_ast_walk_order(self):
        tree = ast.parse(SOURCE)
        self.assertEqual([id(n) for n in writers._walk_nodes(tree)],
                         [id(n) for n in ast.walk(tree)])


class SingleParseMatrixTests(unittest.TestCase):
    def test_handed_off_scan_equals_independent_scan_and_matrix_reference(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            _make_repo(root)
            handed = {}
            first = writers._scan_source(root, handed)
            second = writers.scan_source(root)
            first.pop("created_utc"), second.pop("created_utc")
            self.assertEqual(first, second)
            # The unparseable file is reported, never handed off.
            self.assertNotIn("components/gravity/bad.py", handed)
            self.assertEqual(first["parse_errors"][0]["error"], "SyntaxError")
            report = pairs.build_matrix(root)
            for path in writers.source_files(root):
                rel = path.relative_to(root).as_posix()
                row = next(r for r in report["sources"] if r["source"] == rel)
                if rel == "components/gravity/bad.py":
                    self.assertEqual(row["local_imports"], [])
                    continue
                tree = ast.parse(path.read_text(encoding="utf-8-sig"))
                expected = [n for n in _reference_import_targets(tree, rel, root)
                            if n.startswith(("components.", "tools.", "src.", "OpenSees_"))]
                self.assertEqual(row["local_imports"], expected)
            # Original behaviour: the bad file appears twice (scan + matrix).
            self.assertEqual([e["path"] if "path" in e else None
                              for e in report["parse_errors"]],
                             ["components/gravity/bad.py"] * 2)

    def test_unchanged_file_reuses_scan_parse_and_edited_file_is_reparsed(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            _make_repo(root)
            target = root / "components" / "gravity" / "flow.py"
            rel = "components/gravity/flow.py"
            handed = {}
            writers._scan_source(root, handed)
            real_parse = ast.parse
            with mock.patch.object(pairs.ast, "parse", side_effect=real_parse) as spy:
                fresh = pairs._deps_for(target, rel, root, handed)
                self.assertEqual(spy.call_count, 0)  # reused, not re-parsed
            target.write_text(SOURCE + "import brand_new_module\n", encoding="utf-8")
            with mock.patch.object(pairs.ast, "parse", side_effect=real_parse) as spy:
                stale = pairs._deps_for(target, rel, root, handed)
                self.assertEqual(spy.call_count, 1)  # edited: re-read and re-parsed
            self.assertNotIn("brand_new_module", fresh)
            self.assertIn("brand_new_module", stale)
            reference = _reference_import_targets(
                ast.parse(target.read_text(encoding="utf-8-sig")), rel, root)
            self.assertEqual(stale, reference)

    def test_same_size_edit_with_new_mtime_is_not_served_stale(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            _make_repo(root)
            target = root / "top.py"
            target.write_text("import aaa\n", encoding="utf-8")
            handed = {}
            writers._scan_source(root, handed)
            before = target.stat()
            target.write_text("import bbb\n", encoding="utf-8")
            import os
            os.utime(target, ns=(before.st_atime_ns, before.st_mtime_ns + 1_000_000))
            self.assertEqual(pairs._deps_for(target, "top.py", root, handed), ["bbb"])

    def test_scan_records_exact_sha256_for_each_file(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            _make_repo(root)
            for item in writers.scan_source(root)["files"]:
                data = (root / item["source"]).read_bytes()
                self.assertEqual(item["sha256"], hashlib.sha256(data).hexdigest())


if __name__ == "__main__":
    unittest.main()
