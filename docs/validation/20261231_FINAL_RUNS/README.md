# Short nonlinear runs with the final sizes, M0 to M6

## Review of 35 saved intervals on 2 January 2027

The [850 governing checks](QuickResults/Sizes/Checks.csv) were within the project limits. Beams, columns, joints, walls, plates, coupling beams and drift had evidence for 35 of 35 intervals. Braces were present in 25 and dampers in 15. The highest ratio was 0.87665 for the M2 Kocaeli XY damper force, using the assumed rating. The [damper groups](QuickResults/Sizes/Dampers.csv) use separate force and travel limits. Device qualification remains open.

**Overall acceptance remains open.** The [28 individual run pages](QuickResults/Runs/) contain 340 supplementary comparisons. Of these, 81 of 144 exceeded unity on the earlier reinforcement and 109 of 196 on the latest reinforcement. The other seven intervals have a [separate review](../20261231_REVIEW63/README.md). Their 170 governing checks already count toward 850. The earthquake selections differ between schedules, so counts alone cannot measure the effect of reinforcement.

| Supplementary comparison | Peak ratio | Layout and motion | Storey | Review needed |
| --- | ---: | --- | ---: | --- |
| Wall shear against the RC reference | 2.28694 | M5 Chi-Chi XY | 2 | Trace shear across plate, concrete and jambs and verify transfer and anchorage |
| Column axial reference | 1.63196 | M5 Northridge YX | 1 | Check column 1010 with simultaneous bending, confinement and restraint |
| Plate interaction | 1.21644 | M5 Northridge XY | 1 | Compare with recorded strains and verify the assumed composite connection |
| Brace compression and tension | 1.10608 and 1.02324 | M1 Northridge XY | 13 | Review brace 1238, its connections and force transfer to the receiver |
| Coupling shear | 1.00004 | M5 Chi-Chi XY | 7 | Retain the excess for member 468 and verify diagonal force transfer |

The peaks can occur at different times. The combined workbook lists the governing location for each schedule on **Review by bars**. No limit, force, size or material assignment changed in this review. Each layout has two Studio review files and a Revit IFC geometry export. Check the analysis files for confined frame cores and wall ends. The cover and wall webs use the unconfined model. The review files do not reproduce every nonlinear material or bar assignment.

[Northridge review through M3 XY](Northridge_M3_review.md) records the 32-interval snapshot, including reinforcement differences and comparisons above unity.

User requests of 31 December 2026 and 1 January 2027: run the nonlinear time history of all seven layouts with the final sizes, start with the earthquakes that have no finished run yet, finish YX and XY of one earthquake together, and use the newest bars in every new run. The intervals are the ones [already chosen for every record](../../source/components/nonlinear_time_history/peak_window.py.md).

These are short sizing trials. They are no full records under NBC 105:2025 main code §9.3, pp. 45–48, and no design approval. One direction at a time is the project check. NBC 105:2025 main code §9.3.2.3(c), p. 47, asks for the pair of components together.

### Which check decides beside each comparison

None of these ratios is a failed member. Each one uses a limit that does not fit a nonlinear run: a design strength without confinement, a wall without its steel plate, or the first yield of steel. The check with the real strength or the deformation limit decides. The values are the highest of all 28 pages.

| Comparison | Highest | What its limit is | Check that decides | Its highest D/C |
| --- | ---: | --- | --- | ---: |
| Wall shear | 2.29 | 0.62 √fck of a concrete wall without a plate, NBC 105:2025 Annex A §5.2, p. 77 | Shear of a pier on its steel plate alone, ACI 318-25 §A.11.3.2.1, p. 630 | 0.85 |
| Column compression | 1.63 | 0.40 fck Ag for factored design forces, IS 13920:2016 §7.1, p. 7 | 0.80 of the strength with confined concrete, ACI 318-25 §22.4.2, p. 440 | 0.79 |
| Plate forces together | 1.22 | First yield of the plate at 1.1 Fy, ANSI/AISC 341-22 Table A3.2, p. 9.1-6 | Strain of the plate, ACI 318-25 §A.11.3.2.1(c), p. 630 | 0.40 |
| Brace compression | 1.11 | Buckling force, ANSI/AISC 360-22 §E3, pp. 16.1-40–41 | Shortening after buckling, ANSI/AISC 342-22 Table C3.4, p. 38 | 0.39 |
| Brace tension | 1.02 | Yield force, ANSI/AISC 360-22 §D2(a), p. 16.1-32 | Extension after yield, ANSI/AISC 342-22 Table C3.4, p. 39 | 0.19 |
| Coupling beam shear | 1.00004 | Force at which the diagonals yield, NBC 105:2025 Annex A §5.5(2), p. 79 | Rotation, Naish et al. 2013, Table 5, p. 1074 | 0.41 |

