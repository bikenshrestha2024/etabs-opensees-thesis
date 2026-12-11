# tools/audit_literature_code_map.py — source guide

**What:** offline map from each reference (R01-R13 in `docs/00_RESEARCH_REFERENCES.md` and each ID or DOI in `LITERATURE/MASTER_LITERATURE_INDEX.csv`) to the `components/`, `src/` and `tests/` Python files that cite it, or `UNIMPLEMENTED` when none does.

**When:** after adding or removing a `[REF R##]` tag, DOI citation or master-index row, and before merge. `--check` exits 1 when the committed map is stale.

**Why:** the existing `LITERATURE/tools/audit_source_citations.py` indexes DOI and URL strings only. This tool adds register IDs, `[REF ...]` tags, comment and docstring IDs, and the code versus tests split, so unreferenced sources are visible. It is registered in `engineering/registry/CANONICAL_MODULES.csv` as NEW_WITH_JUSTIFICATION.

**How:** Python 3.12 standard library. Scans sorted tracked `*.py` paths using `git ls-files` at the Git work-tree root; otherwise falls back to a filesystem walk. Untracked scratch files do not affect a tracked-tree audit. IDs count only inside `[REF ...]` tags, comments and docstrings (plain string literals such as test data do not count). DOIs match case-insensitively with alphanumeric boundaries. Writes `docs/validation/LITERATURE_CODE_MAP.md` and `.csv`, byte-identical across runs, no timestamps. The output directory must be inside `--root`. It opens no PDF, uses no network and imports no solver.

**Where:** source `tools/audit_literature_code_map.py`; outputs `docs/validation/LITERATURE_CODE_MAP.{md,csv}`; tests `tests/test_literature_code_map.py`.

The inventory report retains historical entries and lists their canonical IDs in `reading_aliases`. Resolved aliases inherit the canonical reading status and have a `canonical_source_id` in the coverage CSV. Reading totals count the canonical entry once.

**Which:** only the two metadata files above and Python source files; `tests/test_literature_code_map.py` is excluded from scanning because it names every R-ID on purpose.

**Who:** software maintainer owns the tool; the thesis author owns the hand-reviewed [gap register](../../validation/DAMPED_OUTRIGGER_NLTHA_GAP_REGISTER.md).

**Limitations:** a citation is provenance, not validation. The existing register author-name/year and specific source-URL patterns detect selected citations without IDs or DOIs; arbitrary master-entry author-year phrases are not comprehensively detected. `UNIMPLEMENTED` means not cited in the scanned folders; it does not mean the source is unused elsewhere (documents, notebooks, root-level scripts).

**Run:** `python tools/audit_literature_code_map.py` (write) or `python tools/audit_literature_code_map.py --check`.

**Performance (profile-guided, output byte-identical):** `cProfile` on the real repository showed `_docstring_and_comment_text` (full `ast.walk` plus full `tokenize` of every file) and the per-file author-year and URL regex searches dominating `build_map`. Four exact-equivalent changes: (1) docstring owners are found by walking statement containers only, in the same breadth-first order as `ast.walk`, so expression subtrees are never visited; (2) a file is tokenised for comments only when it contains `#`, and from `file_ids` only when some ID pattern occurs anywhere in it (a comment is a verbatim source substring, so a comment ID is always a match in the whole text; docstrings are always extracted because their decoded value can differ from the source text); (3) each URL or author-year regex is guarded by a `needle in text` test on its leading literal (`_required_literal`, disabled for alternation or case-insensitive patterns); (4) `file_ids` is memoised per process on a BLAKE2b digest of the file content, so the key holds no path, root or mtime, a changed file is never served stale, differently-rooted calls cannot share state, and every call returns a fresh dict. Invariant: `build_map` output is byte-identical to the unoptimised code on the real repository (golden JSON of rows, Markdown and CSV compared with `cmp`). Measured effect (Python 3.12.3, cold process): one `build_map` about 4.4 s to about 1.9 s; warm repeat in the same process about 0.24 s; the real-repo determinism test about 8.9 s to about 2.1 s and the committed-map test about 4.7 s to about 1.8 s standalone. Regression: `FastPathEquivalenceTests` in `tests/test_literature_code_map.py` pins the fast path against a retained `ast.walk` plus full-tokenise reference on synthetic sources, including escaped and implicitly concatenated docstrings.

## 2026-12-03 — filter title/year/author candidates by parsed year

Group master rows once by their existing parsed publication year. Skip register entries with no parsed author-year and only offer same-year candidates to the unchanged full title/year/author predicate. Preserve iteration order, DOI precedence, existing citation rules, and output bytes. The source guide now accurately describes tracked-file selection and the limited author/URL matching already implemented. No bibliographic record, reading status or engineering parameter is changed.

