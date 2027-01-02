# Strengths, cover, bars and curves of every member, M0 to M6

User request of 31 December 2026: show confined and unconfined strength, cover, cube or cylinder strength, bars and hoops in section, plan and 3D, stress and strain, and hysteresis.

- **Form:** second tab of [46 MAIN NLTHA RUN](../../source/components/ui/member_details_tab.py.md)
- **Excel, Word and pictures:** [MEMBER_DETAILS](../../../REPORTS/STUDIES/DEPTH650_4000/ALL_LAYOUTS/BEAM650X1050/MEMBER_DETAILS/)
- **Revit:** [member data in the IFC files](../../source/components/ui/member_ifc.py.md)

## Which concrete strength is used

| Members | Cube (MPa) | Cylinder, unconfined (MPa) | Confined (MPa) | Clear cover (mm) |
| --- | --- | --- | --- | --- |
| Beams 650 × 1,050 | 45 | 36 | 39.6 to 51.3 | 25 |
| Beams 650 × 950 | 45 | 36 | 40.1 to 49.1 | 25 |
| Beams 950 × 1,150 | 45 | 36 | 50.3 to 63.4 | 25 |
| Columns 1,300 × 1,300 | 45 | 36 | 56.4 to 62.6 | 40 |
| Wall ends, 600 thick | 45 | 36 | 51.4 to 62.1 | 40 |
| Coupling beams 600 × 1,500 | 45 | 36 | not used | 40 |

The nonlinear runs use 36 MPa for the cover and the confined strength inside the hoops. Gravity, ESM and MRSM use the design stress of 20.1 MPa. The beam values above belong to the [latest continuous bars](../20261231_BEAM_BARS/README.md). The earlier beam schedule has 38.9 to 59.3 MPa.

## Matching recorded and calculated loops

The exporter verifies the finished run and its bar schedule with `run_queue.bars`. It checks the original reinforcement file against the saved digest and compares the installed section ID and concrete law for every selected beam and column with their calculated curve. A missing or unverified match stops the export. The recorded force range is separate from the peak magnitude of the reference cycle. Neither is a code acceptance check.

The 35-interval snapshot includes 16 latest and 19 earlier schedules. Each of the seven initial intervals has 84 of 2,228 frame zones with a different section ID from the earlier baseline. Of those 84, 56 have no saved section curve. The Excel **Run coverage** sheet and Word table give counts by interval. All 70 selected frame loops have matching curves. For example, M0 beam 620 at the start of storey 1 has 2Ø36 on each face and a 46.71875 MPa core in the earlier schedule, or 5Ø25 and 46.54144 MPa in the latest. Both have 6Ø16 side bars and 36 MPa cover concrete.

## Where the bars stand

Requests of the user on 31 December 2026: main bars in the stirrup corners, no bent beam bars, a regular column layout, main bars, side bars and stirrups of the coupling beams, a check of braces and dampers, beam bars that sit on their stirrups, a stirrup leg for every beam bar, and hoops of the wall ends that match the main bars.

| Member | Latest detailing | Earlier schedule or model simplification |
| --- | --- | --- |
| Beam along X | One bar size and number from the first to the last support, at the full height | Earlier bars that change along the line |
| Beam along Y | The same, 20 to 40 mm further inside, under the bars along X. The stirrup is lower by the same distance. In storey 12 the beams along X are the lower ones | Earlier bars, 65 mm inside in storeys 1 to 11 and at the full height above. Stirrup of full height |
| Column | One bar or one pair in contact in every stirrup corner | Same bars at other places, bending strength 3 % lower to 5 % higher |
| Wall end | One closed hoop on each side of the steel plate, with a tie at every main bar | One cage over the whole wall thickness in every run. It gives a little less confined strength |
| Coupling beam | One diagonal near each face, inside the bars of the pier. Around them 4Ø20 top and bottom, 9Ø12 at each face and stirrups Ø12 at 150 mm with 4 legs | Shear hinge from the diagonals only, in every run |
| Brace, damper | To scale between the axes: storey 3.8 m, bay 6.0 m, 3.06 m of 4.84 m clear of column and beam | Hinged between the axes |

**Columns.** The layout is the same from all four sides.

| Bars | Storeys | Layout | Bending strength against the earlier places |
| --- | --- | --- | --- |
| 56 (44Ø40 + 12Ø36) | 1 | 28 pairs | 3 % higher |
| 48Ø36 | 1 to 7 | 20 pairs and 8 single bars | Same |
| 28Ø36 | 2 to 13 | 28 single bars | 5 % lower |
| 20Ø36 | 4 to 25 | 20 single bars | 1.5 % lower |

