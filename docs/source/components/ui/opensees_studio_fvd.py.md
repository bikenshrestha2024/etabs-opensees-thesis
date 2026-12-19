# opensees_studio_fvd.py source guide

**Link FVD locations** accepts a Taylor workbook containing the Storey 13
placement input. It independently matches both slopes in all ten bays to
Storey 13 and the cap, then records the workbook and export fingerprints in
the Studio diagnostics folder. Each freshly opened Studio review has two
selectable axis groups per damped level. The review geometry can be
inspected before Maxwell material parameters are available.

**Link Taylor FVD assignments** uses the same placement and nominal parameters
as the native Taylor pilot. It checks ten bays at each level, including the
brace tag, endpoints, source member, and chord length. One atomic diagnostics
receipt stores the workbook hash, assembly identity, all matched Maxwell
assignments and their level-and-axis groups. M2 and M4 have 20 links each.
M6 has 40. See the [placement rules](../sections/fvd_placement.py.md). Studio project
generation and the linked results page consume that receipt. The source
assembly and the solver activation workflow retain their original inputs.
`K` is in kN/m, `Cd` is in `kN/(m/s)^alpha`, and `alpha` is dimensionless.
[OpenSees ViscousDamper](https://opensees.github.io/OpenSeesDocumentation/user/manual/material/uniaxialMaterials/ViscousDamper.html)

The [module](../../../../components/ui/opensees_studio_fvd.py) adds the saved fluid-viscous-damper device law to the read-only [converted-case viewport](opensees_studio_view.py.md). If the selected assembly folder holds `OpenSees_Element_Overrides_V125.json`, selecting a diagonal that has an `FVD_MAXWELL` entry shows its Cd (kN/(m/s)^alpha), K (kN/m), exponent alpha, `weight_reviewed` flag, whether the override file is active, and its citation and status. The window title shows the device count and whether the check below passed.

`check_fvd_integration` checks every override against the assembled model: the object must be a BRACE diagonal, Cd, K and alpha must be positive finite numbers, alpha must not exceed the literature bracket 1.0 (Tan 2014 and the repo's L115 bracket), and an active file requires `weight_reviewed` true. It runs no solver, creates no element and does not change the saved files. Studio draws the device as an ordinary line, so force-velocity evidence still comes from the thesis analysis windows. [Setup and usage](../../../programs/OPENSEES_STUDIO.md)

Test with `tests/test_opensees_studio_fvd.py`, which uses the signed test-run lot. A real Windows check needs OpenSees Studio installed and a saved case folder with the override file. Engineering interpretation requires independent checks. [Thesis acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md)

For M4 and M6, regenerate stored Taylor previews with the X links in B–C and F–G on grids 3 and 4. A stale exterior placement is rejected even when the assembly and workbook have unchanged hashes. Both native project writers use the resolved locations. All BT steel diagonals stay in the model.
