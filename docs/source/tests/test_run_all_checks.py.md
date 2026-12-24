# Run all checks tests

[Test](../../../tests/test_run_all_checks.py) · [Module](../components/model/run_all_checks.py.md)

Checks the job list for every stage and limit state, blocking after a failure, the rule against overlapping stages inside an export, low memory, the STOP file, the site values, the window command, the order of several layouts and their common summary. Both Studios and the main GUI must open the same window. No solver runs.

The design must wait for the ULS and SLS combinations, and the files of a finished layout must be compressed.
