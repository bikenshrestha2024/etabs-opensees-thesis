# JSON documentation generator

Run `python tools/build_json_documentation.py` in a Git checkout. The generator
uses Git's tracked paths and the checked-out bytes of each JSON source outside
documentation directories. Each guide's field observations and SHA-256 come
from the same read. Untracked source files are excluded.

Two folders are not documented (`EXCLUDED_PREFIXES`, Phase 3 de-duplication, 2026-12-20): `archive/test_run_leftovers/`, byte-exact copies of a committed test-run export whose live sources have their own guides, and `engineering/agent_edits/`, change records already indexed by `engineering/agent_edits/INDEX.md` and `INDEX.csv`.

The command retains the generated guide paths under `docs/json/files/`
and publishes `docs/json/00_ALL_JSON_FILES.md` after the changed guides.
The shared refresh contract rolls back on a replacement error. Obsolete guides
are removed after successful replacement. If that cleanup fails, a later
`--check` reports the remaining files.

`--check` compares the expected guides and index without writing. Invalid or
unavailable tracked sources and missing or stale guides appear in the report.
The generated type observations are documentation for source review.
[Documentation method](../../json/00_DOCUMENTATION_METHOD.md)
