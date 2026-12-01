# Native ETABS EQX/EQY and PDelta table extraction

**Canonical source:** [`components/validation/etabs_eq_pdelta_native_extract.py`](../../../../components/validation/etabs_eq_pdelta_native_extract.py)

## Function and evidence boundary

Queries already saved native ETABS cases, step-qualified reactions and table headers. Saves case-aware evidence without modifying EDB or initiating design. Synthetic tests must provide a SapModel.LoadCases mock when the extractor accesses that object. ETABS v23 native API output must be validated, not assumed.

## Local review ZIP

The read-only launcher publishes a timestamped extraction containing native
CSV tables, JSON identity and index files, and logs. Its local review ZIP under
`07_EXPORT_ZIP` includes `UPLOAD_MANIFEST.json` and the selected files. The
manifest lists files larger than 250 MiB that remain in the extraction folder.
Before publication, the launcher reopens the staged ZIP and verifies its
complete member list, manifest bytes, file sizes, CRC and SHA-256. If
compression or verification fails, the launcher retains the extraction and
writes `ETABS_EQ_Extraction_Error.log`. [Read-only launcher](../../../../tools/ETABS_EQX_EQY_PDELTA_EXPORT.py) · [Routing guide](../../../architecture/20261122_CANONICAL_REVIEW_ZIP_ROUTING.md)

## Engineering acceptance

Source-file syntax and synthetic Python unit tests are separate from project-level ETABS↔OpenSees equivalence. Verification of the original EDB/Excel SHA, native 32-node support reactions, EQX/EQY/PDelta results, OpenSees solver convergence, and NBC 105:2025 acceptance remains **NOT VERIFIED** until original project evidence is generated and reviewed. Keep current filename schema and source code intact unless a complete tested migration is approved.

## Developer discipline

Read [canonical engineering rules](../../../../engineering/rules/CORE_RULES.md), current entry points and related tests before editing. Do not duplicate existing implementation, silently change physical loads or modify the original EDB. Record detailed run logs, source table names, units and files in one evidence folder. This guide documents current intended responsibility; it does **not** certify every branch or native case has been inspected.

## 2026-12-01 — docstring and citation pass

Added docstrings to 5 previously undocumented definitions.
Documentation only; behaviour unchanged (AST identical with docstrings stripped).
Limitation: Private helpers only; native table and case extraction needs ETABS and was not run here.
