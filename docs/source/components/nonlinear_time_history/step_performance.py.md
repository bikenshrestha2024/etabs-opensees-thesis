# Step performance

[Source](../../../../components/nonlinear_time_history/step_performance.py) · [Test](../../tests/test_step_performance.py.md) · [Speed study](../../../validation/20261223_NLTHA_SPEED/README.md)

A full nonlinear run saves `Step_Performance.csv` with one row for each accepted step:

| Column | Meaning |
|---|---|
| `time_s`, `dt_s` | Time in the record and size of the accepted step |
| `iterations` | Iterations of the accepted attempt, from the OpenSees command `testIter` |
| `last_correction` | Norm of the last displacement change, from `testNorm`. The run accepts it below its tolerance |
| `solver_s` | Time to solve the step. Rejected attempts before it are included |
| `recording_s` | Time to read and save the response |

`summary` groups the rows into 5 s parts of the record. The Excel and Word reports show it as "Steps, iterations and computer time". `sentence` gives the averages for the run table in Module 37, both OpenSees Studios and `run_health`.

The log only reads the solver after a step has passed. It changes no setting and no result. A step whose response could not be recorded gets no row, because the run does not accept it. Runs before 24 December 2026 have no such file, so their reports leave the table out.

Times depend on the computer and on the other programs running. Compare iterations first, then times.
