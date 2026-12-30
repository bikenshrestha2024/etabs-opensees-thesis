# Damper sizing for M2, M4 and M6

[Module](../../../../components/ui/damper_review.py) · [Live trials](trial_runs.py.md) · [Tests](../../tests/test_damper_review.py.md)

In either Studio, open **Live trials** and choose **Dampers M2 / M4 / M6**. The command line can open the same tab directly.

```powershell
python -m components.ui.trial_runs <outputs folder> --gui --dampers
```

The default view compares the revised T1 frame at Cd 5,200. The top selector also offers 4,800 and 5,800 and the earlier P36 study. Each of the four columns represents one installed device level. The modal results cover all eight pairs with elastic members and nonlinear links. The last row shows the only completed damped T1 building interval in this snapshot. Only 5,200 has a T1 building result. The top table uses piston stroke for the modal screen and terminal motion for the building interval.

The lower selector compares M2 Loma Prieta XY checks with pending M4 and M6 results, assignments, primary elastic response, governing members and earlier nonlinear P36 evidence. A comparison labelled ref is separate from a screen. PMM uses the 276 sampled times. The member button returns to the completed T1 review.

Excel and Word open the indexed report for the chosen study. The tables reject duplicate levels, changed digests, inconsistent margins and wrong trial receipts. The live line reads the queue without operating it. Opening or closing this view never controls a solver.

[Trial 1 results](../../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/FVD_T1/README.md) · [Earlier P36 results](../../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/FVD_M246/README.md)

## Completed interval update

ReviewPanel reads indexed ClosedRuns, ClosedChecks, WallOptions, CommonEnds and Coverage tables when selected. The first table shows six closed trials. The second compares S1, S2 and S6 plates and columns 193 and 199. The last distinguishes elastic demand from building evidence in M2, M4 and M6. Amber marks comparisons or gaps. The PMM bound is conservative at saved forces. Excel and Word buttons verify the indexed report first.
