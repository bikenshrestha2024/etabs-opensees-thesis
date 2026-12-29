# Gorkha: M0 to M6 side by side

**14 of 14 runs of this set are finished. The set is complete.** Above the limit: M5 XY, walls, horizontal steel of the piers; M5 XY, walls, shear of a single pier.

These are short sizing trials and no full records of NBC 105:2025 main code §9.3, printed pp. 45–48. It is a research result and no design approval.

## Calculated part of the earthquake

- YX: 42.38 to 48.38 s of 322.94 s
- XY: 41.785 to 49.285 s of 322.94 s

![Whole earthquake with the calculated seconds, YX](../../Runs/02_M0_Gorkha_YX/Earthquake.png)

![Whole earthquake with the calculated seconds, XY](../../Runs/03_M0_Gorkha_XY/Earthquake.png)

## Runs

The layout opens the page of the run with its curves, Excel workbook and Word report.

| Layout | Direction | State | Top storey X (mm) | Top storey Y (mm) | Drift X (%) | Drift Y (%) | Base shear X (kN) | Base shear Y (kN) | Highest use | Check with the highest use | Result |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [M0](../../Runs/02_M0_Gorkha_YX/README.md) | YX | Finished | 522 | 396 | 0.84 | 0.55 | 66,145 | 52,634 | 0.73 | Beams: shear with the torsion of the same moment | Met |
| [M1](../../Runs/02_M1_Gorkha_YX/README.md) | YX | Finished | 448 | 405 | 0.82 | 0.59 | 68,027 | 54,273 | 0.73 | Beams: shear with the torsion of the same moment | Met |
| [M2](../../Runs/02_M2_Gorkha_YX/README.md) | YX | Finished | 500 | 392 | 0.82 | 0.55 | 66,548 | 52,445 | 0.74 | Dampers: force with the design margins | Met |
| [M3](../../Runs/02_M3_Gorkha_YX/README.md) | YX | Finished | 420 | 407 | 0.80 | 0.59 | 68,853 | 53,964 | 0.73 | Beams: shear with the torsion of the same moment | Met |
| [M4](../../Runs/02_M4_Gorkha_YX/README.md) | YX | Finished | 448 | 396 | 0.83 | 0.56 | 67,821 | 53,161 | 0.73 | Beams: shear with the torsion of the same moment | Met |
| [M5](../../Runs/02_M5_Gorkha_YX/README.md) | YX | Finished | 388 | 383 | 0.77 | 0.52 | 68,600 | 55,701 | 0.72 | Beams: shear with the torsion of the same moment | Met |
| [M6](../../Runs/02_M6_Gorkha_YX/README.md) | YX | Finished | 427 | 382 | 0.81 | 0.51 | 68,135 | 51,820 | 0.73 | Beams: shear with the torsion of the same moment | Met |
| [M0](../../Runs/03_M0_Gorkha_XY/README.md) | XY | Finished | 384 | 726 | 0.51 | 0.95 | 60,243 | 66,850 | 0.79 | Walls: shear of a single pier | Met |
| [M1](../../Runs/03_M1_Gorkha_XY/README.md) | XY | Finished | 371 | 689 | 0.46 | 0.94 | 60,465 | 69,688 | 0.84 | Walls: shear of a single pier | Met |
| [M2](../../Runs/03_M2_Gorkha_XY/README.md) | XY | Finished | 373 | 705 | 0.49 | 0.93 | 59,976 | 67,405 | 0.80 | Walls: shear of a single pier | Met |
| [M3](../../Runs/03_M3_Gorkha_XY/README.md) | XY | Finished | 352 | 675 | 0.45 | 0.93 | 59,749 | 71,777 | 0.88 | Walls: shear of a single pier | Met |
| [M4](../../Runs/03_M4_Gorkha_XY/README.md) | XY | Finished | 362 | 690 | 0.46 | 0.93 | 60,600 | 69,508 | 0.84 | Walls: shear of a single pier | Met |
| [M5](../../Runs/03_M5_Gorkha_XY/README.md) | XY | Finished | 318 | 643 | 0.46 | 0.89 | 55,832 | 84,035 | 2.69 | Walls: horizontal steel of the piers | ABOVE LIMIT |
| [M6](../../Runs/03_M6_Gorkha_XY/README.md) | XY | Finished | 341 | 665 | 0.47 | 0.90 | 58,501 | 76,484 | 0.93 | Walls: shear of a single pier | Met |

