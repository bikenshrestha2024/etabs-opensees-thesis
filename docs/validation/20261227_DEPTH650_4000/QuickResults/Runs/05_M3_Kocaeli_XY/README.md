# M3, Kocaeli XY, 2.125 to 9.625 s of the record

**P36 diagnostic, 19 of 19 applicable screens within limit.** Comparisons above reference 9. Checks with missing data 1. The sampled plate interaction ratio is 1.933378. This short interval cannot establish full-record performance or the effect of a thicker plate.

This is a short sizing trial and no full record of NBC 105:2025 main code §9.3, printed pp. 45–48. It is a research result and no design approval.

Calculated: 2.125 to 9.625 s of the 29.99 s of the earthquake.

[Excel workbook](https://github.com/bikenshrestha2024/etabs-opensees-thesis/releases/download/depth650-records-20261227/05_M3_Kocaeli_XY_Results_984cd9.xlsx), 7.8 MB · [Word report](https://github.com/bikenshrestha2024/etabs-opensees-thesis/releases/download/depth650-records-20261227/05_M3_Kocaeli_XY_Results_87f31e.docx), 3.6 MB

| Response | X | Y |
| --- | --- | --- |
| Top storey movement (mm) | 401.2 at 2.16 s | 577.5 at 2.33 s |
| Largest storey drift (%), limit 2.5, NBC 105:2025 §5.5.3, p. 37 | 0.60 | 0.71 |
| Largest base shear (kN) | 64,640 | 57,944 |

Accepted steps 3,155. Inherent damping 2.5 %. The times start at the first second of this run.

## Checks that decide

| Member | Check | Demand | Limit | Use | Where | Basis |
| --- | --- | --- | --- | --- | --- | --- |
| Storeys | Drift (ratio) | 0.00707 | 0.025 | **0.28** | Storey 19, Y | NBC 105:2025 §5.5.3, p. 37, 2.5% at ULS |
| Columns | Strain of the confined core (ratio of the strain limit) | 0.217 | 1 | **0.22** | Storey 1, 1075 | Strain at hoop fracture of the designed hoops |
| Columns | Shear (kN) | 2,408 | 4,897 | **0.49** | Storey 12, 150 | Design shear strength of the section and its hoops, IS 456:2000 §40 |
| Beams | Strain of the confined core (ratio of the strain limit) | 0.214 | 1 | **0.21** | Storey 14, 402 | Strain at hoop fracture of the designed hoops |
| Beams | Shear (kN) | 1,045 | 1,514 | **0.69** | Storey 5, 806 | Design shear strength of the section and its hoops, IS 456:2000 §40. Use the smaller effective depth when both faces are scheduled. |
| Beams | Shear with the torsion of the same moment (kN) | 1,159 | 1,425 | **0.81** | Storey 5, 808 | Equivalent shear V + 1.6 T/b, IS 456:2000 §41.3.1. The torsion counts up to the cracking torque, ACI 318-25 §22.7.3.2, p. 462 |
| Walls | Strain of the confined ends (ratio of the strain limit) | 0.294 | 1 | **0.29** | Storey 1, 8928 | Strain at hoop fracture of the designed hoops |
| Walls | Strain of the horizontal bars (strain) | 0.000154 | 0.00275 | **0.06** | Storey 2, 8260 | Yield strain of the bars. Deformation check of NBC 105:2025 §9.3.3.2, p. 48 |
| Walls | Strain of the diagonal concrete (strain) | 0.00235 | 0.0035 | **0.67** | Storey 1, 9562 | 0.0035, IS 456:2000 §38.1(b). Deformation check of NBC 105:2025 §9.3.3.2, p. 48 |
| Walls | Shear angle of the piers (ratio) | 0.00053 | 0.006 | **0.09** | Storey 2, X6_Z4-6.5_X10-14 | 0.60%, FEMA 356 Table 6-19, p. 6-52, life safety. Deformation check of NBC 105:2025 §9.3.3.2, p. 48 |
| Walls | Shear of the whole wall against its expected strength (MPa on the net area) | 5.66 | 12.4 | **0.46** | Storey 13, Y12_Z48-51.8_X6-12 | PEER 2017/06 Eq. 4-2, p. 4-29, for walls with small bending strains |
| Walls | Shear of all walls of one direction (MPa on the net area) | 5.15 | 8.6 | **0.60** | Storey 2, All X walls, plate alone | ACI 318-25 §A.11.3.2.1, p. 630, with ASCE 7-22 Eq. 16.4-1, p. 190. Project rule for the wall shear of nonlinear runs. The reinforced concrete alone or its steel plate alone, ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126, never both added |
| Walls | Shear of a single pier (MPa on the net area) | 5.99 | 8.6 | **0.70** | Storey 2, X12_Z4-6.5_X10-14, plate alone | ACI 318-25 §A.11.3.2.1, p. 630, with ASCE 7-22 Eq. 16.4-1, p. 190. Project rule for the wall shear of nonlinear runs. The reinforced concrete alone or its steel plate alone, ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126, never both added |
| Walls | Vertical concrete strain at the wall ends (strain) | 0.00237 | 0.005 | **0.47** | Storey 1, 9562 | 0.005, ACI 318-25 §A.11.3.2.1(c), p. 630. Below it the shear strength of the rule holds |
| Walls | Vertical bar strain at the wall ends (strain) | 0.00254 | 0.01 | **0.25** | Storey 1, 6426 | 0.01, ACI 318-25 §A.11.3.2.1(d), p. 630. Below it the shear strength of the rule holds |
| Walls | Horizontal steel, minimum only for plated piers (mm²) | 150 | 402 | **0.37** | Storey 1, X6_Z0-2.5_X6-8 | NBC 105:2025 Annex A §5.2, p. 77. On plated piers this checks minimum detailing only where the separate plate screen holds. Transfer and RC resistance remain open |
| Steel plates | Shear in the plate itself (kN) | 9,487 | 26,827 | **0.35** | Storey 2, X6_Z4-6.5_X10-14 | 0.9 × 0.6 Fy of the plate area, ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126 |
| Coupling beams | Hinge rotation after yield (mrad) | 8.4 | 35 | **0.24** | Storey 4, 471 | Rotation at which strength loss starts, without the bending of the beam, Naish et al. 2013 Table 5 |
| Braces | Shortening after buckling (mm) | 15.2 | 34.9 | **0.44** | Storey 13, 1239 | ANSI/AISC 342-22 Table C3.4, p. 38, life safety. Deformation check of NBC 105:2025 §9.3.3.2, p. 48 |
| Braces | Extension after yield (mm) | 3.11 | 21.8 | **0.14** | Storey 13, 1238 | ANSI/AISC 342-22 Table C3.4, p. 39, life safety. Deformation check of NBC 105:2025 §9.3.3.2, p. 48 |

## Side values

These inform. Another check decides, as the last column says.

| Member | Check | Demand | Limit | Use | Where | Basis |
| --- | --- | --- | --- | --- | --- | --- |
| Columns | Axial compression with gravity (kN) | 44,158 | 30,420 | **1.45** | Storey 1, 985 | 0.40 fck Ag, IS 13920:2016 §7.1, p. 7, for factored design forces. The strain of the core decides |
| Walls | Shear of all walls of one direction, as if they had no plate (MPa on the net area) | 5.15 | 3.1 | **1.66** | Storey 2, All X walls | ACI 318-25 §A.11.3.2.1, p. 630, with ASCE 7-22 Eq. 16.4-1, p. 190. Shows what the plate is needed for |
| Walls | Shear of a single pier, as if it had no plate (MPa on the net area) | 5.99 | 3.88 | **1.55** | Storey 2, X12_Z4-6.5_X10-14 | ACI 318-25 §A.11.3.2.1, p. 630, with ASCE 7-22 Eq. 16.4-1, p. 190. Shows what the plate is needed for |
| Walls | Total demand on gross RC reference screen (MPa) | 7.07 | 4.16 | **1.70** | Storey 13, Y12_Z48-51.8_X6-12 | NBC 105:2025 Annex A §5.2, p. 77. A hypothetical solid RC wall takes the entire shear |
| Walls | Gross RC bar reference without plate (mm²) | 570 | 628 | **0.91** | Storey 11, Y12_Z40-44_X6-12 | NBC 105:2025 Annex A §5.2, p. 77. Valid only below the solid RC stress ceiling |
| Steel plates | Axial force, bending and shear of the plate at the same time (share of the strength) | 1.93 | 1 | **1.93** | Storey 1, X6_Z0-2.5_X6-8 | 0.9 Fy, lowered by the shear stress (von Mises), M/Mp + (N/Np)². The plate bends with the wall, so the wall strains decide |
| Coupling beams | Shear (kN) | 5,101 | 5,101 | **1.00** | Storey 4, 471 | Shear at which the hinge yields. A yielded beam stays at it and the rotation decides |
| Braces | Way from the longest to the shortest state (mm) | 27.8 | 108 | **0.26** | Storey 13, 1229 | Expected fracture of hollow tubes, Ashwin Kumar and Sahoo 2018 Eq. 2 and 3, p. 359. Our braces are shorter than the tested ones, so this informs only. The model has no fracture |
| Braces | Tension (kN) | 8,508 | 8,376 | **1.02** | Storey 13, 1238 | Yield strength. The extension decides |
| Braces | Compression (kN) | 8,185 | 7,676 | **1.07** | Storey 13, 1232 | Buckling strength. The shortening decides |

## Figures

![Highest use of every check. 1.00 is the limit](01_Use.png)

*Highest use of every check. 1.00 is the limit.*

![Largest storey drift at the floor edges](02_Drift.png)

*Largest storey drift at the floor edges.*

![Movement of the top storey](03_Top_Movement.png)

*Movement of the top storey.*

![Largest storey shear by member group](04_Storey_Shear.png)

*Largest storey shear by member group.*

![Whole earthquake with the calculated seconds marked](Earthquake.png)

*Whole earthquake with the calculated seconds marked.*

![Base shear against roof displacement](Base_Shear_Roof.png)

*Base shear against roof displacement.*

![Moment and rotation of the beam with the widest rotation range](Beam_Loop.png)

*Moment and rotation of the beam with the widest rotation range.*

![Moment and rotation of the column with the widest rotation range](Column_Loop.png)

*Moment and rotation of the column with the widest rotation range.*

![Axial force and moment of the pier with the largest moment](Pier_Force_Path.png)

*Axial force and moment of the pier with the largest moment.*

![Actions of the steel plate in the critical wall pier](Plate_Actions.png)

*Actions of the steel plate in the critical wall pier.*

![Coupling-beam shear against slip](Coupling_Beam_Loop.png)

*Coupling-beam shear against slip.*

![Brace with the largest force](Brace.png)

*Brace with the largest force.*

![Energy balance](Energy.png)

*Energy balance.*

## Data

[Checks](Checks.csv) · [Use by storey](Use_By_Storey.csv) · [Values](Values.json) · [Storey response](Storeys.csv) · [Largest forces of every member type](Member_Peaks.csv) · [Steel plates](Steel_plates.csv) · [Concrete strengths](Concrete_strengths.csv) · [Section strengths](Section_strengths.csv)

[Complete recorder output](https://github.com/bikenshrestha2024/etabs-opensees-thesis/releases/download/depth650-records-20261227/window_05_M3.zip), 205 MB. It holds the forces, moments, torsion, strains and rotations of every beam, column, wall, coupling beam, brace, damper and steel plate over time. SHA-256 `e1a2b1a13002d4e3f5afbec3f24b054e8831f29f6014e61afefea3e5a078cf9f`.

Model SHA-256 `ee324c632c5e72ebe667ef1ca3f423211eb22fc474cfe0ad4569db94b4c8b01b`.

## Sources

How each limit is found, with authors, pages and DOI: [member checks](../../../../../source/components/nonlinear_time_history/record_demands.py.md), [wall shear](../../../../../source/components/nonlinear_time_history/aci_wall_shear.py.md), [steel plates](../../../../../source/components/nonlinear_time_history/wall_steel_plates.py.md), [braces](../../../../../source/components/nonlinear_time_history/buckling_braces.py.md). How the seconds were chosen: [peak time intervals](../../../../../source/components/nonlinear_time_history/peak_window.py.md), after Chopra and Goel 2002, [doi:10.1002/eqe.144](https://doi.org/10.1002/eqe.144), and Lin and Chopra 2002, [doi:10.1002/eqe.179](https://doi.org/10.1002/eqe.179).
