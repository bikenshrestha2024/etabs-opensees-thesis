# Data of every member

[Module](../../../../components/nbc105/member_details.py) · [Drawings](../ui/member_drawings.py.md) · [Tab in the form](../ui/member_details_tab.py.md) · [Tables and report](../../../validation/20261231_MEMBER_DETAILS/README.md) · [Tests](../../../../tests/test_member_details.py)

Gives strengths, cover, bars, hoops and curves of each beam, column, wall, coupling beam, brace and damper of the final sizes, M0 to M6. The form, the report and the Revit files read the same rows, so they cannot differ.

| Function | Gives |
| --- | --- |
| `members(layout, family, storey)` | The members with their place, zones and gravity force |
| `rows(member, zone)` | Group, item and value of every strength, cover and bar |
| `section_of`, `wall`, `coupling_beam` | The section with bars and hoops |
| `even_bars`, `drawn_bars` | Main bars at their place in the cage: in every stirrup corner of a column, touching the stirrup in a beam |
| `leg_places`, `open_corners` | Stirrup legs at even spacing, and their corners without a bar |
| `lower_mm`, `layers`, `lowering`, `at_the_column` | Level of the bars where two beams cross in a column, and how far one set still has to go lower |
| `runs_along`, `end_section`, `supports`, `brace_frame` | Direction, end bars and supports of a beam, and the bay of a brace or damper |
| `coupling_mesh_bars` | Mesh around the diagonals of a coupling beam |
| `curves`, `law`, `section_loop` | Stress and strain curves and the loops under growing cycles |

## Concrete strength

| Strength | Value | Used for |
| --- | --- | --- |
| Cube (grade M45) | 45 MPa | The name of the grade. IS 456:2000 §6.1.1 and Table 2 |
| Cylinder, unconfined | 36 MPa | NLTHA, cover and wall web. 0.8 × cube |
| Confined | 38.9 to 62.6 MPa | NLTHA, inside the hoops. Mander et al. 1988, Eqs. 5, 22–24 and 29, https://doi.org/10.1061/(ASCE)0733-9445(1988)114:8(1804) |
| Design stress | 20.1 MPa | Gravity, ESM and MRSM. 0.67 fck / 1.5, IS 456:2000 §38.1(c) |

## Places of the bars

The running models hold the column bars grouped nearer to the corners, and the end zones of one beam direction 65 mm lower. The drawings show the bars as they have to be built. The rows name both. The mesh of the coupling beams follows ACI 318-25 §18.10.7.4(c), p. 368, and NBC 105:2025 Annex A Fig. 5-1, p. 80. It is not counted in the strength.

Clear cover to the hoops is 25 mm in beams and 40 mm in columns and walls.
