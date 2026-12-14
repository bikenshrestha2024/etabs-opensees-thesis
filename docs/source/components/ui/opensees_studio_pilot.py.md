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
