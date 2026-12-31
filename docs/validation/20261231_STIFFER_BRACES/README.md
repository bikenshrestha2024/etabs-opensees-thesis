# Layout M5 with 35 % stiffer steel braces

The user asked for this check on 31 December 2026. The model has pinned braces between work points and no rigid end zones. The brace is 4.84 m long in the model and 3.57 m clear between its ends, so with fully rigid ends it would be about 35 % stiffer (4.84 / 3.57 = 1.36). This is the upper limit. The model of the thesis does not change.

[Results](Results.csv) · [Program](stiffer_braces.py) · [Thesis text on connections](../20261230_FINAL_SIZES/README.md#text-for-the-thesis-connections)

## Result

Only the axial stiffness of the 112 braces is 35 % higher. Sizes, weight, bars and loads are the same. No member goes over its limit.

| Quantity | As it is | Braces 35 % stiffer | Change |
| --- | --- | --- | --- |
| First period | 2.230 s | 2.203 s | −1.2 % |
| Base shear X | 31,382 kN | 31,684 kN | +1.0 % |
| Base shear Y | 28,570 kN | 28,570 kN | 0, the period limit of the code governs |
| Storey drift at ULS, limit 2.5 % | 1.048 % | 1.023 % | −2.4 % |
| Largest force, outrigger braces | 4,694 kN | 5,499 kN | +17 % |
| Largest force, belt braces | 4,746 kN | 5,564 kN | +17 % |
| Largest force, cap truss braces | 2,221 kN | 2,507 kN | +13 % |

| Largest use, limit 1.0 | As it is | Braces 35 % stiffer |
| --- | --- | --- |
| Braces | 0.694 | 0.813 |
| Beams | 0.990 | 0.983 |
| Columns (storey 12) | 0.736 | 0.789 |
| Joints | 0.813 | 0.835 |
| Walls | 0.897 | 0.897 |
| Coupling beams | 0.943 | 0.953 |

The braces take more force. The building as a whole hardly changes. Beside the braces the columns of storeys 11 and 12 change most, with 0.05 more use. The highest use of the beams does not grow. Those above the braces are designed for the pull of the braces at yield, and that depends on their strength and not on their stiffness.

## Limits

- Linear only: gravity, ESM and MRSM at ULS, with P-Delta in the drift. SLS was not run, because the archived export belongs to the ULS file. In the finished check of M5 the SLS drift is 0.19 % with a limit of 0.6 %.
- It says nothing about the time histories. There the braces can buckle and yield, and the forces then depend on their strength. New nonlinear runs are on hold.
- Only M5 was checked. M2 has no steel braces.
- Both runs keep the pins at the brace ends. Bending of the braces with fixed ends is not included.

## The model is a rebuild

The original files of Trial 3 are on the workstation and were not reachable. The program takes the archived model A of [Review 46](../20261230_REVIEW46/README.md), which has the same nodes, supports, walls, plates, columns and braces, and gives its beams the sizes of Trial 3 with `size_at` of [build_sizes.py](../20261230_FINAL_SIZES/build_sizes.py). Load audit, metadata and connectivity come from an older export of the same building in `Saved_Project_V156`. They only feed the input checks of the model builder.

The rebuilt model without a change gives the published values of M5:

| Quantity | Published | Rebuilt |
| --- | --- | --- |
| Dead plus live load | 354,137.3205 kN | 354,137.3205 kN |
| First period | 2.23027 s | 2.23027 s |
| Base shear X and Y | 31,382.1 and 28,570.3 kN | 31,382.1 and 28,570.3 kN |
| Storey drift at ULS | 1.0478 % | 1.0478 % |
| Largest use of each kind of member | | at most 0.0002 different |

The cause of the last small difference is not known. It is far below the changes in the tables above.

## Steps

1. `stiffer_braces.py build <empty folder>` rebuilds the model and stops if the load or a size differs from Trial 3.
2. `stiffer_braces.py run <folder> 1 forces period members drift`, then the same with `1.35`.
3. `stiffer_braces.py compare <folder>` writes `Results.csv`.
