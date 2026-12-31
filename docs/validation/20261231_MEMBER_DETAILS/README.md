# Strengths, cover, bars and curves of every member, M0 to M6

User request of 31 December 2026: show confined and unconfined strength, cover, cube or cylinder strength, bars and hoops in section, plan and 3D, stress and strain, and hysteresis.

- **Form:** second tab of [Live NLTHA trials](../../source/components/ui/member_details_tab.py.md)
- **Excel, Word and pictures:** [MEMBER_DETAILS](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/MEMBER_DETAILS/)
- **Revit:** [member data in the IFC files](../../source/components/ui/member_ifc.py.md)

## Which concrete strength is used

| Members | Cube (MPa) | Cylinder, unconfined (MPa) | Confined (MPa) | Clear cover (mm) |
| --- | --- | --- | --- | --- |
| Beams 650 × 1,050 | 45 | 36 | 38.9 to 50.5 | 25 |
| Beams 650 × 950 | 45 | 36 | 39.0 to 48.0 | 25 |
| Beams 950 × 1,150 | 45 | 36 | 48.4 to 59.3 | 25 |
| Columns 1,300 × 1,300 | 45 | 36 | 56.4 to 62.6 | 40 |
| Wall ends, 600 thick | 45 | 36 | 51.4 to 62.1 | 40 |
| Coupling beams 600 × 1,500 | 45 | 36 | not used | 40 |

The nonlinear runs use 36 MPa for the cover and the confined strength inside the hoops. Gravity, ESM and MRSM use the design stress of 20.1 MPa.

## Where the bars stand

Second user request of 31 December 2026: main bars in the stirrup corners, bars and mesh of the coupling beams, and a check of braces and dampers.

| Member | In the drawings | In the running models |
| --- | --- | --- |
| Beam, between the columns | Main bars touch the stirrup. Stirrup legs at even spacing | End zones of one direction 65 mm lower |
| Beam, in the column | Bars of one direction pass under those of the other | Same level in storeys 1 to 11. In storeys 12 to 25 both directions are at one height |
| Column | Same bars at even spacing, one in every stirrup corner | Same bars grouped nearer to the corners, 1 to 9 % more bending strength |
| Coupling beam | One diagonal near each face, inside the bars of the pier. Mesh Ø12 at 150 mm around them | Shear hinge from the diagonals only. The mesh is not counted |
| Brace, damper | To scale between the axes: storey 3.8 m, bay 6.0 m, 3.06 m of 4.84 m clear of column and beam | Hinged between the axes |

**Columns.** Even spacing passes gravity, ESM and MRSM in M0 to M6 for all 450 columns. The largest use stays 0.736, because the axial force limit decides there. The use of a single column rises by 4 % at most ([table](Tables/Even_Columns.csv)). With 5 mm to the column bars, 250 of 2,518 layers of beam bars do not fit in one layer. With the grouped bars it is 306. These layers need a second layer or bars moved sideways.

**Beam bars in storeys 12 to 25.** One direction has to go lower at 346 beam ends, by 16 to 65 mm until the bars touch. The largest bending use then is 0.969 and the largest stirrup use 1.013, at eight ends of the roof ([table](Tables/Bar_Levels.csv)). The roof needs slightly closer stirrups there.

**Less beam steel in storey 1 than in storey 9.** The base is fixed and the walls carry most of the load at the bottom. The design drift is 0.18 % in storey 1, 0.65 % in storey 9 and 0.71 % at most in storeys 15 to 18. Beam 620 in storey 1 has to carry 860 kN·m and beam 612 in storey 9 has to carry 1,674 kN·m at the start. The 2Ø36 of storey 1 are just above the least steel of NBC 105:2025 Annex A §4.1.2, p. 60.

**Coupling beams.** The mesh has 0.25 % steel in both directions. ACI 318-25 §18.10.7.4(c), p. 368, asks for 0.20 % and at most 305 mm spacing. NBC 105:2025 Annex A Fig. 5-1, p. 80, shows the same mesh. Its horizontal bars end 150 mm inside the wall, so that they do not add bending strength.

## Files

| File | Content |
| --- | --- |
| `Tables/Members.csv` | 1,677 members with place, storey, layouts, zones, plate and gravity force |
| `Tables/Curves.json` | 175 sections, their stress and strain curves and their loops under growing cycles |
| `Tables/Recorded_Loops.csv` | Widest recorded loop of each member kind in the seven finished XY runs |
| `Tables/Even_Columns.csv` | Use of every column with grouped and with even bars, largest of M0 to M6 |
| `Tables/Bar_Levels.csv` | Beam ends whose bars have to go lower, with their use before and after |

```powershell
python -B docs/validation/20261231_MEMBER_DETAILS/build_details.py <outputs folder>
python -B docs/validation/20261231_MEMBER_DETAILS/report_details.py <outputs folder> <report folder>
python -B docs/validation/20261231_MEMBER_DETAILS/verify_cards.py <Direct_OpenSeesPy_Model.py>
python -B docs/validation/20261231_MEMBER_DETAILS/even_columns.py <outputs folder> <result folder> M0 M1 M2 M3 M4 M5 M6
python -B docs/validation/20261231_MEMBER_DETAILS/even_columns.py <outputs folder> <result folder>
python -B docs/validation/20261231_MEMBER_DETAILS/bar_levels.py <folder with M0 to M6 of check_trials.py>
```

`build_details.py` reads the files of the running models and stops where a strength, a plate or a hinge differs from the tables of the final sizes.

## Check of the running models

`verify_cards.py` starts at every beam, column, brace and wall element and follows it down to its material cards.

| Model | Beams, columns and braces (MPa) | Walls (MPa) | Bars and braces (MPa) |
| --- | --- | --- | --- |
| Chi-Chi YX, M0 to M5 | 36.0 to 62.6 | 36.0 to 62.1 | 550, braces 345 |

Every strength is in the tables. The scripts also hold ten or eleven old cards, for example concrete of 55.8 and 67.1 MPa and bars of 402.7 MPa. No member uses them.

The finished XY runs of M4, M5 and M6 have one strength that is no longer in the tables: 58.2 MPa in four beams of storey 13. These runs still had four hoop legs there. Six legs give 58.6 to 58.8 MPa. The current M4 and M5 models have six legs. M6 is checked when its run starts.

## Open

- The bar tables of the models still have the grouped column bars and the beam bars at one height in storeys 12 to 25. Both change together, in all seven layouts. Row 41 of the [work list](../../../engineering/registry/WORK_BOARD.csv).
- Every wall end has stirrup corners without a bar: the legs over the wall thickness, and some legs along the wall. The legs over the thickness also have to pass the steel plate, through holes or with a weld.
- The diagonal cages are 128 mm wide. NBC 105:2025 Annex A Fig. 5-1, p. 80, asks for half the beam width, 300 mm. The steel plate of the wall takes this room. The supervisor has to accept this or the diagonals need another arrangement.
- One diagonal on each side bends the coupling beam sideways. The slab has to hold it.
- In 770 of 1,778 beam zones fewer bars stand side by side than there are hoop legs. The drawings need a bar in the corner of every inner leg. Row 33 of the [work list](../../../engineering/registry/WORK_BOARD.csv).
- The calculated loops hold the axial force constant. In an earthquake it changes.
- The recorded loops come from short intervals in one direction. They are research output and no design approval.
