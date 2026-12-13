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

## Storey-13 proxy replay result (2026-12-12, stopped at the 2 h background limit)

Model: saved V156 export with the 112 brace frames re-pointed to the storey-13 brace nodes and rebuilt with `tools/run_nltha_headless.py rebuild` (identity `OUTRIGGER_STOREY_13_OF_25`). Walls, lintels and floors are V156's, not the storey-13 case, so this is an exploratory check only. Conventional lot (no dampers), Kobe RSN1120 YX, 2.5 % inherent damping, 6 s bound, the repository's default recovery order.

| Item | Result |
| --- | --- |
| Gravity | PASS, 20 steps, equilibrium error 1.7e-9 % |
| Progress | t = 2.99 s of 6 s in 6780 s wall time; process stopped at the time limit, not by a solver failure |
| Failed analyze attempts | 4, all at t = 2.93, 2.95, 2.96 and 2.97 s (rc -3); no bisections, no stall at 2.48 s |
| Time-step data | 68 accepted steps from t = 2.32 s, top-30 force-change elements each |

Storey 3 (earlier replays) failed from 2.48 s and 2.62 s; the storey-13 proxy passes those times and first fails at 2.93 s, so the outrigger storey changes when the stall appears.

Culprit ranking, top-30 force-change frequency:

| Window | Elements (E_SFI_MVLEM3d) | Where |
| --- | --- | --- |
| All 68 steps | 109462 (54 steps), 109455 (52), 108567 (41), 114262 (35), 108574 (29), 114255 (28) | Base-storey wall panels, z 0 to 3.8 m, at x = 6, 12 and 18 m, y = 6 to 12 m |
| Steps at the failures (t 2.90 to 2.99, 9 steps) | 110426 (5 steps, max change 6599), 110425 (4, 6328), 110424 (4, 4738), 110423 (4, 4529), 108567 (4), 108574 (4) | 110423 to 110426: wall panels at y = 12 m, z 51.7 to 57 m; the rest at the base |

So two groups appear: base-level wall panels that dominate throughout, and upper-wall panels near the 13th-storey region (z about 52 to 57 m, y = 12 m) that dominate right at the failed steps. This differs from the storey-3 interim ranking (lintel-type panels at z 37 to 45 m). Only 7 of 270 top slots in the failure window are frames (ForceBeamColumn3d).

Not established: the cause. The ranking shows where the force changes are largest, not why Newton fails. A full-record run on the storey-13 case itself is still needed.

## Storey-13 proxy, windowed-record replay (2026-12-12, stopped at the 2 h background limit)

Same storey-13 proxy model and conventional lot as above. Input: the Kobe RSN1120 record from 1.58 s onward (the first 1.58 s, with accelerations up to 0.07 to 0.09 g, removed), with only the first sample set to exactly 0 g because the runner requires a zero first sample (change at most 0.0007 g). Window time = record time - 1.58 s. This is a diagnostic only: the structure starts undamaged at the window start, so it is not a replay of the full record.

| Item | Result |
| --- | --- |
| Progress | window t = 1.12 s (record 2.70 s) after 6670 s of wall time |
| Failed analyze attempts | 16, from window t = 0.91 s (record 2.49 s): 0.91, 0.93, 0.95, 0.97, 0.99, 1.01, 1.02, 1.03, 1.03, 1.05, 1.06, 1.07, 1.08, 1.09, 1.10, 1.11; no bisections |
| Captured | 23 accepted steps, window t 0.90 to 1.12 s, top-30 force-change elements each |

The first failure falls at record time 2.49 s, the same time the storey-3 replays first failed (2.48 s), while the full-record storey-13 proxy passed that time and failed at 2.93 s. The lead-in therefore matters for when the failures begin.

Culprit ranking, top-30 frequency over the 23 captured steps (all `E_SFI_MVLEM3d` wall panels, 677 of 690 slots; 13 slots are `ForceBeamColumn3d`):

| Element | Steps | Max force change | Location (x, y, z m) |
| --- | ---: | ---: | --- |
| 110474 | 14 | 4782 | (15, 12, 55.5 to 57.0) |
| 113579 | 11 | 4691 | (14, 12, 53.2 to 55.5) |
| 110472 | 10 | 4937 | (15, 12, 59.3 to 60.8) |
| 113565 | 10 | 4963 | (14, 12, 57.0 to 59.3) |
| 112321 | 9 | 5416 | (14, 6, 41.8 to 44.1) |
| 110380 | 9 | 5119 | (15, 6, 44.1 to 45.6) |
| 110482 | 9 | 4729 | (15, 12, 40.3 to 41.8) |
| 110473 | 8 | 3879 | (16, 12, 55.5 to 57.0) |
| 113633 | 8 | 4926 | (12.4, 12, 41.8 to 44.1) |
| 110382 | 8 | 5261 | (15, 6, 40.3 to 41.8) |

The culprits are upper wall panels at y = 12 m and y = 6 m, z about 40 to 61 m, x = 12 to 16 m. They overlap the storey-3 interim ranking (z 37 to 45 m at y = 6 m and y = 12 m) and the failure-window panels of the full-record proxy run (110423 to 110426, z 51.7 to 57 m at y = 12 m). Base-storey panels, which dominated the full-record proxy run overall, do not appear here.

Not established: the cause of the Newton failure, and whether these panels would fail the same way with the full-record history on the storey-13 case itself.
