# Finished nonlinear runs against the real strength

Trial 3 with the final sizes, 31 December 2026. [Word report](Nonlinear_Strength_M0-M6.docx) · [Excel tables](Nonlinear_Strength_M0-M6.xlsx) · [How it was made](../../../../../../docs/validation/20261231_NONLINEAR_STRENGTH/README.md)

Every member of the five finished runs is inside its limit. The values use confined concrete, real yield strengths and strains. 1 is the limit.

| Member | Compared | M0 Loma Prieta XY | M2 Kocaeli XY | M4 Loma Prieta XY | M5 Gorkha XY | M6 Gorkha XY |
| --- | --- | --- | --- | --- | --- | --- |
| Beams | Strain of the confined concrete | 0.39 | 0.44 | 0.31 | 0.32 | 0.31 |
| Beams | Shear and torsion over the real strength of the hoops | 0.71 | 0.68 | 0.71 | 0.71 | 0.66 |
| Columns | Strain of the confined concrete | 0.15 | 0.15 | 0.14 | 0.15 | 0.14 |
| Columns | Bending with axial force over the confined strength | 0.94 | 0.84 | 0.86 | 0.78 | 0.71 |
| Columns | Axial force over 0.80 P0 | 0.57 | 0.60 | 0.63 | 0.76 | 0.74 |
| Columns | Shear over the real strength of the hoops | 0.44 | 0.40 | 0.42 | 0.40 | 0.35 |
| Shear walls | Strain of the confined wall ends | 0.26 | 0.26 | 0.24 | 0.25 | 0.26 |
| Shear walls | Vertical concrete strain over 0.005 | 0.41 | 0.38 | 0.38 | 0.33 | 0.34 |
| Shear walls | Vertical bar strain over 0.01 | 0.19 | 0.19 | 0.18 | 0.17 | 0.17 |
| Shear walls | Shear of one pier, plate alone, with safety factors | 0.61 | 0.56 | 0.66 | 0.76 | 0.69 |
| Shear walls | Shear in the concrete over its real strength | 0.75 | 0.71 | 0.74 | 0.73 | 0.70 |
| Steel plates | Vertical strain over the wall limits | 0.41 | 0.37 | 0.38 | 0.32 | 0.34 |
| Steel plates | Shear, with safety factor | 0.29 | 0.25 | 0.29 | 0.31 | 0.29 |
| Coupling beams | Rotation over the start of strength loss | 0.22 | 0.21 | 0.17 | 0.19 | 0.12 |
| Braces | Shortening over the limit | none | none | 0.11 | 0.22 | 0.06 |
| Braces | Extension over the limit | none | none | 0.01 | 0.02 | 0.00 |
| Dampers | Force over the rating, with margins | none | 0.88 | 0.73 | none | 0.82 |
| Dampers | Stroke over the rating, with margins | none | 0.33 | 0.32 | none | 0.31 |
| Storeys | Drift over 2.5 % | 0.38 | 0.31 | 0.37 | 0.36 | 0.37 |

![Every member against its real strength](01_Members.png)

![A brace that buckled, and one brace alone against tests](02_Brace_Loops.png)

![Strain of the steel plate](03_Plate_Strain.png)

![Beam 287 with the former and the new bars](04_Beam_287.png)

- Braces of 21 mm or a thicker plate are not needed. A run of M5 with [21 mm braces](Braces_21mm.csv) lowers only the brace shortening, from 0.25 to 0.20. A [thicker plate](Thicker_Plate.csv) would still yield at the wall foot.
- M1 and M3 with Gorkha XY are still running.
- Design strengths and forces after yield are in [References](References.csv). A value above 1 there is no failure.

Tables: [Beam_287](Beam_287.csv) · [Beam_Ties](Beam_Ties.csv) · [Brace_Test](Brace_Test.csv) · [Braces](Braces.csv) · [Braces_21mm](Braces_21mm.csv) · [Concrete_Strength](Concrete_Strength.csv) · [Members](Members.csv) · [Plate_Strain](Plate_Strain.csv) · [References](References.csv) · [Same_Earthquake](Same_Earthquake.csv) · [Six_Legs](Six_Legs.csv) · [Thicker_Plate](Thicker_Plate.csv) · [Use_By_Storey](Use_By_Storey.csv) · [Wall_Bars](Wall_Bars.csv)

Research result. A finished solution is not a design approval.
