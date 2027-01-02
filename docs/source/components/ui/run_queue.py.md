# Run queue tab of the main NLTHA run

[Module](../../../../components/ui/run_queue.py) · [Order and pauses](run_order.py.md) · [Form](trial_runs.py.md) · [Final runs](../../../validation/20261231_FINAL_RUNS/README.md) · [Tests](../../../../tests/test_run_queue_tab.py)

Open **46 MAIN NLTHA RUN.cmd**, or **Live trials & sizes** in either Studio. The first tab lists all runs with the final sizes for M0 to M6: eight earthquakes, YX and XY, 126 runs in the queue and seven XY runs from before.

## Table

Working runs come first, then the waiting ones with their place, then removed and finished runs. The filters choose earthquake, direction, layout, bars and state. The earthquake data name the component in X and Y, the scale factor taken and the mean of the record over the NBC target. The line below the table explains the deciding check of the selected run in plain words, with its value and PASS or FAIL (`explained`). Drift comes from `Response.csv` beside `Checks.csv`, so a finished run shows it before its page is published. The highest use and the deciding check come from `Checks.csv` of [check_runs.py](../../../validation/20261231_FINAL_RUNS/check_runs.py), which counts confined concrete and real steel strength. Until a run is in that file, the values of its published page are shown. A run over a limit is red.

**Bars** shows `earlier` for the original setup or `latest` for the second setup in `Line_Bars`. The identity must match the layout, motion, direction, part, duration, model, frame and reinforcement table. For finished runs the completion receipt must also match the identity. A waiting or removed job shows `latest` when its own preparation matches the current setup. The queue makes the files of a run just before its start and takes the latest setup (`nonlinear_run.bar_folder`), so a job without files also shows `latest`, and its data list shows the planned strengths (`planned_rows`). Missing, stale or unknown identities show `unverified`.

## Buttons

| Section | Buttons |
| --- | --- |
| 1 Queue | Start, hold or continue. Number of runs together |
| 2 All runs | Pause all and Resume all. Pause before you hibernate the PC |
| 3 Selected run | Start next, Pause, Resume |
| 4 Order | First, Up, Down, Last, Remove, Put back |
| 5 Files | Folder of the selected run |

The time left of a working run comes from the finished runs with the same seconds of the same earthquake. Their logs show how long the coming seconds take, and the speed of the run so far scales them. Without such a run the mean pace counts. Asked at 90 points of 18 finished runs, this estimate was wrong by 7 minutes on average, and by 14 minutes without a finished run of that earthquake. The last steps alone were wrong by 48 minutes, because strong shaking needs more iterations. The data of the selected run name its computing time and its speed against the finished runs. A waiting run takes `PACE_H`, 0.73 h for each second of shaking. That is the mean of the first 12 finished runs, which took 0.65 to 0.81 h with six runs together. Sleep and pauses do not count.

There is no stop button, because a stopped run is lost. **Hibernate PC** is at the top right for all tabs. A run starts only with 5 GB of free memory, 7 GB of commit and 25 GB of disk space.

## Data of the selected run

The drawing shows both records over their whole length. A waiting run has no files of its own before its start. Its record is then read from the folder that the other runs of the queue use, and only when the file has the sha256 of the register. The light band is the studied interval and the dark band is the part that is calculated. In YX the second component acts in X.

The list shows the record, scale, seconds, site, analysis settings, concrete strengths, wall, brace, coupling beam and damper models, recorders, member sizes, results and file identities. The input file hash and saved configuration must match the selected job. The reader never borrows another interval's preparation. The size cache is separate for each input folder and refreshes on changes to the input files. One direction pair is used, NBC 105:2025 main code §9.3.2.3(c), p. 47.

**Concrete** reads `NONLINEAR_RC/<direction>/Designed_Reinforcement_In_Model.json` from that interval and compares its design digest with the run identity. Beam and column rows distinguish the cube grade, unconfined cylinder strength and confined core range. The wall end range comes from the end panels. Wall webs are unconfined. Limit strains are dimensionless. Missing records, mismatched reinforcement, incomplete section families and a cutoff at or before peak strain leave the strengths unverified. Planned runs have no installed material values. The shared `Strengths.csv` is a reference schedule only.
The maximum is selected using the saved precision before rounding for display. Invalid ratios leave the check open and a value close to unity retains five decimal places.
