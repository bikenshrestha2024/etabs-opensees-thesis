# Validate two levels of diagonal braces

[Geometry code](../../../../components/sections/fvd_placement.py) reads the exported frame order, model and connectivity. It obtains the storey identity from brace roles and elevations. It checks the config digest and matches both diagonal slopes at each of ten bays in the Storey 12–13 and 24–25 bands. End node identity, physical coordinates, solver tags, source objects and unit conventions must agree. Split, missing, repeated or ambiguous members stop the process.

The current Taylor schedule uses the ETABS G1 grid A, B, C, D, F, G and H with 6 m spacing. The binder checks the plan endpoints against the named bay when the schedule uses this grid. A drawing review still needs to confirm pin offsets, clearances and independent extender paths. See the [case workflow](../nonlinear_time_history/taylor_case.py.md).

## Storey 13 comparison

The nominal workbook specifies 20 paired diagonal positions per level. For single-level M2 and M4, the binder verifies the original template against its saved source fingerprints before resolving the selected assembly. Each retained position must match the source object and end nodes at Storey 13. The binder obtains export and solver tags from the selected model.

M2 has no belt or cap. The eight X devices use both slopes in B–C and F–G at grids 3 and 4. These placements shift the template's A–B and G–H bays inward by 6 m without moving any joint. The twelve Y devices remain on C, D and F in bays 2–3 and 4–5. The binder retains the workbook bay and source frame with the resolved geometry. M4 and M6 use exactly the same outrigger positions as M2. The steel belt remains intact. At Storey 25 M6 matches each outrigger chord to a cap chord with the same lower-to-upper plan coordinates, including the inboard X bays. The source workbook remains the sizing template. Its original frame identities and grid labels stay available for traceability. Missing, ambiguous, released incorrectly or wrong-role diagonals block assignment.

A single-level research review leaves the two-level activation workflow unchanged. Inspect [native trial records](../nonlinear_time_history/taylor_native_research.py.md) for actual installation. These checks establish placement and preserve the nominal device properties. They do not qualify member connections or confirm a completed earthquake history.

## Remeshed layouts

Regular-grid M6 follows the same workbook provenance check as the single-level layouts. Match the original schedule to the hash-verified source export first. Then resolve the current member by its level, directed endpoints, roles and approved grid bay. New frame subdivisions can change solver element numbers. Retain all identity, count and orientation checks and keep belt members steel. Never copy old numerical tags into a remeshed model.
