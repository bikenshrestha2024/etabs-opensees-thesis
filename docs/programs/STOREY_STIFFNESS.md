# 41 — Storey stiffness against height

Plots storey stiffness from the base to the roof and flags any soft storey under NBC 105:2025 §5.4.1.2 (printed
p. 33): a storey whose stiffness is below 70% of the storey above, or below 80% of the mean of the three storeys
above.

**Diagnostic only, not engineering acceptance.** It checks stiffness, not strength (the §5.4.1.1 weak-storey check
needs reviewed capacities). Method, sources and limits:
[module note](../source/components/validation/storey_stiffness_profile.py.md).

## Main building

```powershell
python 41_STOREY_STIFFNESS.py --export 'D:\Thesis\Saved export'
python 41_STOREY_STIFFNESS.py --export 'D:\Thesis\Saved export' --states SLS
```

This runs the same model review as the irregularity check: the elastic model preloaded with the seismic gravity
state, with a centred lateral load of 1% of the seismic weight in X and in Y. It is built with
`build_complete_model` (32 physical supports; the 44 shear-wall mesh points stay shell nodes). Results go to
`09_SOFTWARE_DIAGNOSTICS/RUNS/PRELOADED/STOREY_STIFFNESS/<run>/02_RESULTS/` unless `--out` is given. The review's
own files are kept in `irregularity_review/`.

## Stiffness variants and M6 models

```powershell
python 41_STOREY_STIFFNESS.py --table '...\STIFFNESS_SENSITIVITY\<run>\02_RESULTS\Storey_Response.csv' --out '...\storey_check'
```

A launcher 40 table gives one screen per stiffness variant, so you can see whether cracked walls or slab modifiers
create a soft storey. Any CSV with case, axis, storey and stiffness columns works, including M6 cuts. `--out` is
required with `--table`. Compare ratios within one table: launcher 40 and the model review use different reference
loads.

## Outputs

| File | Content |
|---|---|
| `Stiffness_Basis.xlsx` | With `--export`: the whole calculation from the member to the storey, with formulas, clauses, sources and comments |
| `Stiffness_Basis.docx` | With `--export`: the same explanation as a report with a worked example |
| `Storey_Stiffness.docx` | Word report: read-first note, figure, soft storeys (or the full profile when none) |
| `Storey_Stiffness.xlsx` | Excel: summary, profile, soft storeys, read-first note |
| `Storey_Stiffness_Profile.png` | Stiffness against storey (log scale) per axis, soft storeys circled in red |
| `Storey_Stiffness_Profile.csv` | Every storey: stiffness, both ratios, status |
| `Soft_Storeys.csv` | Flagged storeys only |
| `Storey_Stiffness.json` | Full result and source |

## How the stiffness is calculated

Read the [stiffness review note](../../REVIEW_MAIN/09_ENGINEERING_QA/06_STIFFNESS/README.md). It explains the factors of NBC 105:2025 Table 3-1 (printed p. 19), the slab factor of IS 16700:2023, storey stiffness K = V / δ and the results of M0 to M6. The [module guide](../source/components/validation/stiffness_basis_report.py.md) shows how to write one pair of files for all layouts.
