# Gorkha: M0 to M6 side by side

**2 of 14 runs of this set are finished. Still to come: M1 YX, M2 YX, M3 YX, M4 YX, M5 YX, M6 YX, M1 XY, M2 XY, M3 XY, M4 XY, M5 XY, M6 XY.** Every deciding check of the finished nonlinear runs is met.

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
| M1 | YX | Waiting |  |  |  |  |  |  |  |  |  |
| M2 | YX | Waiting |  |  |  |  |  |  |  |  |  |
| M3 | YX | Waiting |  |  |  |  |  |  |  |  |  |
| M4 | YX | Waiting |  |  |  |  |  |  |  |  |  |
| M5 | YX | Waiting |  |  |  |  |  |  |  |  |  |
| M6 | YX | Waiting |  |  |  |  |  |  |  |  |  |
| [M0](../../Runs/03_M0_Gorkha_XY/README.md) | XY | Finished | 384 | 726 | 0.51 | 0.95 | 60,243 | 66,850 | 0.79 | Walls: shear of a single pier | Met |
| M1 | XY | Waiting |  |  |  |  |  |  |  |  |  |
| M2 | XY | Waiting |  |  |  |  |  |  |  |  |  |
| M3 | XY | Waiting |  |  |  |  |  |  |  |  |  |
| M4 | XY | Waiting |  |  |  |  |  |  |  |  |  |
| M5 | XY | Waiting |  |  |  |  |  |  |  |  |  |
| M6 | XY | Waiting |  |  |  |  |  |  |  |  |  |

## All methods

Use is demand divided by strength or limit. The linear checks compare factored forces with design strength. The nonlinear checks compare strains, rotations and forces with their own limits. The sheets Linear checks and Nonlinear checks name each one. An empty cell has no such check or no finished run. Dampers carry no force in the linear strength checks.

