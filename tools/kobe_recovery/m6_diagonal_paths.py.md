# M6 diagonal load paths and motion

From the repository root run `python -B -m tools.kobe_recovery.m6_diagonal_paths <M6_Edge_Kobe>`. This reads the active attempts in `Pair.json` and replaces only its four `Load_Path/Diagonal*` reports. No OpenSees domain is created. Rerun after the accepted times change. A failed check raises an exception and older reports may remain.

## Connectivity

The two attempts must have identical model, configuration, element map, wall inventory and assignment hashes. `Diagonal_Members.csv` identifies the 40 axial Maxwell links, 36 belt trusses (BT) and 36 remaining cap trusses (CT). Host releases describe the original brace. The research builder removes each selected truss before installing one axial link on the same nodes. Each joint must have a single coplanar diaphragm and a downward route to a physical support through collinear column or retained wall edges. `Diagonal_Chains.json` lists a route per joint. This checks continuity without credit for slabs, diaphragms or diagonals.

The load ledger must include one half of each original diagonal weight at each end. Weights for replaced braces are proxies. The saved seismic preload and total reaction are separate from the full 1D+1L benchmark. Connectivity and global equilibrium cannot validate local force sharing, connection design or ETABS agreement.

## Accepted histories

`Diagonal.json` records the snapshot times, counts, fingerprints, signed values at peak absolute force and independent maxima. `Diagonal_Devices.csv` gives per-link envelopes. Each accepted time must have one finite axial force, velocity and displacement per device and one record per floor. Displacement increments must match average terminal velocity times the step within a numerical tolerance of 1e-10 m. Rejection counts include only retries followed by a committed step in the chosen interval. The checker matches every such scan to its log, prior clock and the project's [Maxwell rollback signature](../../docs/source/components/nonlinear_time_history/failure_evidence.py.md). Post-failure responses cannot establish the cause of rejection.

The diaphragm contributes `(UX - RZ·dy, UY + RZ·dx)` at each joint relative to the floor master. Project the difference from i to j onto the original link axis. The residual of measured axial motion minus this horizontal projection, divided by the vertical direction cosine, gives the **implied** differential vertical movement. Joint UZ records would be needed for an independent three-dimensional check. The 72 truss force histories are unavailable.

For the zero-force gravity reference, piston movement is `u - F/K`. Integrate signed piston speed `sign(F)·(|F|/Cd)^(1/α)` by trapezoids on accepted times. Sum absolute discrepancies in displacement increments for the recorded force sign and its inverse in `law_error_mm` and `reverse_error_mm`. A smaller error supports that sign. Finite quadrature error is expected. This diagnostic leaves the recorder's qualification unchanged. See the [device sampler](../../docs/source/components/nonlinear_time_history/device_recording.py.md), [R05, Eq. 5](https://doi.org/10.3390/buildings16040711) and [M6 study](M6.md).

Run `python -B -m unittest discover -s tests -p test_m6_diagonal_paths.py` for the independent fixtures.
