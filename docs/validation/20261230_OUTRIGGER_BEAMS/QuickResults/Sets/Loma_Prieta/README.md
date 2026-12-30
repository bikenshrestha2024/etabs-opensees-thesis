# Loma Prieta: M0 to M6 side by side

**2 of 14 runs of this set are finished. Still to come: M1 XY, M3 XY, M4 XY, M5 XY, M6 XY, M0 YX, M1 YX, M2 YX, M3 YX, M4 YX, M5 YX, M6 YX.** Every deciding check of the finished nonlinear runs is met.

These are short sizing trials and no full records of NBC 105:2025 main code §9.3, printed pp. 45–48. It is a research result and no design approval.

## Calculated part of the earthquake

- XY: 4.355 to 9.855 s of 39.98 s
- YX: 4.355 to 11.855 s

![Whole earthquake with the calculated seconds, XY](../../Runs/001_M0_Loma_Prieta_XY/Earthquake.png)

## Runs

The layout opens the page of the run with its curves, Excel workbook and Word report.

| Layout | Direction | State | Top storey X (mm) | Top storey Y (mm) | Drift X (%) | Drift Y (%) | Base shear X (kN) | Base shear Y (kN) | Highest use | Check with the highest use | Result |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [M0](../../Runs/001_M0_Loma_Prieta_XY/README.md) | XY | Finished | 528 | 656 | 0.77 | 0.93 | 59,848 | 70,069 | 0.78 | Beams: shear with the torsion of the same moment | Met |
| M1 | XY | Waiting |  |  |  |  |  |  |  |  |  |
| [M2](../../Runs/003_M2_Loma_Prieta_XY/README.md) | XY | Finished | 517 | 638 | 0.75 | 0.91 | 59,385 | 70,545 | 0.78 | Beams: shear with the torsion of the same moment | Met |
| M3 | XY | Waiting |  |  |  |  |  |  |  |  |  |
| M4 | XY | Waiting |  |  |  |  |  |  |  |  |  |
| M5 | XY | Waiting |  |  |  |  |  |  |  |  |  |
| M6 | XY | Waiting |  |  |  |  |  |  |  |  |  |
| M0 | YX | Waiting |  |  |  |  |  |  |  |  |  |
| M1 | YX | Waiting |  |  |  |  |  |  |  |  |  |
| M2 | YX | Waiting |  |  |  |  |  |  |  |  |  |
| M3 | YX | Waiting |  |  |  |  |  |  |  |  |  |
| M4 | YX | Waiting |  |  |  |  |  |  |  |  |  |
| M5 | YX | Waiting |  |  |  |  |  |  |  |  |  |
| M6 | YX | Waiting |  |  |  |  |  |  |  |  |  |

## All methods

Use is demand divided by strength or limit. The linear checks compare factored forces with design strength. The nonlinear checks compare strains, rotations and forces with their own limits. The sheets Linear checks and Nonlinear checks name each one. An empty cell has no such check or no finished run. Dampers carry no force in the linear strength checks.

| Members | Layout | Gravity | ESM, SLS | ESM, ULS | MRSM, SLS | MRSM, ULS | NLTHA Loma Prieta XY | NLTHA Loma Prieta YX | Largest use | Result |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Storeys | M0 |  |  |  |  |  | 0.37 |  | 0.37 | Met |
| Storeys | M2 |  |  |  |  |  | 0.36 |  | 0.36 | Met |
| Beams | M0 |  |  |  |  |  | 0.78 |  | 0.78 | Met |
| Beams | M2 |  |  |  |  |  | 0.78 |  | 0.78 | Met |
| Columns | M0 |  |  |  |  |  | 0.54 |  | 0.54 | Met |
| Columns | M2 |  |  |  |  |  | 0.52 |  | 0.52 | Met |
| Walls | M0 |  |  |  |  |  | 0.62 |  | 0.62 | Met |
| Walls | M2 |  |  |  |  |  | 0.62 |  | 0.62 | Met |
| Steel plates | M0 |  |  |  |  |  | 0.28 |  | 0.28 | Met |
| Steel plates | M2 |  |  |  |  |  | 0.28 |  | 0.28 | Met |
| Coupling beams | M0 |  |  |  |  |  | 0.21 |  | 0.21 | Met |
| Coupling beams | M2 |  |  |  |  |  | 0.19 |  | 0.19 | Met |
| Dampers | M2 |  |  |  |  |  | 0.77 |  | 0.77 | Met |

## Nonlinear checks

