# Coupling beam trial checks

[Test file](../../../tests/test_chs457_coupling.py) · [Reader](../components/nbc105/chs457_coupling.py.md) · [Evidence](../../validation/CHS457_COUPLING.md)

Run `python -m pytest -q tests/test_chs457_coupling.py`. Five tests exercise the M5 storey 5 signed force example, equivalent moment shear, isolation of different cases and ends, projected strength and roof development, infeasible loading, mismatched plates and output isolation. They require no external analysis.

For the full private archive, run the reader guide and compare the 700 original layout-member rows against Forces/Coupling.csv. The reader verifies each action group and governing case before writing. A matching trial is evidence of numerical reproducibility only.
