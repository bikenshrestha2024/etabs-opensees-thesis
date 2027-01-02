# Know the building without opening the model

[Contents](README.md) · [Members](05_MEMBERS_AND_DETAILS.md) · [Evidence and references](08_REFERENCES.md)

## Read the elevation from below

The R90 reference is 25 storeys at 3.8 m, giving 95 m. A storey number identifies the band between two floor elevations. Storey 13 extends from 45.6 to 49.4 m. Storey 25 extends from 91.2 to 95.0 m. The floor at 95 m has been classified by the project owner as occupied, ordinary use. Device layout does not set occupancy.

| Layout | Band 13 | Band 25 | Active steel legs | Proposed FVD legs |
|---|---|---|---:|---:|
| M0 | RC frame and core only | No cap | 0 | 0 |
| M1 | 20 steel outrigger legs | No cap | 20 | 0 |
| M2 | 20 FVD legs | No cap | 0 | 20 |
| M3 | 20 steel outrigger + 36 belt | No cap | 56 | 0 |
| M4 | 20 FVD + 36 steel belt | No cap | 36 | 20 |
| M5 | 20 steel outrigger + 36 belt | 20 steel radial + 36 perimeter | 112 | 0 |
| M6 | 20 FVD + 36 steel belt | 20 FVD + 36 steel perimeter | 72 | 40 |

The count is by **leg**. A two-legged inverted V represents two devices when both legs are damped. The belt ties perimeter columns together. The radial truss links the core to the perimeter. The cap supplies a second transfer band. M0 is the RC frame and core benchmark. Removing the core creates a different model for the independent frame test.

### Device map per damped band

| Direction | Bays in the saved review | Bays × legs |
|---|---|---:|
| X | 3-BC, 3-FG, 4-BC, 4-FG | 4 × 2 = 8 |
| Y | C-23, C-45, D-23, D-45, F-23, F-45 | 6 × 2 = 12 |

M2 and M4 use this map at 13. M6 repeats it at 25. Check each leg’s two actual pin coordinates, available stroke and apex beam. Every proposed device replaces its conventional host. The direct host-free linear model omits the FVD force. A proposed device in the viewer is insufficient evidence of an active nonlinear element.

## What was checked

The archived explicit coupling beam export dated 25 December 2026 was cross-checked against all seven configuration files, the solver element lists and the three inverted-V device reviews. Steel legs occupied the expected bands. The [selection register](../REPORTS/STUDIES/R90/ALL_LAYOUTS/FVD_SIZING/R90_20261225_1453/Selection.csv) records model identifiers and counts, and the [layout builder](../components/model/outrigger_layout.py) defines the presets. The [common section checker](../components/model/common_sections.py) excludes replaced hosts. The [plated results](PLATED_RESULTS.md) must identify their own models.

The explicit reference domains contain 450 column segments, 3,300 beam segments, 7,000 floor panels and 3,400 vertical wall panels per layout. The 100 physical coupling beams use 200 beam halves, 100 centre joints, 600 transfer arms and 200 jamb ties. Those transfer elements implement connection kinematics. Grouping them as extra physical RC beams inflates counts and can duplicate force recovery. A refined mesh or plated variant can have different element totals. Verify the geometry and partitions instead of forcing old totals.

## Which question can each comparison answer?

| Contrast | Change | Main caveat |
|---|---|---|
| M0 → M1 | Steel outrigger | Includes changed brace mass, stiffness and force distribution |
| M1 → M3 | Add belt | Check whether more perimeter columns participate |
| M3 → M5 | Add steel roof cap | New load transfer and added roof mass |
| M1 ↔ M2, M3 ↔ M4, M5 ↔ M6 | Replace radial steel legs with dampers | Changes stiffness, mass and damping together |
| M2 → M4 | Belt with the same 20 devices | Different relative pin velocities can alter device work |
| M4 → M6 | Damped cap | Both the number of devices and the transfer elevation change |

The nonlinear answer to these questions, with the same sizes in all layouts, is in the [comparison of M0 to M6](../docs/validation/20261231_FINAL_RUNS/QuickResults/Sizes/Layout_Comparison.md). It renews itself after every run.

For a damping-only experiment, keep pin geometry, mass and support flexibility controlled and run a documented device-off variant. Keep the same input pair, orientation and common intensity for that physical sensitivity. Present any separately required code-scaled cases alongside it.

**Why level 13?** It is the source template near mid-height. It is a defensible reference, not a demonstrated optimum. An elevation sweep moves the transfer band to one of 3, 5, 7, 9, 11, 13, 15, 17, 19, 21 or 23. Keep the cap at 25 where applicable. Rank feasible schemes using drift, acceleration, transfer demand, device travel and cost. M0 needs only one run for identical inputs.
