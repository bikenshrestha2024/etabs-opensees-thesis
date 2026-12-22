# Modal time history of V156, all eight matched pairs

**Status:** linear elastic solver output. Not code acceptance and not a replacement for the nonlinear time history.
**Model:** V156 source mesh, 32 supports, cracked walls (0.50 at ULS), rebuilt on 22 December 2026; model SHA-256 `a26b7b5438e1…`.
**Made with:** [launcher 45](../../programs/MODAL_TIME_HISTORY.md), [modal_history.py](../../source/components/linear_time_history/modal_history.py.md).
**Records:** [registered matched pairs](../../ground_motions/seismomatch_20261104/README.md). Target C(T)/Ω_u, conditional soil C.

## Result

![Storey shear and drift of every pair, the suite value and the response spectrum](Modal_LTHA_vs_MRSM.png)

- 16 analyses (8 pairs, XY and YX, 237,660 steps) took 239 s including every table. Direct integration of the same steps, at 1.26 s a step with the recorder, needs about 83 hours.
- The suite value is the mean of the pair maxima, because more than seven pairs are used (NBC 105:2025 §8.1.3, pp. 42–43). Forces are divided by R_μ = 3.5 (§8.1.3.2, p. 43).
- Storey shear is 4 to 25 % above the unscaled response spectrum in X and 3 to 12 % in Y. Drift is 2 to 11 % above in X and 3 to 7 % in Y.
- The records do not cause this. At the periods of the first nine modes the mean of the pair maxima is 1 to 7 % above the target spectrum (1.3 % at 2.06 s, 2.5 % at 2.82 s). The rest comes from the second and third translational modes, which reach their peaks close to the peak of the first mode. CQC does not assume this.
- The suite value stays below the response spectrum forces **scaled** to the static base shear (§7.5, p. 41) at every storey: at most 0.99 of them in X and 0.64 in Y. Single pairs exceed the scaled forces in X: Gorkha (storeys 21–25), Kocaeli (storeys 19–25), Loma Prieta (storeys 1–3 and 18–25).
- Damper velocity: the time history gives an axial brace velocity 28 to 32 % above the pseudo-velocity of the response spectrum. Do not size a damper from the pseudo-velocity.

| Quantity (largest over the height) | Time history, suite ÷ R_μ | MRSM | MRSM scaled (§7.5) | Time history / MRSM |
|---|---:|---:|---:|---:|
| Pier P1 (= P3) axial force, kN | 42,546 | 40,091 | 50,912 | 1.06 |
| Pier P1 moment about X, kN·m | 88,352 | 84,494 | 147,870 | 1.05 |
| Pier P2 shear X, kN | 11,104 | 9,817 | 12,467 | 1.13 |
| Pier P2 moment about X, kN·m | 135,195 | 129,666 | 226,922 | 1.04 |
| Lintel S1 shear, kN | 2,958 | 2,612 | 3,317 | 1.13 |
| Lintel S1 end moment, kN·m | 1,975 | 1,747 | 2,218 | 1.13 |
| Lintel S1 rotation, mrad | 1.81 | 1.59 | – | 1.14 |
| Outrigger brace axial force, kN | 1,771 | 1,410 | 1,967 | 1.26 |
| Belt brace axial force, kN | 950 | 809 | 1,226 | 1.17 |
| Cap brace axial force, kN | 1,163 | 952 | 1,209 | 1.22 |
| Outrigger brace elongation, mm | 9.8 | 7.8 | – | 1.26 |
| Outrigger brace axial velocity, mm/s | 49.9 | 38.0 | – | 1.31 |
| Belt brace axial velocity, mm/s | 28.6 | 22.4 | – | 1.28 |
| Cap brace axial velocity, mm/s | 33.5 | 25.4 | – | 1.32 |

Elongation, rotation and velocity are not divided by R_μ. Files: [components](Modal_LTHA_vs_MRSM_Components.csv), [storeys](Modal_LTHA_vs_MRSM_Storeys.csv).

## Every record

Elastic values, **not** divided by R_μ. Drift is the largest over the height. File: [case summary](Modal_LTHA_Case_Summary.csv).

