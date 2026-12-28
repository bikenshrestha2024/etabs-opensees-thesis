# Depth650 quick check timing

[Shared queue reader](../../../../components/ui/queue_pace.py) · [Studio controls](studio_damped_nltha.py.md) · [Active clock](../nonlinear_time_history/active_timing.py.md)

The run form reads the study’s `Build/QuickChecks.csv` and the queue tables under `Cases/Nonlinear_Queue`. It identifies each interval by layout, record, orientation and part, and checks the model hash. A finished interval from an earlier batch counts once. The banner counts all 133 intervals even when a filter hides rows. GitHub totals count local publication receipts, which can lag completed runs.

The clock excludes sleep and pauses. The queue estimate divides the remaining motion by the sum of the running jobs’ active rates. The form waits for a minute of active measurements from each job and identifies workers still setting up. A paused worker, a queue hold or a stale supervisor suppresses the forecast. Future setup and publication time are outside this estimate.

The study command line and the result publisher import the same reader through `Build/queue_pace.py`. Opening a second Windows shortcut brings the integrated form forward. The form uses the existing detached supervisor and publisher. Only an explicit control action requests a pause, resume or hibernation.
