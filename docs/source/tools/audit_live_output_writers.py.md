# Repository-wide output writer and path-inventory audit

Source: [audit_live_output_writers.py](../../../tools/audit_live_output_writers.py)

## Purpose

Inventory potential output writers and literal legacy paths in *active* Python
sources without running an ETABS/OpenSees model or modifying historical outputs.
The scanner reads repository-root Python launchers and Python files under
`components/` and `tools/`. It intentionally excludes tests, literature PDFs,
historical snapshots and generated model results from the active-writer list.

The method parses Python AST rather than grepping prose; calls to
`Path.write_text`, `write_bytes`, `mkdir`, `save`, `savefig`,
`to_excel`, `to_csv`, `to_json`, `json.dump`, file `open`
in a literal write/append mode, and related file-writing methods are flagged as
**possible** writers. Literal references to canonical stage names and known
legacy output paths are recorded with file/line number and exact source-file SHA256.

These results are a navigation index, not a call graph or proof that a function
is executed, and not a certification that files are organized, engineering values
are correct, or all live writers have migrated. Dynamic paths and indirect calls
cannot reliably be classified statically. False positives include writing to an
in-memory buffer. A legacy literal may be a compatibility reader or warning.

## Commands

Read-only from the checked-out repository:

```powershell
python tools/audit_live_output_writers.py --repo .
```

Write a structured report to the selected ETABS export:

```powershell
python tools/audit_live_output_writers.py --repo . --export "D:\Thesis Opensees\ETABS 11-14-2026\3" --write
```

Only `--write` creates local report artifacts; `--export` is required with it:

```text
<EXPORT>/
  09_SOFTWARE_DIAGNOSTICS/
    WRITER_AUDITS/
      RUNS/
        <UTC>/
          JSON/Writer_Audit.json
          CSV/Writer_References.csv
          REPORT/READ_FIRST.md
```

The JSON contains source-relative file paths, exact source-byte hashes, literal
path markers and line numbers. The writer does not alter original EDB, Excel,
solver files, regression data or any historical reports. The saved JSON omits
the absolute repository path.

## Prioritization

Use `legacy_literal_occurrences` to select candidate modules. Trace each
module's actual writer, saved manifest, result reader, GUI callbacks, plotter,
Excel and ZIP publication, and model/case identity before migrating its output
location. Where a legacy writer must remain temporarily, retain explicit
compatibility readers and source-matched hashes; never bulk-move prior results.

The analysis must be followed by native Windows ETABS/OpenSees comparison.
Global gravity reaction equilibrium is not individual foundation equivalence.
MESH_04/08/16 shell–beam–wall load transfer, brace releases, stiffness, floor
inertia, initial P-Delta, nonlinear wall parameters, and complete NLTHA
remain separate engineering acceptance gates.

Validation: `tests/test_deep_output_inventory_v16.py` and
`.github/workflows/deep-output-audit.yml`.

## V22 static-mode detection correction (2026-11-15)

The writer inventory now distinguishes **built-in** `open(path, mode)` from **path-bound** `Path(path).open(mode)`. The former uses positional argument 2, while the latter uses positional argument 1. Earlier scans omitted `Path.open("w")` and `Path.open("a")`, understating writer candidates. Explicit `mode="w"` is also recognized. Default `open()` and known `"r"` modes remain read-only and are omitted. A variable/dynamic mode is now included with `mode_classification=DYNAMIC_MODE_REVIEW_REQUIRED`, not silently assumed safe or confirmed as an executed write. The AST inventory is conservative and not an executed caller/reader graph. Regression: `tests/test_deep_output_inventory_v16.py`.

## 2026-11-22 code-versus-documentation classification

Legacy path literals are now tagged `CODE_LITERAL_REVIEW` or `DOCSTRING_REFERENCE` using AST ownership rather than naive text grep. The active inventory contained 95 marker occurrences: 82 inside executable/configuration string expressions and 13 inside Python docstrings. Counts are **reference candidates**, not proved runtime writers, and the inventory still includes intentional legacy read aliases and scanner constants. A new two-part CSV matrix in `tools/audit_output_writer_reader_pairs.py` exports exact source/line/owner information for producer and consumer review. See `tests/test_deep_output_inventory_v16.py` and `tests/test_all_active_output_pair_matrix.py`.

## 2026-12-01 single-traversal scan (performance only, output unchanged)

`scan_source` is now a thin wrapper over the private `_scan_source`. Each file is parsed once and its nodes are materialised once, in exactly `ast.walk` breadth-first order (`_walk_nodes`), then shared by the docstring pass and the occurrence pass. The former two full traversals per file were the dominant cost in the pair-matrix test. Occurrence ties are stably sorted, so node order is preserved on purpose.

`_scan_source(repo, import_nodes)` can also hand back, per parsed file, `(st_mtime_ns, st_size, [Import/ImportFrom nodes])`. The stat is taken before the read. An edit that changes `(st_mtime_ns, st_size)` makes the consumer (`tools/audit_output_writer_reader_pairs.py`) re-read and re-parse; a same-size rewrite within one mtime tick during a single call is not detected. The dict is call-scoped and holds only import nodes, never trees. Files that fail to parse (`SyntaxError`, `UnicodeError`, `OSError`) are reported in `parse_errors` exactly as before and are never handed off.

Invariant: the returned report (except `created_utc`) is byte-identical to the previous implementation. Measured (Python 3.12.3, Linux sandbox, cold process, median): `pytest tests/test_all_active_output_pair_matrix.py` 4.60 s to 2.50 s (7 runs each); `build_matrix` called directly about 9.2 s to 5.1 s. Byte-identical output is pinned by `tests/test_import_edge_single_parse.py`; the full evidence record is `engineering/agent_edits/2026-12-01/claude-audit-tool-hotspot-sweep.json`.
