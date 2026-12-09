# EQX/EQY P-Delta matrix example

[`EQ_PDelta_4Case_Input_TEMPLATE.json`](EQ_PDelta_4Case_Input_TEMPLATE.json)
lists the plain and positive dependent cases for X and Y. The example leaves
saved responses and unverified case definitions blank. Running it as shipped
produces four rows with `BLOCKED_MISSING_SAVED_RESPONSE`.

Run the offline check from the repository root. Pass an existing local export
root for managed output. The command prints the new run path when the matrix
report is ready.

```text
python tools/verify_eq_pdelta_4case_matrix.py examples/EQ_PDelta_4Case_Input_TEMPLATE.json --output-root "<export-root>"
```

Each attempt gets a fresh `08_ETABS_COMPARISONS/RUNS/AS_CONFIGURED/EQ_PDELTA_MATRIX/<run-id>/`.

| Artifact | Path inside the run |
| --- | --- |
| Case manifest and exact copy of the index read by the tool | `00_INPUT_SOURCE/CASE_MANIFEST.json` and `00_INPUT_SOURCE/Matrix_Input.json` |
| Matrix JSON and index SHA-256 | `02_RESULTS/EQ_PDelta_4Case_Matrix.json` |
| Matrix workbook, when openpyxl is installed | `03_EXCEL/EQ_PDelta_4Case_Matrix.xlsx` |
| Evidence for a supplied CSV pair | `05_COMPARISONS/<axis>_<role>/`, with per-case reports and any generated workbook or figure |

The matrix JSON is published after the workbook. A successful command means
the offline report was written. Read each row’s status for its comparison gate.
Run `python tools/audit_output_layout.py "<run-dir>" --json` to check the folder
and case manifest. Use `--out "<new-or-empty-directory>"` for standalone output,
where the matrix files and per-case folders stay together. [Output-folder standard](../docs/OUTPUT_FOLDER_STANDARD.md#choose-an-audit)

To compare saved responses, copy the template and fill it from verified
case definitions and normalized response CSVs. Use absolute CSV paths or paths
relative to your working directory. The per-case SHA-256 values identify the
exact CSV bytes used for the comparison. [Native verification runbook](../docs/review/ETABS_EQX_EQY_PDELTA_NATIVE_VALIDATION_RUNBOOK_20261109.md) · [Matrix tool guide](../docs/source/tools/verify_eq_pdelta_4case_matrix.py.md)
