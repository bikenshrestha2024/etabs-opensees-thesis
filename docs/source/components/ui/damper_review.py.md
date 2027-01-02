# Damper sizing for M2, M4 and M6

The activity line distinguishes **T3 critical** from **T1 critical** and **T1 common**. Live clocks and partial peaks do not enter indexed comparisons or establish a new member pass.

## Member review

The tab answers one question: does every finished run with the sizes of today pass? The first line says PASS or FAIL for all runs together.

| Part | Shows |
| --- | --- |
| 1 Choose a finished run | One line per run: PASS or FAIL, highest D/C ratio, the member that governs, its storey and the bars. A failure stands first, then the newest earthquake. Green means pass and red means fail |
| 2 Members in the chosen run | One line per kind of member with its highest check in plain words and its [clause](../validation/check_sources.py.md) |
| Filters | Layout, earthquake, direction, result and bars |
| All checks of this run | The [window with every check](trial_review.py.md), its place, rule and comparisons. A double-click on the run opens it too |
| Excel, Word | The [result report](size_results.py.md) of all runs |
| Earlier trials | A window of its own for the closed trials with other sizes: Trial 1, L5R40, B21, and the earlier reviews with their Office files |

The values come from the same tables as the [results tab](size_results.py.md), so both tabs agree. They also count the axial force of the columns over 0.80 P0 and the shear left for the wall concrete. The window with every check shows other axial and wall comparisons, so its highest value can be a little lower. The tab reads the tables again when a run was added, and never the histories of a running one. A finished run that is still being checked is named under the first line.

[Module](../../../../components/ui/damper_review.py) · [Live trials](trial_runs.py.md) · [Tests](../../tests/test_damper_review.py.md)

In either Studio, open **Live trials** and choose **Dampers M2 / M4 / M6**. The command line can open the same tab directly.

```powershell
python -m components.ui.trial_runs <outputs folder> --gui --dampers
```

The default view compares the revised T1 frame at Cd 5,200. The top selector also offers 4,800 and 5,800 and the earlier P36 study. Each of the four columns represents one installed device level. The modal results cover all eight pairs with elastic members and nonlinear links. The last row shows the only completed damped T1 building interval in this snapshot. Only 5,200 has a T1 building result. The top table uses piston stroke for the modal screen and terminal motion for the building interval.

The lower selector compares M2 Loma Prieta XY checks with pending M4 and M6 results, assignments, primary elastic response, governing members and earlier nonlinear P36 evidence. A comparison labelled ref is separate from a screen. PMM uses the 276 sampled times. The member button returns to the completed T1 review.

Excel and Word open the indexed report for the chosen study. The tables reject duplicate levels, changed digests, inconsistent margins and wrong trial receipts. The live line reads the queue without operating it. Opening or closing this view never controls a solver.

[Trial 1 results](../../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/FVD_T1/README.md) · [Earlier P36 results](../../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/FVD_M246/README.md)

## Earlier trials

The **Earlier trials** window combines the six Trial 1 and Gorkha reviews with both M5 L5R40 Kocaeli directions. The table reads the indexed ClosedRuns and ClosedChecks files alongside the earlier TrialSources, Impact and ColumnSummary files. Kocaeli XY and YX each have 18 screens. Their 11 and 9 references above unity exclude the separately sampled column PMM. A dash in the gap column means the earlier report did not count gaps.

The heading counts locally reviewed completions and reports running critical tests separately from the common queue. Reviewed requires a completed local run and matching receipts. Indexed means only the published result is available. Check receipt hides values when local files disagree. The tab follows Progress state changes without opening worker histories. The damper activity line identifies M2, M4 and M6 Kocaeli YX tests as **T1 critical** even while **T1 common** remains on hold.

Everything in this window belongs to closed trials, not to the building of today. The second table compares S1, S2 and S6 plates and columns 193 and 199 at saved forces. The last distinguishes elastic demand from building evidence in M2, M4 and M6. Excel and Word buttons verify the indexed T1 interaction report first. Open a completed interval on Progress for its individual checks and report.