| Members | Check | M0 | M1 | M2 | M3 | M4 | M5 | M6 | Largest use | Where | Counts | Basis |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Storeys | Drift | 0.37 |  | 0.36 |  |  |  |  | 0.37 | M0 XY, storey 21, Y | Decides | NBC 105:2025 §5.5.3, p. 37, 2.5% at ULS |
| Columns | Strain of the confined core | 0.15 |  | 0.15 |  |  |  |  | 0.15 | M0 XY, storey 1, 1075 | Decides | Strain at hoop fracture of the designed hoops |
| Columns | Shear | 0.54 |  | 0.52 |  |  |  |  | 0.54 | M0 XY, storey 13, 149 | Decides | Design shear strength of the section and its hoops, IS 456:2000 §40 |
| Columns | Axial compression with gravity | 1.12 |  | 1.13 |  |  |  |  | 1.13 | M2 XY, storey 1, 220 | Informs only | 0.40 fck Ag, IS 13920:2016 §7.1, p. 7, for factored design forces. The strain of the core decides |
| Beams | Strain of the confined core | 0.28 |  | 0.27 |  |  |  |  | 0.28 | M0 XY, storey 14, 402 | Decides | Strain at hoop fracture of the designed hoops |
| Beams | Shear | 0.72 |  | 0.71 |  |  |  |  | 0.72 | M0 XY, storey 14, 378 | Decides | Design shear strength of the section and its hoops, IS 456:2000 §40. Use the smaller effective depth when both faces are scheduled. |
| Beams | Shear with the torsion of the same moment | 0.78 |  | 0.78 |  |  |  |  | 0.78 | M0 XY, storey 5, 810 | Decides | Equivalent shear V + 1.6 T/b, IS 456:2000 §41.3.1. The torsion counts up to the cracking torque, ACI 318-25 §22.7.3.2, p. 462 |
| Walls | Strain of the confined ends | 0.27 |  | 0.27 |  |  |  |  | 0.27 | M0 XY, storey 1, 9568 | Decides | Strain at hoop fracture of the designed hoops |
| Walls | Strain of the horizontal bars | 0.04 |  | 0.04 |  |  |  |  | 0.04 | M0 XY, storey 7, 8190 | Decides | Yield strain of the bars. Deformation check of NBC 105:2025 §9.3.3.2, p. 48 |
| Walls | Strain of the diagonal concrete | 0.62 |  | 0.60 |  |  |  |  | 0.62 | M0 XY, storey 1, 9562 | Decides | 0.0035, IS 456:2000 §38.1(b). Deformation check of NBC 105:2025 §9.3.3.2, p. 48 |
| Walls | Shear angle of the piers | 0.08 |  | 0.08 |  |  |  |  | 0.08 | M0 XY, storey 2, Y12_Z4-8_X6-12 | Decides | 0.60%, FEMA 356 Table 6-19, p. 6-52, life safety. Deformation check of NBC 105:2025 §9.3.3.2, p. 48 |
| Walls | Shear of the whole wall against its expected strength | 0.43 |  | 0.43 |  |  |  |  | 0.43 | M2 XY, storey 6, Y12_Z20-24_X6-12 | Decides | PEER 2017/06 Eq. 4-2, p. 4-29, for walls with small bending strains |
| Walls | Shear of all walls of one direction | 0.51 |  | 0.52 |  |  |  |  | 0.52 | M2 XY, storey 6, All Y walls, plate alone | Decides | ACI 318-25 §A.11.3.2.1, p. 630, with ASCE 7-22 Eq. 16.4-1, p. 190. Project rule for the wall shear of nonlinear runs. The reinforced concrete alone or its steel plate alone, ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126, never both added |
| Walls | Shear of a single pier | 0.62 |  | 0.62 |  |  |  |  | 0.62 | M2 XY, storey 6, Y12_Z20-24_X6-12, plate alone | Decides | ACI 318-25 §A.11.3.2.1, p. 630, with ASCE 7-22 Eq. 16.4-1, p. 190. Project rule for the wall shear of nonlinear runs. The reinforced concrete alone or its steel plate alone, ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126, never both added |
| Walls | Shear of all walls of one direction, as if they had no plate | 1.90 |  | 1.90 |  |  |  |  | 1.90 | M2 XY, storey 2, All Y walls | Informs only | ACI 318-25 §A.11.3.2.1, p. 630, with ASCE 7-22 Eq. 16.4-1, p. 190. Shows what the plate is needed for |
| Walls | Shear of a single pier, as if it had no plate | 1.75 |  | 1.77 |  |  |  |  | 1.77 | M2 XY, storey 2, Y12_Z4-8_X6-12 | Informs only | ACI 318-25 §A.11.3.2.1, p. 630, with ASCE 7-22 Eq. 16.4-1, p. 190. Shows what the plate is needed for |
| Walls | Vertical concrete strain at the wall ends | 0.43 |  | 0.42 |  |  |  |  | 0.43 | M0 XY, storey 1, 9562 | Decides | 0.005, ACI 318-25 §A.11.3.2.1(c), p. 630. Below it the shear strength of the rule holds |
| Walls | Vertical bar strain at the wall ends | 0.20 |  | 0.20 |  |  |  |  | 0.20 | M0 XY, storey 1, 6414 | Decides | 0.01, ACI 318-25 §A.11.3.2.1(d), p. 630. Below it the shear strength of the rule holds |
| Walls | Total demand on gross RC reference screen | 2.04 |  | 2.07 |  |  |  |  | 2.07 | M2 XY, storey 2, Y12_Z4-8_X6-12 | Informs only | NBC 105:2025 Annex A §5.2, p. 77. A hypothetical solid RC wall takes the entire shear |
| Walls | Horizontal steel, minimum only for plated piers | 0.30 |  | 0.30 |  |  |  |  | 0.30 | M0 XY, storey 1, X6_Z0-2.5_X6-8 | Decides | NBC 105:2025 Annex A §5.2, p. 77. On plated piers this checks minimum detailing only where the separate plate screen holds. Transfer and RC resistance remain open |
| Walls | Gross RC bar reference without plate | 0.91 |  | 0.92 |  |  |  |  | 0.92 | M2 XY, storey 8, X6_Z28-30.5_X10-14 | Informs only | NBC 105:2025 Annex A §5.2, p. 77. Valid only below the solid RC stress ceiling |
| Steel plates | Shear in the plate itself | 0.28 |  | 0.28 |  |  |  |  | 0.28 | M0 XY, storey 7, X6_Z24-26.5_X10-14 | Decides | 0.9 × 0.6 Fy of the plate area, ANSI/AISC 341-22 Eq. H6-1, p. 9.1-126 |
| Steel plates | Axial force, bending and shear of the plate at the same time | 1.42 |  | 1.34 |  |  |  |  | 1.42 | M0 XY, storey 1, X6_Z0-2.5_X6-8 | Informs only | 0.9 Fy, lowered by the shear stress (von Mises), M/Mp + (N/Np)². The plate bends with the wall, so the wall strains decide |
| Coupling beams | Shear | 1.00 |  | 1.00 |  |  |  |  | 1.00 | M0 XY, storey 15, 833 | Informs only | Shear at which the hinge yields. A yielded beam stays at it and the rotation decides |
| Coupling beams | Hinge rotation after yield | 0.21 |  | 0.19 |  |  |  |  | 0.21 | M0 XY, storey 15, 833 | Decides | Rotation at which strength loss starts, without the bending of the beam, Naish et al. 2013 Table 5 |
| Dampers | Force with the design margins |  |  | 0.77 |  |  |  |  | 0.77 | M2 XY, storey 13, Y | Decides | Assumed rating |
| Dampers | Stroke with the design margins |  |  | 0.34 |  |  |  |  | 0.34 | M2 XY, storey 13, Y | Decides | Assumed rating |

