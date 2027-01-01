# Tests of the damper sizing

[Test](../../../tests/test_damper_sizing.py) · [Module](../components/sections/damper_sizing.py.md)

- The design force holds 15% on the damper constant and 30% on the piston speed.
- Each direction shows its hardest worked leg. A force above the rating is named.
- A leg without a recorded force stops the table.
- Missing, duplicate or unexpected tags, invalid peaks, incomplete coverage, mismatched frame, device type and direction stop the saved-run table.
- A saved run and the reduced study give the expected rows.

```powershell
python -m pytest -q tests/test_damper_sizing.py
```