Review 51 Excel and Word open the separate sizing reports after checking each file against the report index. For Cd 5,200 the full-motion display uses the greater of original and refined peaks in the indexed Review 51 envelope. It checks that the four model and storey combinations are unique, original peaks remain covered and the project margins agree. M6 uses one coefficient on both storeys. No live peak replaces a completed value.

## Review 52

The live member review adds M5 B21 and opens its own indexed Office files. Interrupted intervals are counted separately. For a critical run that ended early, the damper view shows elapsed time and excludes partial device peaks. The historical table remains reproducible with no live state argument.

Sizing by storey checks the three indexed schedule files. It lists the ten decisions and all 25 floors side by side with the governing elastic beam zone and the saved-force plate options across nine intervals. The historical four-layout comparison covers Loma Prieta only.

## Review 53

Sizing by storey shows 14 ordered Review 53 decisions above the 25 Review 52 baseline rows. Amber flags unresolved checks. The two Office buttons verify SHA-256 against the report index. This view makes no assignment or queue change.

## Review 54

Review 54 has 12 ordered decisions. Use the adjacent Review 53 tab for the earlier 14 decisions. Each tab verifies its own CSV and Office files against the report index. Amber marks open decisions. The lower pane retains the Review 52 baseline. If a review is missing or fails verification, its pane shows the error and the other reviews remain accessible.

## Review 55

The Review 55 tab retains its 13 ordered decisions. Red marks EXCEEDS and HOLD. Amber marks OPEN, LIMIT and CONCEPT. SCREEN retains neutral shading because the comparison uses saved actions and cannot establish a revised building response. The reader rejects unknown statuses. Word and Excel links check the indexed report hashes before opening.

## Review 56

Review 56 reads 13 decisions from the indexed `REVIEW_56/Decision56.csv` in the same order and colours as Review 55. The D1 release row also appears at the top in red when it is on HOLD. Review 56 uses M50 in the wall study. The M65 and M70 estimates are superseded.

## Review 57

**Sizing by storey** opens Review 57 first. Its 13 ordered lines come from the indexed `REVIEW_57/Decision57.csv`. The status colours and red HOLD notice follow Review 56. The M45 grade gives 36 MPa unconfined in the project library. The specified 50 MPa unconfined value is a ceiling. Confined strengths apply only to effectively restrained cores. Trial 3 elastic results remain separate from checks that apply revised capacities to saved forces from earlier buildings. The prior tabs for Reviews 53–56 keep their own verified Office links above the Review 52 baseline. Changing tabs leaves all assignments and queues untouched.

## Trial 3 sizes

The **Final sizes** button opens the separate M0 to M6 schedule. The first table shows the sizes, materials and checks for each family. The second compares beams, columns, walls and plates across 25 storeys, with the mesh and end bars of the walls and the diagonals of the coupling beams. The view checks four indexed tables in FINAL_SIZES and rejects changed files and missing storeys. Amber flags plate interaction ratios above one, where the plate yields. Its strain decides. Excel and Word open this schedule's indexed reports. Choose a layout to open its existing project in either Studio edition or its Revit folder. The model files are under `OutriggerBeams/T3` in the outputs folder. A missing file appears in the status line.

Trial 3 reduces 330 beams on storeys 14–24 to 650 × 950. The nonlinear values come from the finished Trial 3 runs with confined concrete and real yield strengths, see the [review](../../../validation/20261231_NONLINEAR_STRENGTH/README.md). They replace the former estimate of 0.848. Its 1,300 mm M45 columns, 55/36 mm plate, 406.4 × 20 mm tube and RC coupling hinge remain separate from Reviews 55 and 56. Neither review changes existing Studio projects or Revit files.

## Review 61

The sizing view distinguishes uniform M45, the assumed 36 MPa plain material, the 50 MPa cube limit and the six-leg schedule. Values near unity show six decimals. The cap-truss summary must agree with the indexed roof row. Review 61 opens indexed, digest-checked files only.

**Installed cores** uses the indexed UniformGrade61 table. The displayed material ranges require complete records for M0 through M6. The report distinguishes assignment from response completion.

The final sizes panel opens the selected layout’s geometry or its separate Revit member data folder. The member data IFC carries current and earlier schedule information. The viewer identifies the file and reports a missing supplement even if the geometry exists.
