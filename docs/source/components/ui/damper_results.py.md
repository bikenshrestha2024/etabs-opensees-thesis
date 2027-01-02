# Dampers M2, M4 and M6

[Module](../../../../components/ui/damper_results.py) · [Tests](../../../../tests/test_damper_results.py) · [Data](../nonlinear_time_history/damper_response.py.md) · [Form](trial_runs.py.md)

One line for each run, storey and direction, highest ratio first, with force and stroke side by side. Before, they were mixed in one list. The text above the table says what the two limits mean and where the margins come from.

The filters are layout, earthquake, direction, bars, storey, along and result. A mark on a line draws the damper with the largest force of that line. Any other damper of the run can be chosen.

| Drawing | Shows |
| --- | --- |
| Hysteresis curves of one damper | Force against stroke, force against speed beside the law F = 5,200 · v^0.4, and the energy over time |
| Force, stroke and speed over time | The three histories with their largest values |
| All dampers of this run | Largest force and stroke of every damper, with the value that would give D/C = 1.00 |
| M2, M4 and M6 in every earthquake | Highest force and stroke ratio of each layout |

The table is `Dampers.csv` of the results, which the publisher renews after every finished run. The curves need the run on this computer.
