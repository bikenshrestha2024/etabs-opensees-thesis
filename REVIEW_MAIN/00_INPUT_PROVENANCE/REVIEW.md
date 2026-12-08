# RV-PROV-001 — EDB and workbook source identity
**Priority:** P0 | **Status:** OPEN_HIGH

**Observed:** Source workbook `SCALING SUMMARY!B14/B15` carries Aw-X≈1.9582936 m² and Aw-Y≈2.2030803 m², but `B4` refers in several runs to a different saved SERVICE model while the selected EDB is ULTIMATE. A later ETABS Linked output said SAME_EDB_PATH_REFERENCE; a path match alone does not prove identical bytes or analysis state. Git LFS pointers surfaced when ZIP exports omitted the original workbook.

**Engineering judgment:** Matching an EDB pathname, nominal wall thickness or a copied Excel calculation is not validation of the loaded model. A ULS/SLS comparison is invalid if gravity, mass, diaphragm, material modifiers, case settings or geometric state differ.

**Required evidence:** EDB and workbook SHA256 before/after, export manifest and source-cell references; actual ETABS OAPI current model path, saved file hash, material sections, load patterns, mass source, end offsets, support DOFs, case settings and timestamp; generated OpenSees model and script revision; precise ULS/SLS distinction.

**Acceptance:** independent identity and configuration checks, zero silent substitutions, explicit mapping for each model state. Preserve original sources read-only.

## Current conversion audit

The import worker writes `01_ETABS_EXPORT/00_MANIFEST/Optional_Workbook_Conversion_Audit.json` under the owning export. Each role records whether its source is registered, present, an LFS pointer, SHA-256 verified, or rejected for a hash mismatch. When `PROJECT_SOURCES.private.json` exists in the same manifest folder, it controls the audit's optional workbook identities. Keep the report private because it can contain local registry paths.

The worker skips optional pointers during conversion. Use the explicit workbook evidence workflow to recover a tracked pointer or select the original workbook with the registered digest. Native EDB, workbook cell and ULS/SLS equivalence checks remain open. [Source guide](../../docs/source/components/inputs/lfs_workbook_recovery.py.md) · [Folder review and findings](../../engineering/agent_edits/2026-12-07/00-input-provenance-output.json)

## Dated source fingerprint review

On 8 December 2026, three supplied EDB copies and one EBK produced the same SHA-256 from 5,539,909 bytes each. That digest matched the EDB identity in three local incomplete import markers and all three associated conversion audits. Each audit left conversion unblocked and reported four optional workbook roles without registered sources. The recorded successful Windows model-only transfer still requires an independent check of its original `IMPORT_COMPLETION.json` against the exact assembly report and matching EDB. The original Windows marker and report were unavailable in the inspected workspace and Drive results. [Recorded Windows transfer](../../docs/validation/20261207_NLTHA_COMPONENTS_AND_THREE_LOTS.md#windows-transfer-and-independent-openseespy-run)

Rehashed the complete 530,969,448-byte ULS full-table workbook and matched the Git LFS pointer's digest and size. Read-only Excel inspection found 164 worksheets. Five other tracked workbook files matched their respective Git blobs by SHA-256. The ULS and SLS scaling workbooks store the same Aw values in `SCALING SUMMARY!B14/B15`, while `B4` names the ULTIMATE and SERVICE EDB respectively. The check establishes file identity. The original model-aligned V10.7 workbook and its model binding remain open. [Fingerprint register](SOURCE_FINGERPRINT_REVIEW.csv)

The private Excel delivery register's **Input provenance** tab shows these dated findings. Use **Files** to locate the private readback and native transfer artifacts when available. Use **Saved runs** with package verification enabled to see EDB, assembly and import receipt fingerprints recorded in the linked Stage 38 status. Reconcile those values against the same source export before using the comparison. [Thesis workflow and evidence index](../../docs/00_THESIS_DELIVERY_INDEX.md) · [Excel register instructions](../../docs/source/tools/build_thesis_delivery_workbook.py.md)

For an independent readback, build the workbook with the original export root and EDB selected together. The **Selected source** tab validates the receipt's assembly report and EDB hashes and separately checks the model-aligned workbook registration. The follow-up replay on a local export reported an incomplete import and no workbook registration. Independent Windows transfer binding remains open. [Readback instructions](../../docs/source/tools/build_thesis_delivery_workbook.py.md#recheck-one-original-etabs-export)