| Members | Layout | Gravity | ESM, SLS | ESM, ULS | MRSM, SLS | MRSM, ULS | NLTHA Gorkha YX | NLTHA Gorkha XY | Largest use | Result |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Storeys | M0 |  |  |  |  |  | 0.34 | 0.38 | 0.38 | Met |
| Beams | M0 | 0.32 | 0.99 | 1.00 | 0.93 | 0.92 | 0.73 | 0.79 | 1.00 | Met |
| Beams | M1 | 0.32 | 0.97 | 0.95 | 0.95 | 0.89 |  |  | 0.97 | Met |
| Beams | M2 | 0.32 | 0.99 | 1.00 | 0.94 | 0.92 |  |  | 1.00 | Met |
| Beams | M3 | 0.30 | 0.97 | 0.94 | 0.94 | 0.89 |  |  | 0.97 | Met |
| Beams | M4 | 0.30 | 1.00 | 0.98 | 0.94 | 0.92 |  |  | 1.00 | Met |
| Beams | M5 | 0.24 | 0.98 | 0.94 | 0.94 | 0.89 |  |  | 0.98 | Met |
| Beams | M6 | 0.24 | 1.00 | 0.98 | 0.94 | 0.92 |  |  | 1.00 | Met |
| Columns | M0 | 0.47 | 0.62 | 0.70 | 0.57 | 0.63 | 0.61 | 0.59 | 0.70 | Met |
| Columns | M1 | 0.46 | 0.64 | 0.80 | 0.58 | 0.65 |  |  | 0.80 | Met |
| Columns | M2 | 0.47 | 0.62 | 0.70 | 0.57 | 0.63 |  |  | 0.70 | Met |
| Columns | M3 | 0.46 | 0.63 | 0.82 | 0.58 | 0.64 |  |  | 0.82 | Met |
| Columns | M4 | 0.46 | 0.62 | 0.69 | 0.57 | 0.62 |  |  | 0.69 | Met |
| Columns | M5 | 0.46 | 0.63 | 0.81 | 0.58 | 0.64 |  |  | 0.81 | Met |
| Columns | M6 | 0.46 | 0.62 | 0.69 | 0.57 | 0.62 |  |  | 0.69 | Met |
| Walls | M0 | 0.33 | 0.86 | 0.99 | 0.86 | 0.84 | 0.68 | 0.79 | 0.99 | Met |
| Walls | M1 | 0.33 | 0.86 | 0.94 | 0.86 | 0.85 |  |  | 0.94 | Met |
| Walls | M2 | 0.33 | 0.86 | 0.99 | 0.86 | 0.84 |  |  | 0.99 | Met |
| Walls | M3 | 0.32 | 0.87 | 0.95 | 0.87 | 0.87 |  |  | 0.95 | Met |
| Walls | M4 | 0.32 | 0.87 | 0.96 | 0.86 | 0.86 |  |  | 0.96 | Met |
| Walls | M5 | 0.32 | 0.87 | 0.96 | 0.87 | 0.87 |  |  | 0.96 | Met |
| Walls | M6 | 0.32 | 0.87 | 0.97 | 0.86 | 0.86 |  |  | 0.97 | Met |
| Steel plates | M0 | 0.12 | 0.31 | 0.47 | 0.31 | 0.45 | 0.37 | 0.34 | 0.47 | Met |
| Steel plates | M1 | 0.12 | 0.31 | 0.47 | 0.31 | 0.46 |  |  | 0.47 | Met |
| Steel plates | M2 | 0.12 | 0.31 | 0.47 | 0.31 | 0.45 |  |  | 0.47 | Met |
| Steel plates | M3 | 0.12 | 0.31 | 0.47 | 0.31 | 0.46 |  |  | 0.47 | Met |
| Steel plates | M4 | 0.12 | 0.31 | 0.47 | 0.31 | 0.46 |  |  | 0.47 | Met |
| Steel plates | M5 | 0.12 | 0.31 | 0.47 | 0.32 | 0.47 |  |  | 0.47 | Met |
| Steel plates | M6 | 0.12 | 0.31 | 0.47 | 0.31 | 0.46 |  |  | 0.47 | Met |
| Coupling beams | M0 | 0.15 | 0.74 | 0.92 | 0.72 | 0.89 | 0.38 | 0.12 | 0.92 | Met |
| Coupling beams | M1 | 0.15 | 0.76 | 0.96 | 0.74 | 0.94 |  |  | 0.96 | Met |
| Coupling beams | M2 | 0.15 | 0.74 | 0.92 | 0.72 | 0.90 |  |  | 0.92 | Met |
| Coupling beams | M3 | 0.15 | 0.77 | 0.97 | 0.75 | 0.95 |  |  | 0.97 | Met |
| Coupling beams | M4 | 0.15 | 0.75 | 0.95 | 0.73 | 0.92 |  |  | 0.95 | Met |
| Coupling beams | M5 | 0.15 | 0.77 | 0.98 | 0.75 | 0.96 |  |  | 0.98 | Met |
| Coupling beams | M6 | 0.15 | 0.75 | 0.95 | 0.73 | 0.92 |  |  | 0.95 | Met |
| Braces | M1 | 0.06 | 0.47 | 0.82 | 0.42 | 0.65 |  |  | 0.82 | Met |
| Braces | M3 | 0.13 | 0.41 | 0.72 | 0.36 | 0.59 |  |  | 0.72 | Met |
| Braces | M4 | 0.13 | 0.40 | 0.74 | 0.33 | 0.59 |  |  | 0.74 | Met |
| Braces | M5 | 0.12 | 0.40 | 0.71 | 0.35 | 0.58 |  |  | 0.71 | Met |
| Braces | M6 | 0.12 | 0.40 | 0.72 | 0.33 | 0.57 |  |  | 0.72 | Met |

## Nonlinear checks

