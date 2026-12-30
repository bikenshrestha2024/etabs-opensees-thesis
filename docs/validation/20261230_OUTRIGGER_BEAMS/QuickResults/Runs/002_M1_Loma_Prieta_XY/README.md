# M1, Loma Prieta XY, 4.355 to 9.855 s of the record

**Every deciding check is met.** The highest use is **0.76**: beams, shear with the torsion of the same moment.

This is a short sizing trial and no full record of NBC 105:2025 main code §9.3, printed pp. 45–48. It is a research result and no design approval.

Calculated: 4.355 to 9.855 s of the 39.98 s of the earthquake.

[Excel workbook](https://github.com/bikenshrestha2024/etabs-opensees-thesis/releases/download/depth650-records-20261227/Trial1_002_M1_Loma_Prieta_XY_Results_b07283.xlsx), 6.9 MB · [Word report](https://github.com/bikenshrestha2024/etabs-opensees-thesis/releases/download/depth650-records-20261227/Trial1_002_M1_Loma_Prieta_XY_Results_f0c2a0.docx), 3.2 MB

| Response | X | Y |
| --- | --- | --- |
| Top storey movement (mm) | 498.0 at 4.47 s | 647.2 at 5.22 s |
| Largest storey drift (%), limit 2.5, NBC 105:2025 §5.5.3, p. 37 | 0.68 | 0.91 |
| Largest base shear (kN) | 59,828 | 76,367 |

Accepted steps 2,261. Inherent damping 2.5 %. The times start at the first second of this run.

## Checks that decide

| Member | Check | Demand | Limit | Use | Where | Basis |
| --- | --- | --- | --- | --- | --- | --- |
| Storeys | Drift (ratio) | 0.00913 | 0.025 | **0.37** | Storey 22, Y | NBC 105:2025 §5.5.3, p. 37, 2.5% at ULS |
| Columns | Strain of the confined core (ratio of the strain limit) | 0.141 | 1 | **0.14** | Storey 1, 1075 | Strain at hoop fracture of the designed hoops |
| Columns | Shear (kN) | 2,216 | 4,418 | **0.50** | Storey 14, 128 | Design shear strength of the section and its hoops, IS 456:2000 §40 |
| Beams | Strain of the confined core (ratio of the strain limit) | 0.191 | 1 | **0.19** | Storey 18, 546 | Strain at hoop fracture of the designed hoops |
| Beams | Shear (kN) | 2,719 | 3,705 | **0.73** | Storey 13, 321 | Design shear strength of the section and its hoops, IS 456:2000 §40. Use the smaller effective depth when both faces are scheduled. |
| Beams | Shear with the torsion of the same moment (kN) | 2,813 | 3,705 | **0.76** | Storey 13, 287 | Equivalent shear V + 1.6 T/b, IS 456:2000 §41.3.1. The torsion counts up to the cracking torque, ACI 318-25 §22.7.3.2, p. 462 |
| Walls | Strain of the confined ends (ratio of the strain limit) | 0.25 | 1 | **0.25** | Storey 1, 9568 | Strain at hoop fracture of the designed hoops |
| Walls | Strain of the horizontal bars (strain) | 9.47e-05 | 0.00275 | **0.03** | Storey 6, 8204 | Yield strain of the bars. Deformation check of NBC 105:2025 §9.3.3.2, p. 48 |
| Walls | Strain of the diagonal concrete (strain) | 0.00197 | 0.0035 | **0.56** | Storey 1, 9562 | 0.0035, IS 456:2000 §38.1(b). Deformation check of NBC 105:2025 §9.3.3.2, p. 48 |
| Walls | Shear angle of the piers (ratio) | 0.000529 | 0.006 | **0.09** | Storey 2, Y12_Z4-8_X6-12 | 0.60%, FEMA 356 Table 6-19, p. 6-52, life safety. Deformation check of NBC 105:2025 §9.3.3.2, p. 48 |
| Walls | Shear of the whole wall against its expected strength (MPa on the net area) | 5.7 | 12.4 | **0.46** | Storey 6, Y12_Z20-24_X6-12 | PEER 2017/06 Eq. 4-2, p. 4-29, for walls with small bending strains |
| Walls | Shear of all walls of one direction (MPa on the net area) | 4.67 | 8.6 | **0.54** | Storey 6, All Y walls, plate alone | ACI 318-25 §A.11.3.2.1, p. 630, with ASCE 7-22 Eq. 16.4-1, p. 190. Project rule for the wall shear of nonlinear runs. The reinforced concrete alone or its steel plate alone, ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126, never both added |
| Walls | Shear of a single pier (MPa on the net area) | 5.7 | 8.6 | **0.66** | Storey 6, Y12_Z20-24_X6-12, plate alone | ACI 318-25 §A.11.3.2.1, p. 630, with ASCE 7-22 Eq. 16.4-1, p. 190. Project rule for the wall shear of nonlinear runs. The reinforced concrete alone or its steel plate alone, ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126, never both added |
| Walls | Vertical concrete strain at the wall ends (strain) | 0.00198 | 0.005 | **0.40** | Storey 1, 9562 | 0.005, ACI 318-25 §A.11.3.2.1(c), p. 630. Below it the shear strength of the rule holds |
| Walls | Vertical bar strain at the wall ends (strain) | 0.00182 | 0.01 | **0.18** | Storey 1, 6414 | 0.01, ACI 318-25 §A.11.3.2.1(d), p. 630. Below it the shear strength of the rule holds |
| Walls | Horizontal steel, minimum only for plated piers (mm²) | 188 | 628 | **0.30** | Storey 1, X6_Z0-2.5_X6-8 | NBC 105:2025 Annex A §5.2, p. 77. On plated piers this checks minimum detailing only where the separate plate screen holds. Transfer and RC resistance remain open |
| Steel plates | Shear in the plate itself (kN) | 3,834 | 13,414 | **0.29** | Storey 10, X6_Z36-38.5_X6-8 | 0.9 × 0.6 Fy of the plate area, ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126 |
| Coupling beams | Hinge rotation after yield (mrad) | 6.09 | 35 | **0.17** | Storey 4, 594 | Rotation at which strength loss starts, without the bending of the beam, Naish et al. 2013 Table 5 |
| Braces | Shortening after buckling (mm) | 15.6 | 50.3 | **0.31** | Storey 13, 1232 | ANSI/AISC 342-22 Table C3.4, p. 38, life safety. Deformation check of NBC 105:2025 §9.3.3.2, p. 48 |
| Braces | Extension after yield (mm) | 4.22 | 33.6 | **0.13** | Storey 13, 1233 | ANSI/AISC 342-22 Table C3.4, p. 39, life safety. Deformation check of NBC 105:2025 §9.3.3.2, p. 48 |

## Side values

These inform. Another check decides, as the last column says.

| Member | Check | Demand | Limit | Use | Where | Basis |
| --- | --- | --- | --- | --- | --- | --- |
| Columns | Axial compression with gravity (kN) | 37,595 | 30,420 | **1.24** | Storey 1, 220 | 0.40 fck Ag, IS 13920:2016 §7.1, p. 7, for factored design forces. The strain of the core decides |
| Walls | Shear of all walls of one direction, as if they had no plate (MPa on the net area) | 6.43 | 3.1 | **2.07** | Storey 2, All Y walls | ACI 318-25 §A.11.3.2.1, p. 630, with ASCE 7-22 Eq. 16.4-1, p. 190. Shows what the plate is needed for |
| Walls | Shear of a single pier, as if it had no plate (MPa on the net area) | 7.58 | 3.88 | **1.95** | Storey 2, Y12_Z4-8_X6-12 | ACI 318-25 §A.11.3.2.1, p. 630, with ASCE 7-22 Eq. 16.4-1, p. 190. Shows what the plate is needed for |
| Walls | Total demand on gross RC reference screen (MPa) | 9.47 | 4.16 | **2.28** | Storey 2, Y12_Z4-8_X6-12 | NBC 105:2025 Annex A §5.2, p. 77. A hypothetical solid RC wall takes the entire shear |
| Walls | Gross RC bar reference without plate (mm²) | 568 | 628 | **0.90** | Storey 17, X6_Z63.8-66.3_X16-18 | NBC 105:2025 Annex A §5.2, p. 77. Valid only below the solid RC stress ceiling |
| Steel plates | Axial force, bending and shear of the plate at the same time (share of the strength) | 1.2 | 1 | **1.20** | Storey 1, X6_Z0-2.5_X6-8 | 0.9 Fy, lowered by the shear stress (von Mises), M/Mp + (N/Np)². The plate bends with the wall, so the wall strains decide |
| Coupling beams | Shear (kN) | 5,101 | 5,101 | **1.00** | Storey 4, 594 | Shear at which the hinge yields. A yielded beam stays at it and the rotation decides |
| Braces | Way from the longest to the shortest state (mm) | 30.9 | 153 | **0.20** | Storey 13, 1232 | Expected fracture of hollow tubes, Ashwin Kumar and Sahoo 2018 Eq. 2 and 3, p. 359. Our braces are shorter than the tested ones, so this informs only. The model has no fracture |
| Braces | Tension (kN) | 8,566 | 8,376 | **1.02** | Storey 13, 1233 | Yield strength. The extension decides |
| Braces | Compression (kN) | 8,131 | 7,523 | **1.08** | Storey 13, 1229 | Buckling strength. The shortening decides |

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

[Complete recorder output](https://github.com/bikenshrestha2024/etabs-opensees-thesis/releases/download/depth650-records-20261227/trial1_M1_Loma-Prieta_XY_1.zip), 153 MB. It holds the forces, moments, torsion, strains and rotations of every beam, column, wall, coupling beam, brace, damper and steel plate over time. SHA-256 `76ccd2b98fa2be49f4ce9fd874aac0cbfee9e916c5fb182822e28569982b98e1`.

Model SHA-256 `7d8adb2504e20bf25dfaccdc2930923ffc5f970d82c0f12c99091880aace276d`.

## Sources

How each limit is found, with authors, pages and DOI: [member checks](../../../../../source/components/nonlinear_time_history/record_demands.py.md), [wall shear](../../../../../source/components/nonlinear_time_history/aci_wall_shear.py.md), [steel plates](../../../../../source/components/nonlinear_time_history/wall_steel_plates.py.md), [braces](../../../../../source/components/nonlinear_time_history/buckling_braces.py.md). How the seconds were chosen: [peak time intervals](../../../../../source/components/nonlinear_time_history/peak_window.py.md), after Chopra and Goel 2002, [doi:10.1002/eqe.144](https://doi.org/10.1002/eqe.144), and Lin and Chopra 2002, [doi:10.1002/eqe.179](https://doi.org/10.1002/eqe.179).
