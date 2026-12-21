# 42 — Stiffness change during the time history

Shows how much stiffness the building and each damper or brace keeps as the earthquake goes on. For each half cycle
of response it takes the secant stiffness between the two opposite peaks, for:

* base shear against roof displacement, X and Y;
* each FVD or BRB, force against stroke.

It reads the files your completed NLTHA runs already wrote. It does not re-run anything.

**Diagnostic only, not engineering acceptance.** Method and limits:
[module note](../source/components/validation/stiffness_history.py.md).

## Main building and M6 models

```powershell
python 42_STIFFNESS_CHANGE.py --results 'D:\Thesis\NLTHA results' --out 'D:\Thesis\stiffness_change'
python 42_STIFFNESS_CHANGE.py --results 'D:\Thesis\M6 run matrix' --out 'D:\Thesis\stiffness_change_M6'
```

`--results` is searched through all subfolders, so one call covers a run matrix, every ground-motion pair, and the
M0–M6 sets. Each case is labelled by its path below `--results`.

* `--reference-x`, `--reference-y` (kN/m): the stiffness to compare against, for example the elastic base-shear to
  roof stiffness from your own elastic run. Without them, each channel is compared with its own first half cycle, which may already be
  nonlinear.
* `--reversal-fraction` (default 0.10): a peak counts once the response has moved back by this fraction of its
  range.
* `--no-devices`: base shear against roof only.

## Outputs

| File | Content |
|---|---|
| `Stiffness_Change.docx` | Word report: read-first note, figure, summary table |
| `Stiffness_Change.xlsx` | Excel: summary and every half cycle |
| `Stiffness_Change.png` | K / K_ref against time, X and Y |
| `Stiffness_Change_Summary.csv` | Per case and channel: reference, minimum, last, ratios, period indicator, status |
| `Half_Cycles.csv` | Every half cycle |
| `Stiffness_Change.json` | Full result |

A pure viscous FVD has almost no stiffness at its stroke peaks, so its ratios are not reported. That is expected.
Storeys are not checked here because the NLTHA runs do not record storey shears.
