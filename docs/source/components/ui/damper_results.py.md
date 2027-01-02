# Dampers M2, M4 and M6

[Module](../../../../components/ui/damper_results.py) · [Tests](../../../../tests/test_damper_results.py) · [Data](../nonlinear_time_history/damper_response.py.md) · [Form](trial_runs.py.md)

One line for each run, storey and direction, highest ratio first, with force and stroke side by side. Before, they were mixed in one list. The text above the table says what the two limits mean and where the margins come from.

The filters are layout, earthquake, direction, part, bars, storey, along and result. A mark on a line draws the damper with the largest force of that line. Any other damper of the run can be chosen.

The two limits apply separately. Either ratio above one gives FAIL even when its companion is missing. A missing or negative ratio, a duplicate group or an uncertain match to the run and its bars leaves the result Open unless an excess is known. The comparison keeps record parts separate and skips invalid values. Terminal travel is a proxy for piston stroke. The device ratings still require confirmation.

| Drawing | Shows |
| --- | --- |
| Hysteresis curves of one damper | Force against stroke, force against speed beside the law F = 5,200 · v^0.4, and the energy over time |
| Force, stroke and speed over time | The three histories with their largest values |
| All dampers of this run | Largest force and stroke of every damper, with the value that would give D/C = 1.00 |
| M2, M4 and M6 in every earthquake | Highest force and stroke ratios for each layout and earthquake direction among the filtered rows |

The table uses `Dampers.csv` for demand and `Response.csv` for the bar schedule. The comparison uses the saved ratios at their original precision. For example, choosing **latest** and storey **13** excludes the earlier bars and the storey 25 dampers from both the table and the comparison.

The individual curves need the recorded history on this computer. An empty selection or unavailable history clears the previous plot. Changing the selection while a history is loading prevents that history from replacing the new selection.

**Bars** also offers **paired**, the [third set of bars](../../../validation/20270102_PAIR_BARS/README.md) of the runs from Kobe on.
