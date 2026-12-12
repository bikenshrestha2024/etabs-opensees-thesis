# NLTHA Newton stall from 2.48 s (Kobe RSN1120): cause search

Model: storey-3 outrigger model (`OUTRIGGER_STOREY_3_OF_25`). Status: UNRESOLVED; no engineering acceptance.

## Found and fixed
| Item | Evidence | Effect on the building replays |
|---|---|---|
| `define_wall_reference_materials` passed the PEER printed absolute a1 = 18.5 as OpenSees SteelMPF `cR1` (must be a1/R0 = 0.925) | native strain cycle: -989 MPa before, bounded after; test `tests/test_steelmpf_cr1_conversion_20261212.py` | None: the building path (`material_source_sets.peer_single_source`) already used 0.925. Affects only the optional literature benchmark path. |

## Checked and found correct (no change)
- FSAM `nu` is the concrete friction coefficient (0 < nu < 1.5), not a Poisson ratio; PEER value 0.8. Element Poisson (0.25) is a separate input.
- FSAM argument order (rho, sX, sY, conc, rouX, rouY, nu, alfadow) in `definitions`, `wall_boundary_mapping`, `one_storey_wall_probe`, `parameter_studies`.
- ConcreteCM argument order matches the repo `CM` key order; SteelMPF `MPF` order matches the docs.
- Single PEER card kept: concrete 55.8 MPa, steel 402.7 MPa, rho 0.0074, nu 0.8, alfadow 0.01. Project values (M45, HYSD550, rho about 0.00524) are NOT mixed in. The rho difference is an open sensitivity only. The boundary card needs a user `wall_boundary_manifest`; boundary lengths are not inferred.

## Noted, not changed
- `parameter_studies.effective_wall_materials` falls back to nu = 0.1 when a study supplies no `fsam`; the PEER card is 0.8. Study default only; not used by the building path.

## Isolated-panel coupon matrix (3 panels, 12 variants x cantilever/fixed-top x 0/3/6 MPa, 216 runs)
Completed of 18: baseline 6, fibres8 7, nu 0.1 8, rho 0.0100 9, nu 0.05 7, alpha 0 5, alpha 0.02 6, tol 1e-5 5, nu 0.0 13, fibres8+nu 0.0 10.
- Results are non-smooth in every parameter; no single value is a robust fix.
- nu = 0.0 looks best but removes shear friction and lies outside the documented range 0 < nu; recorded as a sensitivity, NOT adopted.
- Failures are near-converged stalls (norm about 1e-5 against 1e-6): consistent with non-smooth FSAM/ConcreteCM/SteelMPF response, not one wrong input.

## Building replays (KRYLOV_FIRST, storey-3 model)
Newton is rejected at 2.48 s (baseline) and 2.62 s (0.04 Ec), the same times as the default order, so recovery order is not the cause; KrylovNewton at original dt recovers in place. Default order unchanged. Culprit-element ranking is reported when the replays finish.

## Untested
Lintel reinforcement, boundary-zone lengths, FVD temperature/fatigue data, brace grade (all need user data).
