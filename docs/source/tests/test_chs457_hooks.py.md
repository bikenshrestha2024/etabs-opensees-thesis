# CHS457 beam anchorage tests

[Tests](../../../tests/test_chs457_hooks.py) · [Calculation](../components/nbc105/chs457_hooks.py.md) · [Interpretation](../../validation/CHS457_HOOKS.md)

Run `python -m pytest -q tests/test_chs457_hooks.py` in the project environment. The cases test shared and separated return planes, same-face nesting, transverse lanes, rejection of altered source rows and coverage of all 550 M45 trial ends. Bar counts and proposed mass are checked independently of the solver.
