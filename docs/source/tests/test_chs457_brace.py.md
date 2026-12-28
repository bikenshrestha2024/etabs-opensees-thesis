# CHS457 brace regression tests

[Tests](../../../tests/test_chs457_brace.py) · [Replay](../components/nbc105/chs457_brace.py.md) · [Engineering interpretation](../../validation/CHS457_BRACE.md)

Run `python -B -m pytest -q tests/test_chs457_brace.py` from the repository in the project Conda environment. The tests replay [published actions](../../../REPORTS/STUDIES/CHS457/Forces/Braces.csv) offline into a temporary directory. They exercise the nominal and reduced wall assumptions, highly ductile section limit, full-length buckling and deformation references, unequal load sharing, loss of a fork, reversed bearing and adverse same-sign forces. They reject changed data, negative compression magnitudes, nonfinite inputs, mismatched capacity and duplicate accounting through count checks. These checks establish reproducibility only.
