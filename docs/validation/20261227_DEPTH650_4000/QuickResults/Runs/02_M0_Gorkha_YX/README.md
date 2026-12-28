# M0, Gorkha YX, 42.38 to 48.38 s of the record

**Every deciding check is met.** The highest use is **0.73**: beams, shear with the torsion of the same moment.

This is a short sizing trial and no full record of NBC 105:2025 main code §9.3, printed pp. 45–48. It is a research result and no design approval.

Calculated: 42.38 to 48.38 s of the 322.94 s of the earthquake.

[Excel workbook](https://github.com/bikenshrestha2024/etabs-opensees-thesis/releases/download/depth650-records-20261227/02_M0_Gorkha_YX_Results_11e05e.xlsx), 6.8 MB · [Word report](https://github.com/bikenshrestha2024/etabs-opensees-thesis/releases/download/depth650-records-20261227/02_M0_Gorkha_YX_Results_eef4ac.docx), 3.0 MB

**Remark.** This run saved 3 of the 6 forces of the steel plates (in-plane shear, axial force and moment). It is repeated after all other runs, so that all six plate forces are on record. Its other results stay valid.

| Response | X | Y |
| --- | --- | --- |
| Top storey movement (mm) | 521.6 at 4.65 s | 395.8 at 3.85 s |
| Largest storey drift (%), limit 2.5, NBC 105:2025 §5.5.3, p. 37 | 0.84 | 0.55 |
| Largest base shear (kN) | 66,145 | 52,634 |

Accepted steps 2,467. Inherent damping 2.5 %. The times start at the first second of this run.

## Checks that decide

| Member | Check | Demand | Limit | Use | Where | Basis |
| --- | --- | --- | --- | --- | --- | --- |
| Storeys | Drift (ratio) | 0.00841 | 0.025 | **0.34** | Storey 7, X | NBC 105:2025 §5.5.3, p. 37, 2.5% at ULS |
| Columns | Strain of the confined core (ratio of the strain limit) | 0.178 | 1 | **0.18** | Storey 1, 1170 | Strain at hoop fracture of the designed hoops |
| Columns | Shear (kN) | 3,010 | 4,947 | **0.61** | Storey 13, 29 | Design shear strength of the section and its hoops, IS 456:2000 §40 |
| Beams | Strain of the confined core (ratio of the strain limit) | 0.245 | 1 | **0.24** | Storey 6, 798 | Strain at hoop fracture of the designed hoops |
| Beams | Shear (kN) | 1,066 | 1,514 | **0.70** | Storey 4, 782 | Design shear strength of the section and its hoops, IS 456:2000 §40. Use the smaller effective depth when both faces are scheduled. |
| Beams | Shear with the torsion of the same moment (kN) | 1,007 | 1,382 | **0.73** | Storey 18, 544 | Equivalent shear V + 1.6 T/b, IS 456:2000 §41.3.1. The torsion counts up to the cracking torque, ACI 318-25 §22.7.3.2, p. 462 |
| Walls | Strain of the confined ends (ratio of the strain limit) | 0.264 | 1 | **0.26** | Storey 1, 8922 | Strain at hoop fracture of the designed hoops |
| Walls | Strain of the horizontal bars (strain) | 0.000136 | 0.00275 | **0.05** | Storey 2, 8598 | Yield strain of the bars. Deformation check of NBC 105:2025 §9.3.3.2, p. 48 |
| Walls | Strain of the diagonal concrete (strain) | 0.00186 | 0.0035 | **0.53** | Storey 1, 8912 | 0.0035, IS 456:2000 §38.1(b). Deformation check of NBC 105:2025 §9.3.3.2, p. 48 |
| Walls | Shear angle of the piers (ratio) | 0.000558 | 0.006 | **0.09** | Storey 2, X6_Z4-6.5_X10-14 | 0.60%, FEMA 356 Table 6-19, p. 6-52, life safety. Deformation check of NBC 105:2025 §9.3.3.2, p. 48 |
| Walls | Shear of the whole wall against its expected strength (MPa on the net area) | 5.5 | 12.4 | **0.44** | Storey 2, Y6_Z4-8_X6-12 | PEER 2017/06 Eq. 4-2, p. 4-29, for walls with small bending strains |
| Walls | Shear of all walls of one direction (MPa on the net area) | 5.21 | 8.6 | **0.61** | Storey 2, All X walls, plate alone | ACI 318-25 §A.11.3.2.1, p. 630, with ASCE 7-22 Eq. 16.4-1, p. 190. Project rule for the wall shear of nonlinear runs. The reinforced concrete alone or its steel plate alone, ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126, never both added |
| Walls | Shear of a single pier (MPa on the net area) | 5.83 | 8.6 | **0.68** | Storey 1, X12_Z0-2.5_X10-14, plate alone | ACI 318-25 §A.11.3.2.1, p. 630, with ASCE 7-22 Eq. 16.4-1, p. 190. Project rule for the wall shear of nonlinear runs. The reinforced concrete alone or its steel plate alone, ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126, never both added |
| Walls | Vertical concrete strain at the wall ends (strain) | 0.00198 | 0.005 | **0.40** | Storey 1, 8912 | 0.005, ACI 318-25 §A.11.3.2.1(c), p. 630. Below it the shear strength of the rule holds |
| Walls | Vertical bar strain at the wall ends (strain) | 0.00185 | 0.01 | **0.19** | Storey 1, 8262 | 0.01, ACI 318-25 §A.11.3.2.1(d), p. 630. Below it the shear strength of the rule holds |
| Walls | Horizontal steel of the piers (mm²) | 150 | 402 | **0.37** | Storey 1, X6_Z0-2.5_X6-8 | NBC 105:2025 Annex A §5.2, p. 77. The least steel where the steel plate alone carries the shear, ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126 |
| Steel plates | Shear in the plate itself (kN) | 9,940 | 26,827 | **0.37** | Storey 2, X6_Z4-6.5_X10-14 | 0.9 × 0.6 Fy of the plate area, ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126 |
| Coupling beams | Hinge rotation after yield (mrad) | 13.2 | 35 | **0.38** | Storey 6, 717 | Rotation at which strength loss starts, without the bending of the beam, Naish et al. 2013 Table 5 |

## Side values

These inform. Another check decides, as the last column says.

| Member | Check | Demand | Limit | Use | Where | Basis |
| --- | --- | --- | --- | --- | --- | --- |
| Columns | Axial compression with gravity (kN) | 32,160 | 30,420 | **1.06** | Storey 1, 960 | 0.40 fck Ag, IS 13920:2016 §7.1, p. 7, for factored design forces. The strain of the core decides |
| Walls | Shear of all walls of one direction, as if they had no plate (MPa on the net area) | 5.21 | 3.1 | **1.68** | Storey 2, All X walls | ACI 318-25 §A.11.3.2.1, p. 630, with ASCE 7-22 Eq. 16.4-1, p. 190. Shows what the plate is needed for |
| Walls | Shear of a single pier, as if it had no plate (MPa on the net area) | 5.83 | 3.88 | **1.50** | Storey 1, X12_Z0-2.5_X10-14 | ACI 318-25 §A.11.3.2.1, p. 630, with ASCE 7-22 Eq. 16.4-1, p. 190. Shows what the plate is needed for |
| Walls | Shear stress against the design limit, as a screen (MPa) | 6.87 | 4.16 | **1.65** | Storey 2, Y6_Z4-8_X6-12 | NBC 105:2025 Annex A §5.2, p. 77, 0.62√fck. A rule for the factored design shear |
| Walls | Horizontal steel of the piers, as if they had no plate (mm²) | 1,242 | 628 | **1.98** | Storey 1, X12_Z0-2.5_X10-14 | NBC 105:2025 Annex A §5.2, p. 77, also above its stress limit. Shows what the plate is needed for |
| Steel plates | Axial force, bending and shear of the plate at the same time (share of the strength) | 1.57 | 1 | **1.57** | Storey 1, X6_Z0-2.5_X16-18 | 0.9 Fy, lowered by the shear stress (von Mises), M/Mp + (N/Np)². The plate bends with the wall, so the wall strains decide |
| Coupling beams | Shear (kN) | 5,101 | 5,101 | **1.00** | Storey 6, 717 | Shear at which the hinge yields. A yielded beam stays at it and the rotation decides |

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

![Energy balance](Energy.png)

*Energy balance.*

## Data

[Checks](Checks.csv) · [Use by storey](Use_By_Storey.csv) · [Values](Values.json) · [Storey response](Storeys.csv) · [Largest forces of every member type](Member_Peaks.csv) · [Steel plates](Steel_plates.csv) · [Concrete strengths](Concrete_strengths.csv) · [Section strengths](Section_strengths.csv)

[Complete recorder output](https://github.com/bikenshrestha2024/etabs-opensees-thesis/releases/download/depth650-records-20261227/window_02_M0.zip), 163 MB. It holds the forces, moments, torsion, strains and rotations of every beam, column, wall, coupling beam, brace, damper and steel plate over time. SHA-256 `ea431d7de2d972121e4835174c643775788e779a8c45d3dac038eea0aaf647e6`.

Model SHA-256 `2483dacc70d0c9df332b6a1dc0ad359ac56341b8ca720b8cca561c273b6ed6dc`.

## Sources

How each limit is found, with authors, pages and DOI: [member checks](../../../../../source/components/nonlinear_time_history/record_demands.py.md), [wall shear](../../../../../source/components/nonlinear_time_history/aci_wall_shear.py.md), [steel plates](../../../../../source/components/nonlinear_time_history/wall_steel_plates.py.md), [braces](../../../../../source/components/nonlinear_time_history/buckling_braces.py.md). How the seconds were chosen: [peak time intervals](../../../../../source/components/nonlinear_time_history/peak_window.py.md), after Chopra and Goel 2002, [doi:10.1002/eqe.144](https://doi.org/10.1002/eqe.144), and Lin and Chopra 2002, [doi:10.1002/eqe.179](https://doi.org/10.1002/eqe.179).
