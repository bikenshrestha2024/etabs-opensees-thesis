# Brace ends, plate welds and studs

[Code](../../../../components/nbc105/brace_end.py) · [Tests](../../tests/test_brace_end.py.md) · [Sizes and results](../../../validation/20261226_CURRENT_BUILDING/README.md)

First sizes of the steel connections of a round brace and of the two wall plates (`common_sections.PLATE` and `LOWER_PLATE`).

```
python -m components.nbc105.brace_end --tube-mm 406.4 20
```

## How the brace end works

The tube is slotted and welded to one gusset plate. The gusset continues into the middle of the concrete beam as one plate with headed studs on both faces. The brace force goes from the tube through the slot welds into the gusset and from the studs into the beam. A bare strip of twice the gusset thickness lets the brace bend sideways without tearing the plate.

## Forces

| Force | Rule | Value for 406.4 × 20 mm |
|---|---|---|
| Connection force | NBC 105:2025 Annex B §3.1(c), Eq. 3.1, p. 87: 1.1 × 1.25 × design yield strength × area | 11,517 kN |
| Expected tension | ANSI/AISC 341-22 §F2.6c(1), p. 9.1-74: Ry Fy Ag | 10,470 kN |
| Expected compression | ANSI/AISC 341-22 §F2.3, p. 9.1-69: smaller of Ry Fy Ag and Fne Ag / 0.877 | 10,470 kN or less |

The larger NBC force is used for tension. After one brace has buckled, 0.3 of its expected compression stays (ANSI/AISC 341-22 §F2.3).

## Functions

- `connection_force(tube)` and `expected_compression(tube)` give the forces in kN.
- `shear_lag(tube, plate, length)` gives the eccentricity and the factor U of ANSI/AISC 360-22 Table D3.1, case 5, p. 16.1-34.
- `tube_end(tube, ...)` checks the slot welds, the slotted tube with its side plates and the gusset in tension, tearing and compression.
- `stud_forces(...)` shares a force and a moment among the studs of a plate in proportion to their distance from its middle.
- `embedded_plate(tube, ...)` checks the studs for both braces at full force, after one brace has buckled, and with one brace alone.
- `wall_plate(pitch, plate_m, weld_mm)` checks the studs of every pier width and the edge weld of one plate. `wall_plates()` gives both plates of the building.
- `parts(tube)` lists what to build and `drawing(tube)` draws it to scale.

Every row has its rule with page, the demand, the strength and the use. A use of 1.00 is the limit.

## What is not covered

- Concrete breakout and pryout of the stud groups, and the stirrups that must act as anchor bars.
- Beam bars and stirrups that cross the plate inside the beam.
- Lower brace ends at the columns, where the plate has to pass the column bars.
- The base of the wall plate and the foundation. This needs the raft depth. The studs below the base have not been checked for the 55 mm plate.
- The edge members of ANSI/AISC 341-22 §H6.5d at the full strength of the plate. The design forces use only a small part of the plate.
- Fracture of the welds and the tube under repeated loading.
- Damper ends. They follow the maker of the damper.

The connections make the free length of the tube shorter than in the model. The model keeps the longer length.

These sizes are a proposal for the supervisor and the fabricator. They do not change the analysis model.

| Wall plate | Studs 19 × 160 mm, both faces | Highest use | Two fillet welds along each edge | Use |
| --- | --- | --- | --- | --- |
| 36 mm, storeys 6 to 25 | at 150 mm | 0.92 | 25 mm | 0.96 |
| 55 mm, storeys 1 to 5 | at 120 mm | 0.97 | 40 mm, or a full-penetration groove weld | 0.91 |

**The 55 mm plate gets its own details** (user decision, 31 December 2026). With those of the 36 mm plate, studs at 150 mm would reach 1.41 on the 2 m piers and 25 mm welds 1.46.

The studs fit into the web of the wall. Beside the 55 mm plate are 272.5 mm of concrete. The cover and the two bar layers take 40 + 20 + 25 = 85 mm and the stud 160 mm, so 27.5 mm stay free. The wall ends with their hoops and the bars beside the doors still have to be drawn.

## Ribs are not needed

`wall_ratio(tube)` compares the diameter over wall with the limit 0.053 E/(Ry Fy) for a highly ductile round tube, ANSI/AISC 341-22 Table D1.1a, printed p. 9.1-17.

| Tube 406.4 × 20 | Diameter over wall | Limit | Use |
| --- | --- | --- | --- |
| ASTM A1085 Grade A, Ry 1.25 | 20.3 | 24.6 | 0.83 |
| ASTM A500 Grade C, wall counted 0.93, Ry 1.30 | 21.9 | 23.6 | 0.92 |

NBC 105:2025 Annex B §2.3, printed p. 86, asks for plastic or compact sections. The AISC limit is stricter. The slenderness of the brace is 25.6 over its clear length and 35.4 between work points. The limit of Annex B §6.1.1, printed p. 93, is 144.5. The ribs of earlier studies belonged to the flat faces of a square tube.
