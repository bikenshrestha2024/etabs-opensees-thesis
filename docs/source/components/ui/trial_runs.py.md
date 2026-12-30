# Runs of trial buildings

[Module](../../../../components/ui/trial_runs.py) · [Run form](studio_damped_nltha.py.md) · [Outrigger beam trials](../../../validation/20261230_OUTRIGGER_BEAMS/README.md)

A trial building has its own folder, so its runs lie outside the case folders of M0 to M6. The run form lists only runs below those folders. This module finds the trials at fixed places below the outputs folder:

| Place | Name in the table |
| --- | --- |
| `OutriggerBeams/T1/Nonlinear/Runs` | M5 Trial 1 |
| `OutriggerBeams/T1/Nonlinear_M0_M6/Runs` | M0 to M6 Trial 1, one set of bars |
| `OutriggerBeams/T2/Nonlinear/Runs` | M5 Trial 2 |
| `Study42/Trials/Runs` | M5 present, the building with 55 mm plates in storeys 1 to 5 |

A folder counts as a trial when `Identity.json` lies beside the run folder. The newest run comes first.

The names of the other run folders end in the number of their process. A trial folder has no such number. Its worker holds a lock in `Control`, and [pilot_control](../nonlinear_time_history/pilot_control.py.md) reads from it whether the worker still lives. A run without that file is still in its setup.

The module only reads. **Start all**, **Pause all** and **Stop all** of the form belong to the queue of the current building and never touch a trial. **Pause selected** and **Resume selected** work.

For an Anaconda prompt in the project folder:

```
conda activate D:\condaenvs\etabs_env312
python -m components.ui.trial_runs <outputs folder>
```
