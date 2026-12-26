# Common diagonal bar tests

[Tests](../../../tests/test_chs457_coupling_bars.py) · [Source guide](../components/nbc105/chs457_coupling_bars.py.md) · [Evidence](../../validation/CHS457_COUPLING_BARS.md)

Run `python -m pytest -q tests/test_chs457_coupling_bars.py tests/test_chs457_coupling.py` from the repository. These tests use small fixtures for the M5 signed demand, CQC bounds, separate initial case, three cage marks, roof cover and wall-band changes. They distinguish an area check from the Fig. 5-1 width and projected jamb checks. The full seven-layout verification uses the private archives through the source guide.
