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

Requests of the user on 31 December 2026: main bars in the stirrup corners, no bent beam bars, a regular column layout, bars and mesh of the coupling beams, a check of braces and dampers, beam bars that sit on their stirrups, and hoops of the wall ends that match the main bars.

| Member | In the drawings | In the running models |
| --- | --- | --- |
| Beam along X | Straight bars on the legs of a stirrup of full height | Same, except 16 zones of storey 12 |
| Beam along Y, storeys 1 to 11 | Straight bars 36 or 40 mm further inside, under the bars along X. The stirrup is lower by the same distance | Bars 65 mm inside, stirrup of full height |
| Beam along Y, storeys 12 to 25 | Straight bars up to 65 mm inside, one level for each beam line. The stirrup is lower by the same distance | Bars and stirrup at the full height |
| Column | One bar or one pair in contact in every stirrup corner | Same bars at other places, bending strength 3 % lower to 5 % higher |
| Wall end | One closed hoop on each side of the steel plate, with a tie at every main bar | One cage over the whole wall thickness |
| Coupling beam | One diagonal near each face, inside the bars of the pier. Mesh Ø12 at 150 mm around them | Shear hinge from the diagonals only. The mesh is not counted |
| Brace, damper | To scale between the axes: storey 3.8 m, bay 6.0 m, 3.06 m of 4.84 m clear of column and beam | Hinged between the axes |

**Columns.** The layout is the same from all four sides.

| Bars | Storeys | Layout | Bending strength against the running models |
| --- | --- | --- | --- |
| 56 (44Ø40 + 12Ø36) | 1 | 28 pairs | 3 % higher |
| 48Ø36 | 1 to 7 | 20 pairs and 8 single bars | Same |
| 28Ø36 | 2 to 13 | 28 single bars | 5 % lower |
| 20Ø36 | 4 to 25 | 20 single bars | 1.5 % lower |

Two full layers 100 mm apart were also checked. They give 1 to 6 % less bending strength than the running models, so pairs are better. IS 456:2000 §26.1.1 allows bars over 32 mm in a bundle only in columns. All 450 columns pass gravity, ESM and MRSM in M0 to M6. The largest use is 0.733 and no column rises by more than 4 % ([table](Tables/Even_Columns.csv)). With 5 mm to the column bars, 200 of 2,518 layers of beam bars do not fit in one layer. With the bars of the running models it is 306. These layers need a second layer or bars moved sideways.

**Beams.** The bars run straight over the whole beam line. The stirrup is bent around them: the outer bars stand in its corners, the inner bars lie on its horizontal legs and are tied there with wire. A beam along Y has a stirrup of 908 mm height in storeys 1 to 11 and a cover of 71 mm at the top and bottom. Every inner leg stands beside a main bar or has a small bar Ø12 in its corner. The small bars end at the column and are not counted in the strength. In 23 zones with 13 to 19 bars side by side the inner legs move by up to 18 mm, so that 25 mm stay free between the bars.

The levels differ from the running models in 874 of 1,778 zones. The largest bending use is then 0.974. The stirrup use is over 1 in 16 zones of storeys 24 and 25, with 1.013 at most ([table](Tables/Bar_Levels.csv)). These zones need slightly closer stirrups. The confined strength inside the lower stirrups is 0 to 3 % higher than in the models ([table](Tables/Beam_Hoops.csv)).

**Wall ends.** The steel plate divides every end, and no leg can pass it. Each side has its own closed hoop Ø12 at 100 mm that touches the main bars. A tie Ø12 stands at every main bar between the corners. Small bars Ø12 hold the corners at the plate.

| Pier (mm) | Bars of an end | Confined strength, models (MPa) | With these hoops (MPa) | Force of the confined end against the models | Steel needed for one leg (mm²) | Ø12 (mm²) |
| --- | --- | --- | --- | --- | --- | --- |
| 2,000 | 6Ø36, 6Ø25 | 62.1, 60.4 | 64.5, 61.8 | 2 to 3 % lower | 89, 91 | 113 |
| 4,000 | 12Ø36, 12Ø25 | 56.0, 55.2 | 56.3, 55.6 | 4 % lower | 86, 74 | 113 |
| 6,000 | 18Ø36, 18Ø25 | 51.9, 51.4 | 57.9, 56.5 | 5 to 6 % higher | 79, 83 | 113 |

The strip between the hoops and the plate counts with 36 MPa in the force. The steel for one leg follows NBC 105:2025 Annex A §4.3(c), pp. 67–70. The strip counts as core there, because it cannot spall between hoop and plate ([table](Tables/Wall_Ends.csv)).

