# Check of every member over all earthquake records

[Source](../../../../components/nonlinear_time_history/record_demands.py) · [Runs](damped_outrigger.py.md) · [Short trials](peak_window.py.md) · [Design](../nbc105/reinforcement_design.py.md) · [Damper sizes](../sections/damper_sizing.py.md) · [Run form](../ui/studio_damped_nltha.py.md) · [Tests](../../tests/test_record_demands.py.md)

It reads the newest finished nonlinear run of each layout and record, compares every member with its limit and shows the largest use beside the size of the member. It starts no analysis.

```powershell
python -m components.nonlinear_time_history.record_demands "<folder with M0 to M6>"
```

In both Studios and the main window press **Check all records** in the damped NLTHA form. The Excel workbook, Word report, table and five figures go to `REPORTS/ALL_LAYOUTS/EARTHQUAKE_RECORDS`.

| Member | Demand | Limit |
|---|---|---|
| Storeys | Largest drift of the two floor edges | 2.5% at ULS, NBC 105:2025 §5.5.3, printed p. 37 |
| Beams, columns, wall ends | Compression strain of the confined core | Strain at hoop fracture of the designed hoops |
| Beams, columns | Shear, both directions together | Design shear strength of concrete and hoops, IS 456:2000 §40, up to the stress limit of the section |
| Walls | Strain of the horizontal bars, largest of all panels of a wall element | Yield strain fy / Es, 0.0025 for Fe500. Deformation check of NBC 105:2025 §9.3.3.2, printed p. 48 |
| Walls | Compression strain of the diagonal concrete, both strut directions | 0.0035, IS 456:2000 §38.1(b). Deformation check of the same clause |
| Walls | Shear stress on the planes through the openings, all piers of a wall together at one instant | 0.62√fck, NBC 105:2025 Annex A §5.2 and §5.6(1), printed pp. 77 and 79 |
| Walls | Horizontal steel that a pier needs | Horizontal steel of the design |
| Coupling beams | Hinge rotation | Rotation at which strength loss starts |
| Braces | Shortening after the buckling load, extension after tension yield | [FEMA 356 Table 5-7](buckling_braces.py.md), p. 5-44, life safety. Deformation check of NBC 105:2025 §9.3.3.2 |
| Braces | Tension and compression | Yield and buckling strength. A force near 1.0 means that the brace has reached its strength, not how far it went |
| Dampers | Force and stroke with the design margins | Assumed rating of 3,000 kN and 125 mm |

| Rule | Reason |
|---|---|
| The largest value and the mean of the records are both given | NBC 105:2025 §9.3.3, printed p. 47, takes the largest of fewer than 7 records and the mean of more than 7. It does not name exactly 7, so the largest is taken there |
| Only runs of the present model count | An older size would mix two buildings |
| A full record or a [short trial around the ground peak](peak_window.py.md) counts, any other piece does not | A piece without the peak says nothing about the size |
| A newer run of the same record replaces the older one | One value for each record |
| The solver number of a frame is its place in the model plus 100001 | The design counts from 0 and the solver from 1. The bars of the neighbour would be compared otherwise |
| The effective depth is read back from the shear stress of the design | The check uses the same section as the design |

NBC 105:2025 §9.3.3.2, printed p. 48, judges members of a nonlinear run by their deformation. A wall fails in shear when its horizontal bars yield or when its diagonal concrete crushes, so both strains are checked. NBC gives no number for them. The yield strain and 0.0035 are chosen on the safe side, because confined wall ends can take more. The wall shear stress and the strength of the braces come from the linear design and serve as further checks. A brace is meant to yield or buckle before the members beside it (Annex B §6.1, printed p. 93), so a use of 1.0 there is no failure of the building.

The sources, the results and the options are in the [note on wall shear](../../../validation/20261225_WALL_SHEAR_NLTHA/README.md).

The values of a run are kept beside it in `Record_Demands.json`, so a second call is fast. Nothing here is a design approval.
