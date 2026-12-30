# Common Trial 1 lower-wall plate options

[Offline calculation](../../../../validation/20261230_T1_INTERACTION/wall.py) · [Accepted-state alignment and interaction equation](../20261230_FVD_T1/plate.py.md) · [Wall material and weight](../../../components/nonlinear_time_history/wall_steel_plates.py.md)

From the repository root, choose a directory without existing WallOptions, WallLevels or WallEvidence CSVs. The calculation reads four pinned M0–M3 Loma Prieta XY ULS completion receipts and their saved inputs, forces and models. It never starts OpenSees or changes a run.

```powershell
python -B docs/validation/20261230_T1_INTERACTION/wall.py ../outputs ../outputs/T1_INTERACTION_CHECK
```

## What the peak means

The 4.355–9.855 s windows contain 9,060 states including the initial gravity states. At each of the 375 cuts per state, the signed total must equal the concurrent steel, concrete and link resultants. The calculation also checks clocks, signed recorder hashes, all peak shear splits, and all 276 sampled states per layout against the double-precision stream at the saved precision.

M2 is the only damped layout in this set. Its sampled maximum 1.342414 increases to 1.343425 across the accepted states. The critical cut is the base of X6_Z0-2.5_X6-8 at record time 8.445 s. Its concurrent steel actions are −27,646.94 kN axial, +11,154.29 kN m bending and −3,666.27 kN shear. The concrete carries −134.98 kN shear, giving −3,801.24 kN total with zero link contribution. Ignoring shear and setting φ to 1 still gives a maximum axial and bending reference of 1.118606. Neither independent peak combinations nor recorder decimation explains the flag.

The rectangular reference uses forces recovered at section cuts. A value above one signals a discrepancy with this idealization. Nodal resultants near a support can reflect stress redistribution and local effects. The records do not establish the Gauss-point stress state, biaxial yielding or local strains. A matched check should compare shell stress integration with the cut recovery before attributing the discrepancy to inadequate plate thickness.

## Options at unchanged steel forces

The archived J2 plate material takes 345 MPa from BRACE_FY. The script pins the two archived source files, checks for material overrides and checks the current reference constants. The 335 MPa column is a lower-strength sensitivity only. The additional 5% sensitivity scales simultaneous steel N, M and V together at 335 MPa. It is a numerical perturbation, without a prescribed design factor.

| S1 / S2 / S3–5 / S6 / S7–25, mm | Added kN | Peak at 345 | Peak at 335 | Peak at 335 and +5% actions |
|---|---:|---:|---:|---:|
| 55 / 55 / 55 / 36 / 36 | 0.00 | 1.41734 | 1.48481 | 1.60517 |
| 70 / 60 / 55 / 36 / 36 | 141.48 | 0.98037 | 1.02429 | 1.10221 |
| 72 / 58 / 55 / 36 / 36 | 141.48 | 0.94362 | 0.98797 | 1.06697 |
| 75 / 60 / 55 / 36 / 36 | 176.85 | 0.91045 | 0.95470 | 1.03398 |
| 80 / 60 / 55 / 36 / 36 | 212.22 | 0.91045 | 0.95470 | 1.03398 |
| 75 / 65 / 55 / 40 / 36 | 240.52 | 0.88567 | 0.92468 | 0.99389 |

M0 governs these four-layout maxima. At 335 MPa the required S1 and S2 thicknesses for unchanged forces are 71.135 and 57.554 mm. Increasing only S1 beyond 75 mm leaves the 75/60 peak unchanged. At +5% the S2 and S6 thickness bounds rise to 60.432 and 36.740 mm. The last option has little margin even in this limited sensitivity. Changes in mass, stiffness, RC net area and load sharing require new matched building response before selecting a schedule. The comparison cannot resolve M4 or M6, other earthquakes or the full records.

## Evidence

- **WallEvidence.csv** contains four peaks, concurrent components, sampled maxima, the diagnostic with no shear and φ = 1, and model, cut and completion hashes.
- **WallOptions.csv** contains 24 layout and schedule combinations. Each strength case reports its maximum, number of distinct cuts over one, and the peak storey, pier, elevation and record time. The 600 mm gross wall has one centred plate. Each concrete skin is half the thickness remaining. Added weight uses the measured 3,200 shell areas, 3,386.4 m² in total, and the steel volume increment times 77.0085 − 24.992618 kN/m³. Steel displaces equal concrete volume.
- **WallLevels.csv** lists 25 storeys for each of four layouts. The analytical inverse of the concurrent reference gives minimum thickness at each sensitivity. The other columns show peaks and cut counts over one for the baseline, 75/60 and 75/65 with 40 at S6. Counts refer to cuts within each layout. A single pier may have several cuts.
