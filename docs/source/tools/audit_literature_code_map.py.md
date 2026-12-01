# tools/audit_literature_code_map.py — source guide

**What:** offline map from each reference (R01-R13 in `docs/00_RESEARCH_REFERENCES.md` and each ID or DOI in `LITERATURE/MASTER_LITERATURE_INDEX.csv`) to the `components/`, `src/` and `tests/` Python files that cite it, or `UNIMPLEMENTED` when none does.

**When:** after adding or removing a `[REF R##]` tag, DOI citation or master-index row, and before merge. `--check` exits 1 when the committed map is stale.

**Why:** the existing `LITERATURE/tools/audit_source_citations.py` indexes DOI and URL strings only. This tool adds register IDs, `[REF ...]` tags, comment and docstring IDs, and the code versus tests split, so unreferenced sources are visible. It is registered in `engineering/registry/CANONICAL_MODULES.csv` as NEW_WITH_JUSTIFICATION.

**How:** Python 3.12 standard library. Scans `*.py` by filesystem walk in sorted order (not `git ls-files`), so the output depends only on file content. IDs count only inside `[REF ...]` tags, comments and docstrings (plain string literals such as test data do not count). DOIs match case-insensitively with alphanumeric boundaries. Writes `docs/validation/LITERATURE_CODE_MAP.md` and `.csv`, byte-identical across runs, no timestamps. The output directory must be inside `--root`. It opens no PDF, uses no network and imports no solver.

**Where:** source `tools/audit_literature_code_map.py`; outputs `docs/validation/LITERATURE_CODE_MAP.{md,csv}`; tests `tests/test_literature_code_map.py`.

**Which:** only the two metadata files above and Python source files; `tests/test_literature_code_map.py` is excluded from scanning because it names every R-ID on purpose.

**Who:** software maintainer owns the tool; the thesis author owns the hand-reviewed [gap register](../../validation/DAMPED_OUTRIGGER_NLTHA_GAP_REGISTER.md).

**Limitations:** a citation is provenance, not validation. Author-year citations without an ID or DOI are not detected. `UNIMPLEMENTED` means not cited in the scanned folders; it does not mean the source is unused elsewhere (documents, notebooks, root-level scripts).

**Run:** `python tools/audit_literature_code_map.py` (write) or `python tools/audit_literature_code_map.py --check`.

**Performance (profile-guided, output byte-identical):** `cProfile` on the real repository showed `_docstring_and_comment_text` (full `ast.walk` plus full `tokenize` of every file) and the per-file author-year and URL regex searches dominating `build_map`. Four exact-equivalent changes: (1) docstring owners are found by walking statement containers only, in the same breadth-first order as `ast.walk`, so expression subtrees are never visited; (2) a file is tokenised for comments only when it contains `#`, and from `file_ids` only when some ID pattern occurs anywhere in it (a comment is a verbatim source substring, so a comment ID is always a match in the whole text; docstrings are always extracted because their decoded value can differ from the source text); (3) each URL or author-year regex is guarded by a `needle in text` test on its leading literal (`_required_literal`, disabled for alternation or case-insensitive patterns); (4) `file_ids` is memoised per process on a BLAKE2b digest of the file content, so the key holds no path, root or mtime, a changed file is never served stale, differently-rooted calls cannot share state, and every call returns a fresh dict. Invariant: `build_map` output is byte-identical to the unoptimised code on the real repository (golden JSON of rows, Markdown and CSV compared with `cmp`). Measured effect (Python 3.12.3, cold process): one `build_map` about 4.4 s to about 1.9 s; warm repeat in the same process about 0.24 s; the real-repo determinism test about 8.9 s to about 2.1 s and the committed-map test about 4.7 s to about 1.8 s standalone. Regression: `FastPathEquivalenceTests` in `tests/test_literature_code_map.py` pins the fast path against a retained `ast.walk` plus full-tokenise reference on synthetic sources, including escaped and implicitly concatenated docstrings.
