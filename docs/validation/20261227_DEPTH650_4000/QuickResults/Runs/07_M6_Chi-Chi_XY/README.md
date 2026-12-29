# M6, Chi-Chi XY, 34.875 to 38.875 s of the record

**Every deciding check is met.** The highest use is **0.77**: dampers, force with the design margins.

This is a short sizing trial and no full record of NBC 105:2025 main code §9.3, printed pp. 45–48. It is a research result and no design approval.

Calculated: 34.875 to 38.875 s of the 89.99 s of the earthquake.

[Excel workbook](https://github.com/bikenshrestha2024/etabs-opensees-thesis/releases/download/depth650-records-20261227/07_M6_Chi-Chi_XY_Results_57098d.xlsx), 7.5 MB · [Word report](https://github.com/bikenshrestha2024/etabs-opensees-thesis/releases/download/depth650-records-20261227/07_M6_Chi-Chi_XY_Results_d4467c.docx), 3.4 MB

| Response | X | Y |
| --- | --- | --- |
| Top storey movement (mm) | 535.0 at 2.31 s | 509.0 at 3.38 s |
| Largest storey drift (%), limit 2.5, NBC 105:2025 §5.5.3, p. 37 | 0.86 | 0.69 |
| Largest base shear (kN) | 60,932 | 58,950 |

Accepted steps 1,669. Inherent damping 2.5 %. The times start at the first second of this run.

## Checks that decide

| Member | Check | Demand | Limit | Use | Where | Basis |
| --- | --- | --- | --- | --- | --- | --- |
| Storeys | Drift (ratio) | 0.00863 | 0.025 | **0.35** | Storey 8, X | NBC 105:2025 §5.5.3, p. 37, 2.5% at ULS |
| Columns | Strain of the confined core (ratio of the strain limit) | 0.159 | 1 | **0.16** | Storey 1, 1075 | Strain at hoop fracture of the designed hoops |
| Columns | Shear (kN) | 2,318 | 4,897 | **0.47** | Storey 12, 150 | Design shear strength of the section and its hoops, IS 456:2000 §40 |
| Beams | Strain of the confined core (ratio of the strain limit) | 0.261 | 1 | **0.26** | Storey 6, 798 | Strain at hoop fracture of the designed hoops |
| Beams | Shear (kN) | 1,084 | 1,514 | **0.72** | Storey 6, 799 | Design shear strength of the section and its hoops, IS 456:2000 §40. Use the smaller effective depth when both faces are scheduled. |
| Beams | Shear with the torsion of the same moment (kN) | 1,215 | 1,584 | **0.77** | Storey 7, 644 | Equivalent shear V + 1.6 T/b, IS 456:2000 §41.3.1. The torsion counts up to the cracking torque, ACI 318-25 §22.7.3.2, p. 462 |
| Walls | Strain of the confined ends (ratio of the strain limit) | 0.252 | 1 | **0.25** | Storey 1, 8928 | Strain at hoop fracture of the designed hoops |
| Walls | Strain of the horizontal bars (strain) | 9.65e-05 | 0.00275 | **0.04** | Storey 2, 8260 | Yield strain of the bars. Deformation check of NBC 105:2025 §9.3.3.2, p. 48 |
| Walls | Strain of the diagonal concrete (strain) | 0.00179 | 0.0035 | **0.51** | Storey 1, 9562 | 0.0035, IS 456:2000 §38.1(b). Deformation check of NBC 105:2025 §9.3.3.2, p. 48 |
| Walls | Shear angle of the piers (ratio) | 0.000515 | 0.006 | **0.09** | Storey 2, Y6_Z4-8_X6-12 | 0.60%, FEMA 356 Table 6-19, p. 6-52, life safety. Deformation check of NBC 105:2025 §9.3.3.2, p. 48 |
| Walls | Shear of the whole wall against its expected strength (MPa on the net area) | 6.16 | 12.4 | **0.50** | Storey 2, Y12_Z4-8_X6-12 | PEER 2017/06 Eq. 4-2, p. 4-29, for walls with small bending strains |
| Walls | Shear of all walls of one direction (MPa on the net area) | 4.94 | 8.6 | **0.57** | Storey 2, All X walls, plate alone | ACI 318-25 §A.11.3.2.1, p. 630, with ASCE 7-22 Eq. 16.4-1, p. 190. Project rule for the wall shear of nonlinear runs. The reinforced concrete alone or its steel plate alone, ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126, never both added |
| Walls | Shear of a single pier (MPa on the net area) | 6.16 | 8.6 | **0.72** | Storey 2, Y12_Z4-8_X6-12, plate alone | ACI 318-25 §A.11.3.2.1, p. 630, with ASCE 7-22 Eq. 16.4-1, p. 190. Project rule for the wall shear of nonlinear runs. The reinforced concrete alone or its steel plate alone, ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126, never both added |
| Walls | Vertical concrete strain at the wall ends (strain) | 0.0018 | 0.005 | **0.36** | Storey 1, 9562 | 0.005, ACI 318-25 §A.11.3.2.1(c), p. 630. Below it the shear strength of the rule holds |
| Walls | Vertical bar strain at the wall ends (strain) | 0.00182 | 0.01 | **0.18** | Storey 1, 6426 | 0.01, ACI 318-25 §A.11.3.2.1(d), p. 630. Below it the shear strength of the rule holds |
| Walls | Horizontal steel of the piers (mm²) | 150 | 402 | **0.37** | Storey 1, X6_Z0-2.5_X6-8 | NBC 105:2025 Annex A §5.2, p. 77. The least steel where the steel plate alone carries the shear, ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126 |
| Steel plates | Shear in the plate itself (kN) | 7,695 | 26,827 | **0.29** | Storey 1, X12_Z0-2.5_X10-14 | 0.9 × 0.6 Fy of the plate area, ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126 |
| Coupling beams | Hinge rotation after yield (mrad) | 13.3 | 35 | **0.38** | Storey 6, 469 | Rotation at which strength loss starts, without the bending of the beam, Naish et al. 2013 Table 5 |
| Braces | Shortening after buckling (mm) | 1.89 | 34.9 | **0.05** | Storey 13, 1245 | ANSI/AISC 342-22 Table C3.4, p. 38, life safety. Deformation check of NBC 105:2025 §9.3.3.2, p. 48 |
| Braces | Extension after yield (mm) | 1.48 | 21.8 | **0.07** | Storey 13, 1244 | ANSI/AISC 342-22 Table C3.4, p. 39, life safety. Deformation check of NBC 105:2025 §9.3.3.2, p. 48 |
| Dampers | Force with the design margins (kN) | 2,315 | 3,000 | **0.77** | Storey 25, Y | Assumed rating |
| Dampers | Stroke with the design margins (mm) | 32.2 | 125 | **0.26** | Storey 25, Y | Assumed rating |

## Side values

These inform. Another check decides, as the last column says.

| Member | Check | Demand | Limit | Use | Where | Basis |
| --- | --- | --- | --- | --- | --- | --- |
| Columns | Axial compression with gravity (kN) | 40,399 | 30,420 | **1.33** | Storey 1, 985 | 0.40 fck Ag, IS 13920:2016 §7.1, p. 7, for factored design forces. The strain of the core decides |
| Walls | Shear of all walls of one direction, as if they had no plate (MPa on the net area) | 4.94 | 3.1 | **1.59** | Storey 2, All X walls | ACI 318-25 §A.11.3.2.1, p. 630, with ASCE 7-22 Eq. 16.4-1, p. 190. Shows what the plate is needed for |
| Walls | Shear of a single pier, as if it had no plate (MPa on the net area) | 6.16 | 3.88 | **1.59** | Storey 2, Y12_Z4-8_X6-12 | ACI 318-25 §A.11.3.2.1, p. 630, with ASCE 7-22 Eq. 16.4-1, p. 190. Shows what the plate is needed for |
| Walls | Shear stress against the design limit, as a screen (MPa) | 7.7 | 4.16 | **1.85** | Storey 2, Y12_Z4-8_X6-12 | NBC 105:2025 Annex A §5.2, p. 77, 0.62√fck. A rule for the factored design shear |
| Walls | Horizontal steel of the piers, as if they had no plate (mm²) | 1,209 | 628 | **1.92** | Storey 2, X12_Z4-6.5_X10-14 | NBC 105:2025 Annex A §5.2, p. 77, also above its stress limit. Shows what the plate is needed for |
| Steel plates | Axial force, bending and shear of the plate at the same time (share of the strength) | 1.58 | 1 | **1.58** | Storey 1, X6_Z0-2.5_X6-8 | 0.9 Fy, lowered by the shear stress (von Mises), M/Mp + (N/Np)². The plate bends with the wall, so the wall strains decide |
| Coupling beams | Shear (kN) | 5,101 | 5,101 | **1.00** | Storey 7, 468 | Shear at which the hinge yields. A yielded beam stays at it and the rotation decides |
| Braces | Way from the longest to the shortest state (mm) | 12.7 | 110 | **0.12** | Storey 13, 1300 | Expected fracture of hollow tubes, Ashwin Kumar and Sahoo 2018 Eq. 2 and 3, p. 359. Our braces are shorter than the tested ones, so this informs only. The model has no fracture |
| Braces | Tension (kN) | 7,961 | 8,376 | **0.95** | Storey 13, 1244 | Yield strength. The extension decides |
| Braces | Compression (kN) | 7,999 | 7,676 | **1.04** | Storey 13, 1245 | Buckling strength. The shortening decides |

## Fluid viscous dampers

Largest value of one damper in each group. [All dampers](Dampers.csv).

| Storey | Direction | Dampers | Force (kN) | Displacement (mm) | Velocity (m/s) | Energy taken (kJ) |
| --- | --- | --- | --- | --- | --- | --- |
| 13 | X | 8 | 1644 | 16.1 | 0.060 | 91 |
| 13 | Y | 12 | 1412 | 17.1 | 0.051 | 58 |
| 25 | X | 8 | 1614 | 12.8 | 0.067 | 52 |
| 25 | Y | 12 | 1813 | 15.7 | 0.088 | 51 |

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

[Complete recorder output](https://github.com/bikenshrestha2024/etabs-opensees-thesis/releases/download/depth650-records-20261227/window_07_M6.zip), 121 MB. It holds the forces, moments, torsion, strains and rotations of every beam, column, wall, coupling beam, brace, damper and steel plate over time. SHA-256 `248d4ff178560f89813d91a07a50787913f068e561111a34c3569432b94f71eb`.

Model SHA-256 `96df06ad3e3cd561bded46034b7b044849b87c7f648fe65c6f68f52b5e1c747b`.

## Sources

How each limit is found, with authors, pages and DOI: [member checks](../../../../../source/components/nonlinear_time_history/record_demands.py.md), [wall shear](../../../../../source/components/nonlinear_time_history/aci_wall_shear.py.md), [steel plates](../../../../../source/components/nonlinear_time_history/wall_steel_plates.py.md), [braces](../../../../../source/components/nonlinear_time_history/buckling_braces.py.md). How the seconds were chosen: [peak time intervals](../../../../../source/components/nonlinear_time_history/peak_window.py.md), after Chopra and Goel 2002, [doi:10.1002/eqe.144](https://doi.org/10.1002/eqe.144), and Lin and Chopra 2002, [doi:10.1002/eqe.179](https://doi.org/10.1002/eqe.179).
