# YX east wall core controls

Run [m6_east_controls.py](m6_east_controls.py) from the repository with the prepared Python 3.12 environment, `KOBE_REVIEW_WORKER=1` and `KOBE_WORKER_REPO` pointing to this repository. Use `python -B tools/kobe_recovery/m6_east_controls.py <One_Metre>` with the path to the private study. Outputs under `M6_Edge_Kobe/Load_Path/EastControls` are protected from overwrite. Each JSON references its original YX control by filename and CSV digest. The [tests](../../tests/test_m6_east_controls.py) run with `python -B -m unittest discover -s tests -p test_m6_east_controls.py -v`.

## What changed

The script reuses the [fixed-cut Newmark replay](m6_pier_dynamic.py.md) and [corner balance control](m6_corner_balance.py.md) material convention. It replaces the FSAM matrix in exactly 40 confined panels per cut with PlasticDamageConcretePlaneStress, using the panel modulus and Poisson ratio, the original concrete tensile strength magnitude and the cage's confined compression strength magnitude. The full steel layers, covers, core thickness, out-of-plane shear wrapper, other ten panels, geometry, gravity estimate, wall mass and Rayleigh coefficients stay the same. The saved section metadata check covers the layout and source inputs. It cannot verify an equivalent material law.

Storey 16 monitors node 4372 and storey 18 monitors node 4311. Both are at X = 18 m and Y = 12 m, 0.766667 m above the lower cut. The replay retains all 275 regular time points through 2.74 s, skipping 28 extra commits in each source history. Each 5 ms midpoint uses the linear interpolant. Both displacement histories are prescribed, so the test cannot predict a change in building drift. Peak absolute centre drift inputs in X and Y were 0.1020% and 0.1410% for storey 16, and 0.1043% and 0.1407% for storey 18.

## Convergence and actions

All four runs reached 2.74 s without retries or subdivisions. The largest absolute boundary discrepancy was below 1e−17 m or rad. The maximum number of iterations was five.

| Storey | Step (ms) | Peak free force residual (kN) | Peak absolute X reaction (kN) | Peak absolute Y reaction (kN) |
| --- | ---: | ---: | ---: | ---: |
| 16 | 10 | 1.34e−7 | 3,859 | 13,287 |
| 16 | 5 | 1.05e−6 | 3,864 | 13,285 |
| 18 | 10 | 5.71e−7 | 3,454 | 12,014 |
| 18 | 5 | 6.32e−7 | 3,458 | 12,013 |

Halving the step changed each full-run peak reaction magnitude by at most 0.133%. For comparisons with the saved FSAM runs, use identical 10 ms samples through 1.75 s on storey 16 and 2.74 s on storey 18. The 5 ms FSAM run at storey 16 exhausted cutbacks at 1.75375 s. Its 10 ms counterpart has an extreme force residual at 1.81 s. Changes below are relative to each corresponding FSAM history. Residuals in those histories limit the precision of this comparison.

| Storey | Step (ms) | X chord | Y chord | Peak X action | Peak Y action | Corner Y displacement range |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 16 | 10 | −0.85% | −0.98% | −0.38% | +0.002% | +2.52% |
| 16 | 5 | −0.94% | −1.03% | −0.44% | +0.13% | +2.63% |
| 18 | 10 | −2.21% | +0.11% | −2.90% | −1.65% | −2.45% |
| 18 | 5 | −2.31% | +0.35% | −2.95% | −1.43% | −2.48% |

Each directional chord is minus the change in signed lower-cut reaction divided by the change in prescribed web-centre displacement between its minimum and maximum, using X = 18 m and Y = 9 m. This measure includes inertia, damping and loading history. It gives no direct tangent stiffness. The local Y displacement range divided by the first edge height removes a constant preload offset. Even with similar peaks, simultaneous Y reactions differed by up to 237.25 kN.

The comparison isolates a useful numerical sensitivity. The replacement has no demonstrated equivalence to the original confined peak strain, cyclic unloading, crack transfer, post-peak behaviour or energy dissipation. The fixed lower cut, prescribed motion and estimated axial forces omit global feedback. Full-building response, capacity and failure remain unverified.
