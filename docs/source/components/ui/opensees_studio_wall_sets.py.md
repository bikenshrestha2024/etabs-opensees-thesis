# Wall set controls

[Source](../../../../components/ui/opensees_studio_wall_sets.py)

Opens **Wall pier / spandrel / coupling-beam sets** from the converter (Module 37),
the OpenSeesPy Studio, the Tcl Studio and the main GUI (Group 4). The table lists
every set with its kind, wall-object count, plan extent and height range. Select rows, choose
NONLINEAR or ELASTIC with a stiffness factor, press *Apply to selected sets*, then
*Save*. The file `Wall_Set_Modes.json` is written beside the export and is used by
the next nonlinear model build. See the [set and mode definitions](../model/wall_sets.py.md).
Saving does not alter the export's model or configuration hashes, so existing
results and progress receipts stay valid. Rebuilt models use the new modes.
