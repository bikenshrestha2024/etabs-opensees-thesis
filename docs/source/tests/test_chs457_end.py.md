# Single-eye and paired-action checks

[Tests](../../../tests/test_chs457_end.py) · [Module guide](../components/nbc105/chs457_end.py.md) · [Reference limits](../../validation/CHS457_END.md)

Run `python -m pytest -q tests/test_chs457_end.py` in the project Conda environment. The tests reproduce the public 6,808-row extraction, reject duplicate coverage, distinguish signed cancellation from component bounds, check the thin-neck diagnostic independently from the shoulder and pin, and verify that a geometry override does not change the action source. No native solver or weld qualification is involved.
