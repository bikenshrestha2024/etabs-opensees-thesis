# Linked ULS FVD pilot controls

[Source](../../../../components/ui/opensees_studio_pilot.py)

Open **Full-record ULS FVD pilot** in the thesis workbench or from the linked
Studio analysis cases. The Tcl edition also offers it under **Dynamic → Time
History**. Each view uses the same model-bound working-folder preference and
reads the same four progress files. Closing the controls leaves the
background workers available.

**Pause** and **Resume live** control the active workers at accepted
record boundaries. **Start / Reuse** opens the same working folder after
an interruption. The solver verifies completed case snapshots and replays
only the missing or unfinished cases. The existing Results controls open
the published comparison and case-specific evidence.

[Solver and continuation guide](../nonlinear_time_history/taylor_uls_pilot.py.md)

All three controls offer **Record full-domain energy balance** for a new
attempt. The option and working folder are saved with the model-bound
preferences. The expanded recorder files open from the existing Results
viewers. Use a fresh working folder when collecting new channels for an
already completed pilot.

The progress table estimates local finish time from recent accepted-step
intervals for each live worker. It needs two observations from one attempt.
A pause or a different attempt resets that estimate. Pause and Resume live
use the same model, assembly configuration and EDB checks as the table.
The controller continues after the window closes and verifies finished
cases for reuse.
