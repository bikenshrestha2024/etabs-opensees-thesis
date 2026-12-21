# Beam work points for V and inverted-V damper pairs

[Geometry helper](apex_projection.py) · [Modal extraction](layout_basis.py.md) · [Chevron response and force checks](chevron_screen.py.md) · [Layout and connection references](nodal_sources.md)

Each **inclined leg** contains a fluid viscous damper. Two legs meet at an existing beam node halfway across the bay. The [layout references](nodal_sources.md) also discuss a different chevron mechanism in which a horizontal damper spans a gap between a brace apex and a separate frame point. That mechanism requires a relative displacement across the gap. The present study uses axial extension along each inclined leg.

## Mapping the source model

`axes(model, links)` reads the model's Cartesian node coordinates in metres, its BEAM connectivity and the scheduled lower-to-upper source pairs. It returns two lists in input order. The function makes no model edits or file writes. Use the same link order for the projection matrix, signed force columns and apex summation.

| Key | Work points returned for a source chord from i to j | Shared endpoint |
|---|---|---|
| `V` | Lower beam midpoint → upper corner j | First node |
| `Inverted` | Lower corner i → upper beam midpoint | Second node |

For each source diagonal the helper verifies a 6 m span along X or Y, constant transverse coordinate and 3.8 m rise. It looks up the plan midpoint at each beam elevation, rounding XYZ to six decimal places in metres. Each lookup must identify exactly one existing tag. Beam neighbours at the same elevation must extend along the bay axis on **both sides** of that tag. Missing or coincident candidate tags, a one-sided beam, duplicate leg pairs and apex counts other than two stop extraction.

The checks establish local mesh connectivity. They do not trace the entire beam to its supports, check moment releases, identify the physical attachment, verify diaphragm transfer or determine member capacity. Review the source bay allocation separately. An incidental coordinate match alone gives no connection detail.

## Reproducible geometry check

In the private M6 basis, storey 13 bay 3-BC spans X = 0 to 6 m at Y = 6 m. Cross-check `Plan.json`, `Midpoints.json` and the staged model in `Layouts_Study/Diagonal/Apex/Bases/M6`.

| Geometry | Midpoint tag and XYZ in m | Ordered legs |
|---|---|---|
| V | 4905 at (3, 6, 45.6) | 4905 → 1308 and 4905 → 1304 |
| Inverted V | 4860 at (3, 6, 49.4) | 1204 → 4860 and 1208 → 4860 |

The example tags belong to that mesh only. The stored lists identify 10 apices in M2, 10 in M4 and 20 in M6 for each orientation. The M6 allocation covers levels 13 and 25. Its other 36 steel X bays retain both steel chords.

Each inclined work line has length `L = √(3² + 3.8²) = 4.84149 m`. The horizontal and vertical direction-cosine magnitudes are 0.61964 and 0.78488. This dimension includes all components between work points. Establish the available cylinder, extender, end fitting and stroke envelope separately.

[The basis builder](layout_basis.py) removes scheduled devices for the elastic structural modes. With `--chevron` it records the pairs in `Midpoints.json` and writes a matrix for each orientation to `Modes.npz`. Each entry is `(φj − φi) · (xj − xi) / L`, using the **new** leg endpoints and three translational components of a mass-normalized mode. This retains projected vertical beam motion in the chosen modes. No new beam node, midpoint restraint, rigid link or connection spring is introduced.

## Precedent and checks

G. Haskell and D. Lee, [*Fluid Viscous Damping as an Alternative to Base Isolation*, Taylor Devices technical paper 44](https://www.taylordevices.com/white-paper/44-fluid-viscous-damping-as-an-alternative-to-base-isolation/), distinguish a horizontal apex arrangement from a version with a damper in each inclined member. See the [paragraph following Fig. 9](https://taylordevices.com/wp-content/uploads/44-Fluid-Vis-Damp-Alt-To-Base-Isolation.pdf#page=5). The hosted paper gives no clear publication year. N. Canney, A. Klembczyk and K. Eriksen, [*Prescriptive Design of Damped Moment Frames*, STRUCTURE, November 2023, p. 12, opening photograph](https://www.taylordevices.com/wp-content/uploads/651-Gateway-Strucutre-11-1-23-1.pdf#page=2), illustrate a pair meeting at a lower support. These examples support the arrangement only. Neither supplies the M6 midpoint detail or its rating.

The [geometry tests](../../tests/test_diagonal_screen.py) exercise both axes, removal of a beam neighbour at either elevation, ambiguous tags and repeated legs. See the [screen guide](chevron_screen.py.md) for the extraction command and interpretation of concurrent forces.
