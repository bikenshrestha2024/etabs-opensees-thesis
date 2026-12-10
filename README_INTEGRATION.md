# FVD integration proposal (Malik and Kolay 2023 sizing, diagonal X-brace outrigger)

Status: SOFTWARE_ONLY. Nothing here was run in ETABS or OpenSees. No repo file and no existing export file was changed.
Verdicts: software = module + 4 unit tests pass in the sandbox; numerical = NOT RUN; native = NOT RUN; engineering acceptance = NOT GRANTED.

## What is proposed
* 16 braces become FVD_MAXWELL candidates: storey 3 and storey 25, X-brace bays touching the perimeter columns (x -6..0 and 24..30, planes y=6 and y=12). Belt and inner-bay braces stay braces.
* alpha = 0.5 (my pick inside the paper's 0.4-0.6 seismic range), chi1 = 0.35 (middle of 0.2-0.5), Kd = 10 Kc, all per Malik and Kolay 2023.
* K per diagonal is filled. Cd per diagonal is null on purpose: it needs omega*u0 (damper velocity amplitude) from a linear alpha=1 run (paper Eq. 5). The report holds a Cd sensitivity table for 0.02-0.2 m/s.
* The override file is active=false and weight_reviewed=false, so mapping_audit refuses it until you review it.

## Things you must check
1. "Two sets of braces" = my reading (perimeter-column bays). Confirm.
2. Storey 3 (eta 0.12) and the cap (eta 1.0) are outside the paper's damped optimum eta 0.6-0.9. Kept because you asked; a mid-height placement study is a separate step.
3. rho_c = total NBC 105 mass / H is an UNVERIFIED reading of the paper's "mass per unit length of core".
4. Rigid-outrigger assumption of the paper; a flexible truss bay needs the native device benchmark.
5. Core I = 387.524 m4 is gross, uncracked, from the shell mesh.

## To adopt (repo not git here, so no branch/PR was made)
Copy fvd_outrigger_integration.py to components/sections/, the test to tests/, add a docs/source guide and a CANONICAL_MODULES.csv row, then run
`python3 -m pytest tests -q -p no:cacheprovider --deselect tests/test_material_result_display_recovery.py`.
Native: after a linear alpha=1 run gives omega*u0, rerun the module with --damper-velocity-m-s, review, then use the proposed override and brace-role CSV with direct_existing_model.py --check-only before any Kobe run. (Exact CLI flags unverified.)