The column limit of IS 13920 holds where it applies. Read from the saved design runs of all seven layouts, the largest compression is 0.56 of 0.40 fck Ag in gravity, 0.91 in ESM and 0.81 in MRSM, all in M1 except gravity in M0 and M2.

The load path still has to be designed: the connections and the beams beside a brace for its full force (8,571 kN in tension and 8,321 kN in compression in M1 Northridge XY), and the studs and the anchorage of the plate. The form and the combined Excel and Word reports show the deciding check beside every comparison.

## Order

126 runs, 802 s of shaking. YX runs first and XY follows, each with M0 to M6. Then the next earthquake starts, so both directions of an earthquake are complete early.

| Place | Earthquake | Intervals in YX | Intervals in XY |
| --- | --- | --- | --- |
| 1 | Chi-Chi | 1 | 1 |
| 2 | Northridge | 1 | 1 |
| 3 | Hector Mine | 2 | 2 |
| 4 | Kobe | 1 | 2 |
| 5 | Landers | 1 | 1 |
| 6 | Gorkha | 1 | 1 |
| 7 | Loma Prieta | 1 | 1 |
| 8 | Kocaeli | 1 | 1 |

## Bars

The sizes are the same in all runs. The bars changed once, on 1 January 2027 at 00:31.

| Runs | Beam bars | Column bars |
| --- | --- | --- |
| Original XY intervals of 31 December, M0 and M4 Loma Prieta, M2 Kocaeli, M1, M3, M5 and M6 Gorkha | [Earlier bars with four hoop legs at S13](../20261231_REVIEW63/README.md) | Earlier positions |
| Chi-Chi YX in M0 to M6, Northridge YX in M0 to M4 | [Tables of 30 December](../20261230_FINAL_SIZES/Tables/) | Places of 30 December |
| All others | [Continuous bars](../20261231_BEAM_BARS/README.md), a stirrup leg for every bar | Same bars, one bar or one pair in every stirrup corner |

The new bars passed gravity, ESM and MRSM in all seven layouts before the first run with them. `nonlinear_setup.py --second` compared every bar of the seven models with the table. A finished run always keeps the set that its identity file names, and the [results page](QuickResults/Sizes/README.md) shows it for every run.

The first five earthquakes had no finished run on these sizes. Seven XY runs finished on 31 December 2026 and are not repeated: Loma Prieta in M0 and M4, Kocaeli in M2, Gorkha in M1, M3, M5 and M6. They have four hoop legs instead of six in the storey 13 beams above the braces, and the earlier rotation limits of the coupling beams (0.0425 instead of 0.0387 rad in storeys 18 to 24). Their results are in the [review of the finished runs](../20261231_NONLINEAR_STRENGTH/README.md).

### Repeat of two runs, 1 January 2027

M0 and M1 Chi-Chi XY were the first runs with the new bars. Both ended at 0.245 s of 4 s, at 01:26 and 01:35, and the queue then held all new runs. No member failed, and the solver had no difficult step. OpenSees has [room for 509 result files](../../source/components/nonlinear_time_history/full_recorders.py.md), and the new bars need about 560. The first save then missed a file.

`nonlinear_run.py` now takes the corrected recorder module from `Recorders` beside the runs (`own_recorders`), and its hash is in the identity file of each run. The locked solver code did not change. Both runs start again from the beginning, and the two ended folders are kept in `Ended_Early`. The finished runs need 478 to 485 files, so none of them lost a value.

## What the model holds

`verify_members.py` reads the files that the solver uses and stops at the first difference. It passed for all seven layouts before the first run.

| Member | In every layout | Model |
| --- | --- | --- |
| Beams | 3,300 elements | Fibre sections with confined core and unconfined cover, bars with yield and hardening |
| Columns | 450 elements | The same, 1,300 mm square |
| Shear walls | 3,200 shells | Nonlinear layered shells, all 225 piers with hooped ends, steel plate in every shell |
| Coupling beams | 100 beam elements | Hinges at their strength with tested pinching |
| Slab | all floors | Elastic with cracked stiffness |

