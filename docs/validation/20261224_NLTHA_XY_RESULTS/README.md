# Nonlinear time history of M0 to M6, Kobe pair, direction XY, ULS

Research output, not a design approval. **For comparison only.** In these runs the rigid floor held both ends of every beam, so the beams could not change length. That adds axial force and strength to them. Runs with released beams are not finished.

Beams, columns, core walls, coupling beams, steel braces and fluid viscous dampers are nonlinear. Beam and column cores and wall ends are confined. Slabs and rigid links are elastic. All seven runs cover the full record of 40.94 s.

| Result | M0 | M1 | M2 | M3 | M4 | M5 | M6 |
|---|---|---|---|---|---|---|---|
| Base shear X / Y (MN) | 50.6 / 41.0 | 54.7 / 43.2 | 50.4 / 41.4 | 58.8 / 43.9 | 55.1 / 42.5 | 59.1 / 43.3 | 56.4 / 42.7 |
| Roof displacement X / Y (mm) | 570 / 665 | 507 / 610 | 479 / 601 | 509 / 598 | 499 / 601 | 502 / 585 | 491 / 583 |
| Peak storey drift X / Y (%) | 0.70 / 0.85 | 0.63 / 0.72 | 0.62 / 0.75 | 0.63 / 0.71 | 0.62 / 0.72 | 0.63 / 0.70 | 0.65 / 0.73 |
| Drift left at the end X / Y (%) | 0.08 / 0.13 | 0.07 / 0.08 | 0.07 / 0.08 | 0.07 / 0.07 | 0.07 / 0.07 | 0.07 / 0.05 | 0.07 / 0.07 |
| Early stiffness left X / Y (%) | 50 / 45 | 56 / 49 | 54 / 52 | 55 / 50 | 57 / 51 | 55 / 46 | 57 / 49 |
| Coupling beams yielded, of 100 | 100 | 100 | 100 | 96 | 96 | 94 | 94 |
| Beams yielded, of 3300 | 692 | 362 | 467 | 261 | 377 | 216 | 315 |
| Columns yielded, of 450 | 145 | 145 | 121 | 124 | 115 | 121 | 105 |
| Wall elements yielded, of 3200 | 167 | 146 | 114 | 143 | 137 | 167 | 121 |
| Steel braces yielded | – | 17 of 20 | – | 15 of 56 | 5 of 36 | 12 of 112 | 3 of 72 |
| Largest damper force (kN) | – | – | 1852 | – | 1641 | – | 1683 |
| Input energy taken by dampers (%) | – | – | 11.3 | – | 7.9 | – | 10.2 |
| Wall piers above the NBC shear stress limit, of 225 | 75 | 88 | 67 | 96 | 81 | 97 | 82 |
| Highest pier stress over the limit | 2.17 | 2.11 | 2.03 | 2.26 | 2.19 | 2.21 | 2.13 |
| More piers with too few horizontal bars | 122 | 108 | 130 | 101 | 114 | 108 | 121 |
| Reports | [folder](../../../REPORTS/M0/6_NONLINEAR/M0_Kobe_XY_ULS_1798062441919811700_35976) | [folder](../../../REPORTS/M1/6_NONLINEAR/M1_Kobe_XY_ULS_1798062447820959700_27240) | [folder](../../../REPORTS/M2/6_NONLINEAR/M2_Kobe_XY_ULS_1798062436238680600_11240) | [folder](../../../REPORTS/M3/6_NONLINEAR/M3_Kobe_XY_ULS_1798062453632005200_28592) | [folder](../../../REPORTS/M4/6_NONLINEAR/M4_Kobe_XY_ULS_1798062951423896200_19388) | [folder](../../../REPORTS/M5/6_NONLINEAR/M5_Kobe_XY_ULS_1798066848136191900_16236) | [folder](../../../REPORTS/M6/6_NONLINEAR/M6_Kobe_XY_ULS_1798062430514350900_8460) |

M2, M4 and M6 have the outriggers of M1, M3 and M5, where dampers replace 20, 20 and 40 of the steel braces.

![Base shear against roof displacement](06_Base_Shear_Roof_Comparison.png)

![Storey drift](01_Drift_Comparison.png)

![Order and number of members that yield](08_Yielding_Comparison.png)

![Softening](07_Softening_Comparison.png)

## Reading the results

- Every layout stays far below the ULS drift limit of 2.5 % (NBC 105:2025 §5.5.3, printed p. 37).
- Every layout fails the shear stress limit of the walls (Annex A §5.2(3), printed p. 77). The core walls need more thickness or less shear.
- Coupling beams yield first in every layout, at about 2.5 s.
- One pair of ground motions in one direction was run. NBC 105:2025 asks for at least three pairs (§9.3.2.1, printed p. 46) and for each pair with its two components interchanged (§9.3.2.3(c), printed p. 47). One direction is accepted here as a project check, because each run is long.

The Excel and Word report of each layout lists every member, the clauses and the papers. All files are in [REPORTS](../../../REPORTS/README.md). The numbers are in [Layout_Comparison.csv](Layout_Comparison.csv).
