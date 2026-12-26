> **How the stiffness is calculated** [Review note of 25 December 2026](../REVIEW_MAIN/09_ENGINEERING_QA/06_STIFFNESS/README.md) with [Excel](../REPORTS/ALL_LAYOUTS/STIFFNESS/Stiffness_Basis.xlsx) and [Word](../REPORTS/ALL_LAYOUTS/STIFFNESS/Stiffness_Basis.docx). Corrected on 26 December: with coupling beams as beam elements, M3 has soft storeys in X.
>
> **Current building** [Sizes and checks of M0 to M6](../docs/validation/20261226_CURRENT_BUILDING/README.md), 26 December 2026. **Before it** [84 × 15 mm ribs, stronger beams above the braces](../docs/validation/20261226_SHS350x16_R84x15_SIZES/README.md). **Earlier step** [Same sizes and same bars in M0 to M6](../docs/validation/20261225_COMMON_BARS/README.md) with [Excel](../REPORTS/ALL_LAYOUTS/COMMON_BARS/20261225_SHS350x16_R90x14/Common_Bars.xlsx) and [Word](../REPORTS/ALL_LAYOUTS/COMMON_BARS/20261225_SHS350x16_R90x14/Common_Bars.docx), and [why the braces have ribs](../docs/validation/20261225_SHS350x16_R90x14_SIZES/README.md). **Wall shear in the nonlinear runs** [What NBC 105 asks and what can be done](../docs/validation/20261225_WALL_SHEAR_NLTHA/README.md). **Coupling beams are beam elements in every analysis** [Best practice, model and checks](../docs/validation/20261225_COUPLING_BEAMS_AS_BEAM_ELEMENTS.md). **Coupling beams and §9.3** [Clause check of Annex A §§5.2, 5.5 and §9.3](../docs/validation/20261225_COUPLING_BEAM_AND_NLTHA_CLAUSES/README.md).
>
> **Steel plates inside the shear walls** [Review note of 26 December 2026](../REVIEW_MAIN/09_ENGINEERING_QA/08_WALL_STEEL_PLATES/README.md). One 28 mm plate in every wall pier of M0 to M6.
>
> **How the dampers are sized** [Review note of 25 December 2026](../REVIEW_MAIN/09_ENGINEERING_QA/07_DAMPER_SIZING/README.md) with [Excel](../REPORTS/ALL_LAYOUTS/FVD_SIZING/20261225_SHS350x20/FVD_Sizing.xlsx) and [Word](../REPORTS/ALL_LAYOUTS/FVD_SIZING/20261225_SHS350x20/FVD_Sizing.docx).

> **X wall length 12 m** [Completed geometry review](../REVIEW_MAIN/02_ESM/Aw_Validation/20261112_EXPORT_NODE_GEOMETRY_REVIEW_COMPLETED.md) and [correction of 24 December 2026](../docs/nbc105/WALL_GROUPING_AW_METHOD.md). Each X wall is one connected 12 m wall with two doors. Do not return to four 6 m walls.

> **Gravity P0** [Dated 32/76/97 source and support redistribution review](../REVIEW_MAIN/01_GRAVITY/20261112_GRAVITY_GUI_AND_LOAD_PATH_EVIDENCE_REVIEW.md). The reviewed cases balance global reactions. Foundation reaction and element load-transfer equivalence remain unresolved.

> **NBC 105 load purposes** [Full gravity, seismic weight and linear history preload](NBC105_2025_LOAD_CASE_PURPOSE_GUIDE.md). Compare matching purposes and live-load factors when assessing ETABS/OpenSees differences.

> **New Kobe linear-history evidence:** [full XY/YX pair review, drift and modal provenance](../REVIEW_MAIN/05_LINEAR_TH/20261112_KOBE_FULL_PAIR_TIMING_DRIFT_AND_PERIOD_AUDIT.md). Both cases completed; performance and engineering acceptance remain distinct.

# 07 — Thesis engineering review and discrepancy control

**Canonical numbered navigation:** `07_REVIEW_MAIN/`.  
**Authoritative historical issue records:** [`REVIEW_MAIN/`](../REVIEW_MAIN/README.md).

This numbered folder is the **front door** to the thesis review backbone. Existing review files remain in `REVIEW_MAIN/` for compatibility with source links, scripts, output manifests, saved local paths and historical evidence. This is a deliberate **navigation alias, not a duplicate review store**, and it does not claim that structural validation has passed.

## Current review case directory

