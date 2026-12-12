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

## Culprit elements, interim (KRYLOV_FIRST replays NOT finished)
Ranked by how often an element is in the top-30 force-change list over the steps at and after the first Newton rejection (kry t >= 2.50 s, 9 saved steps; kry04 t >= 2.60 s, 9 saved steps). Tags map to ETABS objects through NLTHA_Wall_Geometry_Preflight.json; lintel-type means the object is in engineering/model_candidates/lintel_wall_objects.json. Ranking is a force-change screen, not proof of cause.

| Run | E_SFI tag | ETABS area | Family | In top-30 (steps) | Mean / max force change |
|---|---|---|---|---|---|
| kry | 110319 | 464 | lintel-type (1.0 x 1.5 m, y = 6 m, z 40.3-41.8 m) | 5 of 9 | 2423 / 3517 |
| kry | 110321 | 465 | lintel-type | 5 of 9 | 2379 / 3445 |
| kry | 110317 | 463 | lintel-type | 5 of 9 | 2344 / 3409 |
| kry | 110320, 110318, 110322, 110323 | 464, 463, 465, 466 | lintel-type | 4 of 9 | 2300-2500 |
| kry | 110431, 110433 (y = 12 m), 110473 (x = 15.5, y = 12) | 712, 713, 833 | lintel-type | 4 of 9 | 2340 |
| kry04 | 111887, 112263, 112249, 112235, 111873 | 387, 414, 413, 412, 386 | ordinary wall (0.4 x 2.3 m, y = 6 m, z 58-70 m) | 6 of 9 | 3900-4240 / up to 6083 |

Reading: with the default 0.03 Ec the stall sits in the 1.5 m lintel-type panels over the door openings (about 27 percent of the top-30 slots are lintel-type here, 63 percent in the earlier default-order run); with 0.04 Ec it moves up to ordinary wall panels at z 58-70 m. This matches the earlier finding that fixing one family moves the failure elsewhere. The recovery order does not change which elements fail.
Status at the last check: kry at t = 2.54 s (9 failed attempts, 3 bisections, smallest dt 1.25 ms); kry04 at t = 2.67 s (7 failed attempts, 1 bisection). Neither has completed.
