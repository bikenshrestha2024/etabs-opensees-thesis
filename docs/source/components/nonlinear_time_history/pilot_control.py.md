# Live pilot pause and resume

[Source](../../../../components/nonlinear_time_history/pilot_control.py) · [Tests](../../../../tests/test_pilot_control.py)

The runner owns one fresh local control directory per invocation, normally
`out / "Control"`. Give `PilotControl` a folder of `None` to disable it.
Use the same path and the displayed run ID for GUI requests.

```python
with PilotControl(folder, layout="M1", event="Northridge") as control:
    control.boundary("CASE", case="M1", time_s=0.0)
    # After the caller has solved and recorded each accepted increment:
    control.boundary("STEP", time_s=accepted_time, streams=(history_file,))
    control.finish("COMPLETED" if history_complete else "FAILED")
```

The worker checks for `PAUSE` at every boundary. Before waiting, it flushes
the Python streams supplied by the caller and publishes `PAUSED_LIVE`.
It polls every 0.4 s until the marker is removed. The solver domain stays
in that process. The helper never interrupts a solve, changes the step size,
or controls the operating system's power settings. Native recorder buffering
remains with the solver.

`read_status(folder)` returns an empty dictionary for missing or unrecognized
status. For a live worker, call `request_pause(folder, True, run_id=record["run_id"])`
and pass `False` for resume. A pending request can coexist with `RUNNING`.
Only `PAUSED_LIVE` confirms the pause. Wait for `RUNNING` after resume.
Requests target the selected worker alone.

`Progress.json` records identity, PID, run ID, stage, time in seconds, process
status, update time (Unix seconds) and caller progress. Identity fields take
precedence over progress. Repeated STEP snapshots are rate limited to one
per second, with immediate writes for transitions, pauses and exit. The
reader checks the operating-system lock on `worker.lock`. When a saved live
state outlasts that lock the reader returns `INTERRUPTED`, leaving the original
file intact. Start a new attempt in a fresh directory after process exit.
There is no disk checkpoint or restart of an existing domain.

The context manager reports ordinary exit as `COMPLETED`. Call `finish("FAILED")`
for a failure returned without an exception. Uncaught exceptions report
`FAILED`, except for KeyboardInterrupt and SystemExit, which report
`INTERRUPTED`. These states describe the worker alone. Check the original
recorders, completion criteria and engineering results separately.

## Local implementation references

- [Taylor pilot](../../../../components/nonlinear_time_history/taylor_uls_pilot.py) defines the live pause and worker lock pattern. Its historical root-wide pause flag stays outside this worker-specific controller.
- [Output contract](../../../../components/inputs/output_contract.py) writes each snapshot atomically.
- [Export path guard](../../../../components/inputs/export_mirror.py) checks for linked folders and files. Use a trusted local folder that supports exclusive locks. Avoid moving the folder or substituting paths while the worker is active.
