# Full Kobe records with an elastic tower, M0 to M6

23 December 2026. Research output, not design approval.

**These are comparison runs, not the nonlinear study.** Beams, columns, walls and steel braces stay elastic. Only the dampers of M2, M4 and M6 are nonlinear. The runs with nonlinear beams, columns, walls and braces have not completed a record. See [convergence](../20261223_WALL_TANGENT/README.md).

![Peak storey drift](Kobe_Peak_Drift.png)

| Layout | Pair | Drift X % | Drift Y % | Base shear X, MN | Base shear Y, MN |
|---|---|---:|---:|---:|---:|
| M0 | XY | 1.093 | 1.248 | 101.5 | 63.9 |
| M0 | YX | 1.038 | 0.968 | 96.2 | 72.3 |
| M1 | XY | 0.848 | 1.038 | 104.6 | 67.4 |
| M1 | YX | 0.771 | 0.891 | 114.2 | 70.1 |
| M2 | XY | 0.872 | 1.016 | 96.5 | 55.0 |
| M2 | YX | 0.780 | 0.895 | 86.6 | 64.9 |
| M3 | XY | 0.828 | 1.081 | 99.2 | 73.6 |
| M3 | YX | 0.814 | 0.854 | 117.1 | 65.1 |
| M4 | XY | 0.817 | 0.860 | 98.2 | 56.2 |
| M4 | YX | 0.735 | 0.861 | 101.3 | 69.0 |
| M5 | XY | 0.772 | 1.209 | 111.4 | 83.6 |
| M5 | YX | 0.905 | 0.871 | 122.8 | 61.0 |
| M6 | XY | 0.690 | 0.844 | 100.3 | 54.5 |
| M6 | YX | 0.712 | 0.865 | 100.2 | 51.5 |

All peak drifts are below the ULS limit of 2.5% that the project takes from NBC 105:2025. That is a screen for one record pair, not a code check.

## What the runs suggest

- Each outrigger layout has lower peak drift than M0 in both directions and for both record orders.
- Dampers do not lower every peak. M2 has less drift than M1 only in Y for pair XY. M4 is at or below M3 except in Y for pair YX, where they differ by 0.01 points.
- M6 has less drift than M5 in all four comparisons. It has the lowest X drift of all layouts for both record orders. In Y it is lowest for pair XY, but M3 and M4 are slightly lower for pair YX.
- Damper force peaks at 2,235 kN and stroke at 38.5 mm. The dampers of M2 take up 24 to 30 MJ and those of M4 14 to 19 MJ. The 40 dampers of M6 take up 20 to 24 MJ.
- One record pair cannot rank the layouts. NBC 105:2025 asks for at least three.

## Settings

Kobe RSN1120, matched ULS pair, 40.94 s at 0.01 s. XY puts component A on X and component B on Y. YX swaps them. 32 physical supports, P-Delta, source-distributed seismic mass, seismic gravity before the record, 2.5% inherent damping, tolerance 1e-7. M2 and M4 have 20 dampers and M6 has 40 (Cd 5,200, exponent and stiffness from the sizing study) in place of their host braces.

## Checks

| Check | Largest value in 14 records |
|---|---|
| Record reached | 40.94 of 40.94 s in all, no step was cut |
| Energy balance error | 0.024% |
| First-storey shear against base shear | 0.10% of the peak |
| Sum of support reactions against base shear | 0.0003% of the peak |

`Kobe_Elastic_Tower.csv` has every value and `Storey_Drift.csv` the peak drift of each storey. `make_tables.py` repeats the checks from saved run folders. Raw histories stay on the user's PC.

## Limits

- Base shear is 52 to 123 MN, so many members would yield. Real forces would be lower and drift would differ.
- End drift comes from motion that is still going on at the end of the record. It is not residual drift.
- Vertical ground motion, foundations, slabs and connections are not included.
