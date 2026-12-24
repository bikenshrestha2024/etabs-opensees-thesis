# Run all checks tests

The [layout selector](../components/ui/opensees_studio_run_all.py.md#load-m0m6-directly) is tested against seven temporary folders, a changed load file and a mismatched template.

[Test](../../../tests/test_run_all_checks.py) · [Module](../components/model/run_all_checks.py.md)

Checks the job list for every stage and limit state, blocking after a failure, the rule against overlapping stages inside an export, low memory, the STOP file, the site values, the window command, the order of several layouts and their common summary. Both Studios and the main GUI must open the same window. No solver runs.

The design must wait for the ULS and SLS combinations, and the files of a finished layout must be compressed.

The direct study tests check pinned inputs, changed audit detection, first-layout order, common site values, exclusion of histories and validation of the last layout before starting any job.

The saved-layout tests distinguish previous, live and absent runs. With a Tk display they check the individual Start action, both Studio buttons, repeat clicks and separate batch controls without launching any analyses.

The initial P-Delta ordering test simulates failure of the selected IS 16700:2023 §7.2(d) check with four worker slots. It checks that the final diagnostic still runs and no dependent solver starts. Separate initial and serviceability requests have no dependency on unselected stages.
