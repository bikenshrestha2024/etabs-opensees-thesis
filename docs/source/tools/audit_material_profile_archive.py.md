# V159 material profile archive audit

Run from the repository root. The first command prints the audit as JSON. The second writes the audit and byte copies of the evidence into a fresh managed run under the specified output owner.

```sh
python tools/audit_material_profile_archive.py
python tools/audit_material_profile_archive.py --output-root /path/to/existing-output-owner
```

The managed case places source cards and material definitions in `00_INPUT_SOURCE`, logs in `01_LOGS`, reports and response histories in `02_RESULTS`, workbooks in `03_EXCEL`, plots in `04_FIGURES`, and provenance and basis notes in `06_REVIEW`. The report in `02_RESULTS/Material_Profile_Archive_Audit.json` records the relative source paths and SHA-256 of all 93 files. The tool parses the Python definitions as syntax and leaves them unexecuted. Both source archives retain their original bytes. [Source evidence](../../../Verification_V159/) · [Centralized workbooks](../../../excel/historical/Verification_V159/)

All eight workbooks match their registered SHA-256 and original path. The audit checks each response worksheet against its CSV values and verifies the coupon stress-conversion formulas as stored. Seven of the eight completed workers have finite numerical histories. The PEER SteelMPF worker also reported `COMPLETED`, and its 211-row CSV contains 12 steps with nonfinite stress and tangent values. Excel preserves those observations as 24 blank cells. Keep that archived history out of numerical comparisons. The active OpenSees example produced 211 finite rows with the existing source-convention conversion, which keeps the recorded `18.5` and uses `0.925` in the native command. [Current conversion evidence](../components/validation/material_catalog.py.md#native-failure-and-source-convention-correction)

The saved PEER E-SFI patch failed at cyclic step 31 with code `-3` and retained 31 partial samples. `Fit_Steel02` used an already fitted input card and records a numerical response with an empty optimiser record. `Export_Check` carries source and provenance only. The saved GUI observations are carried through as historical metadata. Reopening the worksheets does not recalculate formulas or verify a material calibration. The managed case reports `PREFLIGHT_ONLY_NO_SOLVER_RUN` and engineering acceptance `NOT_VERIFIED`.
