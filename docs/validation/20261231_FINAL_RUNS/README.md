# Short nonlinear runs with the final sizes, M0 to M6

User request of 31 December 2026: run the nonlinear time history of all seven layouts with the final sizes, YX for all eight earthquakes first and then XY, and start with the earthquakes that have no finished run yet. The intervals are the ones [already chosen for every record](../../source/components/nonlinear_time_history/peak_window.py.md).

These are short sizing trials. They are no full records under NBC 105:2025 main code §9.3, pp. 45–48, and no design approval. One direction at a time is the project check. NBC 105:2025 main code §9.3.2.3(c), p. 47, asks for the pair of components together.

## Order

126 runs, 802 s of shaking. One set is one earthquake in one direction with M0 to M6, and a set is finished before the next one starts.

| Place | YX, 63 runs | XY, 63 runs |
| --- | --- | --- |
| 1 | Chi-Chi | Chi-Chi |
| 2 | Northridge | Landers |
| 3 | Hector Mine, two intervals | Northridge |
| 4 | Kobe | Kobe, two intervals |
| 5 | Landers | Hector Mine, two intervals |
| 6 | Gorkha | Loma Prieta |
| 7 | Loma Prieta | Gorkha |
| 8 | Kocaeli | Kocaeli |

The first five earthquakes had no finished run on these sizes. Seven XY runs finished on 31 December 2026 and are not repeated: Loma Prieta in M0 and M4, Kocaeli in M2, Gorkha in M1, M3, M5 and M6. They have four hoop legs instead of six in the storey 13 beams above the braces, and the earlier rotation limits of the coupling beams (0.0425 instead of 0.0387 rad in storeys 18 to 24). Their results are in the [review of the finished runs](../20261231_NONLINEAR_STRENGTH/README.md).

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

Strength of the M45 concrete in the model. The cube strength of 45 MPa is a plain cylinder strength of 36 MPa. The hoops raise it. [Mander et al. 1988](https://doi.org/10.1061/(ASCE)0733-9445(1988)114:8(1804))

| Section | Confined strength (MPa) | Strain at hoop fracture |
| --- | --- | --- |
| Beams 650 × 1,050 | 38.9 to 50.5 | 0.0060 to 0.0089 |
| Beams 650 × 950 | 39.0 to 48.0 | 0.0062 to 0.0089 |
| Beams 950 × 1,150 | 48.4 to 59.3 | 0.0079 to 0.0117 |
| Columns 1,300 square | 56.4 to 62.6 | 0.0093 to 0.0103 |
| Wall ends, 600 mm | 51.4 to 62.1 | 0.0097 to 0.0125 |

Tables: [Members.csv](Members.csv), [Strengths.csv](Strengths.csv), [Settings.csv](Settings.csv). Gravity, ESM and MRSM of the same bars passed in every layout before the run folder was made. `nonlinear_setup.py --final` stops otherwise.

## Which strength decides

- Bending and axial force: strain of the confined concrete against the strain at hoop fracture.
- Shear of beams and columns: the hoops at their real yield strength, ACI 318-25 §A.11.3.2, p. 630. The codes give no higher shear strength for confined concrete. The design strength of IS 456:2000 §40 stays in the tables as a named reference.
- Shear of walls: ACI 318-25 §A.11.3.2.1, p. 630, with ASCE 7-22 Eq. 16.4-1, p. 190. The plate alone or the concrete alone, never added.
- Coupling beams: rotation of the hinge, [Naish et al. 2013](https://doi.org/10.14359/51686161), Table 5, p. 1074. Braces: shortening after buckling and extension after yield, ANSI/AISC 342-22 Table C3.4, pp. 38–39. Dampers: force and stroke with the design margins.
- Drift: 2.5 % at ULS, NBC 105:2025 main code §5.5.3, p. 37.

## Drift, displacement, base shear, D/C ratios and sizes

The [results page](QuickResults/Sizes/README.md) has the top displacement, the largest drift, the base shear and the highest D/C ratio of every finished run, the same values of ESM and MRSM, and one line for each member size with the decision. The third tab of the form shows them ([guide](../../source/components/ui/size_results.py.md)). Excel and Word are in [EARTHQUAKE_SETS](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/FINAL_RUNS/EARTHQUAKE_SETS/).

The publisher adds every finished run by itself. `check_runs.py` compares the members of a run with their limits, and `size_report.py` adds the response and writes tables, pictures, Excel and Word. Both only read the run folders. A size stays as long as no check is over 1.00. If one goes over, its bars change first, then its size, in all seven layouts.

## Start, pause, results

- The first tab of **Live NLTHA trials** is the [run queue](../../source/components/ui/run_queue.py.md): all earthquakes in YX and XY, the order, start, pause and resume for one run or all, and the data of each run. No black window opens.
- `Start_Queue.cmd` in the run folder `OutriggerBeams/T3/Nonlinear_M0_M6` goes on after a restart of the PC. Finished runs are never repeated. A run that was lost by a restart is listed as stopped, and it is not started again by itself. **Start next** in the form starts it again and keeps the old folder.
- Every finished run goes to [QuickResults](QuickResults) with page, tables and figures, and its ZIP, Excel and Word files go to the GitHub release. After each finished set the page of the earthquake shows M0 to M6 side by side.

```
python -B docs/validation/20261230_OUTRIGGER_BEAMS/nonlinear_setup.py <outputs> --final <checked design>
python -B docs/validation/20261230_OUTRIGGER_BEAMS/nonlinear_queue.py <outputs> --final
python -B docs/validation/20261230_OUTRIGGER_BEAMS/nonlinear_publish.py <outputs> --final --watch
python -B docs/validation/20261231_FINAL_RUNS/verify_members.py <outputs>
python -B docs/validation/20261231_FINAL_RUNS/size_report.py <outputs>
python -B docs/validation/20261231_FINAL_RUNS/size_report.py <outputs> --linear <results of check_trials.py>
```

## Member review of every finished run

The publisher writes the full member report of a run (Excel, Word, table and figures) to the local folder `Reports/<job>` before the run goes to GitHub. The form opens it under **Progress and individual sizes**. Until 31 December 2026 the queue wrote no such report and the list knew only the seven runs made before it, so a finished run showed "No indexed member review for this trial yet". See the [reader](../../source/components/ui/trial_t3_reports.py.md).

All runs of this queue have the final sizes and the [bars of 30 December](../20261230_FINAL_SIZES/Tables/). The [continuous beam bars](../20261231_BEAM_BARS/README.md) of 31 December came later. They pass gravity, ESM and MRSM and are compared with the finished runs there.