Two full layers 100 mm apart were also checked. They give 1 to 6 % less bending strength than the earlier places, so pairs are better. IS 456:2000 §26.1.1 allows bars over 32 mm in a bundle only in columns. All 450 columns pass gravity, ESM and MRSM in M0 to M6, with a largest use of 0.736.

**Beams.** The bars run straight through the whole grid line. The [beam bar page](../20261231_BEAM_BARS/README.md) has the rule, the checks and the table of all lines. Every bar stands at its own stirrup leg, at the top and at the bottom, so no small bars are needed. The confined strength inside the lower stirrups is 0 to 2 % higher than the table counts ([table](Tables/Beam_Hoops.csv)).

**Wall ends.** The steel plate divides every end, and no leg can pass it. Each side has its own closed hoop Ø12 at 100 mm that touches the main bars. A tie Ø12 stands at every main bar between the corners. Small bars Ø12 hold the corners at the plate.

| Pier (mm) | Bars of an end | Confined strength, models (MPa) | With these hoops (MPa) | Force of the confined end against the models | Steel needed for one leg (mm²) | Ø12 (mm²) |
| --- | --- | --- | --- | --- | --- | --- |
| 2,000 | 6Ø36, 6Ø25 | 62.1, 60.4 | 64.5, 61.8 | 2 to 3 % lower | 89, 91 | 113 |
| 4,000 | 12Ø36, 12Ø25 | 56.0, 55.2 | 56.3, 55.6 | 4 % lower | 86, 74 | 113 |
| 6,000 | 18Ø36, 18Ø25 | 51.9, 51.4 | 57.9, 56.5 | 5 to 6 % higher | 79, 83 | 113 |

The strip between the hoops and the plate counts with 36 MPa in the force. The steel for one leg follows NBC 105:2025 Annex A §4.3(c), pp. 67–70. The strip counts as core there, because it cannot spall between hoop and plate ([table](Tables/Wall_Ends.csv)).

**Length of the boundary elements.** NBC 105:2025 Annex A §5.3(2), p. 78, sets 0.2 times the wall length at each side, and every wall has exactly that. The central part is three times as long as one boundary element.

| Pier (mm) | Walls | Each boundary element (mm) | Central part (mm) | ACI 318-25, concrete and bars (mm) | ACI 318-25, with the steel plate (mm) |
| --- | --- | --- | --- | --- | --- |
| 2,000 | 100 | 400 | 1,200 | 758 | 805 |
| 4,000 | 50 | 800 | 2,400 | 1,367 | 1,552 |
| 6,000 | 75 | 1,200 | 3,600 | 1,609 | 2,166 |

NBC decides. The ACI columns are a comparison: §18.10.6.4(a), p. 358, asks for the larger of c − 0.1 lw and c/2, with c the neutral axis depth at the nominal strength under the largest factored axial force. They are the largest values of all storeys and layouts. Counted with concrete and bars, ACI asks for more than NBC in storeys 1 to 6 ([table](Tables/Wall_Length.csv)). So the boundary elements are not too long by either code. In the 19 finished nonlinear runs the concrete of the central part reached a compression strain of 0.0016 at most, below the 0.0020 at its peak stress ([table](Tables/Wall_Strains.csv)). Whether the lowest storeys should follow ACI as well is a question for the supervisor.

**Less beam steel in storey 1 than in storey 9.** The base is fixed and the walls carry most of the load at the bottom. The design drift is 0.18 % in storey 1, 0.65 % in storey 9 and 0.71 % at most in storeys 15 to 18. Beam 620 in storey 1 has to carry 860 kN·m and beam 612 in storey 9 has to carry 1,674 kN·m at the start. The 5Ø25 of storey 1 are above the least steel of NBC 105:2025 Annex A §4.1.2, p. 60.

**Coupling beams.** The two diagonals carry the whole force, as NBC 105:2025 Annex A §5.5(2), p. 79, asks. Around them stand 4Ø20 main bars at the top and 4Ø20 at the bottom, 9Ø12 side bars at each face, and stirrups Ø12 at 150 mm with four legs: one outer stirrup, and one inner stirrup between the diagonals. A main bar stands in every stirrup corner. ACI 318-25 §18.10.7.4(c), pp. 368–369, asks for 0.20 % steel in both directions and at most 305 mm spacing. NBC 105:2025 Annex A Fig. 5-1, p. 80, shows the same arrangement. Main and side bars end 150 mm inside the wall, so that they do not add bending strength.

