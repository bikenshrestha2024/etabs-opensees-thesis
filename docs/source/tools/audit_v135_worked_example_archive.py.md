# V135 design-check archive audit

Run from the repository root. The first command prints the index. Use the second to publish the index or the third to include byte-verified copies of all 12 release artifacts.

```sh
python tools/audit_v135_worked_example_archive.py
python tools/audit_v135_worked_example_archive.py --output-root /path/to/existing-output-owner
python tools/audit_v135_worked_example_archive.py --output-root /path/to/existing-output-owner --copy-artifacts
```

The index is `02_RESULTS/V135_Worked_Example_Archive_Audit.json` inside `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/WORKED_EXAMPLE_V135_ARCHIVE/<run-id>/`. The case manifest records `PREFLIGHT_ONLY_NO_SOLVER_RUN`. The index records relative locations, checksums and the archived outcome `INCOMPLETE`. [Standard output layout](../../OUTPUT_FOLDER_STANDARD.md) · [Archived files](../../../Worked_Example_V135/) · [Excel catalog](../../../excel/WORKBOOK_CATALOG.json)

| Folder | Evidence in a full copy |
|---|---|
| `00_INPUT_SOURCE/Criteria_Templates` | Four header-only inputs for signed action basis, section criteria, deflection and nonlinear performance |
| `01_LOGS` | Archived design-check log |
| `02_RESULTS` | Original JSON report, four derived CSVs and the new audit index |
| `03_EXCEL` | Original design-check workbook with all nine table sheets and the basis sheet |
| `06_REVIEW` | Original synthetic arithmetic verification note |

## Findings and follow-up evidence

- The four derived CSVs agree with the JSON. The workbook agrees with those table values within spreadsheet rounding. Its five empty result sheets retain the original `NOT EVALUATED` marker. The log agrees with the archived report status and model label.
- All 300 archived drift demands match the saved V134 MRSM values by limit state, case and storey. The largest saved utilization is 19.3% in ULS and 18.6% in SLS. This comparison establishes consistency of the stored drift values. Matching saved values and file labels leave native source model identity and design acceptance unverified. [V134 archive audit](audit_v134_worked_example_archive.py.md)
- None of the 56 combination rows has signed action inputs, and all 2,037 inventory members are `NOT EVALUATED`. The archive supplies no evaluated section, deflection or nonlinear performance rows. To evaluate those checks, use model-matched concurrent actions and reviewed criteria in the active design-check workflow.
- Six open items remain in the archive: vertical earthquake, wind, long-term vertical deflection, nonlinear component acceptance, reinforcement demand, and ULS stability and capacity design. The synthetic note documents arithmetic verification only. [Current design-check outputs](../components/validation/design_checks.py.md)
