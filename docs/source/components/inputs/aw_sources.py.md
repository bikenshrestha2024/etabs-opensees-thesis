# aw_sources.py — implementation guide

**Source:** [components/inputs/aw_sources.py](../../../../components/inputs/aw_sources.py)
**Workstream:** 01 Import/geometry → 04 Modal / ESM period. Added on branch `improve/damping-energy-viz` (2026-11-07).

## What it does

Returns a labelled wall index Aw for the modal audit and ESM windows, so the fields are no longer blank when no same-EDB SCALING SUMMARY workbook exists. Sources, in order of authority:
1. **ORIGINAL_EXCEL_METHOD_ETABS_LINKED**: the newest `*_ETABS_LINKED_ESM.provenance.json` in the state's analysis folder. Its source EDB must be the export's source EDB (same path or same SHA256), its condition must match the limit state, and its direct thickness check must not be MISMATCH.
2. **OpenSees geometry candidate** from `opensees_nbc_sync._source_snapshot` (read-only), e.g. `PROVISIONAL_CONTINUOUS_PIER_DIAGNOSTIC`. This is never NBC acceptance.

A result from a different EDB is not auto-filled; it stays available through the explicit buttons with an identity warning. The modal GUI writes the chosen source to `Modal_<state>/Wall_Aw_Source.json`.

## References

NBC 105:2025 §5.1.2 (R10); docs/review/20261106_THESIS_EXCEL_METHOD_DECISION_REGISTER.md. Tag convention: [REF_TAG_CONVENTION.md](../../../../docs/REF_TAG_CONVENTION.md).

## Verification

Test: `tests/verify_aw_sources_and_thickness.py`. Fake-ETABS and synthetic-file tests only; a live ETABS session is not exercised.

[Guide index](../../00_SOURCE_GUIDE_INDEX.md) · [Thesis gates](../../../../docs/00_THESIS_ACCEPTANCE_GATES.md)


## 2026-11-22 source identity and selection hardening

An ETABS-linked Aw/T reference is **not** automatically source-qualified
because the recorded EDB pathname resembles the current EDB. The active
EDB file must exist and its actual SHA-256 must match a valid 64-hex
`source_edb_sha256` in the provenance JSON. If the digest is missing,
mismatched or the EDB is inaccessible, the record can only remain a
research-comparison reference. Existing values are not silently promoted.

When selecting among multiple verified ETABS-linked Aw provenance files,
`registered_project_source(..., "etabs_linked_audit")` takes priority
provided it passes current EDB identity and ULS/SLS checks. Newer
unregistered files sorted by modification time are only fallback candidates;
a copied old spreadsheet's mtime is never more authoritative than explicit
source registration.

Files are read-only, linked provenance paths are rejected, and no old
workbook or EDB is moved, renamed or overwritten. The matching EDB SHA
does not by itself prove that a current two-12-m X-wall opening/mesh
interpretation is NBC compliant; the grouped-wall geometry and engineering
acceptance checks remain independent.


## 2026-12-04 — one snapshot per resolver call

Reuse the OpenSees snapshot for the primary 12m check and geometry fallback when no linked workbook is eligible. The old path ran the importer twice. If the first snapshot fails, do not retry within the same resolution; report the error and retain existing independent workbook selection behavior. Each subsequent call reads fresh evidence. No persistent cache or changed numerical acceptance policy. Regression: `tests/verify_opensees_first_nbc_sync.py`.
