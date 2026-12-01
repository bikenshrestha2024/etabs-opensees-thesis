"""Pin the no-deepcopy clone fingerprint to the retained reference.

[REF docs/source/tools/audit_cross_module_consistency.py.md]
Static audit-tool regression only; no ETABS or OpenSees run.
"""
from __future__ import annotations

import ast
import tempfile
import unittest
from pathlib import Path

from tools import audit_cross_module_consistency as audit

BODY = '''    total = 0
    for item in values:
        if item < 0:
            total = total - item
        else:
            total = total + item
    if x > total:
        return x - total
    elif x == total:
        return 0
    return total - x
'''

SYNTHETIC = (
    "def plain(x, values):\n" + BODY +
    "def documented(x, values):\n    '''Different docstring.'''\n" + BODY +
    "@staticmethod\ndef decorated(x, values):\n" + BODY +
    "async def coroutine(x, values):\n" + BODY +
    "def doc_only(x):\n    '''Only a docstring.'''\n"
    "def tiny(x):\n    return x\n"
    "def outer(x, values):\n    '''Outer.'''\n"
    "    def inner(x, values):\n"
    + "\n".join("    " + line for line in BODY.splitlines()) + "\n"
    "    return inner(x, values)\n"
    "class K:\n    def method(self, x, values):\n"
    + "\n".join("    " + line for line in BODY.splitlines()) + "\n"
)


class FingerprintEquivalenceTests(unittest.TestCase):
    def test_fast_fingerprint_equals_reference_for_every_function(self):
        tree = ast.parse(SYNTHETIC)
        before = ast.dump(tree)
        nodes, sizes = audit._walk_with_sizes(tree)
        self.assertEqual(nodes, list(ast.walk(tree)))
        for node in nodes:
            self.assertEqual(sizes[id(node)], sum(1 for _ in ast.walk(node)))
        seen = {}
        for node in nodes:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                fast = audit._function_fingerprint(node, sizes[id(node)])
                self.assertEqual(fast, audit._normalized_function(node),
                                 node.name)
                seen[node.name] = fast
        self.assertEqual(ast.dump(tree), before, "input tree was mutated")
        # Identical bodies match despite name, docstring and decorators.
        self.assertIsNotNone(seen["plain"])
        self.assertEqual(seen["plain"], seen["documented"])
        self.assertNotEqual(seen["plain"], seen["decorated"])
        self.assertNotEqual(seen["plain"], seen["coroutine"])
        # Edge cases: docstring-only body and sub-threshold functions.
        self.assertIsNone(seen["doc_only"])
        self.assertIsNone(seen["tiny"])

    def test_symbol_scope_with_precomputed_walk_is_unchanged(self):
        tree = ast.parse("class A:\n    def f(self): pass\n"
                         "    def f(self): pass\n")
        nodes, _ = audit._walk_with_sizes(tree)
        self.assertEqual(audit._symbol_scope(tree, "a.py"),
                         audit._symbol_scope(tree, "a.py", nodes))
        self.assertEqual(len(audit._symbol_scope(tree, "a.py", nodes)), 1)

    def test_scan_clone_groups_match_reference_grouping(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, extra in (("a", ""), ("b", "'''doc'''\n    ")):
                path = root / "components" / "modal" / (name + ".py")
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(
                    "def f_%s(x, values):\n    %s" % (name, extra) +
                    BODY.lstrip(), encoding="utf-8")
            report = audit.scan_consistency(root)
        groups = report["cross_file_exact_body_clone_candidates"]
        self.assertEqual(len(groups), 1)
        fn = ast.parse("def f_a(x, values):\n" + BODY).body[0]
        self.assertEqual(groups[0]["fingerprint"],
                         audit._normalized_function(fn))
        self.assertEqual([o["source"] for o in groups[0]["occurrences"]],
                         ["components/modal/a.py", "components/modal/b.py"])


if __name__ == "__main__":
    unittest.main()
