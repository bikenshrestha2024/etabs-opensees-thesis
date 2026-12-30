# Damper sizing for M2, M4 and M6

[Module](../../../../components/ui/damper_review.py) · [Live trials](trial_runs.py.md) · [Tests](../../tests/test_damper_review.py.md)

In either Studio, open **Live trials** and choose **Dampers M2 / M4 / M6**. The command line can open the same tab directly.

```powershell
python -m components.ui.trial_runs <outputs folder> --gui --dampers
```

The top table compares M2 and M4 at storey 13 with M6 at storeys 13 and 25. The P36 peaks come from short intervals. Each force or travel entry names its own controlling motion. Peak terminal speed and estimated dashpot work refer to individual devices. The force and travel comparisons use the published factored demands and the study screens of 3,000 kN and ±125 mm. **OVER** flags a value greater than its screen before display rounding. The checks do not establish full-record performance.

The lower table compares Trial 1 assignments, elastic results and governing checks by member family. Use the selector to switch measures across all three layouts. **Member checks** selects the P36 nonlinear view. Missing values appear as **Missing**. The live line shows the common Trial 1 queue separately from the published evidence. Its partial peaks reuse the saved device readings from the progress table. These readings can lag the solver clock. A hold applies to new starts and leaves active intervals alone.

Studio reads `Summary.csv` and `Members.csv` under `REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/FVD_M246` and verifies their hashes against [the reports index](../../../../REPORTS/INDEX.csv). The Excel and Word buttons check each file against that index before opening it. Reopening the tab or choosing **Refresh** reloads the indexed evidence. The usual five-second refresh reads the existing monitor states and queue without launching any work.