| Layout | Steel braces, with buckling | Dampers, Cd 5,200 and α 0.4 |
| --- | --- | --- |
| M0 | 0 | 0 |
| M1 | 20 | 0 |
| M2 | 0 | 20 |
| M3 | 56 | 0 |
| M4 | 36 | 20 |
| M5 | 112 | 0 |
| M6 | 72 | 40 |

Strength of the M45 concrete in the model. The cube strength of 45 MPa is a plain cylinder strength of 36 MPa. The hoops raise it. The values belong to the new bars. The first set has 38.9 to 59.3 MPa in the beams and the same values in columns and walls. [Mander et al. 1988](https://doi.org/10.1061/(ASCE)0733-9445(1988)114:8(1804))

| Section | Confined strength (MPa) | Strain at hoop fracture |
| --- | --- | --- |
| Beams 650 × 1,050 | 39.6 to 51.3 | 0.0061 to 0.0100 |
| Beams 650 × 950 | 40.1 to 49.1 | 0.0065 to 0.0100 |
| Beams 950 × 1,150 | 50.3 to 63.4 | 0.0090 to 0.0118 |
| Columns 1,300 square | 56.4 to 62.6 | 0.0093 to 0.0103 |
| Wall ends, 600 mm | 51.4 to 62.1 | 0.0097 to 0.0125 |

Tables: [Members.csv](Members.csv), [Strengths.csv](Strengths.csv), [Settings.csv](Settings.csv). Gravity, ESM and MRSM of the same bars passed in every layout before the run folder was made. `nonlinear_setup.py --final` stops otherwise.

## Which strength decides

- Bending and axial force: strain of the confined concrete against the strain at hoop fracture.
- Shear of beams and columns: the hoops at their real yield strength, ACI 318-25 §A.11.3.2, p. 630. The codes give no higher shear strength for confined concrete. The design strength of IS 456:2000 §40 stays in the tables as a named reference.
- Shear of walls: ACI 318-25 §A.11.3.2.1, p. 630, with ASCE 7-22 Eq. 16.4-1, p. 190. The plate alone or the concrete alone, never added.
- Coupling beams: rotation of the hinge, [Naish et al. 2013](https://doi.org/10.14359/51686161), Table 5, p. 1074. Braces: shortening after buckling and extension after yield, ANSI/AISC 342-22 Table C3.4, pp. 38–39. Dampers: force and stroke with the design margins.
- Beam-column joints: the shear in the middle of each joint at every saved moment, from the end forces of its beams and the column below, against the joint concrete and its hoops, NBC 105:2025 Annex A §4.4.1, pp. 70–72 ([guide](../../source/components/nonlinear_time_history/joint_shear.py.md)).
- Columns: axial force and bending in both directions together against the confined strength, at every saved moment. `column_runs.py` reads either set of bars.
- Drift: 2.5 % at ULS, NBC 105:2025 main code §5.5.3, p. 37.

## Drift, displacement, base shear, D/C ratios and sizes

The [results page](QuickResults/Sizes/README.md) has the top displacement, the largest drift, the base shear and the highest D/C ratio of every finished run, the same values of ESM and MRSM, and one line for each member size with the decision. The third tab of the form shows them ([guide](../../source/components/ui/size_results.py.md)). Excel and Word are in [EARTHQUAKE_SETS](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/FINAL_RUNS/EARTHQUAKE_SETS/).

The publisher adds every finished run by itself. `check_runs.py` compares the members of a run with their limits. Its list has every check that decides in the report of a run. Since 1 January 2027 that includes six wall checks that stood only in the run reports: shear of all walls of one direction, shear of a whole wall, strain of the diagonal concrete and of the horizontal bars, shear angle, and the least horizontal steel. Then `size_report.py` adds the response and writes tables, pictures, Excel and Word. Both only read the run folders. A size stays as long as no check is over 1.00. If one goes over, its bars change first, then its size, in all seven layouts.

## Start, pause, results

- [46 MAIN NLTHA RUN](../../programs/MAIN_NLTHA_RUN.md) opens the form. Its first tab is the [run queue](../../source/components/ui/run_queue.py.md): all earthquakes in YX and XY, the order, start, pause and resume for one run or all, and the data of each run. No black window opens.
- `Start_Queue.cmd` in the run folder `OutriggerBeams/T3/Nonlinear_M0_M6` goes on after a restart of the PC. Finished runs are never repeated. A run that was lost by a restart is listed as stopped, and it is not started again by itself. **Start next** in the form starts it again and keeps the old folder.
- Every finished run goes to [QuickResults](QuickResults) with page, tables and figures, and its ZIP, Excel and Word files go to the GitHub release. After each finished set the page of the earthquake shows M0 to M6 side by side.
- The [Chi-Chi review](Chi_Chi_review.md) separates the two reinforcement editions. Reference coverage appears in the combined workbook and report. The publisher uses the authenticated GitHub account and its [ID-based no-reply address](https://docs.github.com/en/account-and-profile/reference/email-addresses-reference). Commits by another editor can precede a result without changing its author.

```
python -B docs/validation/20261230_OUTRIGGER_BEAMS/nonlinear_setup.py <outputs> --final <checked design>
python -B docs/validation/20261230_OUTRIGGER_BEAMS/nonlinear_queue.py <outputs> --final
python -B docs/validation/20261230_OUTRIGGER_BEAMS/nonlinear_publish.py <outputs> --final --watch
python -B docs/validation/20261231_FINAL_RUNS/verify_members.py <outputs>
python -B docs/validation/20261231_FINAL_RUNS/size_report.py <outputs>
python -B docs/validation/20261231_FINAL_RUNS/size_report.py <outputs> --linear <results of check_trials.py>
python -B docs/validation/20261231_FINAL_RUNS/linear_methods.py <outputs>      # gravity, ESM and MRSM apart, for Methods.csv
```

## Member review of every finished run

The publisher writes the full member report of a run (Excel, Word, table and figures) to the local folder `Reports/<job>` before the run goes to GitHub. The form opens it from the tab **Member review**, which lists every finished run with PASS or FAIL, and under **Progress and individual sizes**. Until 31 December 2026 the queue wrote no such report and the list knew only the seven runs made before it, so a finished run showed "No indexed member review for this trial yet". See the [reader](../../source/components/ui/trial_t3_reports.py.md).

## After every finished run

Trial 3 exports the indexed event and combined Excel and Word reports for partial
directions as each page is published. The combined export uses the staged pages
so the newest matching references are included. The run count and reference
coverage are separate. The seven original windows stay in the governing table
and their supplementary evidence stays in Review 63.

Compare layouts with matching direction, part and reinforcement using the
**Bars** filter. In Northridge YX, M0–M4 used earlier bars and M5–M6 used
the new bars. Northridge XY uses the new bars in every published layout.

The combined [reports](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/FINAL_RUNS/EARTHQUAKE_SETS/)
separate damper force and travel by layout and installed beam bars. M6 can
have its largest force at storey 25 and its largest travel at storey 13.
Each location includes the record direction and the device axis. The
[saved-run checks](../../source/components/sections/damper_sizing.py.md)
reject duplicate device rows and incomplete counts. The trial ratings still
require device qualification.

### 2 January 2027, through Northridge XY M4

All 800 governing checks were within their project limits in 33 of 133
short intervals. The 170 checks from [Review 63](../20261231_REVIEW63/)
are counted once. Of 314 supplementary comparisons on the other 26 run
pages, 174 exceeded unity. Overall member acceptance remains open.

[M4 Northridge XY](QuickResults/Runs/026_M4_Northridge_XY/Checks.csv)
used the new beam bars. Its 20 omitted host frames match the 20 installed
dampers. Each device has 2,463 states including the initial state. Force
and travel with margins reached 0.73457 and 0.33877 of the trial ratings
at storey 13 on the Y axis. Eight supplementary ratios exceeded unity,
including gross wall shear at 2.08123 and plate interaction at 1.10833.
Review load sharing and anchorage before accepting the wall and plate.

The publisher does these steps by itself, about three minutes after a run ends:

1. Member report of the run in Excel and Word, and all checks against their limits, also joints and columns bent in both directions.
2. New results page, table and decision about the sizes. The form reads them again without a restart.
3. Page, tables, figures and reports to GitHub, and the ZIP to the release.
4. The same files into the program folder that the form uses.
