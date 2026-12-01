# tools/audit_output_writer_reader_pairs.py — source guide

**What:** `build_matrix(repo)` builds the whole-active-tree producer/consumer matrix (static AST only, no native solver, no file migration) and the CLI writes JSON/CSV registers under a local `--report-dir`.

**When:** before coordinated output-layout migration, and in `tests/test_all_active_output_pair_matrix.py`.

**How:** `scan_source` rows give per-file read/write/legacy counts; each active source also gets its possible local import edges from `tools/module_import_edges.py`.

**Performance (2026-12-01, output unchanged):** `build_matrix` calls the private `_scan_source` with a call-scoped dict that receives each parsed file's import nodes and its pre-read `(st_mtime_ns, st_size)`. `_deps_for` reuses those nodes only when the file's stat still matches; otherwise, or when the scan could not parse the file, it re-reads and re-parses exactly as before, so a file edited mid-run is never served stale and a `SyntaxError`/`UnicodeError`/`OSError` still lands in `parse_errors` (twice, as before). Only small import nodes are retained, not whole trees. `scan_source` stays importable from this module. Byte-identical `build_matrix` output was checked against the unmodified code on the real repository; timings are in `.superpowers/sdd/plan/task-3-report.md`.

**Where:** `tools/audit_output_writer_reader_pairs.py`; tests `tests/test_all_active_output_pair_matrix.py`, `tests/test_import_edge_single_parse.py`.

**Status:** navigation index only; acceptance remains open until native saved-case parity.
