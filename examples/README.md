# EQX/EQY P-Delta matrix example

[`EQ_PDelta_4Case_Input_TEMPLATE.json`](EQ_PDelta_4Case_Input_TEMPLATE.json)
lists the plain and positive dependent cases for X and Y. The example leaves
saved responses and unverified case definitions blank. Running it as shipped
produces four rows with `BLOCKED_MISSING_SAVED_RESPONSE`.

Run the offline check from the repository root with a fresh report directory.

```text
python tools/verify_eq_pdelta_4case_matrix.py examples/EQ_PDelta_4Case_Input_TEMPLATE.json --out EQ_PDelta_Example_Run
```

The tool writes `EQ_PDelta_4Case_Matrix.json` and, when openpyxl is available,
`EQ_PDelta_4Case_Matrix.xlsx`. The JSON is published after the workbook.
Case reports for supplied responses use folders such as `X_plain/` and
`Y_dependent_positive/`. Each output directory belongs to one run, including
failed attempts, so any existing case evidence stays with its original run.

To compare saved responses, copy the template and fill it from verified
case definitions and normalized response CSVs. Use absolute CSV paths or paths
relative to your working directory. [Native verification runbook](../docs/review/ETABS_EQX_EQY_PDELTA_NATIVE_VALIDATION_RUNBOOK_20261109.md) · [Matrix tool guide](../docs/source/tools/verify_eq_pdelta_4case_matrix.py.md)