| Members | Check | M0 | M1 | M2 | M3 | M4 | M5 | M6 | Largest use | Where | Counts | Basis |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Storeys | Drift | 0.38 |  |  |  |  |  |  | 0.38 | M0 XY, storey 21, Y | Decides | NBC 105:2025 §5.5.3, p. 37, 2.5% at ULS |
| Columns | Strain of the confined core | 0.18 |  |  |  |  |  |  | 0.18 | M0 YX, storey 1, 1170 | Decides | Strain at hoop fracture of the designed hoops |
| Columns | Shear | 0.61 |  |  |  |  |  |  | 0.61 | M0 YX, storey 13, 29 | Decides | Design shear strength of the section and its hoops, IS 456:2000 §40 |
| Columns | Axial compression with gravity | 1.26 |  |  |  |  |  |  | 1.26 | M0 XY, storey 1, 1010 | Informs only | 0.40 fck Ag, IS 13920:2016 §7.1, p. 7, for factored design forces. The strain of the core decides |
| Beams | Strain of the confined core | 0.24 |  |  |  |  |  |  | 0.24 | M0 YX, storey 6, 798 | Decides | Strain at hoop fracture of the designed hoops |
| Beams | Shear | 0.70 |  |  |  |  |  |  | 0.70 | M0 YX, storey 4, 782 | Decides | Design shear strength of the section and its hoops, IS 456:2000 §40. Use the smaller effective depth when both faces are scheduled. |
| Beams | Shear with the torsion of the same moment | 0.79 |  |  |  |  |  |  | 0.79 | M0 XY, storey 6, 798 | Decides | Equivalent shear V + 1.6 T/b, IS 456:2000 §41.3.1. The torsion counts up to the cracking torque, ACI 318-25 §22.7.3.2, p. 462 |
| Walls | Strain of the confined ends | 0.33 |  |  |  |  |  |  | 0.33 | M0 XY, storey 1, 6424 | Decides | Strain at hoop fracture of the designed hoops |
| Walls | Strain of the horizontal bars | 0.05 |  |  |  |  |  |  | 0.05 | M0 YX, storey 2, 8598 | Decides | Yield strain of the bars. Deformation check of NBC 105:2025 §9.3.3.2, p. 48 |
| Walls | Strain of the diagonal concrete | 0.59 |  |  |  |  |  |  | 0.59 | M0 XY, storey 1, 6426 | Decides | 0.0035, IS 456:2000 §38.1(b). Deformation check of NBC 105:2025 §9.3.3.2, p. 48 |
| Walls | Shear angle of the piers | 0.10 |  |  |  |  |  |  | 0.10 | M0 XY, storey 2, Y12_Z4-8_X6-12 | Decides | 0.60%, FEMA 356 Table 6-19, p. 6-52, life safety. Deformation check of NBC 105:2025 §9.3.3.2, p. 48 |
| Walls | Shear of the whole wall against its expected strength | 0.55 |  |  |  |  |  |  | 0.55 | M0 XY, storey 2, Y12_Z4-8_X6-12 | Decides | PEER 2017/06 Eq. 4-2, p. 4-29, for walls with small bending strains |
| Walls | Shear of all walls of one direction | 0.66 |  |  |  |  |  |  | 0.66 | M0 XY, storey 2, All Y walls, plate alone | Decides | ACI 318-25 §A.11.3.2.1, p. 630, with ASCE 7-22 Eq. 16.4-1, p. 190. Project rule for the wall shear of nonlinear runs. The reinforced concrete alone or its steel plate alone, ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126, never both added |
| Walls | Shear of a single pier | 0.79 |  |  |  |  |  |  | 0.79 | M0 XY, storey 2, Y12_Z4-8_X6-12, plate alone | Decides | ACI 318-25 §A.11.3.2.1, p. 630, with ASCE 7-22 Eq. 16.4-1, p. 190. Project rule for the wall shear of nonlinear runs. The reinforced concrete alone or its steel plate alone, ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126, never both added |
| Walls | Shear of all walls of one direction, as if they had no plate | 1.83 |  |  |  |  |  |  | 1.83 | M0 XY, storey 2, All Y walls | Informs only | ACI 318-25 §A.11.3.2.1, p. 630, with ASCE 7-22 Eq. 16.4-1, p. 190. Shows what the plate is needed for |
| Walls | Shear of a single pier, as if it had no plate | 1.76 |  |  |  |  |  |  | 1.76 | M0 XY, storey 2, Y12_Z4-8_X6-12 | Informs only | ACI 318-25 §A.11.3.2.1, p. 630, with ASCE 7-22 Eq. 16.4-1, p. 190. Shows what the plate is needed for |
| Walls | Vertical concrete strain at the wall ends | 0.43 |  |  |  |  |  |  | 0.43 | M0 XY, storey 1, 6426 | Decides | 0.005, ACI 318-25 §A.11.3.2.1(c), p. 630. Below it the shear strength of the rule holds |
| Walls | Vertical bar strain at the wall ends | 0.25 |  |  |  |  |  |  | 0.25 | M0 XY, storey 1, 8927 | Decides | 0.01, ACI 318-25 §A.11.3.2.1(d), p. 630. Below it the shear strength of the rule holds |
| Walls | Shear stress against the design limit, as a screen | 2.05 |  |  |  |  |  |  | 2.05 | M0 XY, storey 2, Y12_Z4-8_X6-12 | Informs only | NBC 105:2025 Annex A §5.2, p. 77, 0.62√fck. A rule for the factored design shear |
| Walls | Horizontal steel of the piers | 0.37 |  |  |  |  |  |  | 0.37 | M0 YX, storey 1, X6_Z0-2.5_X6-8 | Decides | NBC 105:2025 Annex A §5.2, p. 77. The least steel where the steel plate alone carries the shear, ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126 |
| Walls | Horizontal steel of the piers, as if they had no plate | 2.00 |  |  |  |  |  |  | 2.00 | M0 XY, storey 2, Y12_Z4-8_X6-12 | Informs only | NBC 105:2025 Annex A §5.2, p. 77, also above its stress limit. Shows what the plate is needed for |
| Steel plates | Shear in the plate itself | 0.37 |  |  |  |  |  |  | 0.37 | M0 YX, storey 2, X6_Z4-6.5_X10-14 | Decides | 0.9 × 0.6 Fy of the plate area, ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126 |
| Steel plates | Axial force, bending and shear of the plate at the same time | 1.77 |  |  |  |  |  |  | 1.77 | M0 XY, storey 1, X12_Z0-2.5_X16-18 | Informs only | 0.9 Fy, lowered by the shear stress (von Mises), M/Mp + (N/Np)². The plate bends with the wall, so the wall strains decide |
| Coupling beams | Shear | 1.00 |  |  |  |  |  |  | 1.00 | M0 YX, storey 6, 717 | Informs only | Shear at which the hinge yields. A yielded beam stays at it and the rotation decides |
| Coupling beams | Hinge rotation after yield | 0.38 |  |  |  |  |  |  | 0.38 | M0 YX, storey 6, 717 | Decides | Rotation at which strength loss starts, without the bending of the beam, Naish et al. 2013 Table 5 |

