# opensees_studio_fvd.py source guide

**Link FVD locations** accepts a Taylor workbook containing the Storey 13
placement input. It independently matches both slopes in all ten bays to
Storey 13 and the cap, then records the workbook and export fingerprints in
the Studio diagnostics folder. Each freshly opened Studio review has four
selectable element groups by level and axis. The review geometry can be
inspected before Maxwell material parameters are available.

The [module](../../../../components/ui/opensees_studio_fvd.py) adds the saved fluid-viscous-damper device law to the read-only [converted-case viewport](opensees_studio_view.py.md). If the selected assembly folder holds `OpenSees_Element_Overrides_V125.json`, selecting a diagonal that has an `FVD_MAXWELL` entry shows its Cd (kN s/m), K (kN/m), exponent alpha, `weight_reviewed` flag, whether the override file is active, and its citation and status. The window title shows the device count and whether the check below passed.

`check_fvd_integration` checks every override against the assembled model: the object must be a BRACE diagonal, Cd, K and alpha must be positive finite numbers, alpha must not exceed the literature bracket 1.0 (Tan 2014 and the repo's L115 bracket), and an active file requires `weight_reviewed` true. It runs no solver, creates no element and does not change the saved files. Studio draws the device as an ordinary line, so force-velocity evidence still comes from the thesis analysis windows. [Setup and usage](../../../programs/OPENSEES_STUDIO.md)

Test with `tests/test_opensees_studio_fvd.py`, which uses the signed test-run lot. A real Windows check needs OpenSees Studio installed and a saved case folder with the override file. Engineering interpretation requires independent checks. [Thesis acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md)
