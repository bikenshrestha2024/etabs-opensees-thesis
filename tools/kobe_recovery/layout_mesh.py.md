# Mesh check for the current seven-layout study

[layout_mesh.py](layout_mesh.py) reads the exact body of each model through its [basis receipt](layout_basis.py.md). Call `inspect(one)` with the private One_Metre directory as a `Path`. It returns plain JSON-compatible data to the report publisher. It creates no files and calls no native solver. Generate the report outside a GUI event handler.

## Geometry and connectivity

The reader checks source and artifact hashes for each M0–M6 mesh, the 32 physical foundation tags and the six unit force and couple resultants for the 23 regenerated transfer stations. The 44 archived ETABS mesh points belong to a separate source comparison. Full benchmark gravity remains 1D + 1L. The modal study uses its own seismic preload. See [support and case rules](../../engineering/rules/READ_FIRST_PHYSICAL_MODEL_CONTRACT.md).

Each model contains 20,630 payload nodes. The 100 coupling-beam identities come from the mode file. Four original shell cells per opening object are omitted after substitution, leaving 4,250 wall quads and 14,800 slab quads. The geometry digest sorts each group of panel coordinate rows before hashing little-endian binary64 metres. The order within each panel is preserved. Equal digests compare geometry only. They leave materials, incidence tags, stiffness, masses and load transfer to separate tests.

For M6, [the saved connection audit](m6_connectivity.py.md) also verifies both Direct assignments, the assembled map and their common model fingerprint. Its graph and element checks apply to M6 only. Native frame offset equivalence remains unresolved. The plan uses all slab cells on the first elevated floor at 3.8 m. The X–Z elevation at Y = 6 m uses only the retained wall panels.

### First-floor mass centre and 1 m panels

Each layout row in `Mesh.json` includes a `core` value. The reader calculates `mass_centre_m` as the weighted mean of the X and Y coordinates over unique first-floor slab node tags, using the model's scalar `nodal_mass` for each tag once. This point describes the first floor only. A diaphragm control point may coincide with it, but the reader calculates the coordinates independently.

[The slab generator](core_patch.py) leaves the cells with local indices i = 3 and j = 0 or 5 intact and mirrors them across X = 12 m. It checks that each horizontal boundary uses 1 m segments and that cells on both sides of the central wall share each 1 m edge. [The model builder](edge_model.py) applies the template. The two X spans of the four intact squares are 11–12 and 12–13 m. The Y spans are 6–7 and 11–12 m. By contrast, the point at (12, 9) m lies on the central wall between those junctions.

`core_interfaces` compares all 160 actual first-floor core panels to the generated template. Coordinates rounded to seven decimal places in metres identify template stations only. Two nodes with equal coordinates and different tags cannot count as shared. Each of the four squares in `squares_m` must share two adjacent edges with retained wall panels. Each of the two nodes in `junctions_m` must be shared by two squares. The overlay draws `wall_edges_m` once per retained wall edge with both node tags in the slab at the floor elevation. Replacement coupling members are omitted. These checks apply to the current mixed mesh. A future refinement needs its own matching template and a new comparison of the assembled wall and slab edges.

## Quality measures

- Edge lengths are Euclidean distances between adjacent corners in metres. Aspect is the largest edge divided by the smallest in each panel, then maximized over the indicated family.
- The scaled corner Jacobian uses the cross product of two consecutive unit edge vectors projected onto the unit normal from the crossed diagonals. The minimum is over all corners and panels. A planar rectangle scores 1. A collapsed, concave or folded corner stops the check. A global reversal of the panel winding also reverses the local normal, so the metric cannot detect a globally reversed shell axis.
- Warp is the largest perpendicular distance from one corner to the plane through the remaining three corners, checking all four choices. It is displayed in millimetres. The reader sets no engineering tolerance for warp or aspect.

## Local convergence

`Core_Slab_Convergence.csv` supplies 20 separate elastic patch observations. The two shell families and two rotation restraints define four groups. Within the same group, compare the left displacement in mm and first frequency in Hz with the 0.125 m patch using 100 times the absolute value of the trial-to-reference ratio minus one. The 160-cell local pattern applies to the 8 m by 6 m slab patch between X = 8–16 m and Y = 6–12 m. A match between that patch and the first-storey M6 mesh was checked by comparing all sorted corner sets at six decimal places.

The finest patch is a numerical reference. It does not establish a true solution, a mandatory mesh size or convergence of building forces, roof response, drift or opening deformation. Verify those responses in matched tower refinements with unchanged assembly assumptions. Native ETABS equivalence, experimental validation and code acceptance remain unverified.

See [mesh regression checks](../../tests/test_layout_mesh.py) for dimensional, degenerate-panel and mixed-boundary controls.