| Pair | Orientation | Base shear X, kN | Base shear Y, kN | Roof X, m | Roof Y, m | Drift X, % | Drift Y, % | Floor accel. X, g | Floor accel. Y, g |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Gorkha | XY | 76,268 | 62,847 | 0.444 | 0.590 | 0.634 | 0.894 | 0.60 | 0.53 |
| Gorkha | YX | 83,011 | 48,688 | 0.422 | 0.600 | 0.608 | 0.877 | 0.77 | 0.44 |
| Landers | XY | 58,941 | 68,053 | 0.420 | 0.605 | 0.598 | 0.880 | 0.56 | 0.56 |
| Landers | YX | 65,642 | 50,662 | 0.438 | 0.606 | 0.621 | 0.877 | 0.53 | 0.53 |
| Northridge | XY | 70,148 | 52,606 | 0.425 | 0.622 | 0.608 | 0.911 | 0.54 | 0.48 |
| Northridge | YX | 84,862 | 62,560 | 0.441 | 0.596 | 0.638 | 0.875 | 0.67 | 0.61 |
| Kobe | XY | 75,246 | 45,799 | 0.436 | 0.591 | 0.620 | 0.859 | 0.67 | 0.53 |
| Kobe | YX | 77,666 | 53,266 | 0.434 | 0.596 | 0.616 | 0.865 | 0.67 | 0.43 |
| Kocaeli | XY | 68,368 | 56,295 | 0.456 | 0.600 | 0.655 | 0.871 | 0.65 | 0.67 |
| Kocaeli | YX | 84,447 | 55,639 | 0.470 | 0.614 | 0.675 | 0.924 | 0.81 | 0.69 |
| Chi-Chi | XY | 73,607 | 51,457 | 0.421 | 0.634 | 0.603 | 0.915 | 0.49 | 0.54 |
| Chi-Chi | YX | 66,904 | 61,044 | 0.432 | 0.631 | 0.615 | 0.926 | 0.63 | 0.45 |
| Hector Mine | XY | 66,493 | 46,726 | 0.432 | 0.620 | 0.615 | 0.895 | 0.66 | 0.55 |
| Hector Mine | YX | 65,386 | 48,095 | 0.426 | 0.607 | 0.603 | 0.883 | 0.58 | 0.48 |
| Loma Prieta | XY | 64,413 | 59,094 | 0.444 | 0.608 | 0.640 | 0.880 | 0.55 | 0.63 |
| Loma Prieta | YX | 90,475 | 55,988 | 0.445 | 0.586 | 0.646 | 0.847 | 0.86 | 0.58 |

Mean of the pair maxima: base shear 78,275 kN (X) and 58,907 kN (Y), roof 0.442 m and 0.613 m, drift 0.63 % and 0.90 % against the 2.5 % limit of §5.5.3 (p. 37).
Net uplift (history ÷ R_μ plus gravity) occurs at supports in every case, 13,796 kN in the mean at the most loaded support. The model has no uplift element; the foundation has to resist this tension.

## Check against direct integration

The full building (38,040 equations) was integrated for the first 8 s of Kobe XY with the Newmark average acceleration method, step 0.01 s, and Rayleigh damping of 5 % at 2.821 s and 0.251 s. The modal solution used the same damping. The strongest second of the record (4 to 5 s) is inside this window. Ratio = modal / direct peak, for the rows with at least half of the largest value.

| Quantity | Direct, largest | Modal, largest | Mean ratio | Worst ratio | Mean ratio without the static correction |
|---|---:|---:|---:|---:|---:|
| Force of each vertical family, X, kN | 83,433 | 82,814 | 0.9992 | 0.983 | 0.9996 |
| Force of each vertical family, Y, kN | 50,821 | 49,950 | 1.0131 | 1.092 | 1.0136 |
| Pier axial force, kN | 160,302 | 159,964 | 0.9998 | 0.991 | 1.0004 |
| Pier moment about X, kN·m | 411,445 | 410,425 | 1.0014 | 0.993 | 1.0017 |
| Lintel shear, kN | 11,044 | 10,917 | 0.9982 | 0.988 | 0.9981 |
| Lintel rotation, mrad | 1.935 | 1.912 | 0.9983 | 0.988 | 0.9982 |
| Lintel rotation rate, mrad/s | 11.64 | 11.79 | 0.9860 | 0.869 | 0.9860 |
| Brace axial force, kN | 6,647 | 6,648 | 1.0007 | 1.008 | 1.0026 |
| Brace axial velocity, mm/s | 57.2 | 58.1 | 0.9828 | 0.945 | 0.9828 |
| Support vertical reaction, kN | 76,611 | 76,552 | 1.0006 | 1.004 | 1.0002 |
| Floor displacement Y, m | 0.4688 | 0.4692 | 1.0001 | 1.001 | 1.0000 |
| Storey drift X, % | 0.6495 | 0.6495 | 0.9990 | 0.995 | 0.9991 |
| Storey drift Y, % | 0.7263 | 0.7271 | 1.0004 | 0.995 | 1.0008 |
| Floor acceleration X, m/s² | 7.324 | 7.355 | 0.9942 | 0.946 | 0.9942 |

