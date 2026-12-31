# Finished nonlinear runs against the real strength

Trial 3 with the final sizes, 31 December 2026. [Word report](Nonlinear_Strength_M0-M6.docx) · [Excel tables](Nonlinear_Strength_M0-M6.xlsx) · [How it was made](../../../../../../docs/validation/20261231_NONLINEAR_STRENGTH/README.md)

All seven layouts have one finished run. Every member is inside its limit. The values use confined concrete, real yield strengths and strains. 1 is the limit.

| Member | Compared | M0 Loma Prieta XY | M1 Gorkha XY | M2 Kocaeli XY | M3 Gorkha XY | M4 Loma Prieta XY | M5 Gorkha XY | M6 Gorkha XY |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Beams | Strain of the confined concrete | 0.39 | 0.46 | 0.44 | 0.40 | 0.31 | 0.32 | 0.31 |
| Beams | Shear and torsion over the real strength of the hoops | 0.71 | 0.77 | 0.68 | 0.73 | 0.71 | 0.71 | 0.66 |
| Columns | Strain of the confined concrete | 0.15 | 0.16 | 0.15 | 0.15 | 0.14 | 0.15 | 0.14 |
| Columns | Bending in both directions with axial force over the confined strength | 0.69 | 0.73 | 0.63 | 0.67 | 0.63 | 0.58 | 0.53 |
| Columns | Axial force over 0.80 P0 | 0.57 | 0.64 | 0.60 | 0.70 | 0.63 | 0.76 | 0.74 |
| Columns | Shear over the real strength of the hoops | 0.44 | 0.42 | 0.40 | 0.39 | 0.42 | 0.40 | 0.35 |
| Shear walls | Strain of the confined wall ends | 0.26 | 0.25 | 0.26 | 0.25 | 0.24 | 0.25 | 0.26 |
| Shear walls | Vertical concrete strain over 0.005 | 0.41 | 0.33 | 0.38 | 0.33 | 0.38 | 0.33 | 0.34 |
| Shear walls | Vertical bar strain over 0.01 | 0.19 | 0.17 | 0.19 | 0.17 | 0.18 | 0.17 | 0.17 |
| Shear walls | Shear of one pier, plate alone, with safety factors | 0.61 | 0.69 | 0.56 | 0.74 | 0.66 | 0.76 | 0.69 |
| Shear walls | Residual shear in RC and jamb links over the RC reference | 0.75 | 0.75 | 0.71 | 0.76 | 0.74 | 0.73 | 0.70 |
| Steel plates | Vertical strain over the wall limits | 0.41 | 0.32 | 0.37 | 0.33 | 0.38 | 0.32 | 0.34 |
| Steel plates | Shear, with safety factor | 0.29 | 0.28 | 0.25 | 0.28 | 0.29 | 0.31 | 0.29 |
| Coupling beams | Rotation over the start of strength loss | 0.22 | 0.08 | 0.21 | 0.15 | 0.17 | 0.19 | 0.12 |
| Braces | Shortening over the limit | none | 0.34 | none | 0.27 | 0.11 | 0.22 | 0.06 |
| Braces | Extension over the limit | none | 0.14 | none | 0.08 | 0.01 | 0.02 | 0.00 |
| Dampers | Force over the rating, with margins | none | none | 0.88 | none | 0.73 | none | 0.82 |
| Dampers | Stroke over the rating, with margins | none | none | 0.33 | none | 0.32 | none | 0.31 |
| Storeys | Drift over 2.5 % | 0.38 | 0.39 | 0.31 | 0.39 | 0.37 | 0.36 | 0.37 |

![Every member against its real strength](01_Members.png)

![A brace that buckled, and one brace alone against tests](02_Brace_Loops.png)

![Strain of the steel plate](03_Plate_Strain.png)

![Beam 287 with the former and the new bars](04_Beam_287.png)

- Braces of 21 mm or a thicker plate are not needed. A run of M5 with [21 mm braces](Braces_21mm.csv) lowers only the brace shortening, from 0.25 to 0.20. A [thicker plate](Thicker_Plate.csv) would still yield at the wall foot.
- The runs had four hoop legs in the storey 13 beams above the braces. With the safety factor 0.75 of ACI 318-25 on this shear, M1 would reach 1.03. With the [six legs](Six_Legs.csv) chosen since it is 0.84.
- Each run covers one short window of one earthquake in one direction.
- Design strengths and forces after yield are in [References](References.csv). A value above 1 there is no failure.

Tables: [Beam_287](Beam_287.csv) · [Beam_Ties](Beam_Ties.csv) · [Brace_Test](Brace_Test.csv) · [Braces](Braces.csv) · [Braces_21mm](Braces_21mm.csv) · [Concrete_Strength](Concrete_Strength.csv) · [Members](Members.csv) · [Plate_Strain](Plate_Strain.csv) · [References](References.csv) · [Same_Earthquake](Same_Earthquake.csv) · [Six_Legs](Six_Legs.csv) · [Thicker_Plate](Thicker_Plate.csv) · [Use_By_Storey](Use_By_Storey.csv) · [Wall_Bars](Wall_Bars.csv)

Research result. A finished solution is not a design approval.
