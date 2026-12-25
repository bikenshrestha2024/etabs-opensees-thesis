# Kobe trials of M0 and M2 with the 480 × 1,000 mm beam set

25 December 2026 · NBC 105:2025 · research output, not a design approval

**These trials used the SHS 400 × 400 × 16 braces and the bars of 24 December.** The braces and bars were changed because of them. See the [sizes with the new braces](../20261225_SHS350x20_SIZES/README.md).

The [common sizes](../20261224_COMMON_480_SIZES.md) pass every static and spectrum check in all seven layouts. In the first two nonlinear trials drift, columns, beams, coupling beams and dampers have room, but **the walls carry up to 1.59 times the shear stress that the linear design allows**. The sizes are therefore not final. They will be settled when all seven layouts have run with all eight earthquake pairs.

| Element | Size in every layout and storey |
|---|---|
| Beams | 480 × 1,000 mm |
| Columns | 1,100 and 1,250 mm square |
| Walls and coupling beams | 600 mm thick, coupling beams 1,500 mm deep above the openings |
| Slab | 140 mm |
| Braces | inverted V, SHS 400 × 400 × 16 |
| Dampers | inverted V, Cd 5,200 kN(s/m)^0.4 |

## Nonlinear trials, Kobe pair, XY, ULS

Each trial covers 1.58 to 7.68 s of the record, the [piece chosen for this pair](../../source/components/nonlinear_time_history/window_study.py.md). It is a sizing trial and not one of the full-record analyses of NBC 105:2025 §9.3, printed pp. 45–48. Beams, columns, walls and coupling beams are nonlinear in both layouts, with confined cores and wall ends, and so are the dampers of M2.

| Result | M0 | M2 |
|---|---|---|
| Base shear X / Y (MN) | 41.4 / 41.8 | 41.0 / 41.9 |
| Roof displacement X / Y (mm) | 458 / 491 | 453 / 478 |
| Beams yielded, of 3,300 solver elements | 1,453 | 1,425 |
| Columns yielded, of 450 | 0 | 0 |
| Wall elements yielded, of 3,200 | 21 | 9 |
| Members at the strain limit of the confined core | 0 | 0 |
| Energy balance error | 0.017% | 0.019% |

Use is demand over limit, so 1.00 is the limit.

| Member and check | M0 | M2 |
|---|---|---|
| Storey drift, limit 2.5% | 0.28 | 0.27 |
| Column core strain | 0.25 | 0.24 |
| Column shear | 0.71 | 0.73 |
| Beam core strain | 0.21 | 0.20 |
| Beam shear | 0.57 | 0.56 |
| Wall end strain | 0.35 | 0.33 |
| **Wall shear stress, 0.62√fck** | **1.59** | **1.59** |
| **Horizontal steel of the wall piers** | **1.23** | **1.13** |
| Coupling beam rotation | 0.06 | 0.07 |
| Damper force, with the design margins | – | 0.74 |
| Damper stroke, with the design margins | – | 0.31 |

![Wall shear stress over the height of M0 and M2 against the limit](Wall_Shear_by_Storey.png)

The wall shear stress is above the limit in storeys 1 to 7, highest in storey 2. The horizontal steel of the piers is short in storeys 21 to 23.

**How to read the wall result.** NBC 105:2025 §9.3.3.2, printed p. 48, judges members of a nonlinear run by their inelastic deformation, and the wall strains are at about one third of their limit. The stress limit of Annex A §5.2, printed p. 77, belongs to the linear design. It is an extra screen here. The wall elements (E_SFI_MVLEM_3D) already combine shear with bending. One pair decides nothing yet: fewer than 7 pairs are judged by their largest demand and more than 7 by their mean (§9.3.3, printed p. 47).

## How much of a full record a trial shows

An earlier M6 model has a full Kobe run of 40.94 s. The same model was run again from rest over the trial window only.

| Result, share of the full run | Full run, inside the window | Trial |
|---|---|---|
| Base shear X / Y | 1.00 / 1.00 | 1.00 / 1.04 |
| Storey drift X / Y | 1.00 / 0.90 | 0.98 / 0.90 |
| Roof displacement X / Y | 1.00 / 0.79 | 0.98 / 0.80 |
| Damper force / stroke | 1.00 / 0.88 | 1.01 / 0.86 |
| Shear in one wall pier | 1.00 | 0.89 |
| Brace force | 0.84 | 0.83 |
| Column force from the earthquake | 0.75 | 0.75 |

A trial shows the base shear and the damper force well. It shows too little brace force and column force, so those members need a margin or the full record. The two runs differ in one input: the coupling beam strength used 55.8 MPa concrete in the older run and 45 MPa in the trial.

## Static and spectrum results of all seven layouts

