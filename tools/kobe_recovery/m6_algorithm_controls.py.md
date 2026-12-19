# Original M6 YX wall cuts under alternative algorithms

Use `python m6_algorithm_controls.py` from the private One_Metre directory with the project environment. Follow [the cut setup](m6_jambs.py.md). Use `python m6_jambs.py 2.9 --matrix --nodes 19352 19579` to change the confined matrix or web and covers separately. Each run writes a fresh record. Archive an existing directory before repeating. The workbook builder verifies the input clocks, cards, identities, sample logs and file digests. The Wall controls worksheet joins only equal step times rounded to ten decimals.

The solver trial substitutes the first algorithm without changing the 1e-8 displacement tolerance, 48-iteration cap, static preload, motion record, mass, damping, steel or concrete. The baseline uses Newton followed by line search on rejection. The [Krylov-Newton method](https://openseespydoc.readthedocs.io/en/latest/src/krylovNewton.html) uses its default subspace with line search fallback. The other two controls start with [line search](https://openseespydoc.readthedocs.io/en/latest/src/newtonLineSearch.html) using either defaults or bisection with 20 internal search iterations. The cap of 64 rejected attempts limits each local trial. None changes the building.

## Outcomes

At the east opening on storey 15, the original boundary model stopped early across both resolutions for every algorithm. At node 19579, the web-only fit reached 1.9200 and 1.725625 s. The boundary-only fit reached 2.90 s without a retry in both tests. Results from both boundary fits matched the corresponding histories with both changes byte for byte at 19579 and 19352. This isolates the influence of the boundary treatment under these inputs. It does not qualify the fitted law. See [the change in cyclic work](m6_layer_replay.py.md).

Six other matched tests reached 2.935 s with the original sections on the west wall at storeys 5 and 7 and the central wall on storey 2. These were the locations of leading corrections in the larger model. Across 3,104 common accepted times, the largest difference in movement was 0.142% of the peak reference movement or less. Maximum base X, Y and Z differences were below 0.116%, 0.121% and 0.014% respectively. Each denominator is the maximum absolute Newton response at common times for the same quantity and run. The two strategies can have different internal time grids.

| Node | Storey | Newton retries, full / half | Krylov retries, full / half | Maximum imbalance, kN |
|---|---:|---:|---:|---:|
| 12567 | 5 | 17 / 17 | 18 / 13 | 127.26 |
| 19355 | 2 | 29 / 37 | 29 / 14 | 111.22 |
| 12511 | 7 | 6 / 6 | 6 / 4 | 139.64 |

Total elapsed times across these six local cuts were 130.3 s and 82.9 s respectively, including assembly with concurrent work on the host. Neither algorithm corrected the residual spikes. This timing is unsuitable for forecasting a complete 25-storey building run or choosing the production method on its own. Both building orientations remain subject to separate convergence and energy checks.