| ID | Workstream | Issue register | Decision focus |
|---|---|---|---|
| 00 | Original source and input identity | [Input provenance](../REVIEW_MAIN/00_INPUT_PROVENANCE/REVIEW.md) | EDB/workbook and source SHA, LFS identity |
| Model | Model export and library | [Model review](../REVIEW_MAIN/00_MODEL/REVIEW.md) | Assembly config and material-library workbook provenance |
| Import | ETABS source conversion | [Import review](../REVIEW_MAIN/01_ETABS_IMPORT/REVIEW.md) | Export completion and post-import workbench actions |
| 01 | Gravity | [Gravity](../REVIEW_MAIN/01_GRAVITY/REVIEW.md) | 32/76/97 support checks and load transfer |
| 02 | Equivalent static method | [ESM](../REVIEW_MAIN/02_ESM/REVIEW.md) | Source Aw/T1 workbook and seismic force |
| 03 | Modal | [Modal](../REVIEW_MAIN/03_MODAL/REVIEW.md) | T1 X/Y, mass and source stiffness |
| 04 | Modal response spectrum | [MRSM](../REVIEW_MAIN/04_MRSM/REVIEW.md) | CQC, force/drift, ETABS equivalence |
| 05 | Linear time history | [LTH](../REVIEW_MAIN/05_LINEAR_TH/REVIEW.md) | Paired XY/YX completion, damping and speed |
| 06 | Nonlinear time history | [NLTHA](../REVIEW_MAIN/06_NONLINEAR_TH/REVIEW.md) | First-step core-wall failure and materials |
| 07 | ETABS/OpenSees cross-model evidence | [Comparison](../REVIEW_MAIN/07_ETABS_OPENSEES/REVIEW.md) | Matched physical source and demand |
| 08 | Software/security | [Software/security](../REVIEW_MAIN/08_SOFTWARE_SECURITY/REVIEW.md) | GUI, logs, ZIP export and protection |
| TH | Cross-cutting time-history research | [History reviews](../REVIEW_MAIN/07_TIME_HISTORY/REVIEW.md) | Saved workbook routing, performance and full-height bay verification |
| 09 | Engineering Q&A | [Engineering Q&A](../REVIEW_MAIN/09_ENGINEERING_QA/README.md) | Code basis, stiffness, gravity purpose, P-Delta and saved evidence locations |
| Audit | Repository audit | [Repository audit review](../REVIEW_MAIN/09_REPOSITORY_AUDIT/REVIEW.md) | Active inventory, source identity and report publication |
| Handoff | Module handoff and readiness | [Handoff review](../REVIEW_MAIN/09_SOFTWARE_SECURITY/REVIEW.md) | Readiness report ownership and source-bound evidence |
| 90 | Standard issue record | [Issue template](../REVIEW_MAIN/90_TEMPLATES/ISSUE_TEMPLATE.md) | Reproducible discrepancy closure |

The nested `07_TIME_HISTORY` folder predates this navigation layer and overlaps with 05/06 topics. Preserve its original reports and cross-link them; do not merge/move them without reviewing links and citations.

## Saved-case review outputs

For an ETABS comparison of one completed Modal, ESM, or MRSM run, select that run or its `02_RESULTS` folder. Both selections publish the comparison under the same run path in `08_ETABS_COMPARISONS/RUNS`. Choose the export root to browse project-wide evidence. [Comparison guide](../docs/source/components/validation/etabs_comparison.py.md)

Modal and area-integration evidence ZIPs publish to the owning `07_EXPORT_ZIP` after CRC and SHA-256 verification. If a no-overwrite export finds an existing name, the previous archive stays available. [Software and security review](../REVIEW_MAIN/08_SOFTWARE_SECURITY/REVIEW.md#2026-12-07--local-evidence-zip-publication)

Open **ULS/SLS drift / deflection + combination / PDelta review** in the workbench or **Compare saved drift + deflection** in the saved-results window. Each refresh writes a new review under `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/SAVED_CASE_REVIEW/` in the owning export. The workbook and JSON are in `02_RESULTS`, and the GUI plot is in `04_FIGURES`. The chart keeps curves separate by source file, case, direction and floor edge, and gives storeys and elevations their own panels. Start with the workbook's **Read errors** tab for missing or incompatible evidence. Structural acceptance remains `NOT_VERIFIED`. [Output guide](../docs/source/components/validation/case_review.py.md) · [Folder review and findings](../engineering/agent_edits/2026-12-08/07-saved-review-curves.json)

## How review supports the thesis

**What:** maintain an evidence-backed record of each model discrepancy, uncertainty, decision and independent verification.

**When:** after every source change, failed computation, disagreement with ETABS, sensitivity exception or proposed acceptance decision; before advancing to full M0–M6 runs.

**Why:** a successful import, gravity equilibrium, solver return code or one history orientation must not be mistaken for a validated nonlinear high-rise model.

Use the standard issue record to connect the selected run, source identities, case-local evidence, correction and reviewer decision. Store private binaries with the case and use redacted references in the review. [Issue template](../REVIEW_MAIN/90_TEMPLATES/ISSUE_TEMPLATE.md)

**Where:** begin here, follow links to the authoritative `REVIEW_MAIN/<case>/` file; model-bound private evidence remains under the user's existing local analysis output root. Do not relocate files purely to change numbering.

**Which:** source EDB, original NBC 105 calculation workbook and exact cells/SHA, ETABS comparison, calibrated material model, matched waveform identities, XY/YX case/state and code clause/DOI.

**Who:** the researcher gathers reproducible evidence; an independent qualified structural/earthquake reviewer judges physical adequacy; the software maintainer preserves code/regression provenance. Unknown actual signatories must remain unassigned.

## Priority blockers

1. NLTHA first-step X-direction RCC core-wall failure and wall-region/material provenance.
2. Independent ETABS/OpenSees gravity, mass, section and support comparison.
3. Full paired XY/YX record completion and linear/transient performance equivalence.
4. Source-verified FVD/BRB and wall calibration, ground-motion provenance and NBC clause acceptance.
5. Only then assess planned M0–M6 full-duration research matrix and sensitivity results.

See [P0–P2 thesis workboard](../docs/review/20261112_THESIS_DELIVERY_WORKBOARD.md), [engineering gates](../engineering/rules/ENGINEERING_GATES.md) and [thesis knowledge base](../KNOWLEDGE_BASE/README.md).

## Rename policy

- **Now:** `07_REVIEW_MAIN` is the numbered navigation entry; existing `REVIEW_MAIN` is the authoritative storage directory.
- **Later, only if warranted:** a true move of 40+ entries requires finding all import/callers, Markdown links, scripts, output readers, archival and local Windows paths, plus source SHA and CI test evidence. Do not delete the original directory before a compatibility migration has been validated.
- This directory does **not** duplicate issue files; all edits to review cases should continue in the original authoritative location.
