# RV-PROV-001 — EDB and workbook source identity
**Priority:** P0 | **Status:** OPEN_HIGH

**Observed:** Source workbook `SCALING SUMMARY!B14/B15` carries Aw-X≈1.9582936 m² and Aw-Y≈2.2030803 m², but `B4` refers in several runs to a different saved SERVICE model while the selected EDB is ULTIMATE. A later ETABS Linked output said SAME_EDB_PATH_REFERENCE; a path match alone does not prove identical bytes or analysis state. Git LFS pointers surfaced when ZIP exports omitted the original workbook.

**Engineering judgment:** Matching an EDB pathname, nominal wall thickness or a copied Excel calculation is not validation of the loaded model. A ULS/SLS comparison is invalid if gravity, mass, diaphragm, material modifiers, case settings or geometric state differ.

**Required evidence:** EDB and workbook SHA256 before/after, export manifest and source-cell references; actual ETABS OAPI current model path, saved file hash, material sections, load patterns, mass source, end offsets, support DOFs, case settings and timestamp; generated OpenSees model and script revision; precise ULS/SLS distinction.

**Acceptance:** independent identity and configuration checks, zero silent substitutions, explicit mapping for each model state. Preserve original sources read-only.

## Current conversion audit

The import worker writes `01_ETABS_EXPORT/00_MANIFEST/Optional_Workbook_Conversion_Audit.json` under the owning export. Each role records whether its source is registered, present, an LFS pointer, SHA-256 verified, or rejected for a hash mismatch. When `PROJECT_SOURCES.private.json` exists in the same manifest folder, it controls the audit's optional workbook identities. Keep the report private because it can contain local registry paths.

The worker skips optional pointers during conversion. Use the explicit workbook evidence workflow to recover a tracked pointer or select the original workbook with the registered digest. Native EDB, workbook cell and ULS/SLS equivalence checks remain open. [Source guide](../../docs/source/components/inputs/lfs_workbook_recovery.py.md) · [Folder review and findings](../../engineering/agent_edits/2026-12-07/00-input-provenance-output.json)

The private Excel delivery register provides links to the original artifacts. Use **Files** to locate the export completion and workbook conversion audit records. Use **Saved runs** with package verification enabled to see recorded EDB, assembly report and import receipt fingerprints for a verified response package. Check those fingerprints against the same source export before using a linked report in the comparison. [Thesis workflow and evidence index](../../docs/00_THESIS_DELIVERY_INDEX.md) · [Excel register instructions](../../docs/source/tools/build_thesis_delivery_workbook.py.md)