## All methods

Use is demand divided by strength or limit. The linear checks compare factored forces with design strength. The nonlinear checks compare strains, rotations and forces with their own limits. The sheets Linear checks and Nonlinear checks name each one. An empty cell has no such check or no finished run. Dampers carry no force in the linear strength checks.

| Members | Layout | Gravity | ESM, SLS | ESM, ULS | MRSM, SLS | MRSM, ULS | NLTHA Gorkha YX | NLTHA Gorkha XY | Largest use | Result |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Storeys | M0 |  |  |  |  |  | 0.34 | 0.38 | 0.38 | Met |
| Storeys | M1 |  |  |  |  |  | 0.33 | 0.38 | 0.38 | Met |
| Storeys | M2 |  |  |  |  |  | 0.33 | 0.37 | 0.37 | Met |
| Storeys | M3 |  |  |  |  |  | 0.32 | 0.37 | 0.37 | Met |
| Storeys | M4 |  |  |  |  |  | 0.33 | 0.37 | 0.37 | Met |
| Storeys | M5 |  |  |  |  |  | 0.31 | 0.35 | 0.35 | Met |
| Storeys | M6 |  |  |  |  |  | 0.32 | 0.36 | 0.36 | Met |
| Beams | M0 | 0.32 | 0.99 | 1.00 | 0.93 | 0.92 | 0.73 | 0.79 | 1.00 | Met |
| Beams | M1 | 0.32 | 0.97 | 0.95 | 0.95 | 0.89 | 0.73 | 0.77 | 0.97 | Met |
| Beams | M2 | 0.32 | 0.99 | 1.00 | 0.94 | 0.92 | 0.72 | 0.78 | 1.00 | Met |
| Beams | M3 | 0.30 | 0.97 | 0.94 | 0.94 | 0.89 | 0.73 | 0.76 | 0.97 | Met |
| Beams | M4 | 0.30 | 1.00 | 0.98 | 0.94 | 0.92 | 0.73 | 0.78 | 1.00 | Met |
| Beams | M5 | 0.24 | 0.98 | 0.94 | 0.94 | 0.89 | 0.72 | 0.79 | 0.98 | Met |
| Beams | M6 | 0.24 | 1.00 | 0.98 | 0.94 | 0.92 | 0.73 | 0.78 | 1.00 | Met |
| Columns | M0 | 0.47 | 0.62 | 0.70 | 0.57 | 0.63 | 0.61 | 0.59 | 0.70 | Met |
| Columns | M1 | 0.46 | 0.64 | 0.80 | 0.58 | 0.65 | 0.49 | 0.54 | 0.80 | Met |
| Columns | M2 | 0.47 | 0.62 | 0.70 | 0.57 | 0.63 | 0.57 | 0.56 | 0.70 | Met |
| Columns | M3 | 0.46 | 0.63 | 0.82 | 0.58 | 0.64 | 0.48 | 0.51 | 0.82 | Met |
| Columns | M4 | 0.46 | 0.62 | 0.69 | 0.57 | 0.62 | 0.44 | 0.49 | 0.69 | Met |
| Columns | M5 | 0.46 | 0.63 | 0.81 | 0.58 | 0.64 | 0.47 | 0.51 | 0.81 | Met |
| Columns | M6 | 0.46 | 0.62 | 0.69 | 0.57 | 0.62 | 0.43 | 0.46 | 0.69 | Met |
| Walls | M0 | 0.33 | 0.86 | 0.99 | 0.86 | 0.84 | 0.68 | 0.79 | 0.99 | Met |
| Walls | M1 | 0.33 | 0.86 | 0.94 | 0.86 | 0.85 | 0.69 | 0.84 | 0.94 | Met |
| Walls | M2 | 0.33 | 0.86 | 0.99 | 0.86 | 0.84 | 0.68 | 0.80 | 0.99 | Met |
| Walls | M3 | 0.32 | 0.87 | 0.95 | 0.87 | 0.87 | 0.69 | 0.88 | 0.95 | Met |
| Walls | M4 | 0.32 | 0.87 | 0.96 | 0.86 | 0.86 | 0.69 | 0.84 | 0.96 | Met |
| Walls | M5 | 0.32 | 0.87 | 0.96 | 0.87 | 0.87 | 0.67 | 2.69 | 2.69 | ABOVE LIMIT |
| Walls | M6 | 0.32 | 0.87 | 0.97 | 0.86 | 0.86 | 0.68 | 0.93 | 0.97 | Met |
| Steel plates | M0 | 0.12 | 0.31 | 0.47 | 0.31 | 0.45 | 0.37 | 0.34 | 0.47 | Met |
| Steel plates | M1 | 0.12 | 0.31 | 0.47 | 0.31 | 0.46 | 0.39 | 0.35 | 0.47 | Met |
| Steel plates | M2 | 0.12 | 0.31 | 0.47 | 0.31 | 0.45 | 0.37 | 0.34 | 0.47 | Met |
| Steel plates | M3 | 0.12 | 0.31 | 0.47 | 0.31 | 0.46 | 0.40 | 0.36 | 0.47 | Met |
| Steel plates | M4 | 0.12 | 0.31 | 0.47 | 0.31 | 0.46 | 0.39 | 0.35 | 0.47 | Met |
| Steel plates | M5 | 0.12 | 0.31 | 0.47 | 0.32 | 0.47 | 0.40 | 0.42 | 0.47 | Met |
| Steel plates | M6 | 0.12 | 0.31 | 0.47 | 0.31 | 0.46 | 0.39 | 0.38 | 0.47 | Met |
| Coupling beams | M0 | 0.15 | 0.74 | 0.92 | 0.72 | 0.89 | 0.38 | 0.12 | 0.92 | Met |
| Coupling beams | M1 | 0.15 | 0.76 | 0.96 | 0.74 | 0.94 | 0.39 | 0.11 | 0.96 | Met |
| Coupling beams | M2 | 0.15 | 0.74 | 0.92 | 0.72 | 0.90 | 0.37 | 0.11 | 0.92 | Met |
| Coupling beams | M3 | 0.15 | 0.77 | 0.97 | 0.75 | 0.95 | 0.38 | 0.11 | 0.97 | Met |
| Coupling beams | M4 | 0.15 | 0.75 | 0.95 | 0.73 | 0.92 | 0.39 | 0.11 | 0.95 | Met |
| Coupling beams | M5 | 0.15 | 0.77 | 0.98 | 0.75 | 0.96 | 0.37 | 0.13 | 0.98 | Met |
| Coupling beams | M6 | 0.15 | 0.75 | 0.95 | 0.73 | 0.92 | 0.38 | 0.12 | 0.95 | Met |
| Braces | M1 | 0.06 | 0.47 | 0.82 | 0.42 | 0.65 | 0.33 | 0.73 | 0.82 | Met |
| Braces | M3 | 0.13 | 0.41 | 0.72 | 0.36 | 0.59 | 0.24 | 0.57 | 0.72 | Met |
| Braces | M4 | 0.13 | 0.40 | 0.74 | 0.33 | 0.59 | 0.01 | 0.24 | 0.74 | Met |
| Braces | M5 | 0.12 | 0.40 | 0.71 | 0.35 | 0.58 | 0.17 | 0.46 | 0.71 | Met |
| Braces | M6 | 0.12 | 0.40 | 0.72 | 0.33 | 0.57 | 0.00 | 0.18 | 0.72 | Met |
| Dampers | M2 |  |  |  |  |  | 0.74 | 0.76 | 0.76 | Met |
| Dampers | M4 |  |  |  |  |  | 0.67 | 0.74 | 0.74 | Met |
| Dampers | M6 |  |  |  |  |  | 0.66 | 0.79 | 0.79 | Met |

