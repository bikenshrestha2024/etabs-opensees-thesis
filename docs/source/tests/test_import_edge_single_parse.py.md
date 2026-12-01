# tests/test_import_edge_single_parse.py — source guide

**What/when:** regression for the single-parse import-edge and writer-scan fast paths in `tools/module_import_edges.py`, `tools/audit_live_output_writers.py` and `tools/audit_output_writer_reader_pairs.py`; runs in the headless suite.

**Why/how:** keeps a straightforward `ast.walk` reference for `import_targets` and asserts the statement-only walk and the inlined breadth-first `_walk_nodes` give identical results on a synthetic module with try, def, class, async-with, match and conditional imports. A temporary repo checks that the handed-off scan equals an independent `scan_source`, that an unparseable file is reported (twice, as before) and never handed off, that an unchanged file reuses the scan parse (zero `ast.parse` calls), and that an edited file, including a same-size edit with a new mtime, is re-parsed and equals the reference. No timing assertions.

**Where:** `tests/test_import_edge_single_parse.py`.

**Run:** `python -m pytest -q -p no:cacheprovider tests/test_import_edge_single_parse.py`.

**Status:** audit-tool regression only; not engineering validation.