## Files

| File | Content |
| --- | --- |
| `Tables/Members.csv` | 1,677 members with place, storey, layouts, zones, plate and gravity force |
| `Tables/Curves.json` | 406 sections of the new and the earlier bars, their stress and strain curves and their loops under growing cycles |
| `Tables/Recorded_Loops.csv` | Widest recorded loop per plotted family and interval, bar schedule and installed frame strengths |
| `Tables/Beam_Hoops.csv` | Stirrup height and confined strength of every beam section and level, against a stirrup of full height |
| `Tables/Wall_Length.csv` | Boundary elements and central part of the three wall lengths, NBC beside ACI |
| `Tables/Wall_Strains.csv` | Largest compression strain in both parts in every finished run |
| `Tables/Wall_Ends.csv` | Hoops, confined strength and steel of the six kinds of wall ends, against the models |

```powershell
python -B docs/validation/20261231_MEMBER_DETAILS/build_details.py <outputs folder>
python -B docs/validation/20261231_MEMBER_DETAILS/report_details.py <outputs folder> <report folder> [loops.csv]
python -B docs/validation/20261231_MEMBER_DETAILS/verify_cards.py <Direct_OpenSeesPy_Model.py>
python -B docs/validation/20261231_MEMBER_DETAILS/wall_ends.py
python -B docs/validation/20261231_MEMBER_DETAILS/wall_length.py <outputs folder>
```

`report_details.py` takes an optional third path for staging the CSV. Without it the export updates `Tables/Recorded_Loops.csv`. The exporter reads completed intervals only.

`build_details.py` reads the files of the models with the first set of bars and stops where a strength, a plate or a hinge differs from the tables of the final sizes. The confined strength of the new beam bars comes from the function of the models, after it gave the saved strength of every running section.

## Check of the running models

`verify_cards.py` starts at every beam, column, brace and wall element and follows it down to its material cards.

| Model | Beams, columns and braces (MPa) | Walls (MPa) | Bars and braces (MPa) |
| --- | --- | --- | --- |
| Chi-Chi YX, M0 to M6 | 36.0 to 62.6 | 36.0 to 62.1 | 550, braces 345 |

Every strength is in the tables. The scripts also hold ten or eleven old cards, for example concrete of 55.8 and 67.1 MPa and bars of 402.7 MPa. No member uses them.

The finished XY runs of M4, M5 and M6 have one strength that is no longer in the tables: 58.2 MPa in four beams of storey 13. These runs still had four hoop legs there. Six legs give 58.6 to 58.8 MPa. The current M4 and M5 models have six legs.

## Open

- The latest [run setup](../20261231_FINAL_RUNS/README.md) has the new beam bars and column bar positions in all seven layouts. Earlier and latest schedules coexist in the queue. The wall ends keep one hoop over the whole thickness in the model. The two hoops of the drawing give the same or a little more confined strength.
- The 14 columns with 28 pairs have hoops Ø10 at 60 mm. IS 456:2000 §26.5.3.2 accepts Ø10 around bars of 40 mm. ACI 318-25 §25.6.1.2, p. 543, asks for a No. 4 bar, about 13 mm, around bundles. Hoops Ø12 at 85 mm have the same steel and are closer to it.
- These 14 columns have 3.99 % steel, just under the 4 % of NBC 105:2025 Annex A §4.2.2, p. 65. Their bars need couplers, because laps would double the steel.
- The two hoops of a wall end hold each other only through the steel plate and its studs. The supervisor has to accept this or ask for bars through holes in the plate.
- The diagonal cages are 128 mm wide. NBC 105:2025 Annex A Fig. 5-1, p. 80, asks for half the beam width, 300 mm. The steel plate of the wall takes this room. The supervisor has to accept this or the diagonals need another arrangement.
- One diagonal on each side bends the coupling beam sideways. The slab has to hold it.
- In 58 of 2,500 places one layer of beam bars has no room beside the column bars. See the [beam bar page](../20261231_BEAM_BARS/README.md).
- The calculated loops hold the axial force constant. In an earthquake it changes.
- The recorded loops come from short intervals with one XY or YX component assignment per run. They are research output and no design approval.
