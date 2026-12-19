# Linked ULS FVD pilot controls

[Source](../../../../components/ui/opensees_studio_pilot.py)

Open **ULS FVD pilot and solver check** in the thesis workbench or from the linked
Studio analysis cases. The Tcl edition also offers it under **Dynamic → Time
History**. Each view uses the same model-bound working-folder preferences and
worker receipts. Watch accepts the Export 5 queue folder above the profile
and duration folders. Closing the controls leaves background workers available.

**Pause** requests a stop for the selected worker at its next accepted record
boundary. The other direction continues. **Play / Recover** resumes the selected
live worker from that boundary. For a prior version's folder-wide pause, Play clears
the shared pause as well. **Start / Reuse** checks completed case
snapshots and starts any unfinished cases in the working folder. The
existing Results controls open published comparisons and case evidence.

[Solver and continuation guide](../nonlinear_time_history/taylor_uls_pilot.py.md)

**Save settings** persists the analysis mode, worker count, file selections
and optional recording and replay controls for this export without starting an
analysis. The watch-folder selection is saved independently. Settings for a
new attempt are applied at launch. The expanded energy-balance files open from the existing Results
viewers. Use a fresh working folder when collecting new channels for an
already completed pilot.

The progress table estimates local finish time from recent accepted-step
intervals for each live worker. It retains observations spaced at least 25
accepted record increments apart, even when the worker publishes every step.
A recovery inside a record increment displays `Recovering · ETA pending`.
A pause or a different attempt resets that estimate. Pause and Play / Recover
use the same model, assembly configuration and EDB checks as the table.
The **Time left** column converts the same estimate to a remaining duration
(`h min`, `min s` or `s`). The line under the table summarises all RUNNING
workers: mean progress, the latest estimated finish and the time left, since
parallel workers end with the slowest. It reads "still being measured" until
every live worker has its two observations (at least 25 accepted steps in one
attempt). These are elapsed-time projections only. They are not a solver
acceptance result and move with convergence and worker contention.

The main GUI (Group 4 buttons "NLTHA pilot — Play / Recover with progress +
ETA" and "Outrigger layouts M0–M6") opens these same forms for the selected
export through `components.ui.opensees_studio_module --stage`, so the
converter, OpenSeesPy Studio, Tcl Studio and main GUI share one implementation.

The controller continues after the window closes and verifies finished
cases for reuse.

Select **Five-second Kobe solver check** and one to four independent workers.
The check uses the `Five_Second` subfolder inside the chosen working folder.
Completed diagnostic cases appear in the same analysis and Results lists in
the converter and both Studio editions. Select a case to open its metrics,
32-support reactions, device histories and perimeter drift.

Use **Watch run folder** to attach an already-running pilot. Select its
working directory or a parent containing several pilot directories.
Additional selections add to the table. The selected row controls the
target for Pause, Play / Recover and Open selected run. The Analysis dropdown
sets up a new launch independently of the watched workers. The shared
table shows accepted time, progress bars, process status and estimated
finish in local time. The estimate uses the initial elapsed time and
recent accepted-step progress. Convergence changes can move it.

A comparison launcher can supply labels for its watched folders. Nested
duration folders use the closest labeled ancestor, and other workers keep
their model-based labels. This distinguishes a failed control from its
refinement or recovery when all share a model hash and case name.

For a coupling-beam pilot, **Selected run model** displays the beam and
column confinement, shear-wall formulation and material, coupling hinges,
steel brace formulation and active damper option. The panel uses the
selected worker receipt and its saved, model-matched material assignment.
Crossties are shown as part of the column confinement detailing. An
unconfined wall web remains visible even when the frame cores are confined.

## Coupling beam option

The shared pilot controls offer **Five-second coupling-beam research pilot** and **Full-record coupling-beam research**. Select the registered project, the Taylor sizing file, a scratch folder and the case-bound coupling demand JSON. The scratch folder contains `RC_Coupling_5s` and `RC_Coupling_Full` working areas with individual XY/YX status and logs. Check both five-second cases before running the full records. Completed output is available through the ordinary Analysis and Results controls in the converter and both Studio editions.

Select a standard failed or gracefully interrupted Kobe coupling case and
choose **Play / Recover** to reconstruct its verified accepted steps and
continue that direction in a fresh sibling folder. Older attempts may need
the original Taylor workbook selected in the window. The source, materials,
motion, duration and recorded solver build must match. Choose the line-search
option to try it first after the replay.

**Attempt history…** shows the selected case's prior attempts, including their
last accepted times, recovery strategies and failure reasons. Open an attempt
to inspect its saved status, solver log and available rejection diagnostics.
Recovery requires a usable accepted-step trace and a terminal worker receipt.
Custom solver experiments need their matching runner and settings.

Select **Prior failed coupling run** to reconstruct the accepted prefix of
a matching failed five-second pilot. This option appends `_Replay` to the
working subfolder. Review the reconstructed time and the saved comparison
against the original accepted responses before interpreting the new result.

The progress table shows running work, then paused and queued work, then
terminal cases. The phase identifies reconstruction of the accepted prefix
and indicates completed Maxwell rollback recoveries. The finish projection
requires at least 25 accepted nominal increments across observations and
resets on pause or restart. It uses the desktop local timezone.
