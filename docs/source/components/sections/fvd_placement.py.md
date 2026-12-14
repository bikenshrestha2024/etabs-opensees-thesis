# Validate two levels of diagonal braces

[Geometry code](../../../../components/sections/fvd_placement.py) reads the exported frame order, model and connectivity. It obtains the storey identity from brace roles and elevations. It checks the config digest and matches both diagonal slopes at each of ten bays in the Storey 12–13 and 24–25 bands. End node identity, physical coordinates, solver tags, source objects and unit conventions must agree. Split, missing, repeated or ambiguous members stop the process.

The current Taylor schedule uses the ETABS G1 grid A, B, C, D, F, G and H with 6 m spacing. The binder checks the plan endpoints against the named bay when the schedule uses this grid. A drawing review still needs to confirm pin offsets, clearances and independent extender paths. See the [case workflow](../nonlinear_time_history/taylor_case.py.md).
