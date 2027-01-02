# Beams at the outrigger and cap truss floors

## Separate M5 B21 Gorkha XY run

[Input comparison and scope](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/B21_GORKHA_XY/README.md) · [Launcher and memory checks](../../source/docs/validation/20261230_OUTRIGGER_BEAMS/brace21.py.md)

B21 uses the common Trial 1 reinforcement with CHS 406.4 × 21 mm, 950 × 1,150 mm receiver beams and 75 mm links in 74 storey 25 zones. `brace21.py <outputs>` checks an existing build without solving. The one-time `--build` option requires a fresh B21 directory. The separate `--run` option handles the 96-mode demand, installation check, matched preparation, Gorkha XY ULS window and local reports. L5R40 must remain held for new starts. The common queue is independent.

Open **M5 Gorkha XY · All members** in the live monitor or use `python -m components.ui.trial_runs <outputs> --gui --gorkha`. Compare sampled demands at a common elapsed time and inspect completed checks separately.

[Small brace changes in M5](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/T1_BRACE_SCREEN/README.md) compares the same 56 common Trial 1 receivers under two residual compression assumptions. Run `brace_sensitivity.py <outputs> <empty folder>` to reproduce the three CSV files from existing inputs and Gorkha XY history prefixes. It never launches an analysis.

Two linear trials of the beams above the steel braces at storeys 13 and 25, first in layout M5: [report](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/OUTRIGGER_BEAMS_30/README.md). Trial 1 was then checked in all layouts with one set of bars: [report M0 to M6](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/TRIAL1_M0_M6/README.md).

| Trial | Brace (mm) | Beams above the braces (mm) | What changes from the present building L5R40 |
| --- | --- | --- | --- |
| T1 | 406.4 × 20 | 950 × 1,150 | 56 beams |
| T2 | 457 × 22.2 | 1,100 × 1,150 | 56 beams and 112 braces |

All other beams, columns, walls, coupling beams, slabs, steel plates and supports stay as they are. `build_trials.py` stops if anything else differs.

## Rules for the size

- The user asked for beams near 650 × 1,050 mm: first a little deeper, at most 1,200 mm, then wider.
- NBC 105:2025 Annex A §4.1.1(c), p. 60: the depth is at most a quarter of the clear span. 36 of the 56 beams have a clear span of 4.70 m, so 1,175 mm is the most. The trials use 1,150 mm.
- ANSI/AISC 341-22 §F2.3(b), p. 9.1-69: after one brace buckles, the beam carries the full expected tension of the other brace, less 0.3 of the expected compression strength of the buckled one. Expected strength is 1.25 times the yield strength, NBC 105:2025 Annex B §2.2, p. 86. The pull is 5,752 kN for 406.4 × 20 mm and 7,185 kN for 457 × 22.2 mm.
- The tables also show the upper case in which the buckled brace holds nothing: 8,218 kN and 10,264 kN.

## Result

| | Present | T1 | T2 | Limit |
| --- | --- | --- | --- | --- |
| Members over, ANSI/AISC 341-22 brace pull | 0 | 0 | 0 | 0 |
| Load on the supports (kN) | 359,232 | 356,863 | 358,306 | |
| Drift ULS / SLS (%) | 1.01 / not compared | 1.00 / 0.19 | 0.99 / 0.18 | 2.5 / 0.6 |
| Storey 12 stiffness in X over storey 13 | 0.691 | 0.706 | 0.667 | 0.70 |
| Storey 11 stiffness in X over the mean of three above | 0.766 | 0.778 | 0.745 | 0.80 |
| Beams above braces in the upper case | 1.00 | 1.23 | 1.32 | 1.00 |

Codex solved two more buildings with 1,375 and 1,400 mm wide beams: A with 406.4 × 20 mm and B with 508 × 18 mm braces. Both pass the member checks. Their storey 12 ratios are 0.685 and 0.667. The 508 × 18 mm tube exceeds the diameter over wall limit of ANSI/AISC 341-22 Table D1.1a, p. 9.1-17 (28.2 against 24.6).

T1 is the better choice. The stiffness limits are in NBC 105:2025 main code §5.4.1.2, p. 33. A building with a soft storey is irregular. The static method alone is then not enough (§3.2.1, p. 17), and the response spectrum method is allowed (§3.2.2, p. 17). It was run for all buildings here.

