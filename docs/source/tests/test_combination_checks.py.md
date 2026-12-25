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

`test_the_axial_force_counts_in_the_check_of_a_coupling_beam` gives a coupling beam an axial force that its bars were not chosen for. The check must fail with the old bars and pass with the redesigned ones.