**Less beam steel in storey 1 than in storey 9.** The base is fixed and the walls carry most of the load at the bottom. The design drift is 0.18 % in storey 1, 0.65 % in storey 9 and 0.71 % at most in storeys 15 to 18. Beam 620 in storey 1 has to carry 860 kN·m and beam 612 in storey 9 has to carry 1,674 kN·m at the start. The 2Ø36 of storey 1 are just above the least steel of NBC 105:2025 Annex A §4.1.2, p. 60.

**Coupling beams.** The mesh has 0.25 % steel in both directions. ACI 318-25 §18.10.7.4(c), p. 368, asks for 0.20 % and at most 305 mm spacing. NBC 105:2025 Annex A Fig. 5-1, p. 80, shows the same mesh. Its horizontal bars end 150 mm inside the wall, so that they do not add bending strength.

## Files

| File | Content |
| --- | --- |
| `Tables/Members.csv` | 1,677 members with place, storey, layouts, zones, plate and gravity force |
| `Tables/Curves.json` | 175 sections, their stress and strain curves and their loops under growing cycles |
| `Tables/Recorded_Loops.csv` | Widest recorded loop of each member kind in the seven finished XY runs |
| `Tables/Even_Columns.csv` | Use of every column with the bars of the running models (`grouped`) and with singles and pairs (`even`), largest of M0 to M6 |
| `Tables/Bar_Levels.csv` | Beam zones whose bars leave the level of the running models, with their use before and after |
| `Tables/Beam_Hoops.csv` | Stirrup height and confined strength of every beam section and level, against the models |
| `Tables/Wall_Ends.csv` | Hoops, confined strength and steel of the six kinds of wall ends, against the models |

```powershell
python -B docs/validation/20261231_MEMBER_DETAILS/build_details.py <outputs folder>
python -B docs/validation/20261231_MEMBER_DETAILS/report_details.py <outputs folder> <report folder>
python -B docs/validation/20261231_MEMBER_DETAILS/verify_cards.py <Direct_OpenSeesPy_Model.py>
python -B docs/validation/20261231_MEMBER_DETAILS/even_columns.py <outputs folder> <result folder> M0 M1 M2 M3 M4 M5 M6
python -B docs/validation/20261231_MEMBER_DETAILS/even_columns.py <outputs folder> <result folder>
python -B docs/validation/20261231_MEMBER_DETAILS/bar_levels.py <folder with M0 to M6 of check_trials.py>
python -B docs/validation/20261231_MEMBER_DETAILS/wall_ends.py
```

`build_details.py` reads the files of the running models and stops where a strength, a plate or a hinge differs from the tables of the final sizes.

## Check of the running models

`verify_cards.py` starts at every beam, column, brace and wall element and follows it down to its material cards.

| Model | Beams, columns and braces (MPa) | Walls (MPa) | Bars and braces (MPa) |
| --- | --- | --- | --- |
| Chi-Chi YX, M0 to M6 | 36.0 to 62.6 | 36.0 to 62.1 | 550, braces 345 |

Every strength is in the tables. The scripts also hold ten or eleven old cards, for example concrete of 55.8 and 67.1 MPa and bars of 402.7 MPa. No member uses them.

The finished XY runs of M4, M5 and M6 have one strength that is no longer in the tables: 58.2 MPa in four beams of storey 13. These runs still had four hoop legs there. Six legs give 58.6 to 58.8 MPa. The current M4 and M5 models have six legs.

## Open

- The bar tables of the models still have the old places of the column and beam bars, and one hoop over the whole thickness at the wall ends. All change together, in all seven layouts. Row 41 of the [work list](../../../engineering/registry/WORK_BOARD.csv).
- The 14 columns with 28 pairs have hoops Ø10 at 60 mm. IS 456:2000 §26.5.3.2 accepts Ø10 around bars of 40 mm. ACI 318-25 §25.6.1.2, p. 543, asks for a No. 4 bar, about 13 mm, around bundles. Hoops Ø12 at 85 mm have the same steel and are closer to it.
- These 14 columns have 3.99 % steel, just under the 4 % of NBC 105:2025 Annex A §4.2.2, p. 65. Their bars need couplers, because laps would double the steel.
- The two hoops of a wall end hold each other only through the steel plate and its studs. The supervisor has to accept this or ask for bars through holes in the plate.
- The diagonal cages are 128 mm wide. NBC 105:2025 Annex A Fig. 5-1, p. 80, asks for half the beam width, 300 mm. The steel plate of the wall takes this room. The supervisor has to accept this or the diagonals need another arrangement.
- One diagonal on each side bends the coupling beam sideways. The slab has to hold it.
- In 770 of 1,778 beam zones fewer bars stand side by side than there are hoop legs. The drawings need a bar in the corner of every inner leg. Row 33 of the [work list](../../../engineering/registry/WORK_BOARD.csv).
- The calculated loops hold the axial force constant. In an earthquake it changes.
- The recorded loops come from short intervals in one direction. They are research output and no design approval.
