# tools/audit_output_writer_reader_pairs.py — source guide

**What:** `build_matrix(repo)` builds the whole-active-tree producer/consumer matrix (static AST only, no native solver, no file migration) and the CLI writes JSON/CSV registers under a local `--report-dir`.

**When:** before coordinated output-layout migration, and in `tests/test_all_active_output_pair_matrix.py`.

**How:** `scan_source` rows give per-file read/write/legacy counts; each active source also gets its possible local import edges from `tools/module_import_edges.py`.

**Performance (2026-12-01, output unchanged):** `build_matrix` calls the private `_scan_source` with a call-scoped dict that receives each parsed file's import nodes and its pre-read `(st_mtime_ns, st_size)`. `_deps_for` reuses those nodes only when the file's stat still matches; otherwise, or when the scan could not parse the file, it re-reads and re-parses exactly as before, so an edit that changes `(st_mtime_ns, st_size)` is re-parsed (a same-size rewrite within one mtime tick during a single `build_matrix` call is not detected, because it reuses the scan's own parse of the same content), and a `SyntaxError`/`UnicodeError`/`OSError` still lands in `parse_errors` (twice, as before). Only small import nodes are retained, not whole trees. `scan_source` stays importable from this module. Byte-identical `build_matrix` output was checked against the unmodified code on the real repository; measured (Python 3.12.3, Linux sandbox, cold process, median): `pytest tests/test_all_active_output_pair_matrix.py` 4.60 s to 2.50 s (7 runs each), `build_matrix` direct about 9.2 s to 5.1 s. See `tests/test_import_edge_single_parse.py` and `engineering/agent_edits/2026-12-01/claude-audit-tool-hotspot-sweep.json`.

**Where:** `tools/audit_output_writer_reader_pairs.py`; tests `tests/test_all_active_output_pair_matrix.py`, `tests/test_import_edge_single_parse.py`.

**Status:** navigation index only; acceptance remains open until native saved-case parity.
