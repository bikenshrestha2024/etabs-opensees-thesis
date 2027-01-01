# M5, Chi-Chi YX, 34.875 to 38.875 s of the record

**Every deciding check is met.** The highest use is **0.80**: shear walls, shear of one pier, plate alone, with safety factors.

This is a short sizing trial and no full record of NBC 105:2025 main code §9.3, printed pp. 45–48. It is a research result and no design approval.

Calculated: 34.875 to 38.875 s of the 89.99 s of the earthquake.

[Excel workbook](https://github.com/bikenshrestha2024/etabs-opensees-thesis/releases/download/depth650-records-20261227/Final_006_M5_Chi-Chi_YX_Results_91ec85.xlsx), 7.2 MB · [Word report](https://github.com/bikenshrestha2024/etabs-opensees-thesis/releases/download/depth650-records-20261227/Final_006_M5_Chi-Chi_YX_Results_cef2a7.docx), 3.1 MB

| Response | X | Y |
| --- | --- | --- |
| Top storey movement (mm) | 335.8 at 3.19 s | 681.1 at 2.47 s |
| Largest storey drift (%), limit 2.5, NBC 105:2025 §5.5.3, p. 37 | 0.65 | 0.86 |
| Largest base shear (kN) | 69,815 | 58,640 |

Accepted steps 1,658. Inherent damping 2.5 %. The times start at the first second of this run.

## Checks that decide

| Member | Check | Demand | Limit | Use | Where | Basis |
| --- | --- | --- | --- | --- | --- | --- |
| Storeys | Drift (ratio) | 0.0086 | 0.025 | **0.34** | Storey 16, Y | NBC 105:2025 §5.5.3, p. 37, 2.5% at ULS |
| Columns | Strain of the confined core (ratio of the strain limit) | 0.148 | 1 | **0.15** | Storey 1, 220 | Strain at hoop fracture of the designed hoops |
| Columns | Shear against the real strength of the hoops (kN) | 2,267 | 5,456 | **0.42** | Storey 14, 208 | Hoops at their yield strength, ACI 318-25 §A.11.3.2, p. 630, without safety factors. The concrete does not count, §18.7.6.2.1, p. 340. Project rule: factors of nonlinear runs use real strengths |
| Beams | Strain of the confined core (ratio of the strain limit) | 0.267 | 1 | **0.27** | Storey 13, 321 | Strain at hoop fracture of the designed hoops |
| Beams | Shear and torsion against the real strength of the hoops (kN) | 1,091 | 1,709 | **0.64** | Storey 5, 803 | Hoops at their yield strength, ACI 318-25 §A.11.3.2, p. 630, without safety factors. The concrete of a yielding end does not count, §18.6.5.2, p. 333. Project rule: factors of nonlinear runs use real strengths |
| Walls | Strain of the confined ends (ratio of the strain limit) | 0.224 | 1 | **0.22** | Storey 1, 6480 | Strain at hoop fracture of the designed hoops |
| Walls | Strain of the horizontal bars (strain) | 0.000103 | 0.00275 | **0.04** | Storey 7, 7854 | Yield strain of the bars. Deformation check of NBC 105:2025 §9.3.3.2, p. 48 |
| Walls | Strain of the diagonal concrete (strain) | 0.00176 | 0.0035 | **0.50** | Storey 1, 8262 | 0.0035, IS 456:2000 §38.1(b). Deformation check of NBC 105:2025 §9.3.3.2, p. 48 |
| Walls | Shear angle of the piers (ratio) | 0.000564 | 0.006 | **0.09** | Storey 13, Y12_Z48-51.8_X6-12 | 0.60%, FEMA 356 Table 6-19, p. 6-52, life safety. Deformation check of NBC 105:2025 §9.3.3.2, p. 48 |
| Walls | Shear of the whole wall against its expected strength (MPa on the net area) | 6.88 | 12.4 | **0.55** | Storey 13, Y12_Z48-51.8_X6-12 | PEER 2017/06 Eq. 4-2, p. 4-29, for walls with small bending strains |
| Walls | Shear of all walls of one direction (MPa on the net area) | 5.02 | 8.6 | **0.58** | Storey 13, All Y walls, plate alone | ACI 318-25 §A.11.3.2.1, p. 630, with ASCE 7-22 Eq. 16.4-1, p. 190. Project rule for the wall shear of nonlinear runs. The reinforced concrete alone or its steel plate alone, ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126, never both added |
| Walls | Shear of a single pier (MPa on the net area) | 6.88 | 8.6 | **0.80** | Storey 13, Y12_Z48-51.8_X6-12, plate alone | ACI 318-25 §A.11.3.2.1, p. 630, with ASCE 7-22 Eq. 16.4-1, p. 190. Project rule for the wall shear of nonlinear runs. The reinforced concrete alone or its steel plate alone, ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126, never both added |
| Walls | Vertical concrete strain at the wall ends (strain) | 0.00189 | 0.005 | **0.38** | Storey 1, 8262 | 0.005, ACI 318-25 §A.11.3.2.1(c), p. 630. Below it the shear strength of the rule holds |
| Walls | Vertical bar strain at the wall ends (strain) | 0.00176 | 0.01 | **0.18** | Storey 1, 8912 | 0.01, ACI 318-25 §A.11.3.2.1(d), p. 630. Below it the shear strength of the rule holds |
| Walls | Horizontal steel, minimum only for plated piers (mm²) | 188 | 628 | **0.30** | Storey 6, X6_Z20-22.5_X6-8 | NBC 105:2025 Annex A §5.2, p. 77. On plated piers this checks minimum detailing only where the separate plate screen holds. Transfer and RC resistance remain open |
| Steel plates | Shear in the plate itself (kN) | 3,990 | 13,414 | **0.30** | Storey 7, X6_Z24-26.5_X6-8 | 0.9 × 0.6 Fy of the plate area, ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126 |
| Steel plates | Vertical strain of the plate (strain) | 0.00186 | 0.005 | **0.37** | Storey 1, X6_Z0-2.5_X10-14 | 0.005 in compression and 0.01 in tension, the limits of the wall around it, ACI 318-25 §A.11.3.2.1(c)-(d), p. 630. The steel yields at 0.0017 and does not fail there |
| Coupling beams | Hinge rotation after yield (mrad) | 10.9 | 35 | **0.31** | Storey 4, 594 | Rotation at which strength loss starts, without the bending of the beam, Naish et al. 2013 Table 5 |
| Braces | Shortening after buckling (mm) | 10.2 | 50.3 | **0.20** | Storey 13, 1236 | ANSI/AISC 342-22 Table C3.4, p. 38, life safety. Deformation check of NBC 105:2025 §9.3.3.2, p. 48 |
| Braces | Extension after yield (mm) | 1.13 | 33.6 | **0.03** | Storey 13, 1237 | ANSI/AISC 342-22 Table C3.4, p. 39, life safety. Deformation check of NBC 105:2025 §9.3.3.2, p. 48 |

## Side values

These inform. Another check decides, as the last column says.

| Member | Check | Demand | Limit | Use | Where | Basis |
| --- | --- | --- | --- | --- | --- | --- |
| Columns | Shear (kN) | 2,267 | 4,418 | **0.51** | Storey 14, 208 | Design shear strength of the section and its hoops, IS 456:2000 §40. A reference for the linear design. The real strength of the hoops decides |
| Columns | Axial compression with gravity (kN) | 44,688 | 30,420 | **1.47** | Storey 1, 1035 | 0.40 fck Ag, IS 13920:2016 §7.1, p. 7, for factored design forces. The strain of the core decides |
| Beams | Shear (kN) | 3,227 | 4,106 | **0.79** | Storey 13, 321 | Design shear strength of the section and its hoops, IS 456:2000 §40. Use the smaller effective depth when both faces are scheduled. A reference for the linear design. The real strength of the hoops decides |
| Beams | Shear with the torsion of the same moment (kN) | 3,388 | 4,106 | **0.83** | Storey 13, 321 | Equivalent shear V + 1.6 T/b, IS 456:2000 §41.3.1. The torsion counts up to the cracking torque, ACI 318-25 §22.7.3.2, p. 462. A reference for the linear design. The real strength of the hoops decides |
| Walls | Shear of all walls of one direction, as if they had no plate (MPa on the net area) | 5.6 | 3.1 | **1.80** | Storey 2, All X walls | ACI 318-25 §A.11.3.2.1, p. 630, with ASCE 7-22 Eq. 16.4-1, p. 190. Shows what the plate is needed for |
| Walls | Shear of a single pier, as if it had no plate (MPa on the net area) | 6.88 | 3.88 | **1.77** | Storey 13, Y12_Z48-51.8_X6-12 | ACI 318-25 §A.11.3.2.1, p. 630, with ASCE 7-22 Eq. 16.4-1, p. 190. Shows what the plate is needed for |
| Walls | Residual shear in RC and jamb links (MPa on the net area) | 5.18 | 7.47 | **0.69** | Storey 3, X6_Z8-10.5_X16-18 | Expected strength 1.5 (2 √f'ce + ρ fy), ACI 318-25 §A.11.3.2.1.1, p. 630, without safety factors. Sampled total minus simultaneous plate shear includes any jamb links. Use separate signed RC cuts for RC alone. |
| Walls | Total demand on gross RC reference screen (MPa) | 8.6 | 4.16 | **2.07** | Storey 13, Y12_Z48-51.8_X6-12 | NBC 105:2025 Annex A §5.2, p. 77. A hypothetical solid RC wall takes the entire shear |
| Walls | Gross RC bar reference without plate (mm²) | 533 | 628 | **0.85** | Storey 10, X6_Z36-38.5_X16-18 | NBC 105:2025 Annex A §5.2, p. 77. Valid only below the solid RC stress ceiling |
| Steel plates | Axial force, bending and shear of the plate at the same time (share of the real yield strength) | 0.943 | 1 | **0.94** | Storey 1, X12_Z0-2.5_X6-8 | 1.1 Fy without a safety factor, ANSI/AISC 341-22 Table A3.2, p. 9.1-6, lowered by the shear stress (von Mises), M/Mp + (N/Np)². At 1 the plate yields. The strain decides |
| Coupling beams | Shear (kN) | 5,185 | 5,185 | **1.00** | Storey 5, 593 | Shear at which the hinge yields. A yielded beam stays at it and the rotation decides |
| Braces | Way from the longest to the shortest state (mm) | 25 | 153 | **0.16** | Storey 13, 1236 | Expected fracture of hollow tubes, Ashwin Kumar and Sahoo 2018 Eq. 2 and 3, p. 359. Our braces are shorter than the tested ones, so this informs only. The model has no fracture |
| Braces | Tension (kN) | 8,521 | 8,376 | **1.02** | Storey 13, 1237 | Yield strength. The extension decides |
| Braces | Compression (kN) | 8,171 | 7,523 | **1.09** | Storey 25, 1328 | Buckling strength. The shortening decides |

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

[Complete recorder output](https://github.com/bikenshrestha2024/etabs-opensees-thesis/releases/download/depth650-records-20261227/final_M5_Chi-Chi_YX_1.zip), 119 MB. It holds the forces, moments, torsion, strains and rotations of every beam, column, wall, coupling beam, brace, damper and steel plate over time. SHA-256 `3e8089e339e8f2696e851ece08d0a0b61cf94709aa05a314afee3bc7e1652eac`.

Model SHA-256 `8967c29df2dce73d55afbcec56aca5eaf8b9c8bffc4fc3afa9b2d1940fc42ea6`.

## Sources

How each limit is found, with authors, pages and DOI: [member checks](../../../../../source/components/nonlinear_time_history/record_demands.py.md), [wall shear](../../../../../source/components/nonlinear_time_history/aci_wall_shear.py.md), [steel plates](../../../../../source/components/nonlinear_time_history/wall_steel_plates.py.md), [braces](../../../../../source/components/nonlinear_time_history/buckling_braces.py.md). How the seconds were chosen: [peak time intervals](../../../../../source/components/nonlinear_time_history/peak_window.py.md), after Chopra and Goel 2002, [doi:10.1002/eqe.144](https://doi.org/10.1002/eqe.144), and Lin and Chopra 2002, [doi:10.1002/eqe.179](https://doi.org/10.1002/eqe.179).
