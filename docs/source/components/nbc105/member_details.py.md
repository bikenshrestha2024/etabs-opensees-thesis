# Data of every member

[Module](../../../../components/nbc105/member_details.py) · [Drawings](../ui/member_drawings.py.md) · [Tab in the form](../ui/member_details_tab.py.md) · [Tables and report](../../../validation/20261231_MEMBER_DETAILS/README.md) · [Tests](../../../../tests/test_member_details.py)

Gives strengths, cover, bars, hoops and curves of each beam, column, wall, coupling beam, brace and damper of the final sizes, M0 to M6. The form, the report and the Revit files read the same rows, so they cannot differ.

| Function | Gives |
| --- | --- |
| `members(layout, family, storey)` | The members with their place, zones and gravity force |
| `rows(member, zone)` | Group, item and value of every strength, cover and bar |
| `section_of`, `wall`, `coupling_beam` | The section with bars and hoops |
| `curves`, `law`, `section_loop` | Stress and strain curves and the loops under growing cycles |

## Concrete strength

| Strength | Value | Used for |
| --- | --- | --- |
| Cube (grade M45) | 45 MPa | The name of the grade. IS 456:2000 §6.1.1 and Table 2 |
| Cylinder, unconfined | 36 MPa | NLTHA, cover and wall web. 0.8 × cube |
| Confined | 38.9 to 62.6 MPa | NLTHA, inside the hoops. Mander et al. 1988, Eqs. 5, 22–24 and 29, https://doi.org/10.1061/(ASCE)0733-9445(1988)114:8(1804) |
| Design stress | 20.1 MPa | Gravity, ESM and MRSM. 0.67 fck / 1.5, IS 456:2000 §38.1(c) |

Clear cover to the hoops is 25 mm in beams and 40 mm in columns and walls.