These complete runs have the final 140 mm slab. Every beam, column, wall, coupling beam, brace, slab panel, damper and joint is satisfied, and 17 of 17 ULS and 8 of 8 SLS combinations pass in each layout.

| Layout | Columns | Walls | Coupling beams | Braces | Dampers | Static drift ULS X / Y (%) | Spectrum drift ULS X / Y (%) | Static drift SLS X / Y (%) |
|---|---|---|---|---|---|---|---|---|
| M0 | 1.00 | 1.00 | 1.00 | – | – | 0.75 / 1.42 | 0.56 / 0.77 | 0.13 / 0.22 |
| M1 | 0.98 | 1.00 | 1.00 | 0.98 | – | 0.67 / 1.18 | 0.52 / 0.70 | 0.13 / 0.20 |
| M2 | 1.00 | 0.99 | 1.00 | – | 0.98 | 0.75 / 1.42 | 0.56 / 0.77 | 0.13 / 0.22 |
| M3 | 0.98 | 1.00 | 1.00 | 0.84 | – | 0.66 / 1.15 | 0.52 / 0.70 | 0.12 / 0.19 |
| M4 | 1.00 | 1.00 | 1.00 | 0.84 | 0.90 | 0.70 / 1.29 | 0.54 / 0.73 | 0.13 / 0.21 |
| M5 | 0.99 | 1.00 | 1.00 | 0.81 | – | 0.66 / 1.15 | 0.53 / 0.71 | 0.12 / 0.19 |
| M6 | 1.00 | 1.00 | 1.00 | 0.81 | 0.93 | 0.70 / 1.29 | 0.54 / 0.74 | 0.13 / 0.21 |

Bars are chosen for each member, so a use near 1.00 means that the steel was fitted to the force. Drift limits are 2.5% at ULS and 0.6% at SLS (§5.5.3, printed p. 37). The one FAIL of the NBC check in every layout is the number of full nonlinear pairs, 0 of at least 3 (§9.3.2.1, printed p. 46).

M6 was run a second time from the published program, ULS only, from gravity to the NBC check. All 20 result lines equal the first run.

## Storey stiffness

A storey is soft below 0.70 of the stiffness of the storey above, or below 0.80 of the mean of the three above (§5.4.1.2, printed p. 33). No layout has a soft storey at ULS, but **M3 and M5 pass only narrowly at storey 12 in X, 0.714 and 0.715 against 0.70**. The braces make storey 13 stiffer than the storey below it. Stiffer braces at storey 13 could push these two layouts below the limit. Lowest ratios:

| Layout | Direction | To the storey above, limit 0.70 | To the mean of three above, limit 0.80 |
|---|---|---|---|
| M0 | X | 1.046, storey 12 | 1.095, storey 11 |
| M0 | Y | 1.045, storey 12 | 1.091, storey 12 |
| M1 | X | 0.887, storey 12 | 0.959, storey 11 |
| M1 | Y | 0.898, storey 12 | 0.954, storey 10 |
| M2 | X | 1.047, storey 11 | 1.095, storey 11 |
| M2 | Y | 1.045, storey 12 | 1.093, storey 11 |
| M3 | X | 0.714, storey 12 | 0.830, storey 11 |
| M3 | Y | 0.839, storey 12 | 0.911, storey 10 |
| M4 | X | 0.822, storey 12 | 0.926, storey 11 |
| M4 | Y | 0.950, storey 12 | 1.021, storey 11 |
| M5 | X | 0.715, storey 12 | 0.825, storey 11 |
| M5 | Y | 0.837, storey 12 | 0.907, storey 10 |
| M6 | X | 0.823, storey 12 | 0.923, storey 11 |
| M6 | Y | 0.949, storey 12 | 1.018, storey 11 |

## Files

| File | Content |
|---|---|
| [Kobe_Trial_Demands.csv](Kobe_Trial_Demands.csv) | Largest demand, limit and use of each check |
| [Use_by_Storey.csv](Use_by_Storey.csv) | Use of each check at every storey |
| [Window_Check_M6_Kobe.csv](Window_Check_M6_Kobe.csv) | Trial against the full record |
| [Linear_Results_M0-M6.csv](Linear_Results_M0-M6.csv) | Use, drift and base shear by the static and spectrum method |
| [Storey_Stiffness.csv](Storey_Stiffness.csv) | Storey stiffness and ratios |

![Largest use of each kind of member](Largest_Use.png)

## Still open

- The trials of M1 and M3 to M6 with Kobe, and of all layouts with the other seven pairs.
- The wall shear, after the mean of the eight pairs is known.
- At least three full records for each layout.

Code: [check over all records](../../source/components/nonlinear_time_history/record_demands.py.md) · [trial windows](../../source/components/nonlinear_time_history/peak_window.py.md)