## Largest forces

Largest absolute value over both directions. A damper works along its axis only, so it has force, stroke and velocity but no shear or torsion.

| Members | Action | M0 | M1 | M2 | M3 | M4 | M5 | M6 | Largest | Where |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Beams | Axial compression (kN) | 2 |  |  |  |  |  |  | 2 | M0 XY, storey 13, 287 |
| Beams | Axial tension (kN) | 0 |  |  |  |  |  |  | 0 | M0 YX, storey 11, 251 |
| Beams | Shear, vertical (kN) | 2,411 |  |  |  |  |  |  | 2,411 | M0 XY, storey 13, 287 |
| Beams | Shear, sideways (kN) | 0 |  |  |  |  |  |  | 0 | M0 XY, storey 24, 506 |
| Beams | Torsion (kN·m) | 481 |  |  |  |  |  |  | 481 | M0 YX, storey 12, 560 |
| Beams | Moment end I, lowest (kN·m) | 7,079 |  |  |  |  |  |  | 7,079 | M0 XY, storey 13, 331 |
| Beams | Moment end I, highest (kN·m) | 6,549 |  |  |  |  |  |  | 6,549 | M0 YX, storey 13, 295 |
| Beams | Moment end J, lowest (kN·m) | 7,184 |  |  |  |  |  |  | 7,184 | M0 XY, storey 13, 287 |
| Beams | Moment end J, highest (kN·m) | 6,728 |  |  |  |  |  |  | 6,728 | M0 XY, storey 12, 380 |
| Beams | Sideways moment (kN·m) | 0 |  |  |  |  |  |  | 0 | M0 XY, storey 24, 506 |
| Beams | Chord rotation (mrad) | 12 |  |  |  |  |  |  | 12 | M0 XY, storey 19, 283 |
| Beams | Lengthening (mm) | 6 |  |  |  |  |  |  | 6 | M0 XY, storey 25, 518 |
| Columns | Axial compression (kN) | 38,392 |  |  |  |  |  |  | 38,392 | M0 XY, storey 1, 1010 |
| Columns | Axial tension (kN) | 8,128 |  |  |  |  |  |  | 8,128 | M0 XY, storey 3, 238 |
| Columns | Shear, local y (kN) | 2,163 |  |  |  |  |  |  | 2,163 | M0 XY, storey 13, 9 |
| Columns | Shear, local z (kN) | 2,274 |  |  |  |  |  |  | 2,274 | M0 YX, storey 13, 9 |
| Columns | Torsion (kN·m) | 232 |  |  |  |  |  |  | 232 | M0 YX, storey 5, 16 |
| Columns | Moment about local y (kN·m) | 9,733 |  |  |  |  |  |  | 9,733 | M0 YX, storey 1, 80 |
| Columns | Moment about local z (kN·m) | 9,193 |  |  |  |  |  |  | 9,193 | M0 XY, storey 1, 220 |
| Columns | Chord rotation (mrad) | 2 |  |  |  |  |  |  | 2 | M0 YX, storey 1, 60 |
| Walls | Vertical tension strain (‰) | 3 |  |  |  |  |  |  | 3 | M0 XY, storey 1, 8927 |
| Walls | Vertical compression strain (‰) | 2 |  |  |  |  |  |  | 2 | M0 XY, storey 1, 6426 |
| Walls | Edge panel compression (MPa) | 44 |  |  |  |  |  |  | 44 | M0 XY, storey 1, 6426 |
| Walls | Edge panel tension (MPa) | 7 |  |  |  |  |  |  | 7 | M0 XY, storey 1, 8936 |
| Walls | Shear deformation (‰) | 3 |  |  |  |  |  |  | 3 | M0 XY, storey 2, 10391 |
| Wall piers | Axial compression (kN) | 121,322 |  |  |  |  |  |  | 121,322 | M0 YX, storey 1, Y6_Z0-4_X6-12 |
| Wall piers | Axial tension (kN) | 59,169 |  |  |  |  |  |  | 59,169 | M0 XY, storey 1, X12_Z0-2.5_X10-14 |
| Wall piers | In-plane shear (kN) | 24,584 |  |  |  |  |  |  | 24,584 | M0 XY, storey 2, Y12_Z4-8_X6-12 |
| Wall piers | In-plane moment (kN·m) | 201,541 |  |  |  |  |  |  | 201,541 | M0 XY, storey 1, Y6_Z0-4_X6-12 |
| Wall piers | Out-of-plane shear (kN) | 1,646 |  |  |  |  |  |  | 1,646 | M0 YX, storey 2, Y18_Z4-8_X6-12 |
| Wall piers | Out-of-plane moment (kN·m) | 3,768 |  |  |  |  |  |  | 3,768 | M0 YX, storey 2, Y18_Z4-8_X6-12 |
| Wall piers | Torsion (kN·m) | 2,390 |  |  |  |  |  |  | 2,390 | M0 YX, storey 2, Y6_Z4-8_X6-12 |
| Wall piers | Shear stress (MPa) | 9 |  |  |  |  |  |  | 9 | M0 XY, storey 2, Y12_Z4-8_X6-12 |
| Steel plates | In-plane shear (kN) | 13,731 |  |  |  |  |  |  | 13,731 | M0 XY, storey 2, Y12_Z4-8_X6-12 |
| Steel plates | Axial compression (kN) | 44,784 |  |  |  |  |  |  | 44,784 | M0 YX, storey 1, Y6_Z0-4_X6-12 |
| Steel plates | Axial tension (kN) | 51,723 |  |  |  |  |  |  | 51,723 | M0 XY, storey 1, X12_Z0-2.5_X10-14 |
| Steel plates | In-plane moment (kN·m) | 106,996 |  |  |  |  |  |  | 106,996 | M0 XY, storey 1, Y6_Z0-4_X6-12 |
| Coupling beams | Shear (kN) | 5,101 |  |  |  |  |  |  | 5,101 | M0 YX, storey 6, 717 |
| Coupling beams | Axial force (kN) | 2,670 |  |  |  |  |  |  | 2,670 | M0 XY, storey 5, 593 |
| Coupling beams | Sideways shear (kN) | 45 |  |  |  |  |  |  | 45 | M0 YX, storey 4, 594 |
| Coupling beams | Torsion (kN·m) | 5 |  |  |  |  |  |  | 5 | M0 XY, storey 25, 823 |
| Coupling beams | End moment (kN·m) | 5,314 |  |  |  |  |  |  | 5,314 | M0 YX, storey 6, 717 |
| Coupling beams | Sideways moment (kN·m) | 47 |  |  |  |  |  |  | 47 | M0 XY, storey 3, 472 |
| Coupling beams | Mid-span slip (mm) | 26 |  |  |  |  |  |  | 26 | M0 YX, storey 6, 717 |
| Coupling beams | Hinge rotation (mrad) | 13 |  |  |  |  |  |  | 13 | M0 YX, storey 6, 717 |
| Steel plates | Out-of-plane shear (kN) | 1,374 |  |  |  |  |  |  | 1,374 | M0 XY, storey 2, Y6_Z4-8_X6-12 |
| Steel plates | Out-of-plane moment (kN·m) | 2,749 |  |  |  |  |  |  | 2,749 | M0 XY, storey 2, Y6_Z4-8_X6-12 |
| Steel plates | Torsion (kN·m) | 1,702 |  |  |  |  |  |  | 1,702 | M0 XY, storey 2, Y6_Z4-8_X6-12 |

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
