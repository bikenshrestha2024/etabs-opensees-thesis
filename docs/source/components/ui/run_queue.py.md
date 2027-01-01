# Run queue tab of the main NLTHA run

[Module](../../../../components/ui/run_queue.py) · [Order and pauses](run_order.py.md) · [Form](trial_runs.py.md) · [Final runs](../../../validation/20261231_FINAL_RUNS/README.md) · [Tests](../../../../tests/test_run_queue_tab.py)

Open **46 MAIN NLTHA RUN.cmd**, or **Live trials & sizes** in either Studio. The first tab lists all runs with the final sizes for M0 to M6: eight earthquakes, YX and XY, 126 runs in the queue and seven XY runs from before.

## Table

Working runs come first, then the waiting ones with their place, then removed and finished runs. The filters choose earthquake, direction, layout and state. Drift comes from `Response.csv` beside `Checks.csv`, so a finished run shows it before its page is published. The highest use and the deciding check come from `Checks.csv` of [check_runs.py](../../../validation/20261231_FINAL_RUNS/check_runs.py), which counts confined concrete and real steel strength. Until a run is in that file, the values of its published page are shown. A run over a limit is red.

**Bars** says which set a run has. `bars` compares the setup file that the run has signed with the newest one of the queue. Every run that has not started takes the latest set.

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

The drawing shows both records over their whole length. The light band is the studied interval and the dark band is the part that is calculated. In YX the second component acts in X.

The list shows the record, scale, seconds, site, analysis settings, plain and confined concrete strength, wall, brace, coupling beam and damper models, recorders, all member sizes, results and file identities. It reads the files of the run. A waiting run shows the prepared files of the same layout, because the building is the same. One direction pair is used, NBC 105:2025 main code §9.3.2.3(c), p. 47.
