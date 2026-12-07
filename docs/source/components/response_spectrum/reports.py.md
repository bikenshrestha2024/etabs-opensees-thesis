# reports.py — source documentation

**Python source:** [components/response_spectrum/reports.py](../../../../components/response_spectrum/reports.py)
**Git baseline content SHA:** d136a968b6dfb5fbe418db5e414873a5f4902c9d
**Subsystem:** Modal response spectrum and NBC scaling
**Priority:** P1 — verify with unit/integration tests

## Responsibilities and contracts
Part of the response_spectrum implementation subsystem. Check the exact classes/functions, argument names, return structures and imported callers in the linked source before altering its interface. This guide documents engineering verification obligations, not an already-completed API test.

## Source, inputs, units
Document original ETABS export path/SHA, declared kN-m-s model units, stress conversion, local axes, accepted coordinate/section mapping and any third-party scientific input. Do not substitute nominal reinforcement, material grade or a literature benchmark for tested project data.

## Outputs and failure conditions
Capture source commit SHA, model/ground-motion fingerprint, ULS/SLS, record orientation, completed physical duration, solver diagnostics, exception traceback and linked reports. Mark failed or truncated runs and do not include them in thesis rankings.

Both a manifest-backed run folder and its `02_RESULTS` folder select that run's `MRSM_Results_V132.json`. A missing selected file leaves the report empty even when sibling runs have saved responses. Excel, plots and processing metadata publish in the selected run's `02_RESULTS`. Choosing the stage or an export root retains the multi-run browser. [Shared output path guide](../inputs/output_layout.py.md)

## Checked workbook publication

The derived `MRSM_Results_V134.xlsx` is saved to a temporary `.xlsx.tmp` file beside its destination. Both review ZIP collectors exclude it. The shared publisher opens the staged workbook in read-only mode, checks that all expected sheets open in order, hashes the file, and atomically replaces the final workbook. An interrupted save, failed validation, or failed replacement leaves an existing workbook intact. After resolving the file or storage issue, use the same saved report action to retry. Plot export follows workbook publication on its existing path. [Shared workbook publisher](../gravity/workbook_publishing.py.md) · [MRSM engineering review](../../../../REVIEW_MAIN/04_MRSM/REVIEW.md)

## Research and standards
Relevant register IDs: R10. Consult [research reference register](../../../00_RESEARCH_REFERENCES.md). These identify potentially applicable publications, not proof of parameter calibration or test reproduction.

## Regression acceptance
Review source syntax and imports, create a focused unit test, then run an isolated OpenSeesPy component or ETABS-comparison benchmark where applicable. For full-building NLTHA require all [thesis acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md).

[Module documentation index](../../00_SOURCE_GUIDE_INDEX.md)


## 2026-11-12 NBC 105:2025 §5.5 audit and canonical saved-result choice

`saved_cases` prefers only current `MRSM_ULS/MRSM_Results_V132.json` and `MRSM_SLS/MRSM_Results_V132.json`, and excludes `Organized_Results`, `Seismic_Review_Packages`, `Gravity_Evidence_Upload`, `ETABS_Comparison_V148` snapshots during fallback search. Deduplicates by state, case and model fingerprint. Previously `rglob` could display repeated curves for duplicated report copies. Regression: `tests/test_mrsm_saved_report_deduplication.py`.

Per-case Excel now includes `NBC 5.5 Deflections` with elastic raw master displacement, design master displacement and ratio, elastic and design drift ratios, ULS limit 0.025 / SLS 0.006 and physical acceptance left open. NBC §5.5.1.1 requires ULS ESM/MRSM deflections ×Rμ, §5.5.1.2 requires unamplified SLS deflection; §5.5.3 uses effective §3.4 stiffness. Force-only MRSM base-shear scale is not reapplied to displacement/drift. Native ETABS unamplified solver displacement must only be compared with unamplified OpenSees response; do not accidentally multiply Rμ twice. CQC envelopes are non-concurrent. Official source: https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf, pp.36–37.


2026-11-26: the saved MRSM reader now rejects different model, support, seismic mass, gravity or numerical implementation identities within one limit state, even when case keys do not overlap. ULS and SLS may retain independent model hashes, and their pairing is not independently established by a report. Missing states and missing nodal envelopes are explicitly labeled in plots; workbook summary counts each state's saved cases. State-specific Open Excel does not fall back to an unrelated combined/first-found workbook. This is report provenance and missing-data handling, not numerical or NBC acceptance.

Current-main reconciliation retains the canonical drift-limit function and existing error-message compatibility. Both available implementation identifiers and drift basis are compared separately. This is saved-report provenance, not native equivalence.

## 2026-11-30 — case-bound deformation evidence
Both saved plots and Excel use the same deformation reader. A declared deformation SHA256 requires the exact same bytes and case/state/model identity; missing or replaced files block the report. Legacy files without the field remain readable, explicitly labeled LEGACY_UNBOUND, and missing legacy envelopes are labeled MISSING. Plotting respects declared unavailable DOFs. This is evidence binding, not physical validation.


## 2026-12-01 — fixed-column-width report optimization

The report previously iterated every cell in every worksheet through `ws.columns` merely to set a constant width of 22. The replacement enumerates the original maximum column count and resolves each letter using public openpyxl APIs. The existing summary M-column width of 65, filter, freeze pane, header styles, all data, charts, source-case validation and output names are unchanged. Generated sheets contain populated header and response rows; the new loop need not instantiate unused cells in shorter leading rows. No source model or saved responses are modified.

Actual local isolated benchmark: Linux CPython 3.13.5 / openpyxl 3.1.5; 66,582 data rows (6 × 11,097) plus one 13-column header; each row `['ULS','X_E0',i,1.1,2.2,3.8*(i%25),i*1.23456789012345e-7,0.,0.,None,None,None,'Envelope']`. One preconstructed sheet, warm-up of both functions, seven alternating repetitions of width assignment only. Original median 456.007836 ms; new 24.257352 ms (18.799x). Worksheet construction, save, full reports and native solver not timed. Separate serialization test on a 1,000-data-row sheet plus summary with four short leading rows, header and data: all six internal xl/ ZIP members equal byte-for-byte. Whole ZIP metadata/timestamps not compared. Peak memory not measured. Deterministic regression in tests/test_mrsm_saved_report_deduplication.py compares xl/ members and forbids the optimized path from traversing Worksheet.columns. Three public reference-tag exceptions resolved, without weakening the checker.
