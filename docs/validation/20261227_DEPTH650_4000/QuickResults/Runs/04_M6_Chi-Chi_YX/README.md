# M6, Chi-Chi YX, 34.875 to 38.875 s of the record

**Every deciding check is met.** The highest use is **0.78**: beams, shear with the torsion of the same moment.

This is a short sizing trial and no full record of NBC 105:2025 main code §9.3, printed pp. 45–48. It is a research result and no design approval.

Calculated: 34.875 to 38.875 s of the 89.99 s of the earthquake.

[Excel workbook](https://github.com/bikenshrestha2024/etabs-opensees-thesis/releases/download/depth650-records-20261227/04_M6_Chi-Chi_YX_Results_fdd6ca.xlsx), 7.5 MB · [Word report](https://github.com/bikenshrestha2024/etabs-opensees-thesis/releases/download/depth650-records-20261227/04_M6_Chi-Chi_YX_Results_dfac8c.docx), 3.3 MB

| Response | X | Y |
| --- | --- | --- |
| Top storey movement (mm) | 398.5 at 3.25 s | 673.5 at 2.59 s |
| Largest storey drift (%), limit 2.5, NBC 105:2025 §5.5.3, p. 37 | 0.69 | 0.81 |
| Largest base shear (kN) | 66,557 | 55,251 |

Accepted steps 1,661. Inherent damping 2.5 %. The times start at the first second of this run.

## Checks that decide

| Member | Check | Demand | Limit | Use | Where | Basis |
| --- | --- | --- | --- | --- | --- | --- |
| Storeys | Drift (ratio) | 0.00806 | 0.025 | **0.32** | Storey 15, Y | NBC 105:2025 §5.5.3, p. 37, 2.5% at ULS |
| Columns | Strain of the confined core (ratio of the strain limit) | 0.214 | 1 | **0.21** | Storey 1, 1055 | Strain at hoop fracture of the designed hoops |
| Columns | Shear (kN) | 2,337 | 4,897 | **0.48** | Storey 12, 130 | Design shear strength of the section and its hoops, IS 456:2000 §40 |
| Beams | Strain of the confined core (ratio of the strain limit) | 0.219 | 1 | **0.22** | Storey 10, 729 | Strain at hoop fracture of the designed hoops |
| Beams | Shear (kN) | 1,065 | 1,514 | **0.70** | Storey 4, 779 | Design shear strength of the section and its hoops, IS 456:2000 §40. Use the smaller effective depth when both faces are scheduled. |
| Beams | Shear with the torsion of the same moment (kN) | 1,185 | 1,514 | **0.78** | Storey 6, 795 | Equivalent shear V + 1.6 T/b, IS 456:2000 §41.3.1. The torsion counts up to the cracking torque, ACI 318-25 §22.7.3.2, p. 462 |
| Walls | Strain of the confined ends (ratio of the strain limit) | 0.275 | 1 | **0.28** | Storey 1, 8269 | Strain at hoop fracture of the designed hoops |
| Walls | Strain of the horizontal bars (strain) | 0.000141 | 0.00275 | **0.05** | Storey 2, 9560 | Yield strain of the bars. Deformation check of NBC 105:2025 §9.3.3.2, p. 48 |
| Walls | Strain of the diagonal concrete (strain) | 0.00222 | 0.0035 | **0.63** | Storey 1, 8263 | 0.0035, IS 456:2000 §38.1(b). Deformation check of NBC 105:2025 §9.3.3.2, p. 48 |
| Walls | Shear angle of the piers (ratio) | 0.000561 | 0.006 | **0.09** | Storey 2, X12_Z4-6.5_X10-14 | 0.60%, FEMA 356 Table 6-19, p. 6-52, life safety. Deformation check of NBC 105:2025 §9.3.3.2, p. 48 |
| Walls | Shear of the whole wall against its expected strength (MPa on the net area) | 5.53 | 12.4 | **0.45** | Storey 1, X6_Z0-2.5_X6-18 | PEER 2017/06 Eq. 4-2, p. 4-29, for walls with small bending strains |
| Walls | Shear of all walls of one direction (MPa on the net area) | 5.34 | 8.6 | **0.62** | Storey 2, All X walls, plate alone | ACI 318-25 §A.11.3.2.1, p. 630, with ASCE 7-22 Eq. 16.4-1, p. 190. Project rule for the wall shear of nonlinear runs. The reinforced concrete alone or its steel plate alone, ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126, never both added |
| Walls | Shear of a single pier (MPa on the net area) | 6.15 | 8.6 | **0.71** | Storey 1, X6_Z0-2.5_X10-14, plate alone | ACI 318-25 §A.11.3.2.1, p. 630, with ASCE 7-22 Eq. 16.4-1, p. 190. Project rule for the wall shear of nonlinear runs. The reinforced concrete alone or its steel plate alone, ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126, never both added |
| Walls | Vertical concrete strain at the wall ends (strain) | 0.00235 | 0.005 | **0.47** | Storey 1, 8262 | 0.005, ACI 318-25 §A.11.3.2.1(c), p. 630. Below it the shear strength of the rule holds |
| Walls | Vertical bar strain at the wall ends (strain) | 0.00243 | 0.01 | **0.24** | Storey 1, 8912 | 0.01, ACI 318-25 §A.11.3.2.1(d), p. 630. Below it the shear strength of the rule holds |
| Walls | Horizontal steel, minimum only for plated piers (mm²) | 150 | 402 | **0.37** | Storey 1, X6_Z0-2.5_X6-8 | NBC 105:2025 Annex A §5.2, p. 77. On plated piers this checks minimum detailing only where the separate plate screen holds. Transfer and RC resistance remain open |
| Steel plates | Shear in the plate itself (kN) | 10,338 | 26,827 | **0.39** | Storey 2, X12_Z4-6.5_X10-14 | 0.9 × 0.6 Fy of the plate area, ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126 |
| Coupling beams | Hinge rotation after yield (mrad) | 11.2 | 35 | **0.32** | Storey 4, 594 | Rotation at which strength loss starts, without the bending of the beam, Naish et al. 2013 Table 5 |
| Braces | Shortening after buckling (mm) | 6.96 | 34.9 | **0.20** | Storey 13, 1242 | ANSI/AISC 342-22 Table C3.4, p. 38, life safety. Deformation check of NBC 105:2025 §9.3.3.2, p. 48 |
| Braces | Extension after yield (mm) | 2.88 | 21.8 | **0.13** | Storey 13, 1243 | ANSI/AISC 342-22 Table C3.4, p. 39, life safety. Deformation check of NBC 105:2025 §9.3.3.2, p. 48 |
| Dampers | Force with the design margins (kN) | 2,284 | 3,000 | **0.76** | Storey 25, Y | Assumed rating |
| Dampers | Stroke with the design margins (mm) | 37.8 | 125 | **0.30** | Storey 25, Y | Assumed rating |

## Side values

These inform. Another check decides, as the last column says.

| Member | Check | Demand | Limit | Use | Where | Basis |
| --- | --- | --- | --- | --- | --- | --- |
| Columns | Axial compression with gravity (kN) | 43,226 | 30,420 | **1.42** | Storey 1, 1035 | 0.40 fck Ag, IS 13920:2016 §7.1, p. 7, for factored design forces. The strain of the core decides |
| Walls | Shear of all walls of one direction, as if they had no plate (MPa on the net area) | 5.34 | 3.1 | **1.72** | Storey 2, All X walls | ACI 318-25 §A.11.3.2.1, p. 630, with ASCE 7-22 Eq. 16.4-1, p. 190. Shows what the plate is needed for |
| Walls | Shear of a single pier, as if it had no plate (MPa on the net area) | 6.15 | 3.88 | **1.59** | Storey 1, X6_Z0-2.5_X10-14 | ACI 318-25 §A.11.3.2.1, p. 630, with ASCE 7-22 Eq. 16.4-1, p. 190. Shows what the plate is needed for |
| Walls | Total demand on gross RC reference screen (MPa) | 6.91 | 4.16 | **1.66** | Storey 1, X6_Z0-2.5_X6-18 | NBC 105:2025 Annex A §5.2, p. 77. A hypothetical solid RC wall takes the entire shear |
| Walls | Gross RC bar reference without plate (mm²) | 572 | 628 | **0.91** | Storey 25, X12_Z95.8-98.1_X10-14 | NBC 105:2025 Annex A §5.2, p. 77. Valid only below the solid RC stress ceiling |
| Steel plates | Axial force, bending and shear of the plate at the same time (share of the strength) | 1.78 | 1 | **1.78** | Storey 1, X12_Z0-2.5_X6-8 | 0.9 Fy, lowered by the shear stress (von Mises), M/Mp + (N/Np)². The plate bends with the wall, so the wall strains decide |
| Coupling beams | Shear (kN) | 5,101 | 5,101 | **1.00** | Storey 4, 594 | Shear at which the hinge yields. A yielded beam stays at it and the rotation decides |
| Braces | Way from the longest to the shortest state (mm) | 17.8 | 106 | **0.17** | Storey 13, 1242 | Expected fracture of hollow tubes, Ashwin Kumar and Sahoo 2018 Eq. 2 and 3, p. 359. Our braces are shorter than the tested ones, so this informs only. The model has no fracture |
| Braces | Tension (kN) | 8,370 | 8,376 | **1.00** | Storey 13, 1243 | Yield strength. The extension decides |
| Braces | Compression (kN) | 8,166 | 7,676 | **1.06** | Storey 13, 1290 | Buckling strength. The shortening decides |

## Fluid viscous dampers

Largest value of one damper in each group. [All dampers](Dampers.csv).

| Storey | Direction | Dampers | Force (kN) | Displacement (mm) | Velocity (m/s) | Energy taken (kJ) |
| --- | --- | --- | --- | --- | --- | --- |
| 13 | X | 8 | 1625 | 15.4 | 0.060 | 56 |
| 13 | Y | 12 | 1760 | 21.4 | 0.075 | 77 |
| 25 | X | 8 | 1638 | 13.8 | 0.077 | 40 |
| 25 | Y | 12 | 1789 | 17.8 | 0.082 | 50 |

## Figures

![Highest use of every check. 1.00 is the limit](01_Use.png)

*Highest use of every check. 1.00 is the limit.*

![Largest storey drift at the floor edges](02_Drift.png)

*Largest storey drift at the floor edges.*

![Movement of the top storey](03_Top_Movement.png)

*Movement of the top storey.*

![Largest storey shear by member group](04_Storey_Shear.png)

*Largest storey shear by member group.*

![Largest force and displacement of every damper](05_Damper_Peaks.png)

*Largest force and displacement of every damper.*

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

![Damper force, displacement and velocity](Damper_Loop.png)

*Damper force, displacement and velocity.*

![Energy balance](Energy.png)

*Energy balance.*

## Data

[Checks](Checks.csv) · [Use by storey](Use_By_Storey.csv) · [Values](Values.json) · [Storey response](Storeys.csv) · [Largest forces of every member type](Member_Peaks.csv) · [Steel plates](Steel_plates.csv) · [Concrete strengths](Concrete_strengths.csv) · [Section strengths](Section_strengths.csv)

[Complete recorder output](https://github.com/bikenshrestha2024/etabs-opensees-thesis/releases/download/depth650-records-20261227/window_04_M6.zip), 121 MB. It holds the forces, moments, torsion, strains and rotations of every beam, column, wall, coupling beam, brace, damper and steel plate over time. SHA-256 `817a1f240fb270d00194a5a47b6ab11dde14a1bfd312e20f702d95dc96786c62`.

Model SHA-256 `96df06ad3e3cd561bded46034b7b044849b87c7f648fe65c6f68f52b5e1c747b`.

## Sources

How each limit is found, with authors, pages and DOI: [member checks](../../../../../source/components/nonlinear_time_history/record_demands.py.md), [wall shear](../../../../../source/components/nonlinear_time_history/aci_wall_shear.py.md), [steel plates](../../../../../source/components/nonlinear_time_history/wall_steel_plates.py.md), [braces](../../../../../source/components/nonlinear_time_history/buckling_braces.py.md). How the seconds were chosen: [peak time intervals](../../../../../source/components/nonlinear_time_history/peak_window.py.md), after Chopra and Goel 2002, [doi:10.1002/eqe.144](https://doi.org/10.1002/eqe.144), and Lin and Chopra 2002, [doi:10.1002/eqe.179](https://doi.org/10.1002/eqe.179).
