# Checks a user can run alone

[Source](../../../../components/validation/own_checks.py) · [Test](../../tests/test_own_checks.py.md) · [Guide](../../../programs/MY_OWN_CHECKS.md) · [Tab](../ui/studio_own_checks.py.md)

`CHECKS` lists the checks and `commands` gives the exact command line of each. `run` starts them one after another. The test suite is split into eight parts, with at most half of the logical processors in use.

Every check writes `<KEY>.log`. `Status.json` is replaced after each change, so a window can show progress. `Summary.csv` holds the same rows. `result_line` takes the short result from the output of the check and adds no judgement.

`NEEDS_EXPORT` lists the checks that need a model folder. `RAYLEIGH` starts the [Rayleigh check](../nbc105/rayleigh_check.py.md) for every limit state the model holds.

`DONE` means exit code 0. It is not a pass of the structure.
