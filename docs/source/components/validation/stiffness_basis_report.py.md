# stiffness_basis_report.py — how every stiffness is calculated

[`stiffness_basis_report.py`](../../../../components/validation/stiffness_basis_report.py) writes `Stiffness_Basis.xlsx`, `Stiffness_Basis.docx` and two figures. It explains the stiffness from the member to the storey, repeats the hand calculation with formulas and names the clause, page and paper behind each step. It changes no model.

## Use

[Launcher 41](../../41_STOREY_STIFFNESS.py.md) writes the files for its own case. One pair of files for several layouts:

```powershell
python -m components.validation.stiffness_basis_report --case "<study>/M0" "<ULS results of launcher 41>" "<SLS results>" --case "<study>/M1" "<results>" --static "M0=<ESM_Drift_and_PDelta.csv>"
```

Without `--out`, the files go to `Stiffness_Basis` beside the cases. The [report collector](report_folder.py.md) copies them to `REPORTS/ALL_LAYOUTS/STIFFNESS`.

## What it calculates

| Function | Result | Basis |
|---|---|---|
| `rectangle_torsion` | J = b³h(1/3 − 0.21 b/h (1 − b⁴/12h⁴)), b is the shorter side | Matches the ETABS value of every section of the model |
| `slab_input` | E/√f and t√f, so bending becomes f × gross and the stiffness in the plane stays gross | IS 16700:2023 Table 5, p. 7 |
| `brace_stiffness` | EA/L · cos² in the horizontal direction | NBC 105:2025 §3.4, printed p. 19, gross steel |
| `read_case` | Members, floors and storey stiffness K = V/δ of one case | NBC 105:2025 §5.4.1.2, printed p. 33 |
| `lowest`, `example`, `load_difference` | Lowest ratios, worked example and effect of the second load | Same clause |
| `publish` | Workbook, Word report and figures | |

`read_case` stops if the results belong to another model (SHA-256 of the model data) or have another number of storeys. It finds the exponent k of the load from the storey shears, so the report shows the load that was really used.

The second load is the mean of the static cases with +5% and −5% eccentricity. This takes out the added twist.

## Workbook

Blue figures are inputs from the model. Black figures are formulas, and their calculated value is stored in the file, so a viewer without Excel shows it too. Headers with a red corner hold a comment. The sheet `Comments` lists the limits and the sheet `Sources` lists title, authors, page and DOI.

## Limits

Research output, not a design approval. The report covers stiffness. The weak storey check of §5.4.1.1 needs the lateral strength of each storey. Results and review: [stiffness review note](../../../../REVIEW_MAIN/09_ENGINEERING_QA/06_STIFFNESS/README.md). Tests: [test guide](../../tests/test_stiffness_basis_report.py.md).

## Coupling beams

The sheet `Coupling beams` shows size, span, factors and stiffness of the beam elements above the doors. `coupling_beam_stiffness` gives the end shear for 1 m relative movement of two fixed ends, with bending and shear. A test compares it with one OpenSees beam. A model that still has wall panels above the doors keeps the earlier row of Table 3-1.
