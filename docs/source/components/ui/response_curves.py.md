# NLTHA curves and values

[Module](../../../../components/ui/response_curves.py) · [Tests](../../../../tests/test_response_curves.py) · [Curves](../nonlinear_time_history/result_book.py.md) · [List of required results](../../../../docs/validation/20270102_NLTHA_OUTPUTS/README.md) · [Form](trial_runs.py.md)

Mark a finished run on the left and choose a curve above. Filter by layout, earthquake, direction, part or bar schedule. The tab shows the 25 curves of the result book and six more.

- the earthquake in X and Y, its spectrum against the NBC target and the scale factor
- displacement, velocity and acceleration of the top storey over time
- base shear and overturning moment over time
- drift, displacement and storey shear of M0 to M6 for one direction, part and time window

Every plot has a legend. Below the runs are two lists. **Values of this run** gives peaks and sources. For roof displacement, base shear and overturning it reports elapsed seconds in the saved interval and, when the interval starts after zero, seconds in the earthquake record. **Results that codes and papers ask for** names every required result with its clause, page or DOI and its state. Selecting a line there draws its curve when available.

## How the tab checks saved results

The run list excludes duplicate IDs and ambiguous intervals. Highest D/C comes from the deciding checks in Checks.csv at five decimal places. A dash means the tab cannot establish a governing value. Open reference comparisons require separate review.

Before loading a history the tab checks the completion receipt, model, installed bar schedule, input digest, start time, duration and record pair. XY uses components A and B in that order. YX uses B and A. The tab clears the old chart and values when a filter leaves no run or matching histories are unavailable.

Comparison plots join each published Values.json and Storeys.csv with the matching response row. They require both axes at all 25 storeys in all seven layouts. Each legend names the installed bars. The plot uses only the selected part, since an event summary may combine peaks from several parts. Drift is converted to percent, displacement is already in mm and shear is converted from kN to MN.

## How to read the plots

The acceleration histories cover the saved window, with every time checked against the building history. Full-record peaks and spectra refer to the matched components. Roof displacement is relative to the ground. The slope of that displacement estimates relative velocity. Floor acceleration is absolute. The base moment change uses the first saved sample as its origin, about Y for X loading and about X for Y loading. Nonlinear damper travel measures terminal displacement. Piston stroke requires separate evidence.

The error of the energy balance is measured against the largest energy of the run. The tab reads saved files and starts nothing.

**Bars** also offers **paired**, the [third set of bars](../../../validation/20270102_PAIR_BARS/README.md) of the runs from Kobe on.
