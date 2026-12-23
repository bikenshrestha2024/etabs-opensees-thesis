# Full analysis sequence form

The Kobe panel lists live 9 s Newton and Krylov replays by direction and
warns before starting another unfinished replay. The launch uses the same
saved study and isolated environment in both Studio editions.

See [shared FVD and motion controls](studio_device_workflow.py.md) for selection persistence, study provenance and solver comparison.

Model review lists the assembly, load and motion counts, beam policy, wall-edge status and nonlinear blockers. The supplemental Kobe panel monitors the saved pair and launches an independent replay. See the [study worker](studio_kobe_replay.py.md).

[Source](../../../../components/ui/opensees_studio_sequence.py)

Opens from the converter (Module 37), the OpenSeesPy Studio, the Tcl Studio and the main GUI
(Group 1 button "Full analysis sequence"). The table lists the six stages in run order with
saved-run counts and a Saved run, Ready or Blocked state. It refreshes every five seconds.
**Open selected stage** and **Open next stage** start that stage's existing form after checking the export is
unchanged. The same window opens the outrigger layout, wall-set and pilot (Play / Recover with
progress and ETA) forms. Rules and definitions are in [the sequence model](../model/analysis_sequence.py.md).

Selecting a stage shows its NBC 105:2025 clauses and receipt screens below the table
([stage_checks.py](../nbc105/stage_checks.py.md)). These are screens, not acceptance.

**Run damped NLTHA** opens the shared [run form](studio_damped_nltha.py.md) through `DAMPED_NLTHA`.

**Run all checks** opens the [combined run window](opensees_studio_run_all.py.md).
