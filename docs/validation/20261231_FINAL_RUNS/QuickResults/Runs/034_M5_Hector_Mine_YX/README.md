# M5, Hector Mine YX, 5.43 to 15.43 s of the record

**Every deciding check is met.** The highest use is **0.67**: shear walls, residual shear in RC and jamb links over the RC reference.

This is a short sizing trial and no full record of NBC 105:2025 main code §9.3, printed pp. 45–48. It is a research result and no design approval.

Calculated: 5.43 to 15.43 s of the 45.29 s of the earthquake.

[Excel workbook](https://github.com/bikenshrestha2024/etabs-opensees-thesis/releases/download/depth650-records-20261227/Final_034_M5_Hector_Mine_YX_Results_82f560.xlsx), 8.1 MB · [Word report](https://github.com/bikenshrestha2024/etabs-opensees-thesis/releases/download/depth650-records-20261227/Final_034_M5_Hector_Mine_YX_Results_97def5.docx), 3.8 MB

| Response | X | Y |
| --- | --- | --- |
| Top storey movement (mm) | 341.0 at 1.55 s | 391.7 at 3.07 s |
| Largest storey drift (%), limit 2.5, NBC 105:2025 §5.5.3, p. 37 | 0.56 | 0.56 |
| Largest base shear (kN) | 69,148 | 57,869 |

Accepted steps 4,343. Inherent damping 2.5 %. The times start at the first second of this run.

## Checks that decide

| Member | Check | Demand | Limit | Use | Where | Basis |
| --- | --- | --- | --- | --- | --- | --- |
| Storeys | Drift (ratio) | 0.00559 | 0.025 | **0.22** | Storey 5, X | NBC 105:2025 §5.5.3, p. 37, 2.5% at ULS |
| Columns | Strain of the confined core (ratio of the strain limit) | 0.146 | 1 | **0.15** | Storey 1, 960 | Strain at hoop fracture of the designed hoops |
| Columns | Shear against the real strength of the hoops (kN) | 1,985 | 5,399 | **0.37** | Storey 14, 28 | Hoops at their yield strength, ACI 318-25 §A.11.3.2, p. 630, without safety factors. The concrete does not count, §18.7.6.2.1, p. 340. Project rule: factors of nonlinear runs use real strengths |
| Beams | Strain of the confined core (ratio of the strain limit) | 0.225 | 1 | **0.22** | Storey 8, 735 | Strain at hoop fracture of the designed hoops |
| Beams | Shear and torsion against the real strength of the hoops (kN) | 790 | 1,386 | **0.57** | Storey 17, 539 | Hoops at their yield strength, ACI 318-25 §A.11.3.2, p. 630, without safety factors. The concrete of a yielding end does not count, §18.6.5.2, p. 333. Project rule: factors of nonlinear runs use real strengths |
| Walls | Strain of the confined ends (ratio of the strain limit) | 0.214 | 1 | **0.21** | Storey 1, 8922 | Strain at hoop fracture of the designed hoops |
| Walls | Strain of the horizontal bars (strain) | 6.64e-05 | 0.00275 | **0.02** | Storey 2, 8598 | Yield strain of the bars. Deformation check of NBC 105:2025 §9.3.3.2, p. 48 |
| Walls | Strain of the diagonal concrete (strain) | 0.0017 | 0.0035 | **0.49** | Storey 1, 8912 | 0.0035, IS 456:2000 §38.1(b). Deformation check of NBC 105:2025 §9.3.3.2, p. 48 |
| Walls | Shear angle of the piers (ratio) | 0.000374 | 0.006 | **0.06** | Storey 25, Y12_Z95.8-99.6_X6-12 | 0.60%, FEMA 356 Table 6-19, p. 6-52, life safety. Deformation check of NBC 105:2025 §9.3.3.2, p. 48 |
| Walls | Shear of the whole wall against its expected strength (MPa on the net area) | 5.25 | 12.4 | **0.42** | Storey 25, Y12_Z95.8-99.6_X6-12 | PEER 2017/06 Eq. 4-2, p. 4-29, for walls with small bending strains |
| Walls | Shear of all walls of one direction (MPa on the net area) | 4.28 | 8.6 | **0.50** | Storey 6, All X walls, plate alone | ACI 318-25 §A.11.3.2.1, p. 630, with ASCE 7-22 Eq. 16.4-1, p. 190. Project rule for the wall shear of nonlinear runs. The reinforced concrete alone or its steel plate alone, ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126, never both added |
| Walls | Shear of a single pier (MPa on the net area) | 5.25 | 8.6 | **0.61** | Storey 25, Y12_Z95.8-99.6_X6-12, plate alone | ACI 318-25 §A.11.3.2.1, p. 630, with ASCE 7-22 Eq. 16.4-1, p. 190. Project rule for the wall shear of nonlinear runs. The reinforced concrete alone or its steel plate alone, ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126, never both added |
| Walls | Vertical concrete strain at the wall ends (strain) | 0.00175 | 0.005 | **0.35** | Storey 1, 8262 | 0.005, ACI 318-25 §A.11.3.2.1(c), p. 630. Below it the shear strength of the rule holds |
| Walls | Vertical bar strain at the wall ends (strain) | 0.00175 | 0.01 | **0.18** | Storey 1, 8912 | 0.01, ACI 318-25 §A.11.3.2.1(d), p. 630. Below it the shear strength of the rule holds |
| Walls | Horizontal steel, minimum only for plated piers (mm²) | 188 | 628 | **0.30** | Storey 6, X6_Z20-22.5_X6-8 | NBC 105:2025 Annex A §5.2, p. 77. On plated piers this checks minimum detailing only where the separate plate screen holds. Transfer and RC resistance remain open |
| Steel plates | Shear in the plate itself (kN) | 9,997 | 40,986 | **0.24** | Storey 2, X6_Z4-6.5_X10-14 | 0.9 × 0.6 Fy of the plate area, ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126 |
| Steel plates | Vertical strain of the plate (strain) | 0.00173 | 0.005 | **0.35** | Storey 1, X6_Z0-2.5_X10-14 | 0.005 in compression and 0.01 in tension, the limits of the wall around it, ACI 318-25 §A.11.3.2.1(c)-(d), p. 630. The steel yields at 0.0017 and does not fail there |
| Coupling beams | Hinge rotation after yield (mrad) | 8.62 | 35 | **0.25** | Storey 4, 844 | Rotation at which strength loss starts, without the bending of the beam, Naish et al. 2013 Table 5 |
| Braces | Shortening after buckling (mm) | 1.49 | 50.3 | **0.03** | Storey 13, 1226 | ANSI/AISC 342-22 Table C3.4, p. 38, life safety. Deformation check of NBC 105:2025 §9.3.3.2, p. 48 |
| Braces | Extension after yield (mm) | 0 | 33.6 | **0.00** | Storey 25, 1308 | ANSI/AISC 342-22 Table C3.4, p. 39, life safety. Deformation check of NBC 105:2025 §9.3.3.2, p. 48 |

## Side values

These inform. Another check decides, as the last column says.

| Member | Check | Demand | Limit | Use | Where | Basis |
| --- | --- | --- | --- | --- | --- | --- |
| Columns | Shear (kN) | 1,985 | 4,376 | **0.45** | Storey 14, 28 | Design shear strength of the section and its hoops, IS 456:2000 §40. A reference for the linear design. The real strength of the hoops decides |
| Columns | Axial compression with gravity (kN) | 38,052 | 30,420 | **1.25** | Storey 1, 1035 | 0.40 fck Ag, IS 13920:2016 §7.1, p. 7, for factored design forces. The strain of the core decides |
| Beams | Shear (kN) | 1,115 | 1,759 | **0.63** | Storey 8, 731 | Design shear strength of the section and its hoops, IS 456:2000 §40. Use the smaller effective depth when both faces are scheduled. A reference for the linear design. The real strength of the hoops decides |
| Beams | Shear with the torsion of the same moment (kN) | 790 | 1,211 | **0.65** | Storey 17, 539 | Equivalent shear V + 1.6 T/b, IS 456:2000 §41.3.1. The torsion counts up to the cracking torque, ACI 318-25 §22.7.3.2, p. 462. A reference for the linear design. The real strength of the hoops decides |
| Walls | Shear of all walls of one direction, as if they had no plate (MPa on the net area) | 5.52 | 3.1 | **1.78** | Storey 2, All X walls | ACI 318-25 §A.11.3.2.1, p. 630, with ASCE 7-22 Eq. 16.4-1, p. 190. Shows what the plate is needed for |
| Walls | Shear of a single pier, as if it had no plate (MPa on the net area) | 6.01 | 3.88 | **1.55** | Storey 2, X6_Z4-6.5_X10-14 | ACI 318-25 §A.11.3.2.1, p. 630, with ASCE 7-22 Eq. 16.4-1, p. 190. Shows what the plate is needed for |
| Walls | Residual shear in RC and jamb links (MPa on the net area) | 5.01 | 7.47 | **0.67** | Storey 5, X6_Z16-18.5_X6-8 | Expected strength 1.5 (2 √f'ce + ρ fy), ACI 318-25 §A.11.3.2.1.1, p. 630, without safety factors. Sampled total minus simultaneous plate shear includes any jamb links. Use separate signed RC cuts for RC alone. |
| Walls | Total demand on gross RC reference screen (MPa) | 7.13 | 4.16 | **1.71** | Storey 2, Y12_Z4-8_X6-12 | NBC 105:2025 Annex A §5.2, p. 77. A hypothetical solid RC wall takes the entire shear |
| Walls | Gross RC bar reference without plate (mm²) | 546 | 628 | **0.87** | Storey 11, Y12_Z40-44_X6-12 | NBC 105:2025 Annex A §5.2, p. 77. Valid only below the solid RC stress ceiling |
| Steel plates | Axial force, bending and shear of the plate at the same time (share of the real yield strength) | 0.854 | 1 | **0.85** | Storey 1, X6_Z0-2.5_X16-18 | 1.1 Fy without a safety factor, ANSI/AISC 341-22 Table A3.2, p. 9.1-6, lowered by the shear stress (von Mises), M/Mp + (N/Np)². At 1 the plate yields. The strain decides |
| Coupling beams | Shear (kN) | 5,185 | 5,185 | **1.00** | Storey 4, 844 | Shear at which the hinge yields. A yielded beam stays at it and the rotation decides |
| Braces | Way from the longest to the shortest state (mm) | 16.9 | 153 | **0.11** | Storey 13, 1226 | Expected fracture of hollow tubes, Ashwin Kumar and Sahoo 2018 Eq. 2 and 3, p. 359. Our braces are shorter than the tested ones, so this informs only. The model has no fracture |
| Braces | Tension (kN) | 7,798 | 8,376 | **0.93** | Storey 13, 1227 | Yield strength. The extension decides |
| Braces | Compression (kN) | 8,179 | 7,523 | **1.09** | Storey 13, 931 | Buckling strength. The shortening decides |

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

[Complete recorder output](https://github.com/bikenshrestha2024/etabs-opensees-thesis/releases/download/depth650-records-20261227/final_M5_Hector-Mine_YX_1.zip), 275 MB. It holds the forces, moments, torsion, strains and rotations of every beam, column, wall, coupling beam, brace, damper and steel plate over time. SHA-256 `bc7492941a4a9d090346e7e5641d9dec7e25c8620afdf783bde17d22cebdfd5d`.

Model SHA-256 `8967c29df2dce73d55afbcec56aca5eaf8b9c8bffc4fc3afa9b2d1940fc42ea6`.

## Sources

How each limit is found, with authors, pages and DOI: [member checks](../../../../../source/components/nonlinear_time_history/record_demands.py.md), [wall shear](../../../../../source/components/nonlinear_time_history/aci_wall_shear.py.md), [steel plates](../../../../../source/components/nonlinear_time_history/wall_steel_plates.py.md), [braces](../../../../../source/components/nonlinear_time_history/buckling_braces.py.md). How the seconds were chosen: [peak time intervals](../../../../../source/components/nonlinear_time_history/peak_window.py.md), after Chopra and Goel 2002, [doi:10.1002/eqe.144](https://doi.org/10.1002/eqe.144), and Lin and Chopra 2002, [doi:10.1002/eqe.179](https://doi.org/10.1002/eqe.179).
