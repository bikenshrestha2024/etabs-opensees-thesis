# file_hashing.py — source documentation

**Python source:** [components/shared/file_hashing.py](../../../../components/shared/file_hashing.py)
**Subsystem:** Provenance utilities (solver independent)
**Priority:** P2 — pure function, fully covered by a deterministic test

## Responsibilities and contracts
`sha256_file(path)` returns the lowercase hex SHA-256 of the exact file bytes, read in 1 MiB blocks. It raises `OSError` as `open` does. Twenty-one helpers that previously carried identical copies of this loop now delegate to it and keep their original names, so no caller changed. The list is `DELEGATING_HELPERS` in the module.

Helpers with a different contract are deliberately not delegated: `components/inputs/project_workbooks.py` second `digest` (returns raw bytes), `components/model/readiness.py::_file_sha256` (raises `BindingUnreadableError`), `components/nbc105/annex_c_zoning.py::_sha` (hashes normalised text, not a file).

## Verification
`tests/test_shared_file_hashing.py` checks empty, small and multi-block files against `hashlib`, the missing-file error, and that every delegating helper returns the same digest. A SHA-256 match proves file-byte identity only; it is not structural equivalence or engineering acceptance.

## Research and standards
No literature basis: standard-library SHA-256 over file bytes. Source identity rules: [thesis acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md).

[Module documentation index](../../00_SOURCE_GUIDE_INDEX.md)