## Nonlinear checks

| Members | Check | M0 | M1 | M2 | M3 | M4 | M5 | M6 | Largest use | Where | Counts | Basis |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Storeys | Drift | 0.38 | 0.38 | 0.37 | 0.37 | 0.37 | 0.35 | 0.36 | 0.38 | M0 XY, storey 21, Y | Decides | NBC 105:2025 §5.5.3, p. 37, 2.5% at ULS |
| Columns | Strain of the confined core | 0.18 | 0.19 | 0.18 | 0.19 | 0.19 | 0.19 | 0.19 | 0.19 | M3 YX, storey 1, 1170 | Decides | Strain at hoop fracture of the designed hoops |
| Columns | Shear | 0.61 | 0.54 | 0.57 | 0.51 | 0.49 | 0.51 | 0.46 | 0.61 | M0 YX, storey 13, 29 | Decides | Design shear strength of the section and its hoops, IS 456:2000 §40 |
| Columns | Axial compression with gravity | 1.26 | 1.31 | 1.26 | 1.48 | 1.46 | 1.61 | 1.55 | 1.61 | M5 XY, storey 1, 1010 | Informs only | 0.40 fck Ag, IS 13920:2016 §7.1, p. 7, for factored design forces. The strain of the core decides |
| Beams | Strain of the confined core | 0.24 | 0.22 | 0.23 | 0.22 | 0.24 | 0.22 | 0.23 | 0.24 | M0 YX, storey 6, 798 | Decides | Strain at hoop fracture of the designed hoops |
| Beams | Shear | 0.70 | 0.71 | 0.71 | 0.71 | 0.74 | 0.71 | 0.72 | 0.74 | M4 XY, storey 13, 589 | Decides | Design shear strength of the section and its hoops, IS 456:2000 §40. Use the smaller effective depth when both faces are scheduled. |
| Beams | Shear with the torsion of the same moment | 0.79 | 0.77 | 0.78 | 0.76 | 0.78 | 0.79 | 0.78 | 0.79 | M5 XY, storey 6, 798 | Decides | Equivalent shear V + 1.6 T/b, IS 456:2000 §41.3.1. The torsion counts up to the cracking torque, ACI 318-25 §22.7.3.2, p. 462 |
| Walls | Strain of the confined ends | 0.33 | 0.30 | 0.32 | 0.28 | 0.31 | 0.30 | 0.31 | 0.33 | M0 XY, storey 1, 6424 | Decides | Strain at hoop fracture of the designed hoops |
| Walls | Strain of the horizontal bars | 0.05 | 0.06 | 0.05 | 0.06 | 0.06 | 0.06 | 0.06 | 0.06 | M5 XY, storey 2, 10391 | Decides | Yield strain of the bars. Deformation check of NBC 105:2025 §9.3.3.2, p. 48 |
| Walls | Strain of the diagonal concrete | 0.59 | 0.56 | 0.58 | 0.55 | 0.57 | 0.56 | 0.57 | 0.59 | M0 XY, storey 1, 6426 | Decides | 0.0035, IS 456:2000 §38.1(b). Deformation check of NBC 105:2025 §9.3.3.2, p. 48 |
| Walls | Shear angle of the piers | 0.10 | 0.11 | 0.10 | 0.11 | 0.11 | 0.13 | 0.12 | 0.13 | M5 XY, storey 2, Y12_Z4-8_X6-12 | Decides | 0.60%, FEMA 356 Table 6-19, p. 6-52, life safety. Deformation check of NBC 105:2025 §9.3.3.2, p. 48 |
| Walls | Shear of the whole wall against its expected strength | 0.55 | 0.58 | 0.56 | 0.61 | 0.58 | 0.73 | 0.65 | 0.73 | M5 XY, storey 2, Y12_Z4-8_X6-12 | Decides | PEER 2017/06 Eq. 4-2, p. 4-29, for walls with small bending strains |
| Walls | Shear of all walls of one direction | 0.66 | 0.69 | 0.67 | 0.71 | 0.69 | 0.82 | 0.75 | 0.82 | M5 XY, storey 2, All Y walls, plate alone | Decides | ACI 318-25 §A.11.3.2.1, p. 630, with ASCE 7-22 Eq. 16.4-1, p. 190. Project rule for the wall shear of nonlinear runs. The reinforced concrete alone or its steel plate alone, ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126, never both added |
| Walls | Shear of a single pier | 0.79 | 0.84 | 0.80 | 0.88 | 0.84 | 1.05 | 0.93 | 1.05 | M5 XY, storey 2, Y12_Z4-8_X6-12, plate alone | Decides | ACI 318-25 §A.11.3.2.1, p. 630, with ASCE 7-22 Eq. 16.4-1, p. 190. Project rule for the wall shear of nonlinear runs. The reinforced concrete alone or its steel plate alone, ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126, never both added |
| Walls | Shear of all walls of one direction, as if they had no plate | 1.83 | 1.91 | 1.84 | 1.98 | 1.91 | 2.28 | 2.09 | 2.28 | M5 XY, storey 2, All Y walls | Informs only | ACI 318-25 §A.11.3.2.1, p. 630, with ASCE 7-22 Eq. 16.4-1, p. 190. Shows what the plate is needed for |
| Walls | Shear of a single pier, as if it had no plate | 1.76 | 1.87 | 1.78 | 1.95 | 1.85 | 2.33 | 2.07 | 2.33 | M5 XY, storey 2, Y12_Z4-8_X6-12 | Informs only | ACI 318-25 §A.11.3.2.1, p. 630, with ASCE 7-22 Eq. 16.4-1, p. 190. Shows what the plate is needed for |
| Walls | Vertical concrete strain at the wall ends | 0.43 | 0.40 | 0.42 | 0.41 | 0.41 | 0.40 | 0.41 | 0.43 | M0 XY, storey 1, 6426 | Decides | 0.005, ACI 318-25 §A.11.3.2.1(c), p. 630. Below it the shear strength of the rule holds |
| Walls | Vertical bar strain at the wall ends | 0.25 | 0.24 | 0.25 | 0.22 | 0.23 | 0.25 | 0.25 | 0.25 | M0 XY, storey 1, 8927 | Decides | 0.01, ACI 318-25 §A.11.3.2.1(d), p. 630. Below it the shear strength of the rule holds |
| Walls | Shear stress against the design limit, as a screen | 2.05 | 2.18 | 2.08 | 2.27 | 2.16 | 2.72 | 2.41 | 2.72 | M5 XY, storey 2, Y12_Z4-8_X6-12 | Informs only | NBC 105:2025 Annex A §5.2, p. 77, 0.62√fck. A rule for the factored design shear |
| Walls | Horizontal steel of the piers | 0.37 | 0.37 | 0.37 | 0.37 | 0.37 | 2.69 | 0.37 | 2.69 | M5 XY, storey 2, Y12_Z4-8_X6-12 | Decides | NBC 105:2025 Annex A §5.2, p. 77. The least steel where the steel plate alone carries the shear, ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126 |
| Walls | Horizontal steel of the piers, as if they had no plate | 2.00 | 2.13 | 2.03 | 2.23 | 2.11 | 2.69 | 2.38 | 2.69 | M5 XY, storey 2, Y12_Z4-8_X6-12 | Informs only | NBC 105:2025 Annex A §5.2, p. 77, also above its stress limit. Shows what the plate is needed for |
| Steel plates | Shear in the plate itself | 0.37 | 0.39 | 0.37 | 0.40 | 0.39 | 0.42 | 0.39 | 0.42 | M5 XY, storey 2, Y12_Z4-8_X6-12 | Decides | 0.9 × 0.6 Fy of the plate area, ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126 |
| Steel plates | Axial force, bending and shear of the plate at the same time | 1.77 | 1.76 | 1.74 | 1.76 | 1.76 | 1.80 | 1.77 | 1.80 | M5 XY, storey 1, X12_Z0-2.5_X16-18 | Informs only | 0.9 Fy, lowered by the shear stress (von Mises), M/Mp + (N/Np)². The plate bends with the wall, so the wall strains decide |
| Coupling beams | Shear | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | M1 YX, storey 6, 717 | Informs only | Shear at which the hinge yields. A yielded beam stays at it and the rotation decides |
| Coupling beams | Hinge rotation after yield | 0.38 | 0.39 | 0.37 | 0.38 | 0.39 | 0.37 | 0.38 | 0.39 | M1 YX, storey 6, 717 | Decides | Rotation at which strength loss starts, without the bending of the beam, Naish et al. 2013 Table 5 |
| Braces | Shortening after buckling |  | 0.73 |  | 0.57 | 0.24 | 0.46 | 0.18 | 0.73 | M1 XY, storey 13, 1232 | Decides | ANSI/AISC 342-22 Table C3.4, p. 38, life safety. Deformation check of NBC 105:2025 §9.3.3.2, p. 48 |
| Braces | Extension after yield |  | 0.26 |  | 0.18 | 0.15 | 0.12 | 0.12 | 0.26 | M1 XY, storey 13, 1233 | Decides | ANSI/AISC 342-22 Table C3.4, p. 39, life safety. Deformation check of NBC 105:2025 §9.3.3.2, p. 48 |
| Braces | Way from the longest to the shortest state |  | 0.34 |  | 0.29 | 0.18 | 0.25 | 0.16 | 0.34 | M1 XY, storey 13, 1232 | Informs only | Expected fracture of hollow tubes, Ashwin Kumar and Sahoo 2018 Eq. 2 and 3, p. 359. Our braces are shorter than the tested ones, so this informs only. The model has no fracture |
| Braces | Tension |  | 1.02 |  | 1.02 | 1.02 | 1.02 | 1.00 | 1.02 | M1 XY, storey 13, 1233 | Informs only | Yield strength. The extension decides |
| Braces | Compression |  | 1.07 |  | 1.07 | 1.06 | 1.07 | 1.07 | 1.07 | M1 YX, storey 13, 858 | Informs only | Buckling strength. The shortening decides |
| Dampers | Force with the design margins |  |  | 0.76 |  | 0.74 |  | 0.79 | 0.79 | M6 XY, storey 25, Y | Decides | Assumed rating |
| Dampers | Stroke with the design margins |  |  | 0.39 |  | 0.35 |  | 0.32 | 0.39 | M2 XY, storey 13, Y | Decides | Assumed rating |

