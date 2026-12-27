# Shortest useful piece of every earthquake pair

[Source](../../../../components/nonlinear_time_history/window_study.py) · [Windows in use](peak_window.py.md) · [Check over all records](record_demands.py.md) · [Run form](../ui/studio_damped_nltha.py.md) · [Tests](../../tests/test_window_study.py.md)

**Earlier step.** The intervals in use now come from the [member study](member_windows_report.py.md), which follows every member type in both orders. This study is kept as the quick check from modal results alone.

A nonlinear run of a full record takes hours. This study finds how short a trial can be before it misses the demand that decides the sizes. It tries every quiet start and every end of all linked pairs, with both components acting together.

```powershell
python -m components.nonlinear_time_history.window_study "<folder with M0 to M6>"
python -m components.nonlinear_time_history.window_study "<folder with M0 to M6>" --modes "<folder with modal results>" --layout M1 --layout M5
```

The commands above need the ULS Modal stage of M0, M3 and M6 and take about 30 s. The workbook and two figures go to `REPORTS/ALL_LAYOUTS/EARTHQUAKE_RECORDS`.

| Step | How |
|---|---|
| Building | Saved modes, mass shares and floor weights of NBC 105:2025 §5.2, printed p. 30, 2.5% damping. A second case has 15% longer periods for cracking |
| Loading | Component A in X with B in Y, and the reverse, always together |
| Compared | Storey shear X and Y, storey drift X and Y, both drifts together, corner column force from both overturning moments, at every storey |
| Start | Only where both ground accelerations are together below 10% of their peaks. A start on a pulse would jolt the building and show too much |
| Match | 1.00 is the demand of the full record. Showing 10% too much counts the same as 10% too little |
| Seconds | Added where they raise the largest demand of all pairs and the demand of each pair most |

## Result for the eight registered pairs

| Rule | Seconds in all | Largest of the 8 pairs | Single pair |
|---|---|---|---|
| 2 s before to the ground peak | 23 | 0.65 | 0.46 |
| 2 s before to 3 s after | 49 | 0.87 | 0.81 |
| **Chosen windows** | **44** | **0.92** | **0.84** |

Each second adds much up to about 40 s in all, or 5 s for each pair. After 50 s another second adds less than 0.002. The chosen windows were also tried on M1, M2, M4 and M5, which had no part in the choice (0.93), with 30% longer periods (0.87) and with 5% damping (0.96).

Seven earlier full nonlinear Kobe runs show the same. The piece from 1.58 to 7.68 s held 96 to 100% of their base shear and 80 to 100% of their storey drift. A longer piece up to 15 s added almost nothing. The rest of the drift in Y came at about 34 s.

## What it does not show

The building is linear here. The study places the window and gives no member force. A trial begins from rest, never reaches the end of the record and is no check of NBC 105:2025 §9.3, printed pp. 45–48. A member that is close to its limit in the trials needs the full record.

One M6 model was run both ways with Kobe. The trial showed 100 to 104% of the base shear, 90 to 98% of the storey drift and 101% of the damper force, but only 83% of the brace force and 75% of the column force from the earthquake. See [the comparison](../../../validation/20261225_KOBE_TRIALS_480/README.md).
