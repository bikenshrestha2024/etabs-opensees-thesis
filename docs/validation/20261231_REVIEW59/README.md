# Review 59. Trial 3 under Kocaeli and Gorkha XY

**The three 7.5 s intervals converged. All 62 numerical screens stayed within their limits. The member review remains open.** Plate interaction, net RC shear and reduced diagonal shear exceeded their separate references in all three layouts. Peak terminal force and travel stayed within the assumed damper ratings for M2 and M6. M5 has no dampers.

## Files

| Layout and original record time | Reviewed report | Workbook | Archive |
| --- | --- | --- | --- |
| M2 · Kocaeli XY · 2.125–9.625 s | [Word](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_59/Depth650_Review_59_M2_Kocaeli_XY.docx) | [Excel](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_59/Depth650_Review_59_M2_Kocaeli_XY.xlsx) | [Histories and figures](https://github.com/bikenshrestha2024/etabs-opensees-thesis/releases/download/depth650-records-20261227/trial_OutriggerBeamsT3_M2_Kocaeli_XY_ULS_1_1862a028f4de.zip) · [Receipt](ArchiveM2.json) |
| M5 · Gorkha XY · 41.785–49.285 s | [Word](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_59/Depth650_Review_59_M5_Gorkha_XY.docx) | [Excel](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_59/Depth650_Review_59_M5_Gorkha_XY.xlsx) | [Histories and figures](https://github.com/bikenshrestha2024/etabs-opensees-thesis/releases/download/depth650-records-20261227/trial_OutriggerBeamsT3_M5_Gorkha_XY_ULS_1_5a77608e90e5.zip) · [Receipt](ArchiveM5.json) |
| M6 · Gorkha XY · 41.785–49.285 s | [Word](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_59/Depth650_Review_59_M6_Gorkha_XY.docx) | [Excel](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_59/Depth650_Review_59_M6_Gorkha_XY.xlsx) | [Histories and figures](https://github.com/bikenshrestha2024/etabs-opensees-thesis/releases/download/depth650-records-20261227/trial_OutriggerBeamsT3_M6_Gorkha_XY_ULS_1_1ad5e8c6852a.zip) · [Receipt](ArchiveM6.json) |

[All 50 data tables](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/REVIEW_59) · [Frame, brace and device methods](Methods59.md) · [Input register](../20261230_REVIEW57/README.md) · [Earlier M4 result](../20261231_REVIEW58/README.md)

## What changed under Gorkha

M5 and M6 cover the same XY window. M6 replaces 40 of 112 steel legs with dampers across storeys 13 and 25. Compared with M5, M6 reduced peak receiver shear with torsion by 25.1%, coupling rotation by 39.2%, X drift by 17.1% and Y base shear by 5.7%. **Y drift increased by 4.0%.** This compares two whole layouts. It cannot isolate the effect of changing the damper coefficient. M2 used a different earthquake.

| Measured peak or ratio | M2 Kocaeli | M5 Gorkha | M6 Gorkha |
| --- | ---: | ---: | ---: |
| Drift X / Y, % | 0.56003 / 0.76793 | 0.54453 / 0.89139 | 0.45132 / 0.92738 |
| Base shear X / Y, kN | 66,588 / 55,742 | 58,229 / 85,761 | 57,644 / 80,878 |
| Screens within limits | 20/20 | 20/20 | 22/22 |
| Separate reference groups above one | 6/7 | 8/10 | 8/10 |
| Beam shear with concurrent torsion | 0.78657 | 0.91206 | 0.75866 |
| Receiver 287, storey 13 | 0.67958 | 0.91206 | 0.68314 |
| Column shear / core strain | 0.50574 / 0.14858 | 0.49929 / 0.14767 | 0.43357 / 0.14458 |
| Column axial reference, storey 1 | 1.22945 | 1.57059 | 1.52602 |
| Sampled column axial and biaxial interaction | 1.20165 | 1.01173 | 0.96237 |
| Whole pier shear / plate shear | 0.55525 / 0.25023 | 0.75857 / 0.30992 | 0.69410 / 0.29363 |
| Plate axial, moment and shear interaction | 1.49698 | 1.30543 | 1.30587 |
| Net RC stress reference | 1.12641 | 1.63365 | 1.57919 |
| Coupling hinge rotation, mrad | 7.228 | 6.774 | 4.116 |
| Reduced diagonal shear reference | 1.14945 | 1.14945 | 1.14944 |
| Sampled coupling interaction | 1.33450 | 1.32901 | 1.31509 |
| Nominal brace compression / tension | Absent | 1.08784 / 1.02181 | 1.08701 / 1.00968 |
| Peak terminal force, kN / travel, mm | 2,059.07 / 23.80 | Absent | 1,916.91 / 22.34 |
| Force / travel with margins, ratios | 0.87665 / 0.32752 | Absent | 0.81612 / 0.31235 |
| Signed terminal work, kJ | 1,861.77 | Absent | 2,582.71 |

## Where the references govern

**Walls and continuous plate.** Each of 375 cuts balances in six components at each saved state, for 3,505,500 cut and time pairs. At the governing whole-pier shear instant, the plate carried 26.21% in M2 at storey 6, 43.08% in M5 at storey 25 and 43.23% in M6 at storey 6. The shares vary with time and location. The model assumes perfect bond. Equilibrium cannot validate physical force transfer or plate restraint.

The peak plate interaction occurred at storey 1 in every case. Eight, four and five cuts exceeded the reference in M2, M5 and M6 respectively. **All three also exceeded it at storey 6**, where the plate changes from 55 to 36 mm in the 600 mm wall. The net RC stress reference peaked there in every case. The results do not establish that the thickness change caused the peaks. The WallSummary and WallPeaks tables use concurrent all-state actions. Peaks and Checks retain the automatic calculation for comparison. The headline reference counts exclude supplemental checks. A hypothetical all-concrete comparison assigns the full shear to RC and differs from the net RC result.

**Coupling beams.** Peak rotations stayed below 35 mrad. Hinge shear exceeded the nominal reference by less than 0.003% in all three windows, which disappears at three decimals. The reduced diagonal shear reference was exceeded on 84, 76 and 73 of 100 beams. Beam 718 governed on storey 5. The sampled combined reference governed at beam 463 in M2 and 591 in M5 and M6. These ratios do not verify embedment or transfer within 1,920 mm.

**Frame.** Each case has 376 simultaneous frame samples covering 750 beams and 900 column ends. Under Kocaeli, column 200 at end J on storey 25 governed. The five flagged ends were 194, 198, 199, 200 and 250. Columns 193 and 199 reached 0.95482 and 1.07605. In M5, columns 8 and 48 at end I on storey 14 exceeded unity. M6 had no sampled interaction exceedance. Higher values between samples remain possible. Dynamic joint demands remain unavailable. The separate axial reference uses 0.40 fck Ag. The core strain check uses the confined response. Segment yield counts and unique beam counts have different denominators.

**Braces and devices.** The original automatic Word report counted brace labels incorrectly. The reviewed Word copies use the unrounded nominal force ratios, consistent with the workbook. Sixteen M5 and five M6 brace legs reached at least one nominal resistance. Post-buckling shortening and extension stayed inside their screens. The coincident receiver demand does not settle the zero-residual-compression sensitivity. Device peaks occurred on different devices at different times. The sum of signed force integrated against terminal motion reconciles to the energy balance. Internal piston stroke and the physical sign convention remain unverified.

## Scope and reproduction

The unchanged Trial 3 inputs use M45, a 36 MPa unconfined material input, distinct confined curves, Fe550 reinforcement and 1,300 mm square columns. Receiver beams are 950 × 1,150 mm. Main beam widths remain below depth and no depth exceeds 1,200 mm. The coupling beams are 600 × 1,500 mm. Installed braces are CHS 406.4 × 20 mm. The dampers use Cd 5,200 kN(s/m)^0.4 and α 0.4 at every installed level. The beam axial stiffness factor is 10⁻⁵. No section or solver settings changed.

The 3,096, 3,117 and 3,135 states include initial equilibrium. There were 95, 116 and 134 bisections at 10⁻⁷ m tolerance, with no relaxed steps. The last progress lines for M2 and M5 were early. Final receipts, energy, recorder clocks and cut counts confirm 7.500 s. The three short intervals cannot establish full-record performance. The Excel files preserve the original numeric results. The reviewed Word files add the supplemental checks. Public archives omit node identifiers, input decks, private paths and source motions. The automatic reports inside those archives remain unedited.

Both Studio editions and Revit IFC exports match the frozen identities. Native Revit editing, ETABS equivalence, experimental validation and code acceptance remain unverified. Full 1D + 1L gravity and seismic mass are separate from the transient load state.

Run `python -B -X utf8 docs/validation/20261231_REVIEW59/verify59.py` from the repository root to check [published evidence](Evidence.csv) offline. [Cut recovery](cuts59.py), [member recovery](members59.py), [report assembly](review59.py) and [archive preparation](stage59.py) require the original local files. These tools contain no solver starts.

## Controller incident on 31 December 2026

At 05:39:29 Nepal time the controller exited while updating the progress display. The [status writer](../20261230_OUTRIGGER_BEAMS/nonlinear_queue.py#L126-L131) writes a temporary file and calls `os.replace` once. Windows denied that replacement with error 5. The exception reached line 171 of the staged controller and its cleanup removed the lock. The failure occurred outside the nonlinear solvers.

| Local time | Evidence |
| --- | --- |
| 05:39:09.095 | Last successful queue snapshot |
| 05:39:29.098 | New temporary snapshot written. Both files parse, contain 1,240 bytes and differ only in the time field. Both show four completed and three running. |
| 05:39:29.105 | Controller log records the unhandled replacement error |
| 05:39:29.115 | Windows Power-Troubleshooter event 1 reports the start of sleep. Kernel-Power event 42 lists system idle as the reason. |
| 06:07:19.695 | Windows reports wake. The original M0, M1 and M3 workers continued to advance. |

The failed replacement preceded the recorded sleep by about 10 ms. Sleep likely explains the interrupted network transfers. The event timing alone cannot establish why Windows denied the file replacement. Neither queue file was read-only on inspection. An isolated test outside the study reproduced error 5 with a reader holding the destination open. Closing it allowed replacement. A read-only destination also produced error 5. The Studio monitor reads status every five seconds. There is no evidence identifying any particular application as the holder. See [Microsoft file-sharing rules](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-createfilew) and [Python file replacement](https://docs.python.org/3.12/library/os.html#os.replace).

All seven workers had already launched. The queue snapshot is stale. Use worker clocks and final receipts to assess the three outstanding jobs. The controller normally collects each exit and prepares a report. Missing Office files after worker completion require separate offline recovery. No controller restart, input change, power setting change or duplicate job was needed for this review.

For the next controller revision, retry transient sharing failures with a short bound, log any skipped display write, preserve in-memory ownership and continue collecting worker exits. Test this using disposable files before deployment. A stale status file must never authorize a new start. [Coordination on issue 75](https://github.com/bikenshrestha2024/etabs-opensees-thesis/issues/75#issuecomment-8239443365)
