# Isolated M5 Gorkha XY trial

[Launcher](../../../../../docs/validation/20261230_OUTRIGGER_BEAMS/brace21.py) · [Receiver links](brace21_links.py.md) · [Tests](../../../tests/test_brace21.py.md) · [Comparison tab](../../../components/ui/trial_gorkha.py.md)

The launcher accepts an absolute outputs directory. Run it in the project Conda environment on Windows. The optional `--build` mode creates an independent M5 model and common Trial 1 tables with the screened link changes. It refuses an existing B21 directory. With no switch the script checks the building, assignments, interval and motion files using a disposable adapter. The geometry audit has no demand hash and cannot be used for a solve.

The `--run` switch starts a single supervisor. A Windows byte lock prevents duplicate supervisors in the same folder. The supervisor checks the existing L5R40 hold and refuses any existing B21 run folder. It checks these conditions before each launch. Adding `OutriggerBeams/B21/PAUSE_STARTS` prevents a subsequent B21 start. It sends no pause requests to active workers.

The private 96-mode coupling-beam calculation requires three consecutive readings at 15-second intervals above 6 GiB free physical memory, 7 GiB commit headroom and 25 GiB free disk. The NLTHA uses the project runner thresholds of 5, 7 and 25 GiB respectively. CPU library threads are limited to one. A shortfall in the child's own resource check before writing a run sends the supervisor back to waiting. Other errors are recorded in `B21.log`. Studio reads the separate `Progress.json` and the individual worker's progress. Closing the monitor does not close the supervisor.

The adapter checks the 100 coupling beams against a demand receipt for this model and verifies installation of the assigned sections. The dry preparation must match the common T1 plan, scaled motions, plate schedule and solver controls. The copied runner compares the live identity against this preparation before analysis. On completion it checks the accepted steps, member history and 375 signed cuts. The supervisor checks the 112 simulated tubes, then asks the local report writer to generate figures, Excel, Word and a governing-check CSV in `B21/Report`. Software tests do not establish any member capacity.

The 7.5 s interval is diagnostic. The two Trial 1 controls differ in reinforcement. Only the common one is the intended control for the combined change in brace thickness and receiver link spacing. Neither the comparison nor the launcher changes the building selected for other motions.