Executed isolated transcribed comparison in CPython 3.13.5 Linux x86_64: 13 synthetic register entries, 103 synthetic master entries, seed 1203, one pre-existing DOI link. All ordered matching pairs agreed for 200 randomized year assignments and shuffled master orders. Seven alternating benchmark pairs including bucket construction: median 9.922275 ms to 0.446679 ms (22.21x); 1,338 to 34 full predicate calls, 15 matching pairs in both. Scope is title/year/author linking only, not entire source scanning or solver timing. Actual tracked-tree full-map differential regression and fresh CI pending. Evidence: `engineering/agent_edits/2026-12-03/literature-year-candidates.json`.

## Numerical integration coverage (2026-12-05)

Run `python tools/audit_literature_code_map.py --integration-json` to print a machine-readable source-by-source join of the live citation map and the canonical generated verified-value CSV. It counts each master source and numeric key once, retains aliases without duplicating their values, reports every existing Check category and shows zero-row sources for applicability review. Duplicate keys, unresolved source IDs and unknown status values are rejected. It does not write outputs, read private papers or approve a model. Run `python tools/build_verified_values_register.py --check` separately to verify register freshness. Existing citation-map generation and --check output remain unchanged. Tests cover aliases, zero-row sources, invalid data and full-registry row reconciliation.

## Full inventory reconciliation

`python tools/audit_literature_code_map.py --inventory-json` joins all master entries to the canonical reading classifier, numerical coverage and citation mapping. It rejects stale or duplicate pending IDs and returns input-register SHA-256 values, without copying private PDF notes or opening original PDFs. Use `python tools/build_remaining_literature_list.py --offline` to refresh pending entries after actual source review. Existing `--integration-json` and generated citation maps remain unchanged. This is a bounded L037 FAIR metadata and L028 reproducibility application, not a FAIRness certification or engineering acceptance.

## Dated PDF file reconciliation (2026-12-05)

The existing `--inventory-json` report now joins the dated uploaded PDF file inventory, when present, with the canonical source IDs and recorded reading status. It reports every file row, recorded duplicate link, candidate ID (unverified), unmatched row count, distinct reported SHA-256 prefix groups, wholly unmatched groups and conflicting source IDs in a group. The input CSV is hashed; a missing dated register is explicit. Unknown assigned IDs, malformed prefixes, duplicate filenames and invalid duplicate links fail the audit. Conflicts remain visible and are never resolved automatically. Prefix equality is not full-byte identity, and source-level reading status does not establish reading of a particular copy. The audit neither opens PDFs nor verifies original bytes or adopts numerical parameters. Existing citation maps are unchanged. Seven synthetic helper tests were executed locally (new function absent before implementation, seven passed after); actual tracked-tree integration and full CI remain pending.

## Project-owned inventory reports

```powershell
python tools/audit_literature_code_map.py --project "D:/Thesis/PrivateExport"
```

Select an existing export or a directory within one of its analysis stages. The project mode resolves the owning export, checks the same joined inventory as `--inventory-json`, then creates a new `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/LITERATURE_INVENTORY_AUDIT/<run-id>/`. A stale remaining-verification register exits `2` before creating a run. `AUDIT_REPORT_DIR` identifies the run's `02_RESULTS` directory.

| File | Use |
| --- | --- |
| `LITERATURE_INVENTORY.json` | Full joined catalogue, reading evidence counts and input-register hashes, including the dated PDF file inventory when available |
| `LITERATURE_COVERAGE.csv` | One row per master source ID with `reading_evidence`, citation status, numerical counts by status and project acceptance, encoded as UTF-8 with a BOM for Excel |
| `READ_FIRST.md` | Counts by reading evidence category, links to the reports and acceptance scope |

Use `reading_evidence` in both `--inventory-json` and project reports to distinguish `RECORDED_FULL_TEXT`, `RECORDED_LEGACY_MARKER`, `PENDING_SCOPE` and `PENDING_NO_FULL_READ`. The delivery workbook uses the same catalogue classifier. For compatibility, `recorded_read_status` and `recorded_full_text_count` still group explicit full-text notes and inherited markers. The `pending_full_text_count` field includes both pending categories. These are catalogue records of reading scope. [Reading classifier](build_remaining_literature_list.py.md) · [Reading evidence review](../../../engineering/agent_edits/2026-12-08/06-research-reading-evidence.json)

The writer stages the three reports, refuses existing or linked output files, and publishes the JSON index last. A failure during publication can leave companion files without the index. Retain that evidence and rerun into a new project diagnostics run. The manifest in `00_INPUT_SOURCE` records the tool's hash, solver status `INCOMPLETE` on successful publication and engineering acceptance `NOT_VERIFIED`. This mode leaves the repository's generated citation maps and canonical literature registers intact. [Folder review and findings](../../../engineering/agent_edits/2026-12-07/06-research-inventory-output.json)
