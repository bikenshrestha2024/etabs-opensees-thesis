# Active time in Studio

[Timing reader](../../../../components/nonlinear_time_history/active_timing.py) · [Regression tests](../../../../tests/test_active_timing.py) · [Run health](run_health.py.md)

**Left h** estimates the active hours until the end of the selected interval. The queue banner estimates active days across all remaining intervals. Both estimates assume similar progress ahead. They omit setup and final reports.

Studio reads the worker's cumulative solver, recovery, recording and CSV seconds from `Transient_Performance.json`. Each timer starts after the control boundary, so manual holds already cost zero. A rejected attempt and its retries still count as work. The reader obtains Windows sleep and wake times in UTC from Power-Troubleshooter event 1 and clips them to the transient between creation of `Step_Performance.csv` and the saved timer. A sleep during an acknowledged pause is excluded only once. The sleep log is cached for up to a minute. A missing Windows log suppresses the live estimate.

The reader uses accepted motion in seconds, including adaptive substeps. Each row starts with the active mean for the current run. After 20 new accepted steps it uses changes between saved readings spanning up to 100 accepted steps. The queue divides remaining motion by the sum of the active rates for all running layouts. It waits for a minute of active work per worker. A held queue or a paused worker suspends the batch estimate.

The original performance CSV, solver histories and log wall times stay unchanged. Initial solver and recorder shares can move as the last 19 buffered step rows appear. Only the total is used for the rate. Historical exports whose original Windows creation times or power events are missing cannot reconstruct earlier sleep periods reliably. An older controller which left no pause receipt may require the monitor to have seen the pause to identify an overlapping sleep.

## View an existing queue

From the matching code checkout with the project Conda environment active, use the live study path.

```powershell
python -B ../outputs/Depth650_4000/Build/quick_gui.py monitor
```

The integrated [Studio form](../ui/studio_damped_nltha.py.md) shows the active clock, pause, resume and hibernate controls together. The monitor command reconnects to the live queue without submitting jobs or restarting workers.
