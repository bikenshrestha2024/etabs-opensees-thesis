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

The **Member review** tab combines the six Trial 1 and Gorkha reviews with both M5 L5R40 Kocaeli directions. The table reads the indexed ClosedRuns and ClosedChecks files alongside the earlier TrialSources, Impact and ColumnSummary files. Kocaeli XY and YX each have 18 screens. Their 11 and 9 references above unity exclude the separately sampled column PMM. A dash in the gap column means the earlier report did not count gaps.

The heading counts locally reviewed completions and reports running critical tests separately from the common queue. Reviewed requires a completed local run and matching receipts. Indexed means only the published result is available. Check receipt hides values when local files disagree. The tab follows Progress state changes without opening worker histories. The damper activity line identifies M2, M4 and M6 Kocaeli YX tests as **T1 critical** even while **T1 common** remains on hold.

The second table compares S1, S2 and S6 plates and columns 193 and 199 at saved forces. The last distinguishes elastic demand from building evidence in M2, M4 and M6. Amber marks comparisons or gaps. Excel and Word buttons verify the indexed T1 interaction report first. Open a completed interval on Progress for its individual checks and report.

Review 51 Excel and Word open the separate sizing reports after checking each file against the report index. For Cd 5,200 the full-motion display uses the greater of original and refined peaks in the indexed Review 51 envelope. It checks that the four model and storey combinations are unique, original peaks remain covered and the project margins agree. M6 uses one coefficient on both storeys. No live peak replaces a completed value.

## Review 52

The live member review adds M5 B21 and opens its own indexed Office files. Interrupted intervals are counted separately. For a critical run that ended early, the damper view shows elapsed time and excludes partial device peaks. The historical table remains reproducible with no live state argument.

Sizing by storey checks the three indexed schedule files. It lists the ten decisions and all 25 floors side by side with the governing elastic beam zone and the saved-force plate options across nine intervals. The historical four-layout comparison covers Loma Prieta only.

## Review 53

Sizing by storey shows 14 ordered Review 53 decisions above the 25 Review 52 baseline rows. Amber flags unresolved checks. The two Office buttons verify SHA-256 against the report index. This view makes no assignment or queue change.

## Review 54

Review 54 has 12 ordered decisions. Use the adjacent Review 53 tab for the earlier 14 decisions. Each tab verifies its own CSV and Office files against the report index. Amber marks open decisions. The lower pane retains the Review 52 baseline. If a review is missing or fails verification, its pane shows the error and the other reviews remain accessible.

## Review 55

**Sizing by storey** opens on the 13 ordered Review 55 decisions. Red marks EXCEEDS and HOLD. Amber marks OPEN, LIMIT and CONCEPT. SCREEN retains neutral shading because the comparison uses saved actions and cannot establish a revised building response. The reader rejects unknown statuses. Word and Excel links check the indexed report hashes before opening.

## Final sizes

The button Final sizes opens the final member list of M0 to M6. The first table has one row for every member with its size, number, material and the highest use in the linear and nonlinear checks. The second table shows beams, columns, walls and steel plates of all 25 storeys side by side. The view reads the four indexed tables of the folder FINAL_SIZES and refuses a changed file or a missing storey. It starts no solver. Amber rows mark storeys where the force formula of the steel plate is above 1. The strains of the wall decide there. Excel and Word open the indexed report. Below them a list of M0 to M6 and three buttons open the building with these sizes in OpenSeesPy Studio or OpenSees Studio, or the folder with its Revit file. The files are in `OutriggerBeams/T3` of the outputs folder. A missing file is named in the status line.

Trial 3 and Review 55 are different schedules. Trial 3 reduces 330 beams on storeys 14–24 to 650 × 950. Its quoted 0.848 nonlinear use is an estimate. Its 1,300 mm M45 columns, 55/36 mm plate, 406.4 × 20 mm tube and RC coupling hinge do not inherit Review 55 checks. The Final sizes window identifies this difference. Opening an existing Studio file or Revit folder does not transfer Review 55 sections.