## Largest forces

Largest absolute value over both directions. A damper works along its axis only, so it has force, stroke and velocity but no shear or torsion.

| Members | Action | M0 | M1 | M2 | M3 | M4 | M5 | M6 | Largest | Where |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Beams | Axial compression (kN) | 2 | 2 | 2 | 1 | 1 | 1 | 1 | 2 | M1 XY, storey 13, 287 |
| Beams | Axial tension (kN) | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | M6 XY, storey 8, 741 |
| Beams | Shear, vertical (kN) | 2,411 | 3,384 | 2,392 | 3,201 | 2,355 | 3,065 | 2,338 | 3,384 | M1 XY, storey 13, 287 |
| Beams | Shear, sideways (kN) | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | M6 XY, storey 25, 527 |
| Beams | Torsion (kN·m) | 481 | 361 | 456 | 369 | 373 | 382 | 422 | 481 | M0 YX, storey 12, 560 |
| Beams | Moment end I, lowest (kN·m) | 7,079 | 7,062 | 6,873 | 6,820 | 6,537 | 6,636 | 6,506 | 7,079 | M0 XY, storey 13, 331 |
| Beams | Moment end I, highest (kN·m) | 6,549 | 5,791 | 6,542 | 5,579 | 6,425 | 5,325 | 6,391 | 6,549 | M0 YX, storey 13, 295 |
| Beams | Moment end J, lowest (kN·m) | 7,184 | 6,455 | 7,129 | 6,304 | 6,972 | 6,151 | 6,904 | 7,184 | M0 XY, storey 13, 287 |
| Beams | Moment end J, highest (kN·m) | 6,728 | 6,095 | 6,623 | 5,891 | 6,249 | 5,703 | 6,189 | 6,728 | M0 XY, storey 12, 380 |
| Beams | Sideways moment (kN·m) | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | M6 XY, storey 25, 527 |
| Beams | Chord rotation (mrad) | 12 | 11 | 12 | 11 | 11 | 9 | 10 | 12 | M0 XY, storey 19, 283 |
| Beams | Lengthening (mm) | 6 | 6 | 6 | 5 | 5 | 4 | 5 | 6 | M1 XY, storey 13, 287 |
| Columns | Axial compression (kN) | 38,392 | 39,812 | 38,273 | 44,920 | 44,558 | 48,897 | 47,082 | 48,897 | M5 XY, storey 1, 1010 |
| Columns | Axial tension (kN) | 8,128 | 8,408 | 7,978 | 7,969 | 7,891 | 7,710 | 7,731 | 8,408 | M1 XY, storey 3, 238 |
| Columns | Shear, local y (kN) | 2,163 | 1,787 | 2,078 | 1,815 | 1,730 | 2,029 | 1,839 | 2,163 | M0 XY, storey 13, 9 |
| Columns | Shear, local z (kN) | 2,274 | 1,993 | 2,116 | 1,991 | 1,860 | 1,958 | 1,843 | 2,274 | M0 YX, storey 13, 9 |
| Columns | Torsion (kN·m) | 232 | 229 | 222 | 216 | 217 | 258 | 203 | 258 | M5 XY, storey 3, 18 |
| Columns | Moment about local y (kN·m) | 9,733 | 10,100 | 9,755 | 10,168 | 10,006 | 10,232 | 10,034 | 10,232 | M5 YX, storey 1, 80 |
| Columns | Moment about local z (kN·m) | 9,193 | 9,144 | 9,081 | 9,129 | 9,077 | 10,370 | 9,731 | 10,370 | M5 XY, storey 1, 220 |
| Columns | Chord rotation (mrad) | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | M4 YX, storey 1, 60 |
| Walls | Vertical tension strain (‰) | 3 | 2 | 2 | 2 | 2 | 3 | 3 | 3 | M0 XY, storey 1, 8927 |
| Walls | Vertical compression strain (‰) | 2 | 2 | 2 | 2 | 2 | 2 | 2 | 2 | M0 XY, storey 1, 6426 |
| Walls | Edge panel compression (MPa) | 44 | 43 | 44 | 43 | 43 | 42 | 44 | 44 | M0 XY, storey 1, 6426 |
| Walls | Edge panel tension (MPa) | 7 | 7 | 7 | 6 | 6 | 8 | 7 | 8 | M5 XY, storey 1, 8927 |
| Walls | Shear deformation (‰) | 3 | 3 | 3 | 3 | 3 | 4 | 3 | 4 | M5 XY, storey 2, 10391 |
| Wall piers | Axial compression (kN) | 121,322 | 115,704 | 119,669 | 113,768 | 116,746 | 109,310 | 114,412 | 121,322 | M0 YX, storey 1, Y6_Z0-4_X6-12 |
| Wall piers | Axial tension (kN) | 59,169 | 57,531 | 58,494 | 56,967 | 57,784 | 62,058 | 60,695 | 62,058 | M5 XY, storey 1, X12_Z0-2.5_X10-14 |
| Wall piers | In-plane shear (kN) | 24,584 | 26,095 | 24,886 | 27,242 | 25,869 | 32,559 | 28,908 | 32,559 | M5 XY, storey 2, Y12_Z4-8_X6-12 |
| Wall piers | In-plane moment (kN·m) | 201,541 | 189,055 | 197,877 | 181,481 | 191,351 | 196,143 | 199,716 | 201,541 | M0 XY, storey 1, Y6_Z0-4_X6-12 |
| Wall piers | Out-of-plane shear (kN) | 1,646 | 1,739 | 1,647 | 2,305 | 1,821 | 2,230 | 1,794 | 2,305 | M3 YX, storey 13, Y12_Z48-51.8_X6-12 |
| Wall piers | Out-of-plane moment (kN·m) | 3,768 | 3,920 | 3,769 | 4,365 | 3,902 | 4,232 | 3,854 | 4,365 | M3 YX, storey 13, Y12_Z48-51.8_X6-12 |
| Wall piers | Torsion (kN·m) | 2,390 | 2,297 | 2,337 | 2,170 | 2,241 | 2,059 | 2,104 | 2,390 | M0 YX, storey 2, Y6_Z4-8_X6-12 |
| Wall piers | Shear stress (MPa) | 9 | 9 | 9 | 9 | 9 | 11 | 10 | 11 | M5 XY, storey 2, Y12_Z4-8_X6-12 |
| Steel plates | In-plane shear (kN) | 13,731 | 14,039 | 13,716 | 14,418 | 13,932 | 16,844 | 15,448 | 16,844 | M5 XY, storey 2, Y12_Z4-8_X6-12 |
| Steel plates | Axial compression (kN) | 44,784 | 42,654 | 44,229 | 41,958 | 43,555 | 40,372 | 42,296 | 44,784 | M0 YX, storey 1, Y6_Z0-4_X6-12 |
| Steel plates | Axial tension (kN) | 51,723 | 50,337 | 51,135 | 49,849 | 50,586 | 54,215 | 53,110 | 54,215 | M5 XY, storey 1, X12_Z0-2.5_X10-14 |
| Steel plates | In-plane moment (kN·m) | 106,996 | 105,629 | 106,307 | 105,636 | 107,248 | 116,904 | 113,682 | 116,904 | M5 XY, storey 1, Y6_Z0-4_X6-12 |
| Coupling beams | Shear (kN) | 5,101 | 5,101 | 5,101 | 5,101 | 5,101 | 5,101 | 5,101 | 5,101 | M4 YX, storey 6, 717 |
| Coupling beams | Axial force (kN) | 2,670 | 1,995 | 2,097 | 1,882 | 2,137 | 2,374 | 2,136 | 2,670 | M0 XY, storey 5, 593 |
| Coupling beams | Sideways shear (kN) | 45 | 46 | 44 | 44 | 43 | 53 | 44 | 53 | M5 XY, storey 3, 595 |
| Coupling beams | Torsion (kN·m) | 5 | 6 | 5 | 6 | 5 | 6 | 6 | 6 | M5 XY, storey 25, 823 |
| Coupling beams | End moment (kN·m) | 5,314 | 5,323 | 5,310 | 5,321 | 5,322 | 5,316 | 5,321 | 5,323 | M1 YX, storey 6, 717 |
| Coupling beams | Sideways moment (kN·m) | 47 | 49 | 45 | 48 | 47 | 54 | 47 | 54 | M5 XY, storey 3, 595 |
| Coupling beams | Mid-span slip (mm) | 26 | 27 | 26 | 27 | 27 | 26 | 27 | 27 | M1 YX, storey 6, 717 |
| Coupling beams | Hinge rotation (mrad) | 13 | 14 | 13 | 13 | 14 | 13 | 13 | 14 | M1 YX, storey 6, 717 |
| Steel plates | Out-of-plane shear (kN) | 1,374 | 1,667 | 1,578 | 2,199 | 1,745 | 2,127 | 1,719 | 2,199 | M3 YX, storey 13, Y12_Z48-51.8_X6-12 |
| Steel plates | Out-of-plane moment (kN·m) | 2,749 | 3,335 | 3,158 | 4,178 | 3,489 | 4,042 | 3,437 | 4,178 | M3 YX, storey 13, Y12_Z48-51.8_X6-12 |
| Steel plates | Torsion (kN·m) | 1,702 | 2,123 | 2,159 | 2,004 | 2,070 | 1,940 | 1,944 | 2,159 | M2 YX, storey 2, Y6_Z4-8_X6-12 |
| Braces | Tension (kN) |  | 8,580 |  | 8,556 | 8,544 | 8,507 | 8,382 | 8,580 | M1 XY, storey 13, 1233 |
| Braces | Compression (kN) |  | 8,214 |  | 8,188 | 8,123 | 8,188 | 8,189 | 8,214 | M1 YX, storey 13, 858 |
| Braces | Largest extension (mm) |  | 12 |  | 10 | 10 | 9 | 9 | 12 | M1 XY, storey 13, 1233 |
| Braces | Largest shortening (mm) |  | 32 |  | 26 | 15 | 22 | 12 | 32 | M1 XY, storey 13, 1232 |
| Dampers | Force (kN) |  |  | 1,796 |  | 1,738 |  | 1,861 | 1,861 | M6 XY, storey 25, 1325 |
| Dampers | Displacement (mm) |  |  | 30 |  | 25 |  | 23 | 30 | M2 XY, storey 13, 1232 |
| Dampers | Velocity (m/s) |  |  | 0 |  | 0 |  | 0 | 0 | M6 XY, storey 25, 1325 |
| Dampers | Energy taken (kJ) |  |  | 142 |  | 110 |  | 103 | 142 | M2 XY, storey 13, 858 |

## Figures

![Top storey displacement and base shear of every layout](Response.png)

*Top storey displacement and base shear of every layout.*

![Largest storey drift, earthquake YX](Drift_YX.png)

*Largest storey drift, earthquake YX.*

![Largest floor displacement, earthquake YX](Movement_YX.png)

*Largest floor displacement, earthquake YX.*

![Largest storey shear, earthquake YX](Shear_YX.png)

*Largest storey shear, earthquake YX.*

![Largest storey drift, earthquake XY](Drift_XY.png)

*Largest storey drift, earthquake XY.*

![Largest floor displacement, earthquake XY](Movement_XY.png)

*Largest floor displacement, earthquake XY.*

![Largest storey shear, earthquake XY](Shear_XY.png)

*Largest storey shear, earthquake XY.*

![Highest use of every deciding nonlinear check. 1.00 is the limit](Use.png)

*Highest use of every deciding nonlinear check. 1.00 is the limit.*

## Data

[Methods](Methods.csv) · [Nonlinear checks](Checks.csv) · [Linear checks](Linear_Checks.csv) · [Member peaks](Member_Peaks.csv) · [Drift](Drift.csv) · [Movement](Movement.csv) · [Storey shear](Storey_Shear.csv) · [Runs](Runs.csv)