With the full factor 2.75 of Annex B §6.2, p. 94, ten columns at storey 12 are over in every building, the present one included. That clause is written for steel frames. The supervisor has to decide if it applies to this dual system.

## Scripts

Run them from the repository root in this order. `<outputs>` is the folder of the studies and `<results>` a new folder.

1. `screen_sizes.py <outputs> <results>` designs the 56 beams for many sizes with the present forces.
2. `build_trials.py <outputs> <outputs>/OutriggerBeams` builds both models from the frozen parent.
3. `run_trials.py <outputs>/OutriggerBeams/T1 --workers 2` runs gravity, 96 modes, the initial stiffness check, ESM and MRSM. For serviceability add `--states SLS --stages MODAL COMBINATIONS RAYLEIGH DRIFT MRSM`.
4. `check_trials.py <outputs> <results> Present T1 T2 Codex_A Codex_B` designs every member for the own forces of each building, with the frame alone under 25 % of the base shear.
5. `recorded_pulls.py <outputs> <results>` reads the brace pull in all finished nonlinear runs.
6. `hinge_check.py <results>` tests one brace in OpenSeesPy.
7. `report_trials.py <outputs> <results> <report folder>` writes Excel, Word, figures and tables.
8. `nonlinear_demand.py <outputs>/OutriggerBeams/T1` solves the elastic shear of the 100 coupling beams with 96 modes. The hinges need it.
9. `nonlinear_setup.py <outputs> <results>/T1_AISC.json` gives the model its bars and copies the adapter, the recorder and the interval table into the trial folder.
10. `<outputs>/OutriggerBeams/T1/Nonlinear/Adapter/check_adapter.py OutriggerBeamsT1 M5 <outputs>/OutriggerBeams/T1/Nonlinear/Bars --outputs <outputs>` checks all 3,750 frame pieces, 3,200 wall panels and 100 hinges.
11. `nonlinear_run.py <outputs> Gorkha XY` prepares the run and compares its settings. With `--run` it solves.
12. With `--launcher` the same script writes a start file. It opens no command window, and the run writes its log beside that file.
13. `nonlinear_report.py keep <results>/T1_AISC.json <outputs>/OutriggerBeams/T1` saves the linear results beside the runs, once. `nonlinear_report.py report <run folder> <report folder>` then writes Excel, Word, 39 figures and `Member_Checks.csv` of the finished run. `nonlinear_report.py publish <run folder> <new page folder> <page of an earlier run> <label>` puts the ZIP file, Excel and Word into the release and writes the page with `Comparison.csv`, check by check. The run names every bar in a bar pack, and the script turns it into the beam and column rows that the usual report reads.
14. `studio_and_revit.py studio <outputs>/OutriggerBeams/T1` writes the building for both OpenSees Studios, and `studio_and_revit.py revit` writes its IFC file for Revit. Both stay outside Git.

### All layouts M0 to M6

The same building in every layout: Trial 1 beams, plates of 55 mm in storeys 1 to 5 and 36 mm above, 406.4 × 20 mm braces, the same dampers and one set of bars.

