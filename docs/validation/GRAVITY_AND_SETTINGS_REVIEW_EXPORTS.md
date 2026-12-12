# Gravity and NBC settings review exports

## Storey gravity

Choose **Generate detailed storey-gravity Excel from saved model (no ETABS)** in the main GUI. To use a separate review folder, run:

```powershell
python -m components.gravity.storey_loads --workbook --review-zip --output-root "REVIEW_FOLDER" "SAVED_EXPORT_FOLDER"
```

The review files go under `02_GRAVITY/STOREY_LOADS/RUNS/<UTC>`. The sibling `07_EXPORT_ZIP` holds an archive of the Excel workbook, storey CSV, JSON ledger and three processing sidecars. The manifest lists the SHA-256 and byte size of each member. Each sidecar records its artifact hash and the elapsed time for the shared processing stage. The JSON includes the assembled model and configuration digests. Existing scripts can still use `--workbook` to regenerate the conventional case-root files.

The workbook traces pressure, area, node shares, member weights, storey classification and material unit conversions. Open it in Excel to calculate formula cells. The CSV and JSON contain stored numeric totals and the JSON also contains the source-detail ledger. The configured loads use the saved pattern factors. The separate full gravity reference sums applicable dead and live loads at 1.0, including assigned roof live. The configured mass-source weight includes loads at supports before any support screen. Compare reaction results using the same model, gravity profile and support case.

## NBC settings

Open **NBC 105:2025 analysis settings** and choose **Export Excel, JSON and review ZIP**. The JSON and workbook go in `09_SOFTWARE_DIAGNOSTICS/ANALYSIS_SETTINGS/RUNS/<UTC>`. The ZIP is in the stage's `07_EXPORT_ZIP` directory. The workbook links to printed clauses and tables and displays source pattern totals and factors from a hash-matched assembled model. The ZIP may also include the matching saved signed EL results for ULS, PHYSICAL_32 and SOURCE_DISTRIBUTED. Their input fingerprint covers the saved model, configuration, P–Δ input and tracked runtime files. Status in the workbook describes the saved case and its evidence. Wall stiffness, native ETABS equivalence and transfer into time history require their own verification.

Both ZIPs are intended for local review and can contain project paths and model-derived data. The repository tracks the exporter and documentation.

## Source locators

| Authority | Printed locator | Where the export uses it |
|---|---|---|
| Nepal DUDBC, *NBC 105:2025 Seismic Design of Buildings in Nepal* | §3.4 and Table 3-1, pp. 18–19 | Elastic stiffness reference, including separate cracked and uncracked walls |
| Nepal DUDBC, NBC 105:2025 | §3.6, Eqs. (3.6(1)–(3)), pp. 19–21 | Parallel and orthogonal loading combinations, overturning and conditional vertical action |
| Nepal DUDBC, NBC 105:2025 | §5.2, Table 5-1, p. 30, §§8.1.1.2–.3 and 9.3.1.2–.3, pp. 42, 45–46 | 1.0 dead, 0.60 storage live, 0.30 other live and 0.00 roof live for seismic weight, with §5.2 gravity and P–Δ in time histories |
| Bureau of Indian Standards, *IS 16700:2023 Criteria for Structural Safety of Tall Concrete Buildings*, base issue | §7.2(d) and Table 5, p. 7 | Project-adopted initial combination 1.2 DL + 0.5 IL ± 1.5 EL/WL, conventional slab bending 0.25 Ig strength and 0.35 Ig serviceability |

Official sources and amendment record. [DUDBC NBC 105:2025](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf) · [BIS base issue, p. 7](https://www.services.bis.gov.in/tmp/CED20920094_14092023_1.pdf#page=9) · [Gazette notice for IS amendment No. 1, p. 3](https://egazette.gov.in/WriteReadData/2025/260405.pdf#page=3)

The two IS references use the project-adopted base text. The substantive amendment text still needs review. For material and device inputs, use the [verified source values register](../../LITERATURE/Components/VERIFIED_SOURCE_VALUES.md), which records publication, locator, source units, conversion and intended use. The gravity workbook's material conversion formulas show editable candidates, publication benchmarks and source elastic properties. Exact nonlinear assignments and validation evidence belong in the run-linked material schedule.
