# tools/module_import_edges.py — source guide

**What:** `import_targets(tree, source, root=None)` returns the sorted static import targets of one parsed Python module, including package submodules that exist under `root`.

**When:** called by `tools/audit_output_writer_reader_pairs.py` and `tools/audit_cross_module_consistency.py` once per active source file (about 428 calls per audit).

**Why:** a static navigation aid for producer/consumer review. It never imports or executes project code, and an edge is not evidence of runtime use.

**How:** relative imports resolve from the containing package; an imported name becomes a submodule edge only if its `.py` file or directory exists. Since 2026-12-01 the walk visits only statement nodes (`_import_nodes`) instead of every expression node: a statement can only sit inside a statement, an except handler or a match case, so the set of Import/ImportFrom nodes found is identical to `ast.walk`, and the result is sorted so traversal order cannot matter. Signature and return value are unchanged.

**Where:** `tools/module_import_edges.py`; tests `tests/test_source_dependency_edges.py` and `tests/test_import_edge_single_parse.py` (pins the fast walk against a retained `ast.walk` reference, including try/def/class/async/match nesting).

**Run:** `python -m pytest -q -p no:cacheprovider tests/test_source_dependency_edges.py tests/test_import_edge_single_parse.py`.

**Status:** audit utility only; not engineering validation.
