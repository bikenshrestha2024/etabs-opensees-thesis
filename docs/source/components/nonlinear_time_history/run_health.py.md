# Run health

The CLI and CSV show solver and recording costs from the selected run's
`Transient_Performance.json`. Intervals count requested advances. Accepted
steps include subdivisions and exclude the gravity row. Remaining hours
appear only for advancing processes. A truncated completion gate supersedes
a request for the full duration. See [timing definitions](../../../validation/20261224_DAMPED_COST.md).

[Source](../../../../components/nonlinear_time_history/run_health.py) · [Test](../../tests/test_own_checks.py.md) · [Guide](../../../programs/MY_OWN_CHECKS.md)

Reads the files of every run in `07_NONLINEAR_TIME_HISTORY/DAMPED_OUTRIGGER` and gives one row per run: state, time reached, rejected attempts, energy error, peak drift and a short meaning. It builds no model and changes no run.

- The process number is the end of the run folder name. It must be a Python process that started before the folder. Windows reuses process numbers, so the start time matters. Old folders have no process number and show `UNKNOWN` while their files are recent.
- `STUCK ON ONE STEP` needs a quiet time above 15 minutes and above 20 times the average step time. The run may still recover.
- The rejected count comes from `Rejected_Steps.csv`. It stays empty for runs without that file.
- `coverage` lists each given layout in XY and YX with its best fully nonlinear run. A layout without one shows `no run`.
- `coverage_text` also counts the layouts with one direction finished. One direction is the project check. NBC 105:2025 §9.3.2.3(c) asks for both.
- A finished nonlinear run takes its peak drift from the result inside `Completed.json`.

```powershell
python -m components.nonlinear_time_history.run_health "D:\Thesis\M0" --out runs.csv
```
