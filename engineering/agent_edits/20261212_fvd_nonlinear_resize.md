# FVD nonlinear-alpha re-size (20261212)
Model: Claude Sonnet 5.5 (session label)
Files: components/sections/fvd_nonlinear_resize.py (new), tests/test_fvd_nonlinear_resize_20261212.py, docs/source/components/sections/fvd_nonlinear_resize.py.md, components/sections/README.md.
Evidence: research screen only. Storey-13 model data was assembled in memory from Saved_Project_V156 with the uploaded brace connectivity (input_identity gave OUTRIGGER_STOREY_13_OF_25); nothing written, source EDB untouched.
Result: rated force 2000 kN is exceeded 7-12x at storey 13 for every alpha 0.3-1.0; capacity-limited Cd delivers 8-13 % of target damping. No lot signed, approved_for_nltha unchanged.

Follow-up: n_parallel (dampers per diagonal) added to resize(); 4 per diagonal gives 32-53 % of target damping within 4 x 2000 kN, per-damper peak 3.8-6.2 MN still above rating. Periods from model eigenvalues (X 1.429 s, Y 2.006 s, storey-3 modal run proxy).

Follow-up 2: n_parallel 8 and 12 run. 12 per diagonal fits the 2000 kN rating at alpha 0.3-0.5 (X and Y); 8 fits only Y at alpha 0.3-0.5. Screen only, stroke analytic, no sign-off.

Follow-up 3: fvd_lot2_setup.candidate_lot2_nonlinear (12 dampers per diagonal, alpha 0.5) builds an inactive unreviewed lot; local JSON sent to user, not committed. No sign-off.

Follow-up 4 (after merging Codex commits through 1f145d36): the storey-13 numbers here used proxy geometry and storey-3 periods. Codex's local storey-13 case (modal X 1.596 s, Y 2.224 s; 8 X belt-truss and 12 Y core-to-perimeter diagonals; alpha 0.5, Cd 23,447 / 40,847, peak 3.46 / 7.48 MN per link) supersedes them. The 12-damper count was sized on the proxy and is not confirmed. The proxy replay (V156 walls) is an exploratory culprit check only.
