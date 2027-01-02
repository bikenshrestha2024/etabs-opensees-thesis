# Order and pauses of the short nonlinear runs

[Module](../../../../components/ui/run_order.py) · [Run queue tab](run_queue.py.md) · [Queue program](../../../validation/20261230_OUTRIGGER_BEAMS/nonlinear_queue.py) · [Tests](../../../../tests/test_run_order.py)

The form and the queue program are two programs. They share three small files in the folder of the queue.

| File | Meaning |
| --- | --- |
| `Order.json` | Order of the waiting runs, removed runs, number of parallel runs (1 to 6) |
| `PAUSE_STARTS` | No new run starts. Working runs go on |
| `PAUSE_RUNS` | Working runs pause at their next step. A run that still builds its model pauses at its first step |

The queue program reads them every 20 s. Runs that are not named in `Order.json` follow at the end in their usual order. A missing or damaged file counts as no choice.

* **Pause** uses the pause file of the run (`pilot_control`). The solver stays open and goes on where it was, so nothing is calculated twice.
* **Start next** puts runs at the front. A removed run comes back. The folder of a lost run moves to `Interrupted` and the run starts again from 0 s. Finished and working runs are refused.
* **A new queue program takes over the working runs.** `solvers` finds them by the log file in their command line, also while they still build the model. Without this a run could start twice.

No function deletes a result.

`place` gives the folder of a run. A name that starts with `Proof_` belongs to a run in `Proof/Runs`, so a pause reaches it as well.