15. `build_trials.py <outputs> <outputs>/OutriggerBeams --layouts M0 M1 M2 M3 M4 M6` puts the Trial 1 beams into the other layouts, beside the finished M5. It stops if anything but the 56 beams differs from the parent model.
16. `run_trials.py <outputs>/OutriggerBeams/T1 --layout M0 --workers 2`, then once more with `--states SLS --stages MODAL COMBINATIONS RAYLEIGH DRIFT MRSM`. A solved state is not solved again. One layout needs about 1 GB, so several can run side by side. Each layout gets its own Rayleigh period and forces.
17. `check_trials.py <outputs> <results>/M0 T1_M0` checks every member with the bars it really has. `T1_M0` to `T1_M6` read the bar tables of Trial 1, or those of `--tables <folder>`. The bar tables that were checked go into `<results>/Tables`. Every piece of a beam is checked with the bars of that piece, also where a layout has no brace but the common bars change.
18. `common_bars.py <outputs> <results> <new results>/Tables` makes one set for all layouts: every wall pier and every zone of a beam that is over somewhere gets the most steel that any layout needs. Sizes stay. Then step 17 is repeated for all seven layouts with `--tables <new results>/Tables`. If a layout still asks for more, this step is repeated from there.
19. `report_layouts.py <outputs> <new results> <report folder>` writes Excel, Word, two figures and the tables. It needs `<new results>/M0` to `<new results>/M6`, `Tables` and, for the list of changed beam bars, `Tables_before`. The sheet *Upper case* reads the `T1_<Mx>_ZERO.json` files and counts what would be over if a buckled brace held nothing.
20. `nonlinear_demand.py <outputs>/OutriggerBeams/T1 M0` solves the elastic shear of the coupling beams of one more layout.
21. `nonlinear_setup.py <outputs> --all <new results>` makes the input of all seven layouts with one set of bars in `T1/Nonlinear_M0_M6`. It stops if one member of one layout does not pass. The finished input of the first M5 run stays as it is.
22. `check_adapter.py OutriggerBeamsT1 M0 <outputs>/OutriggerBeams/T1/Nonlinear_M0_M6/Bars/M0 --outputs <outputs>` in the new `Adapter` folder checks the bars of one layout, piece by piece.
23. `nonlinear_run.py <outputs> Gorkha XY --layout M0 --place Nonlinear_M0_M6` prepares one run and compares its settings with the present building. In M2, M4 and M6 each damper replaces its own brace leg: Cd 5,200 kN(s/m)^0.4, exponent 0.4, stiffness 362,478 kN/m. `--run` solves, and needs the go-ahead of the user.
24. `nonlinear_queue.py <outputs>` lists the 133 short runs of the seven layouts: one earthquake and one direction at a time, M0 to M6 in each. `--run --workers 4` starts them, and needs the go-ahead of the user. The queue prepares each run once before it starts it (step 23). A file `PAUSE_STARTS` in `T1/Nonlinear_M0_M6` holds new starts, and running ones go on. Two runs in a row without a result also hold it. A stopped run is named and not started again. See [Hibernation](#hibernation-and-restart).
25. `nonlinear_publish.py <outputs> --watch` puts every finished run on GitHub: a ZIP with all recorders, Excel, Word, a page with figures and tables, and the page of its earthquake with M0 to M6 side by side. The program folder that started it gets the same pages. `--dry <folder>` writes the pages locally and sends nothing. Earthquake records, models and scripts are never sent.
26. With `--final`, steps 21, 24 and 25 work on the final sizes (Trial 3) in `T3/Nonlinear_M0_M6`: `nonlinear_setup.py <outputs> --final <checked design>`, `nonlinear_queue.py <outputs> --final` and `nonlinear_publish.py <outputs> --final`. That folder has its own copy of the solver code. YX and XY of one earthquake run together. `nonlinear_setup.py <outputs> --second <checked design>` puts a second set of bars into `Line_Bars` of that folder. It checks every bar of all seven models against the tables, and every run that starts later takes it. See the [page of these runs](../20261231_FINAL_RUNS/README.md).
27. `studio_and_revit.py studio <outputs>/OutriggerBeams/T1 M0` and `studio_and_revit.py revit <outputs>/OutriggerBeams/T1 M0` write the files of one more layout.

## Where to look

| Place | Trial 1 |
| --- | --- |
| Run form | **`02 NLTHA runs M0-M6.cmd`**, row **M5 Trial 1**. It shows the reached second, drift, base shear and roof movement while the run works. Pause, folder, figures, report and member history work for the selected row |
| Anaconda prompt | `python -m components.ui.trial_runs <outputs folder>` in the environment `etabs_env312` prints the same rows |
| OpenSeesPy Studio and OpenSees Studio | `Studios/Beam_M5_OpenSeesPy.cmd` and `Studios/Beam_M5_Tcl.cmd` in the trial folder. **Member groups** isolates the 950 × 1,150 mm beams |
| Revit | `Revit/T1_M5.ifc` in the trial folder. Geometry for coordination only |

[Tests](../../../tests/test_outrigger_beam_trials.py)

## Hibernation and restart

The runs of the queue have no window. They live in memory only, so this is what happens to them:

| Event | Runs that work | What to do |
| --- | --- | --- |
| **Hibernate PC…** in the trial monitor, or hibernate in Windows | They stand still and go on after waking | Check in the monitor that the time advances. The queue waits four minutes after waking before it starts the next run |
| Pause between runs | Running ones finish | **Hold new runs** and **Continue queue** in the trial monitor |
| PC left alone on mains power | They go on. The queue asks Windows not to fall asleep by itself while it works. No Windows setting is changed | Nothing |
| Shut down, restart, power cut or a failed wake-up | They are lost. Finished runs are safe | **Start queue** in the trial monitor, or `Start_Queue.cmd` in `T1/Nonlinear_M0_M6`. The next waiting runs start. A lost run is listed as ended without a result and is not repeated by itself |

Two older queue programs went through a hibernation on 29 December 2026 and worked on. The four runs of this queue went through one on 30 December 2026, from 12:27 to 13:36, and went on by themselves.

## First result

[M5 with Gorkha XY](FirstRun/M5_Gorkha_XY/README.md) is finished. Every check that decides is inside its limit, the highest at 0.75. It has the first M5 bars, so the queue repeats it with the common bars. [Report with the comparison](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/TRIAL1_M5_FIRST_RUN/README.md).

## Brace ends

ETABS has moment releases at both ends of all 112 braces. OpenSeesPy keeps them:

- Linear model: `elasticBeamColumn` with `-releasey 3 -releasez 3`. [Code 3 releases both ends](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/elasticBeamColumn.html).
- Nonlinear model: fibre brace with an initial bow between pins, after Uriz and Mahin 2008 (PEER 2008/08, chapter 4). In the finished M5 Kocaeli XY run the largest moment at the lower end of any brace is 0.02 kN·m.

Real end plates must allow this rotation: ANSI/AISC 341-22 §F2.6c, pp. 9.1-74 to 76, and [Lehman et al. 2008](https://doi.org/10.1061/(ASCE)0733-9445(2008)134:6(890)). A hinge counts the whole 4.84 m as buckling length, which is the careful choice.

## Nonlinear run of Trial 1

The user allowed one short run on 30 December 2026: M5, Gorkha XY, 41.785 to 49.285 s. This is the [studied interval](../../../REPORTS/STUDIES/Peak_Times_8_Earthquakes/README.md). It has the first set of bars, so M5 Gorkha XY is repeated with the common bars.

On the same day the user allowed the 133 short runs of M0 to M6 with the common bars. They started at 12:07. The queue of the building with 36 mm plates stays paused.

- Every setting equals the present M5 building: step 0.0025 s, tolerance 1e-7, 2.5 % damping, buckling fibre braces, coupling beams as beams with tested pinching, all walls, beams and columns nonlinear, 32 supports. The script compares them and stops at any difference.
- The 56 beams above the braces have the bars of the member design (NBC 105:2025 Annex A §4.1.2 and §4.1.3, pp. 60–64). All other beams, the columns and the coupling beams keep their bars. They were checked again for the forces of Trial 1: 0.95, 0.61 and 0.99.
- The present wall bars were chosen for 36 mm plates. With 55 mm plates at storeys 1 to 5 they are short in 38 piers of Trial 1, by up to 6 %, and in 44 piers of the present building, by up to 12 %. Storeys 1 to 4 now have 20 mm horizontal bars at 125 mm. The end piers of the X walls have 20 mm web bars at 200 mm instead of 16 mm at 150 mm in storeys 6 to 24. No size changes. All 225 piers pass (Annex A §5.1 to §5.8, pp. 76–80).
- All recorders are on: every member, the six forces of every steel plate, 375 wall cuts, and the roof in X and Y.

## Limits

The first M5 Gorkha XY run uses the original bars. A matched comparison with B21 needs the common Trial 1 bars. Studio distinguishes the prepared common case from an actual result. These runs are for research only.

## Trial 1 geometry for Revit

[Download the seven IFCs and their geometry receipts](Trial1_IFC.zip). M2 and M4 each have 20 dampers. M6 has 40, with the same Cd of 5,200 and exponent of 0.4 on both levels. The other layouts have none. The exporter checks the device locations and axes against the prepared case.

Run `python -B docs/validation/20261230_OUTRIGGER_BEAMS/verify_revit.py` from the source checkout with the prepared T1 outputs, both Studio installations and their receipts available. The check compares each archived file with the installed copy, reads the STEP geometry and checks it against the assigned members. Native Revit import and structural performance remain separate checks.

Archive SHA-256 is `5d0623a35e4f220a44623b6741f40533efa29f0fefd46ee6a196cf0dfd1f629b`.

`nonlinear_setup.py <outputs> --pairs <linear results>` adds the third folder `Pair_Bars` to a queue, and `nonlinear_run.py --proof` solves one interval again below `Proof` without touching the queue. See [paired bars](../20270102_PAIR_BARS/README.md).
