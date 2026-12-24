# Tests of the load combination check

[Test](../../../tests/test_combination_checks.py) · [Module](../components/nbc105/combination_checks.py.md)

- The worst combination gives the same use as the reinforcement design, for every member group.
- A force above the strength gives `FAIL`, with the member and the combination.
- The text of a combination follows §3.6.1, and members get the right storey.
- The design reads ULS and SLS combinations of both earthquake methods.
- The code check table shows the result of each limit state, and `NOT RUN` when one is missing.

```powershell
python -m pytest -q tests/test_combination_checks.py
```