The rows that have no value in the modal solution (floor rotation, vertical storey cut) are zero by symmetry; the direct solution shows a rotation of 0.00012 rad from the tolerance of the gravity state. Remaining differences come from the period error of the Newmark method at a step of 0.01 s and from modes above 30. All channels: [Modal_History_Verification.csv](Modal_History_Verification.csv).

The direct solution took 1008 s for 800 steps with the recorder; the modal solution took under a second.

## Sensitivity

Change of the largest suite value of each quantity, in percent of the reference (30 modes, static correction, 5 % in every mode, step 0.01 s or that of the record). All rows: [Modal_History_Sensitivity.csv](Modal_History_Sensitivity.csv).

| Variant | Shear X | Shear Y | Drift X | Drift Y | Lintel V | Brace N | Brace velocity | Pier M | Frame M | Floor accel. X |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 30 modes, static correction, 5 % in every mode, step 0.01 s or that of the record | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 | +0.00 |
| no static correction | -0.47 | -1.49 | -0.04 | -0.12 | -0.25 | +0.16 | +0.00 | +0.15 | -0.20 | +0.00 |
| 20 modes | +0.00 | +0.00 | -0.00 | +0.00 | -0.00 | +0.00 | +0.00 | +0.00 | +0.00 | -0.00 |
| 12 modes | -1.13 | -0.60 | +0.08 | +0.10 | -1.07 | -0.34 | -7.99 | -0.18 | -0.23 | -4.33 |
| 9 modes | -1.13 | -1.86 | +0.08 | -0.19 | -1.07 | -0.52 | -8.37 | -0.42 | -0.23 | -4.33 |
| 6 modes | -3.45 | -4.87 | -0.97 | -0.69 | -3.73 | -1.32 | -13.39 | -1.68 | -2.18 | -14.00 |
| 6 modes, no static correction | -3.38 | -6.01 | -0.96 | -0.69 | -3.62 | -1.25 | -13.39 | -1.67 | -2.33 | -14.00 |
| step 0.02 s at most | -0.02 | -0.02 | -0.02 | -0.01 | -0.02 | -0.02 | -0.35 | -0.02 | -0.01 | -0.05 |
| step 0.0025 s at most | +0.02 | +0.01 | +0.01 | +0.00 | +0.02 | +0.01 | +0.07 | +0.01 | +0.01 | +0.08 |
| Rayleigh damping, 5 % at modes 1 and 9 | +11.91 | +6.46 | +11.36 | +3.24 | +11.87 | +10.10 | +11.99 | +4.51 | +12.12 | +9.33 |
| damping 2.5 % | +30.57 | +26.78 | +35.97 | +38.24 | +30.30 | +32.28 | +31.72 | +31.58 | +31.09 | +22.24 |
| damping 3 % | +21.93 | +18.82 | +25.22 | +27.18 | +21.66 | +22.85 | +22.82 | +22.10 | +22.51 | +16.57 |
| damping 4 % | +9.20 | +7.67 | +10.17 | +10.44 | +9.24 | +9.05 | +9.44 | +8.31 | +9.44 | +7.57 |

## Limits

No yielding, no damper, no uplift, no strength loss. The P-Delta stiffness is that of the gravity state. The records are matched to a conditional soil C target that is not approved for a site. The elastic values show what the nonlinear analysis has to be compared with; they do not prove its result.
