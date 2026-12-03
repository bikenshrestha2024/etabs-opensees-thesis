# audit_nltha_literature_use.py — NLTHA literature use map

**Python source:** [tools/audit_nltha_literature_use.py](../../../tools/audit_nltha_literature_use.py)
**Previous Git blob SHA:** b84f4dbcb0e8bd3737164fbb18217ab6e3c34b28 (before the 2026-12-03 optimization; current source identity is recorded by Git and CI).
**Review status:** Source written and covered by `tests/test_nltha_literature_use_map.py`. Metadata and source text only; no PDF is opened.

## What it implements
Reads every `[REF ...]` tag in `components/nonlinear_time_history/*.py`, resolves each to a source through `LITERATURE/NLTHA_SOURCE_KEYS.csv` (master-index IDs L###, register IDs R##, author-year keys, official documentation) and writes `LITERATURE/NLTHA_LITERATURE_USE_MAP.md` and `.csv`: sources with the modules that cite them, sources cited in code but missing from the master index, module coverage and unresolved tags. A tag naming a repository file counts as an internal cross-reference, not a literature source.

## Rules the tests enforce
Every module has a module-docstring tag (`[REF none: reason]` is allowed with a reason of at least 20 characters); no tag is unresolved; every cited L and R ID exists; the key catalogue is well formed; sources marked not indexed are not in the master index; the committed map equals the generator output.

## Limits
A citation records provenance, not validation, and does not show a PDF was read here. Clause numbers and page references inside tags are as the code states them and are not checked against the source. Author-year matching is by text, so a misspelt key is reported as unresolved rather than guessed.

## How to use
`python tools/audit_nltha_literature_use.py` regenerates the map; `--check` exits 1 when it is stale. Add a row to `NLTHA_SOURCE_KEYS.csv` before citing a new source.

## 2026-12-03 — incremental citation location and local resolution reuse

Count newlines between successive regex match starts instead of rescanning each full source prefix. Retain the exact one-based line numbers, tag normalization, source resolution and occurrence counts. Within a single module scan, reuse the resolver result for repeated normalized tag text; no persistent cache, no cross-module or cross-catalogue reuse. The CSV and Markdown outputs must remain byte-identical under the existing freshness gate. Added 100 seeded mixed-tag fixtures against the original prefix-count expression and a real temporary-module fixture covering repeated indexed, internal and unresolved tags. No timed speedup or physical validation is claimed. Evidence: `engineering/agent_edits/2026-12-03/nltha-citation-scan.json`.

### Regression fixture provenance

Synthetic citation strings in the added tests encode their opening bracket as a Python hexadecimal escape. The runtime fixture text, expected line numbers, source counts and assertions are unchanged. The general literature-code map intentionally scans raw source tags, including strings; the escape avoids misclassifying test data as actual research usage. No changes to either scanner's matching policy or freshness checks. CI run 47124294043 identified the stale map (2,965 passed, 1 failed, 7 skipped); fresh CI is required after this correction.

## 2026-12-03 — three-digit indexed source coverage and wall-map refresh

The previous NLTHA source key pattern and indexed-kind checks accepted only L000–L099. The master catalog now includes L100–L103. Use the complete three-digit ID pattern consistently in the catalogue, renderer and test coverage; an absent matching ID remains indexed and must fail the existing membership assertion when cited, not disappear silently. Reject embedded and overlength IDs. No reading or adoption status changes. Scanned all 32 current NLTHA source files at the pinned production revision and found no existing tags containing L100–L999. The wall projection change retains all nine tags; its generated module coverage line count increases from 442 to 443, so only that Markdown row changes and the CSV source counts remain unchanged. The failed freshness test is preserved and fresh CI is required.
