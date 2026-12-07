# MRSM response spectrum / CQC review

The saved MRSM Excel report now uses the checked workbook publisher shared with ESM and gravity. An interrupted write or invalid XLSX leaves the previous workbook available. A successful retry replaces it in the selected run's `02_RESULTS` folder. [Workbook publication guide](../../docs/source/components/response_spectrum/reports.py.md#checked-workbook-publication) · [Verification checkpoint](../../engineering/agent_edits/2026-12-07/04-mrsm-atomic-report-workbook.json)

The source review of `publish_workbook` checked same-directory staging, read-only workbook opening, streamed SHA256, replacement and cleanup. Gravity and ESM callers retain the default `.xlsx` staging suffix. The MRSM regressions verify that both review ZIPs exclude `.xlsx.tmp` files and contain the final workbook byte for byte. The ledger pins this review to the revised publisher blob. [Source review ledger](../../docs/review/ledger/semantic_review_attestations.csv) · [Gravity and mesh publication review](../01_GRAVITY/20261117_XLSX_ATOMIC_PUBLICATION_AND_SEMANTIC_EVIDENCE.md)

The 7 December 2026 folder review traced the selected MRSM run through the saved reports and both archive exporters. Selecting the run or its `02_RESULTS` folder now picks the same evidence and output owner. If a selected run lacks its response JSON, the report shows that the run has no saved response. [MRSM output guide](../../docs/programs/13_RESPONSE_SPECTRUM.md) · [Review checkpoint](../../engineering/agent_edits/2026-12-07/04-mrsm-review-selection.json)

**RV-RSA-001:** P0 OPEN_HIGH — ETABS native comparison missing
**RV-RSA-002:** P1 INVESTIGATE — base-shear scaling, edge drift and graph provenance

## Supplied ULS values (2026-11-11)
X centered Vraw=22586.5843613 kN; scaling S=1.1041063928. Y centered Vraw=16748.1890576 kN; S=1.5793191122. X and Y +5%/-5% accidental eccentricities yielded essentially unchanged reported **global base-shear magnitude**, which does **not** imply unchanged torsion/edge drift or independently verified eccentricity enforcement. The scaled shears are approximately 24939 kN (X) and 26450.7 kN (Y); verify precise values and target definition from source saved cases.

## Engineering interpretation
CQC components are unsigned/nonconcurrent response envelopes; do NOT draw them as one simultaneous physically deformed shape, add signed mode peaks, or compare to a time-history instantaneous deformation. Distinguish floor force accumulation from **recovered cut** storey shear. Drift is a response quantity and its force scale application is governed by the actual NBC analysis procedure; GUI legend indicating 'force-only scale excluded' must be validated against governing provisions and the intended design/use state.

## Next native tests
- Source-native ETABS mass-source, damping, spectra ordinates, g scaling, eccentricity, load cases, 5% breadth, mode combination, torsional modes, PDelta/effective stiffness, direction and response combination.
- Compare identical model states X/Y E0, Eplus, Eminus for base shear, independently recovered storey shear, roof and interstorey displacement, drift at four edges, modal participation and period.
- Show ULS and SLS separately. SLS blank plot signifies MISSING_SLS, never zero. Legend must not duplicate 18 curves where only six exist. 
- Include source EDB hash and CSV/header/unit normalization; ETABS comparison empty/MISSING_ETABS is not validated.

**Acceptance:** ETABS response rows present and same-state comparison valid; deviations explained physically before downstream LTH/NLTHA reliance.
