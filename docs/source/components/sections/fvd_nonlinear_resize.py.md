# fvd_nonlinear_resize.py — Re-size the outrigger FVD lot with a nonlinear exponent

**Python source:** [components/sections/fvd_nonlinear_resize.py](../../../../components/sections/fvd_nonlinear_resize.py)
**Current Git blob SHA:** 1f350d128cc41830eb75d6ac4589e2e52c7925fc
**Review status:** Source content was inspected for these specific behaviors. Physical/numerical validation not executed.

## What this file currently implements
Converts the linear Tan-screen Cd per diagonal into an energy-equivalent nonlinear Cd for exponents 0.3 to 1.0, using a diagonal stroke from the first-mode uniform-cantilever rotation at the outrigger level scaled by the elastic SDOF peak displacement (2.5 % damping, Newmark average acceleration) of the PEER AT2 record. It then checks the peak force Cd(omega u0)^alpha against the Ozkaya 2026 rated force (2000 kN), caps Cd where the rating is exceeded, reports the share of target damping still delivered, and gives K from the L158 series rule.

## Explicit assumptions and known deficiencies
The stroke is an analytic screen (cantilever shape, elastic SDOF Sd), not the native diagonal recording. No temperature, fatigue or rate-limit check. The rated force is one literature card, not a vendor catalogue. Not a calibration, capacity design or NBC acceptance; lot activation needs a named human reviewer.

The motion screen converts acceleration samples from g to m/s² with the project constant 9.81 m/s² from NBC 105:2025 §1.4, printed p. 7. The saved examples below describe historical runs.

## Result on the 25-storey model (Kobe RSN1120, Lot-2 linear Tan candidate, research screen)
Storey 3: peak force 20-34 MN per diagonal against 2 MN rated, 6-10 % of target damping deliverable. Storey 13 (z 47.5 m, Tan alpha_pos 0.5): stroke 41.6 mm (X) and 37.2 mm (Y), peak force 15-25 MN, 8-13 % deliverable. Exponent between 0.3 and 1.0 changes the peak force by under 20 %, so the exponent does not rescue the rating; the number of dampers or the rated force must change.

## Four dampers per diagonal (n_parallel=4), storey 13, periods from model eigenvalues
Dampers in parallel share the stroke; diagonal capacity is 4 x 2000 = 8000 kN. Peak force per damper is 5.3-6.2 MN (X) and 3.8-4.4 MN (Y), still 2-3 times the rating. Deliverable share of target damping: 32-38 % (X), 45-53 % (Y). Per-damper Cd at alpha 0.4: 3.96e3 (X), 4.76e3 (Y) kN/(m/s)^0.4; K per damper about 4.3e4-4.7e4 kN/m. Four dampers are not enough to meet the target within the Ozkaya rating.

## Eight and twelve dampers per diagonal (storey 13, same inputs)
8 per diagonal: X peak 2.7-3.1 MN per damper (64-75 % of target, over rating); Y 1.9-2.2 MN (alpha 0.3 and 0.5 within rating, alpha 1.0 at 91 %). 12 per diagonal: X 1.8-2.1 MN, Y 1.3-1.5 MN; within the 2000 kN rating for alpha 0.3-0.5 in both directions and for Y at alpha 1.0 (X alpha 1.0 at 96 %). Per-damper Cd at 12 and alpha 0.5: 4.4e3 (X), 3.9e3 (Y) kN s/m; K 3.0e4 / 2.6e4 kN/m. Margin on the rating is only 7-35 %, with no allowance for temperature or fatigue.

## Lot with 12 dampers per diagonal, alpha 0.5
`fvd_lot2_setup.candidate_lot2_nonlinear` writes an inactive, unreviewed lot: per-diagonal Cd and K are the sums of the n parallel dampers (storey 13, X: Cd 5.26e4, K 3.6e5; per damper Cd 4382, K 29,795), alpha 0.5, with `nonlinear_sizing` detail per device. Sign-off is still only `sign_off_lot2` by a named human.

## Required thesis engineering changes
Replace the stroke by the native recorded diagonal deformation, then choose damper count and rated force from a vendor or literature capacity range.

## Superseded storey-13 numbers (2026-12-12, after the Codex merge)
The storey-13 figures above used the storey-3 modal periods and a proxy geometry built from the saved V156 export. The later Codex record [storey 13 exterior FVD sizing](../../../../engineering/proposals/fvd_storey13_exterior_diagonals/README.md) uses the local storey-13 case with its own modal run (X 1.596 s, Y 2.224 s), 20 diagonals (8 X belt-truss, 12 Y core-to-perimeter), alpha 0.50, K about 2.98e5 kN/m, Cd 23,447 (X) and 40,847 (Y) kN/(m/s)^0.5, peak 3.46 and 7.48 MN per link. Use those for the storey-13 decision; this module's analytic stroke screen is the cruder method and the 12-damper count below was sized with the proxy.

## Storey 13 exterior diagonal sizing handoff

Run `python -m components.sections.fvd_nonlinear_resize CURRENT_EXPORT ELASTIC_REFERENCE_EXPORT SIZING_EVIDENCE.json NEW_CASE` or use the Stage independent Storey 13 FVD sizing action. The input evidence comes from the independent two-orientation elastic modal projection of terminal motion and the Maxwell force replay. The command recomputes the selected nonlinear coefficients and stages the 20 ordered solver segments against the current exact model SHA. A changed fingerprint is accepted only if the assembled payload and every non-material-review configuration field are equal. The isolated result records both SHAs and preserves any previous inactive assignments for audit.

The current force screen uses (C_d) in kN/(m/s)^α and (K) in kN/m. The nominal reference force is a comparison and does not qualify a damper or a parallel bank. Review force, stroke, fatigue, temperature, load sharing, connection stiffness and installed weight against the actual device and construction evidence before activating. The standard nonlinear solver reads the active mapping from the selected case folder and can explicitly require these 20 Storey 13 links. [Storey 13 method and literature](../../../../engineering/proposals/fvd_storey13_exterior_diagonals/README.md) · [OpenSees ViscousDamper](https://opensees.github.io/OpenSeesDocumentation/user/manual/material/uniaxialMaterials/ViscousDamper.html).

## Storey 13 review

The shared oscillator generator exposes displacement, velocity and acceleration for the component screen. Candidate staging checks the actual model identity and each diagonal elevation and direction before writing any inactive mapping. [Placement checks](../sections/fvd_placement.py.md)
