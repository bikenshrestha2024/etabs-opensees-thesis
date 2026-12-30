# Trial 1 interaction review and completed intervals

[Indexed results](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/T1_INTERACTION/README.md) · [Studio reader](../../source/components/ui/trial_review.py.md) · [T1 damper study](../20261230_FVD_T1/README.md)

This study reads completed intervals and frozen assignments on main at 1dea0dec565d290fb2d66ac14c61d6ec9d067523. It never calls a building solver, updates a case, edits controls or changes the schedule. The comparison retains 32 physical supports, the existing wall mesh and seismic gravity distinct from full dead plus live gravity. No source EDB or native equivalence is inferred.

| File | Use |
|---|---|
| [closed.py](closed.py) | Bind completed local histories to the two M5 and four common T1 receipts. |
| [coverage_check.py](coverage_check.py) | Separate 24 layout and family rows by elastic and nonlinear evidence. |
| [wall.py](wall.py) | Reconcile 375 signed cuts and compare six plate schedules. |
| [column.py](column.py) | Compare simultaneous end actions and upper bounds with three cages. |
| [workbook.mjs](workbook.mjs) | Build the Excel comparisons and verify the decision sheet. |
| [note.py](note.py) | Create the three-page Word report. |
| [verify.py](verify.py) | Check the public CSVs, index, GUI and Office files offline. |

## Public copy

Run `python -B -X utf8 docs/validation/20261230_T1_INTERACTION/verify.py` from the checkout using the project Python 3.12 environment. Assertions must be enabled. The public check requires no raw histories. For live results, use the Live NLTHA trials launcher and select **Member review**. The **Progress and individual sizes** tab also opens the verified receipt for each completed interval.

## Reproduction from saved data

The local workflow requires the original Study42, Study45, Study46 and OutriggerBeams outputs, recorder libraries, scaled records, common T1 receipts and elastic case data. Choose a fresh work folder outside the live study. Run sequentially in the project Conda environment. The Excel builder uses the bundled Node runtime with artifact-tool. Use python-docx for the note.

```powershell
$env:OPENBLAS_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
$env:OMP_NUM_THREADS='1'
(Get-Process -Id $PID).PriorityClass='Idle'
$tools='docs/validation/20261230_T1_INTERACTION'
$work='../outputs/InteractionReplay'
python -B -X utf8 "$tools/column.py" ../outputs $work
python -B -X utf8 "$tools/wall.py" ../outputs $work
python -B -X utf8 "$tools/coverage_check.py" "$work/Coverage.csv" --outputs ../outputs
python -B -X utf8 "$tools/closed.py" ../outputs $work --l5
node "$tools/workbook.mjs" $work
python -B -X utf8 "$tools/note.py" $work
```

The assessment compares common M0–M3 Loma Prieta XY intervals only for section alternatives. The original and L5R40 M5 Gorkha XY observations are separate. Identical event text or a matching folder name alone cannot establish receipt identity. No M4/M6 nonlinear response is inferred from damper-only tests. Full acceptance, unsampled joint and cyclic behaviour remain open.
