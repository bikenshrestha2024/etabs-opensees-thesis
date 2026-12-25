# R90 shell reference mesh

For the current standalone beam model see the [coupling beam guide](r90_line_beams.py.md).

Open **Model & sizes → Wall and coupling mesh** in the direct workflow or **Wall and coupling mesh** in either linked Studio. Choose a storey and an elevation. Hover for panel dimensions and tags. Download **Nodes** and **Panels** for each mesh. The trial uses local IDs.

## Why the coupling beams appear as shells

Each of the 100 physical coupling beams spans a 2 m opening in the core. Its depth is 1.5 m and thickness is 600 mm. The linear assembly models the concrete above the opening with two [four-node ShellMITC4 elements](https://openseespydoc.readthedocs.io/en/latest/src/ShellMITC4.html). The beam shares vertical edges with both piers so displacements at the interface are compatible. Adding a parallel frame beam would duplicate stiffness. The coupling beam group uses the registered source IDs, independently of the shared wall thickness. The displayed 200 is an element count.

The linear header trial scales the elastic modulus by 0.35 for ULS and 0.70 for SLS. This affects membrane and shear response as well as flexure. The Studio material label alone does not describe the solver modifiers. These are modelling assumptions. The separate [hinge option](../../../../components/model/lintel_beam_hinge.py) replaces panels when enabled. The comparison does not establish cyclic behaviour.

## Geometry checks for M0 to M6

The retained review replays the validated linear edge plan, including 200 split parents and 175 added nodes. Of 3,600 wall-plane shells, 3,400 belong to piers and 200 to beams. The solver also has 1,200 transfer connectors outside the member groups. The separate geometry trial divides each height band into six rows and each original beam panel into four columns. Each beam then has 8 × 6 square panels of side 250 mm. Both meshes are checked for upright rectangles and common node pairs at both ends of every header. Child areas must sum to each parent area.

| Wall and beam geometry | Wall panels | Beam panels | Maximum aspect ratio |
|---|---:|---:|---:|
| Linear | 3,400 | 200 | 23 |
| Trial | 22,800 | 4,800 | 4.8 |

## Isolated stiffness check

[The OpenSeesPy test](../../../../tests/test_core_trial.py) holds the left edge fixed and imposes 1 mm vertical displacement on the right edge with all other edge freedoms fixed. It sums the vertical reactions, checks equilibrium and divides by displacement. Thickness is 0.6 m, unscaled E is 33,541,020 kN/m² and Poisson’s ratio is 0.2. SLS stiffness is twice ULS stiffness under these assumptions.

| Panels along span × depth | ULS stiffness, kN/m | Change from 2 × 1 |
|---|---:|---:|
| 2 × 1 | 1,652,634 | 0% |
| 2 × 4 | 1,591,571 | −3.7% |
| 8 × 6 | 1,218,593 | −26.3% |
| 16 × 12 | 1,181,222 | −28.5% |
| 32 × 24 | 1,169,417 | −29.2% |

The 8 × 6 result is still 4.2% above the 32 × 24 result. This isolated check cannot predict changes to building drift or forces. The [comparison tool](../../../../components/model/r90_wall_mesh.py) leaves the analysis mesh unchanged. Before adoption, coordinate slab and diaphragm nodes, edge transfers, support conditions, loads, masses and recorder mappings. Repeat gravity, P-Delta, modal, ESM and scaled MRSM checks for all layouts and compare both global response and local pier and coupling beam forces across refinements.
