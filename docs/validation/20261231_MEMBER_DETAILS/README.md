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

## Files

| File | Content |
| --- | --- |
| `Tables/Members.csv` | 1,677 members with place, storey, layouts, zones, plate and gravity force |
| `Tables/Curves.json` | 175 sections, their stress and strain curves and their loops under growing cycles |
| `Tables/Recorded_Loops.csv` | Widest recorded loop of each member kind in the seven finished XY runs |

```powershell
python -B docs/validation/20261231_MEMBER_DETAILS/build_details.py <outputs folder>
python -B docs/validation/20261231_MEMBER_DETAILS/report_details.py <outputs folder> <report folder>
python -B docs/validation/20261231_MEMBER_DETAILS/verify_cards.py <Direct_OpenSeesPy_Model.py>
```

`build_details.py` reads the files of the running models and stops where a strength, a plate or a hinge differs from the tables of the final sizes.

## Check of the running models

`verify_cards.py` starts at every beam, column, brace and wall element and follows it down to its material cards.

| Model | Beams, columns and braces (MPa) | Walls (MPa) | Bars and braces (MPa) |
| --- | --- | --- | --- |
| Chi-Chi YX, M0 to M3 | 36.0 to 62.6 | 36.0 to 62.1 | 550, braces 345 |

Every strength is in the tables. The scripts also hold ten or eleven old cards, for example concrete of 55.8 and 67.1 MPa and bars of 402.7 MPa. No member uses them.

The finished XY runs of M4, M5 and M6 have one strength that is no longer in the tables: 58.2 MPa in four beams of storey 13. These runs still had four hoop legs there. Six legs give 58.6 to 58.8 MPa. The current M4 to M6 models are checked when their runs start.

## Open

- In 770 of 1,778 beam zones fewer bars stand side by side than there are hoop legs. The drawings need a bar in the corner of every inner leg. Row 33 of the [work list](../../../engineering/registry/WORK_BOARD.csv).
- The calculated loops hold the axial force constant. In an earthquake it changes.
- The recorded loops come from short intervals in one direction. They are research output and no design approval.
