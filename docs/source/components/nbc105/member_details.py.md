# Data of every member

[Module](../../../../components/nbc105/member_details.py) · [Drawings](../ui/member_drawings.py.md) · [Tab in the form](../ui/member_details_tab.py.md) · [Tables and report](../../../validation/20261231_MEMBER_DETAILS/README.md) · [Tests](../../../../tests/test_member_details.py)

Gives strengths, cover, bars, hoops and curves of each beam, column, wall, coupling beam, brace and damper of the final sizes, M0 to M6. The form, the report and the Revit property exports share the same baseline rows. For a finished run, use the verified setup and installed material ledger to identify the actual section.

| Function | Gives |
| --- | --- |
| `members(layout, family, storey)` | The members with their place, zones and gravity force |
| `rows(member, zone)` | Group, item and value of every strength, cover and bar |
| `section_of`, `wall`, `coupling_beam` | The section with bars and hoops |
| `running_section` | The earlier baseline section at this location |
| `scheduled` | The section at this location in the set earlier, latest or paired. `DESIGN` names the set of new runs |
| `web_places`, `second_bars`, `face_bars` | Places of the vertical wall bars, and of the second bars that touch the first ones at both ends of an X wall pier |
| `even_bars`, `drawn_bars` | Main bars at their place in the cage: one bar or one pair in every stirrup corner of a column, straight layers in a beam |
| `leg_places`, `open_corners` | Stirrup legs at even spacing around the main bars, and the small bars in their open corners |
| `wall_end` | Bars, hoops, ties and small bars of one confined wall end |
| `beam_level`, `at_the_column` | One straight level of the main bars for each beam line, and the layers where two beams cross |
| `lower_mm`, `layers`, `lowering` | Level of the bars of a section, and the least distance between crossing layers |
| `runs_along`, `end_section`, `supports`, `brace_frame` | Direction, end bars and supports of a beam, and the bay of a brace or damper |
| `coupling_bars`, `coupling_stirrups` | Main bars, side bars, and the outer and inner stirrup around the diagonals of a coupling beam |
| `curves`, `law`, `section_loop` | Stress and strain curves and the loops under growing cycles |

## Concrete strength

| Strength | Value | Used for |
| --- | --- | --- |
| Cube (grade M45) | 45 MPa | The name of the grade. IS 456:2000 §6.1.1 and Table 2 |
| Cylinder, unconfined | 36 MPa | NLTHA, cover and wall web. 0.8 × cube |
| Confined | 39.6 to 63.4 MPa, 38.9 to 62.6 MPa in the earlier schedule | NLTHA, inside the hoops. Mander et al. 1988, Eqs. 5, 22–24 and 29, https://doi.org/10.1061/(ASCE)0733-9445(1988)114:8(1804) |
| Design stress | 20.1 MPa | Gravity, ESM and MRSM. 0.67 fck / 1.5, IS 456:2000 §38.1(c) |

## Places of the bars

Drawings and [IFC properties](../ui/member_ifc.py.md) show the latest detailing. The **Earlier schedule** row compares it with the earlier baseline. The running date cannot identify the reinforcement. The seven initial runs differ from that baseline at 84 frame zones each. Two column bars in contact are a pair after IS 456:2000 §26.1.1 and ACI 318-25 §25.6.1, p. 543. Every bar stands beside the leg that holds it. Beam bars are straight and the same through the whole grid line ([rule and checks](../../../validation/20261231_BEAM_BARS/README.md)). Every beam bar has its own stirrup leg. Beams along Y have their bars under those along X, and their stirrup is lower by the same distance. In storey 12 it is the other way round. A wall end has one closed hoop on each side of the steel plate and a tie at every main bar, because no leg can pass the plate. A coupling beam has 4Ø20 at the top and at the bottom, 9Ø12 at each face and stirrups Ø12 at 150 mm with four legs around its two diagonals. They follow ACI 318-25 §18.10.7.4(c), pp. 368–369, and NBC 105:2025 Annex A Fig. 5-1, p. 80. The strength counts the diagonals only.

Clear cover to the hoops is 25 mm in beams and 40 mm in columns. As built, the stirrups of the beams have 25 to 31 mm at the sides, and up to 96 mm at the top and bottom of the beams along Y. In walls 40 mm is the cover of the horizontal bars. The hoops of the ends lie inside them.

The drawings and tables show the [paired bars](../../../validation/20270102_PAIR_BARS/README.md) of 2 January 2027. NBC 105:2025 Annex A §5.6(2), p. 79, asks for the steel that a door cuts beside the door.
