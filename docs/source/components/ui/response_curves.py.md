# NLTHA curves and values

[Module](../../../../components/ui/response_curves.py) · [Tests](../../../../tests/test_response_curves.py) · [Curves](../nonlinear_time_history/result_book.py.md) · [List of required results](../../../../docs/validation/20270102_NLTHA_OUTPUTS/README.md) · [Form](trial_runs.py.md)

Mark a finished run on the left and choose a curve above. The tab shows the 25 curves of the result book and six more:

- the earthquake in X and Y, its spectrum against the NBC target and the scale factor
- displacement, velocity and acceleration of the top storey over time
- base shear and overturning moment over time
- drift, displacement and storey shear of M0 to M6 side by side, when all seven layouts are finished

Every part of every curve has a legend. Below the runs are two lists. **Values of this run** has the largest values with their times and sources. **Results that codes and papers ask for** names every required result with its clause, page or DOI and its state. A click on a line there draws its curve.

The velocity is the slope of the recorded displacement. The error of the energy balance is measured against the largest energy of the run. The tab reads saved files and starts nothing.
