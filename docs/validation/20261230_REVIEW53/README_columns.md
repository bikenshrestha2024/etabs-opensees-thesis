# Column checks within 1,400 mm and Ø40

## What the saved forces support

The 1,350 mm square with 56Ø40 is the smallest **tested** base section that clears the axial force and biaxial bending (PMM) comparison at M45. The 1,400 mm square with the same 56 bars reduces the governing base ratio from 0.96181 to 0.83581. The governing motion for both is M5 L5R40 Kocaeli XY at column 985, support 74. Both options remain subject to the supplementary compression reference below.

| S1 section and steel | Highest concurrent base PMM at I | Upper bound at J | Gross compression reference |
| --- | ---: | ---: | ---: |
| 1,300 mm installed cages | 1.28732 | 0.91609 | 1.62864 |
| 1,300 mm with 52Ø40 | 1.31426 | 0.92911 | 1.62864 |
| 1,350 mm with 56Ø40 | 0.96181 | 0.86207 | 1.51023 |
| 1,400 mm with 56Ø40 | 0.83581 | 0.82647 | 1.40429 |
| 1,400 mm with 60Ø40 | 0.77543 | 0.80288 | 1.40429 |

Each row uses the same saved actions and represents a separate section check. The 1,300 mm 52-bar ring has a smaller steel area than the installed mixed 56-bar cage. The installed S1 set contains fourteen mixed cages and four 48Ø36 cages. Beams, wall plates, gravity, mass and stiffness were unchanged in the saved histories. A new analysis is needed to measure redistribution. No new model or analysis was created here.

## What resolved the base flags

The initial independent moment envelopes in `ColumnFloor53.csv` paired each saved axial force with the largest absolute moment in each direction plus a separate near-concentric check. These conservative bounds can mix times. For 1,400 mm with 60Ø40 they reached 1.00776 at 985 I in M3 Loma Prieta XY and 1.01353 at 1010 I in M5 L5R40 Gorkha XY.

Each of the 18 column feet connects to a single frame at a fully fixed node. The histories record reactions at every accepted state. For these verified local axes, local My = −global MY and local Mz = global MX. The script uses the column axial history directly, checks FZ minus the half-column self-weight against N and checks the two moments against every corresponding paired sample and all native signed extrema. Maximum discrepancies were below 0.000009 kN and 0.000488 kN·m. The axial offset was 84.47505 kN. The offset belongs to the saved geometry.

Using concurrent forces at all 431,496 base-end states per option, the two flagged cases above reached **0.58741 and 0.60841**. Use `ColumnBase53.csv` for S1 I and `ColumnBounds53.csv` for the separate S1 J bounds. At installed sections there were 387 base I states above one. These states overlap the original sampled set. Do not add their counts.

## Upper columns and available records

The nine closed intervals consist of M0–M3 common Loma Prieta XY, M5 original, L5R40 and B21 Gorkha XY, and M5 L5R40 Kocaeli XY and YX. Each preserves its own forces, time interval and orientation. No active or pending M4 or M6 interval contributes. The installed check reproduced 195 samples above unity across 2,595,600 paired observations, and 1,157 conservative end bounds above unity. Other than S1 I, the end moments between samples remain unpaired.

| Storeys | Square side | Uniform bars | Peak sample | Upper bound |
| --- | ---: | ---: | ---: | ---: |
| 2–12 | 1,300 mm | 48Ø40 | 0.94770 | 0.98988 |
| 2–12 | 1,300 mm | 52Ø40 | 0.91639 | 0.91646 |
| 13–14 | 1,300 mm | 40Ø40 | 0.66842 | 0.98134 |
| 15–25 | 1,300 mm | 24Ø40 | 0.74113 | 0.92048 |
| 15–25 | 1,300 mm | 28Ø40 | 0.65157 | 0.80480 |

These are individual comparisons. For 24Ø40 at S25, columns 193 and 199 have sampled PMM of 0.74113 and 0.73984, with bounds 0.78028 and 0.84085. The same 24-bar option exceeds unity at S12. `ColumnTargets53.csv` includes the governing times, columns and jobs for selected positions. The 24- and 28-bar cases were considered only for S8–25.

## Limits and scope

- [NBC 105:2025 Annex A §§4.2–4.3](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=87) uses 0.08 fck for the applicability of the column provisions. The project tracks 0.40 fck on gross area separately. This additional ratio is distinct from the PMM calculation, including its near-concentric concrete and steel capacity. S1 reached 49,543.22 kN at 1010 in M5 L5R40 Gorkha XY. At 1,400 mm, 25.277 MPa divided by 0.40 requires 63.19 MPa to clear that reference. Substituting 65 MPa only in that denominator gives 0.97220. `ColumnStrength53.csv` contains arithmetic sensitivities only. No concrete strength change was included in the PMM, confinement, shear, stiffness or response calculations.
- [Annex A §2](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=81) has ductility and strength requirements for reinforcement. The section comparisons use the existing Fe550 analytical law with square symmetric rings, 40 mm clear cover, 16 mm links at 75 mm pitch and 76 mm to longitudinal bar centres. The candidates have 1–4% steel and at least 43.2 mm clear between adjacent bars. `ColumnTies53.csv` checks nominal overlap width up to 300 mm, pitch and required transverse area with a 415 MPa cap. The assumed arrangement supports each bar or every second bar. Historical tie widths are estimates from the leg counts. Hoop anchorage, congestion and actual placement remain outside this check.
- Column shear demand takes the largest of the native component envelope resultant, saved common linear shear and saved capacity shear across seven layouts, and the common Fe550 zero-axial beam sway calculation using both directions of 1.4 times the end-moment sum divided by storey height. The steel-only comparison omits concrete contribution and retains the project 4 MPa ceiling. The main comparison uses the project concrete contribution and no axial enhancement. This is a combined screen across sources. Only the common T1 beam geometry and cages are used for the recalculated sway term.
- [Annex A §4.1.1](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=83) gives a depth limit of one quarter of clear span for beams in scope. The common T1 minimum clear span at two 1,400 mm supports is 4,600 mm. The 1,150 mm depth uses the full allowance at 10 S12 beams and 36 receivers. At the 1,300 mm supports those beams have 25 mm depth margin. `beam_margin_mm` is measured against the common geometry. Joint shear and [column-to-beam strength](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf#page=96) need separate verification following reassignment.

## Reproduction

From the repository root use the project's Python 3.12 environment at idle priority. Supply the existing outputs root and a fresh review folder to `columns53.py`. Run the default comparison, then the same script with `--base-only`, then with `--bounds-only` against the same review folder. No output is replaced. The input binding is inherited from the verified Review 52 readers. The script reads saved files only and checks that OpenSeesPy was never loaded.