## Largest forces

Largest absolute value over both directions. A damper works along its axis only, so it has force, stroke and velocity but no shear or torsion.

| Members | Action | M0 | M1 | M2 | M3 | M4 | M5 | M6 | Largest | Where |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Beams | Axial compression (kN) | 1 |  | 1 |  |  |  |  | 1 | M0 XY, storey 25, 518 |
| Beams | Axial tension (kN) | 0 |  | 0 |  |  |  |  | 0 | M2 XY, storey 11, 251 |
| Beams | Shear, vertical (kN) | 2,284 |  | 2,258 |  |  |  |  | 2,284 | M0 XY, storey 12, 296 |
| Beams | Shear, sideways (kN) | 0 |  | 0 |  |  |  |  | 0 | M2 XY, storey 25, 533 |
| Beams | Torsion (kN·m) | 572 |  | 561 |  |  |  |  | 572 | M0 XY, storey 25, 529 |
| Beams | Moment end I, lowest (kN·m) | 6,881 |  | 6,741 |  |  |  |  | 6,881 | M0 XY, storey 12, 296 |
| Beams | Moment end I, highest (kN·m) | 6,294 |  | 6,227 |  |  |  |  | 6,294 | M0 XY, storey 12, 404 |
| Beams | Moment end J, lowest (kN·m) | 6,497 |  | 6,442 |  |  |  |  | 6,497 | M0 XY, storey 12, 322 |
| Beams | Moment end J, highest (kN·m) | 7,074 |  | 6,979 |  |  |  |  | 7,074 | M0 XY, storey 12, 380 |
| Beams | Sideways moment (kN·m) | 0 |  | 0 |  |  |  |  | 0 | M2 XY, storey 25, 533 |
| Beams | Chord rotation (mrad) | 11 |  | 11 |  |  |  |  | 11 | M0 XY, storey 18, 549 |
| Beams | Lengthening (mm) | 6 |  | 5 |  |  |  |  | 6 | M0 XY, storey 22, 458 |
| Columns | Axial compression (kN) | 34,085 |  | 34,493 |  |  |  |  | 34,493 | M2 XY, storey 1, 220 |
| Columns | Axial tension (kN) | 7,937 |  | 7,912 |  |  |  |  | 7,937 | M0 XY, storey 2, 1009 |
| Columns | Shear, local y (kN) | 2,169 |  | 2,087 |  |  |  |  | 2,169 | M0 XY, storey 13, 129 |
| Columns | Shear, local z (kN) | 2,284 |  | 2,196 |  |  |  |  | 2,284 | M0 XY, storey 13, 149 |
| Columns | Torsion (kN·m) | 231 |  | 202 |  |  |  |  | 231 | M0 XY, storey 16, 6 |
| Columns | Moment about local y (kN·m) | 7,582 |  | 7,544 |  |  |  |  | 7,582 | M0 XY, storey 1, 1055 |
| Columns | Moment about local z (kN·m) | 7,822 |  | 7,666 |  |  |  |  | 7,822 | M0 XY, storey 1, 1035 |
| Columns | Chord rotation (mrad) | 2 |  | 2 |  |  |  |  | 2 | M0 XY, storey 25, 200 |
| Walls | Vertical tension strain (‰) | 2 |  | 2 |  |  |  |  | 2 | M0 XY, storey 1, 6414 |
| Walls | Vertical compression strain (‰) | 2 |  | 2 |  |  |  |  | 2 | M0 XY, storey 1, 9562 |
| Walls | Edge panel compression (MPa) | 41 |  | 40 |  |  |  |  | 41 | M0 XY, storey 1, 8926 |
| Walls | Edge panel tension (MPa) | 6 |  | 6 |  |  |  |  | 6 | M0 XY, storey 1, 8924 |
| Walls | Shear deformation (‰) | 2 |  | 2 |  |  |  |  | 2 | M0 XY, storey 2, 10391 |
| Wall piers | Axial compression (kN) | 115,609 |  | 115,060 |  |  |  |  | 115,609 | M0 XY, storey 1, Y18_Z0-4_X6-12 |
| Wall piers | Axial tension (kN) | 65,124 |  | 64,847 |  |  |  |  | 65,124 | M0 XY, storey 1, X12_Z0-2.5_X10-14 |
| Wall piers | In-plane shear (kN) | 24,487 |  | 24,740 |  |  |  |  | 24,740 | M2 XY, storey 2, Y12_Z4-8_X6-12 |
| Wall piers | In-plane moment (kN·m) | 202,625 |  | 199,512 |  |  |  |  | 202,625 | M0 XY, storey 1, Y18_Z0-4_X6-12 |
| Wall piers | Out-of-plane shear (kN) | 1,382 |  | 1,456 |  |  |  |  | 1,456 | M2 XY, storey 12, Y6_Z44-48_X6-12 |
| Wall piers | Out-of-plane moment (kN·m) | 2,958 |  | 2,969 |  |  |  |  | 2,969 | M2 XY, storey 2, Y6_Z4-8_X6-12 |
| Wall piers | Torsion (kN·m) | 2,710 |  | 2,705 |  |  |  |  | 2,710 | M0 XY, storey 2, Y18_Z4-8_X6-12 |
| Wall piers | Shear stress (MPa) | 9 |  | 9 |  |  |  |  | 9 | M2 XY, storey 2, Y12_Z4-8_X6-12 |
| Wall piers | Total V (kN) | 24,487 |  | 24,740 |  |  |  |  | 24,740 | M2 XY, storey 2, Y12_Z4-8_X6-12 |
| Wall piers | Plate V (kN) | 13,669 |  | 13,214 |  |  |  |  | 13,669 | M0 XY, storey 3, Y12_Z8-12_X6-12 |
| Wall piers | RC V (kN) | 13,057 |  | 12,544 |  |  |  |  | 13,057 | M0 XY, storey 6, Y12_Z20-24_X6-12 |
| Wall piers | Jamb V (kN) | 7,783 |  | 7,700 |  |  |  |  | 7,783 | M0 XY, storey 10, X12_Z36-38.5_X10-14 |
| Wall piers | Net RC (mm) | 564 |  | 564 |  |  |  |  | 564 | M2 XY, storey 6, X6_Z20-22.5_X6-8 |
| Wall piers | Independent RC peak (kN) | 13,938 |  | 14,314 |  |  |  |  | 14,314 | M2 XY, storey 6, Y12_Z20-24_X6-12 |
| Wall piers | RC peak on net leaves (MPa) | 7 |  | 7 |  |  |  |  | 7 | M2 XY, storey 2, X12_Z4-6.5_X10-14 |
| Wall piers | RC reference (MPa) | 4 |  | 4 |  |  |  |  | 4 | M2 XY, storey 1, X6_Z0-2.5_X6-8 |
| Steel plates | In-plane shear (kN) | 15,559 |  | 15,216 |  |  |  |  | 15,559 | M0 XY, storey 2, Y12_Z4-8_X6-12 |
| Steel plates | Axial compression (kN) | 57,215 |  | 56,896 |  |  |  |  | 57,215 | M0 XY, storey 1, Y18_Z0-4_X6-12 |
| Steel plates | Axial tension (kN) | 59,027 |  | 59,011 |  |  |  |  | 59,027 | M0 XY, storey 1, X12_Z0-2.5_X10-14 |
| Steel plates | In-plane moment (kN·m) | 127,808 |  | 125,883 |  |  |  |  | 127,808 | M0 XY, storey 1, Y18_Z0-4_X6-12 |
| Steel plates | Out-of-plane shear (kN) | 1,324 |  | 1,395 |  |  |  |  | 1,395 | M2 XY, storey 12, Y6_Z44-48_X6-12 |
| Steel plates | Out-of-plane moment (kN·m) | 2,648 |  | 2,789 |  |  |  |  | 2,789 | M2 XY, storey 12, Y6_Z44-48_X6-12 |
| Steel plates | Torsion (kN·m) | 2,585 |  | 2,585 |  |  |  |  | 2,585 | M0 XY, storey 2, Y18_Z4-8_X6-12 |
| Coupling beams | Shear (kN) | 5,101 |  | 5,101 |  |  |  |  | 5,101 | M2 XY, storey 4, 594 |
| Coupling beams | Axial force (kN) | 2,686 |  | 2,699 |  |  |  |  | 2,699 | M2 XY, storey 8, 715 |
| Coupling beams | Sideways shear (kN) | 60 |  | 54 |  |  |  |  | 60 | M0 XY, storey 15, 460 |
| Coupling beams | Torsion (kN·m) | 6 |  | 6 |  |  |  |  | 6 | M2 XY, storey 25, 823 |
| Coupling beams | End moment (kN·m) | 5,185 |  | 5,187 |  |  |  |  | 5,187 | M2 XY, storey 8, 715 |
| Coupling beams | Sideways moment (kN·m) | 61 |  | 55 |  |  |  |  | 61 | M0 XY, storey 15, 460 |
| Coupling beams | Mid-span slip (mm) | 14 |  | 14 |  |  |  |  | 14 | M0 XY, storey 15, 833 |
| Coupling beams | Hinge rotation (mrad) | 7 |  | 7 |  |  |  |  | 7 | M0 XY, storey 15, 833 |
| Dampers | Force (kN) |  |  | 1,819 |  |  |  |  | 1,819 | M2 XY, storey 13, 1232 |
| Dampers | Displacement (mm) |  |  | 25 |  |  |  |  | 25 | M2 XY, storey 13, 1232 |
| Dampers | Velocity (m/s) |  |  | 0 |  |  |  |  | 0 | M2 XY, storey 13, 1367 |
| Dampers | Energy taken (kJ) |  |  | 137 |  |  |  |  | 137 | M2 XY, storey 13, 1239 |

## Figures

![Top storey displacement and base shear of every layout](Response.png)

*Top storey displacement and base shear of every layout.*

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
