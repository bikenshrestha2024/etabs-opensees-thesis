# file_hashing.py — source documentation

**Python source:** [components/shared/file_hashing.py](../../../../components/shared/file_hashing.py)
**Subsystem:** Provenance utilities (solver independent)
**Priority:** P2 — pure function, fully covered by a deterministic test

## Responsibilities and contracts
`sha256_file(path)` returns the lowercase hex SHA-256 of the exact file bytes. It opens the file in binary mode, hashes up to 8 KiB and uses Python's `hashlib.file_digest` reusable buffer when that prefix is full. The streaming call continues the same digest from the current file position. It raises `OSError` for file open and read failures. Twenty-one delegating helpers retain their original names in `DELEGATING_HELPERS`. The existing 21 registered delegates retain their contracts; the additional draft call-site migrations are not part of this PR. Short initial reads still continue until EOF. Historical draft benchmark evidence is preserved in `engineering/agent_edits/2026-12-03/shared-digest-isolation.json`; fresh timing is pending.

Helpers with a different contract are deliberately not delegated: `components/inputs/project_workbooks.py` second `digest` (returns raw bytes), `components/model/readiness.py::_file_sha256` (raises `BindingUnreadableError`), `components/nbc105/annex_c_zoning.py::_sha` (hashes normalised text, not a file).

## Verification
`tests/test_shared_file_hashing.py` checks empty, small and multi-block files against `hashlib`, the missing-file error, and that every delegating helper returns the same digest. A SHA-256 match proves file-byte identity only; it is not structural equivalence or engineering acceptance.

## Research and standards
No literature basis: standard-library SHA-256 over file bytes. Source identity rules: [thesis acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md).

[Module documentation index](../../00_SOURCE_GUIDE_INDEX.md)
