# Tests of the damper size on the present buildings

[Test](../../../tests/test_fvd_building_sizing.py) · [Module](../components/sections/fvd_building_sizing.py.md)

- The fast response agrees within 0.2% with an independent solution of the same equations by SciPy.
- Drift is taken at the edge of a floor that turns.
- Dampers lower the response, and the property factor changes only Cd.
- Design force and stroke hold the margins of the project.
- One size must pass in M2, M4 and M6.
- Saved modes of another model are refused.
- The steel braces of each layout are counted from the model.
- The drift of a trial is taken at the edge of a floor that turns, as in the code check.
- Trials show as finished, running or waiting. A run of another model does not count, and a start that failed before its first step still waits.
- The workbook, the table, the figures and the Word report hold all seven layouts.

```powershell
python -m pytest -q tests/test_fvd_building_sizing.py
```
