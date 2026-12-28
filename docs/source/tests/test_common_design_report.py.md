# Tests of the common bars report

[Test](../../../tests/test_common_design_report.py) · [Module](../components/nbc105/common_design_report.py.md)

- The highest use of gravity, ESM, MRSM, SLS and the elastic time histories stand side by side.
- Each member appears once with its bars.
- The steel weight counts every metre of bar.
- Other bars in one layout, or a missing check, stop the report.
- Excel and Word are written and open again.
- The Word file names the one bar setup of all shear walls, by storey.
- Only missing or old checks run again.
- The button asks for the design and the report.

```powershell
python -m pytest -q tests/test_common_design_report.py
```
- With steel plates the report names their thickness and weight, and the workbook has a column for them. Without plates nothing is added.

`test_walls_and_coupling_beams_are_listed_code_by_code` checks each value of the table **Codes** against the saved design and that ACI and IS values stay side values.
