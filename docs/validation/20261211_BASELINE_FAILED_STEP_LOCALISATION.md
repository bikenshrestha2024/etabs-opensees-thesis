# Where the no-damper baseline stalls at about 2.5 s (2026-12-11)

Evidence: [`20261211_BASELINE_YX_FIRST_FAILED_STEP_UNBALANCE.json`](20261211_BASELINE_YX_FIRST_FAILED_STEP_UNBALANCE.json). Replay of the baseline (no dampers, Kobe, YX, dt 0.01 s) with a diagnostic wrapper that, at each failed step, ranks all 11,097 nodes by unbalanced load (`nodeUnbalance`) and lists the elements on them. The solver itself is unchanged. Newton failed at 2.49 s (error -3, 40 iterations, norm 4.6e-5 against 1e-6) and NewtonLineSearch then took over. No node or element was non-finite.

## Result (YX, first failed step)
- The 25 most unbalanced nodes carry 200 to 219 kN each. All of them sit at three levels: **z = 7.6 m and 11.4 m (the storey-3 outrigger / belt-truss zone) and z = 91.2 m (the cap truss)**, on the corner and edge nodes of the 24 m square at x, y in {0, 6, 12, 18, 24}.
- Each of those nodes joins **3 brace elements** (the 112 Steel01 CorotTruss diagonals, tags in 103751-103862) plus 2 columns, 3-4 beams and 2-3 wall/slab shells. 67 distinct brace tags appear.
- The corner nodes at all three levels show the same unbalance vector (-24.0, -34.2, -215.0 kN), which is a symmetry of the model, not three separate events.
- No wall-panel node is among the top 25, so the walls are not where Newton stalls first.

## What this does and does not say
It points at the outrigger/cap-truss brace zone and its column and beam joints as where Newton fails to equilibrate. This matches the 0-10 s FVD runs, which went non-finite on the 20 FVD tags 103809-103862, themselves outrigger diagonals. It is a localisation of the residual, not a proof of cause: the scan is taken in the failed (possibly rolled-back) state, and I did not see the brace forces or strains, so I cannot say whether the braces yield, buckle numerically (corotational truss with Steel01) or only transmit a mismatch from elsewhere.

## Next test
Re-run the baseline with the brace steel made effectively elastic (`brace.fy_mpa` very large) and again with fy 379.5 MPa. If the stall near 2.5 s disappears when the braces cannot yield, the brace law is the cause and the remedy is the brace model (law, hardening, tolerance), not the walls. See [consistency audit](20261211_CONSISTENCY_AUDIT.md) row 9 and the [hub](../00_NLTHA_WORKFLOW_HUB.md).

## Update: XY replay and brace-elastic YX test (2026-12-11)

- XY replay, failed steps at 2.57, 2.59 and 2.61 s (Newton rc -3): the top-25 unbalanced nodes are the same set each time, at z = 11.4 m (10 nodes, vertical unbalance -215.0 kN), z = 7.6 m (9 nodes, -202.5 kN) and z = 91.2 m (6 nodes, -198.0 kN). The vertical residual does not grow with time and the horizontal part is 8-30 kN.
- Brace-elastic YX test (`brace.fy_mpa` 1000, no FVD change): Newton still fails at 2.48 s, 2.49 s and 2.51 s, with the same node set (11.4 m: 10, 7.6 m: 9, 91.2 m: 6) and the same -215.0 kN vertical unbalance. So the Steel01 brace yield law is not the cause of the stall. The process had stopped at t = 2.52 s with no result files, so the run did not finish; why it stopped was not checked.
- Not yet explained. The constant vertical value reported at these nodes was later shown to be the applied gravity load, not a residual (see the correction below).

## Correction (2026-12-11): the -215 kN vertical "residual" is an applied-load readout, not a convergence residual

A short run (`scratchpad/ok_unbal`, no failure) read `nodeUnbalance` at an ACCEPTED gravity step (load factor 0.05). The same nodes rank first (335, 332, 310, 307, 235 at z = 11.4 and 7.6 m, and the cap-truss nodes) with vertical value -10.75 kN, which is 0.05 times -215.0 kN. So `nodeUnbalance` here returns the applied nodal gravity load at the nodes that carry the largest applied loads. The identical -215.0, -202.5 and -198.0 kN at the failed steps are therefore the full applied loads of the storey-3 and cap-truss nodes, not evidence of a load, mass or constraint fault. The statements above that this "points at a load, mass or constraint path" are withdrawn. The failed-step location is still unknown.

Next diagnostic (`scratchpad/stall3/wrap3.py`, YX run replayed from t = 0): at each failed analyze call from t = 2.0 s, rank nodes by displacement change and by unbalance change against the last accepted step.

## Forced-iteration probe at the 2.48 s failure (no culprit found)

Method: the YX baseline was replayed from t = 0 with the runner unchanged. At the first failed `analyze` (accepted time 2.48 s, rc = -3, as before) the wrapper ran one step from the last accepted state with `test FixedNumIter 5`, so the non-converged state could be read (OpenSees reverts the model after a normal failure; an earlier version of this probe compared two identical states and gave all zeros). Result file kept locally; not committed.

| Ranking | What it shows | Reading |
|---|---|---|
| Largest displacement change over the probe step | 16 nodes at x = 12 m, y = 9 m (plan centre), z from 38 to 95 m, no elements attached, Y change 1.5 to 3.5 mm growing with height | These are diaphragm-type nodes that carry the global sway. A smooth rise with height is overall motion, not a local failure. |
| Largest unbalance change | 8.7 (units as returned by `nodeUnbalance`, components -2.69 and -8.28) at the same nodes as before: corner and edge nodes at z = 91.2, 11.4 and 7.6 m; every one has a CorotTruss attached | Identical values at many nodes mean the readout equals mass times the ground-acceleration change, not an element residual. |

Conclusion: this probe does **not** identify a culprit element. Neither readout is a member-level residual. The one recurring feature is that the heavily loaded nodes at 7.6, 11.4 and 91.2 m each have a CorotTruss (tags 103767 to 103854) attached, which is a location, not a cause.

Next check, not yet run: rank all 14,262 elements by the change in their own resisting force (`eleResponse force`) and by section deformation between the accepted state and the probe state, in the same replay (about 75 minutes).

## Replay past 2.48 s: element-force ranking and recovery behaviour (interim, 2026-12-11)

Method: YX baseline replayed from t = 0 (Kobe RSN1120, dt = 0.01 s, runner unchanged, default `EARLY_ALTERNATIVES` recovery, tolerance 1e-6 `NormDispIncr`, 40 iterations). A read-only wrapper ranked elements by the change in `eleResponse force` between accepted steps from t = 2.3 s (top 30 per step). The run was stopped by the time limit of this session, not by a solver failure; it had reached about 2.528 s of a 2.56 s target.

Recovery behaviour observed:
- Newton failed at 2.48 to 2.49 s, 2.51 to 2.52 s and 2.52 to 2.53 s. NewtonLineSearch recovered the first two.
- The 2.52 to 2.53 s step failed under Newton, NewtonLineSearch and KrylovNewton at the full step, then needed bisection to dt = 0.0003125 s (depth 5 of 5) in several places. At 2.5275 s plain Newton failed at depth 5 and NewtonLineSearch converged.
- Halving dt did not clear the failure at depths 1 and 2, but sub-steps did converge at depths 3 to 5, so the failure is not simply a too-large step.

Element ranking (accepted sub-steps 2.47 to 2.527 s, top 30 by absolute force change; counts are appearances among 26 snapshots):

| Element | Position x, y, z (m) | Largest change in one step | Change relative to previous force | Appearances |
|---|---|---|---|---|
| 110473 E_SFI_MVLEM3d | 16, 12, 55.5 | 2319 | up to 3.1 | 6 |
| 110469 | 16, 12, 63.1 | 2178 | up to 4.6 | 5 |
| 110471 | 16, 12, 59.3 | 2526 | up to 3.5 | 5 |
| 110470 | 15, 12, 63.1 | 1974 | up to 3.5 | 5 |
| 110475 | 16, 12, 51.7 | 1679 | up to 2.2 | 5 |
| 110472, 110474, 110476 | x = 15 to 16, z = 51.7 to 59.3 | 1629 to 2328 | 1.9 to 3.0 | 3 to 4 |

Over 2.51 to 2.52 s the force norm of 110473 rose from 746 to about 2,900 and of 110469 from 471 to about 2,600, then swung between about 1,200 and 3,200 across sub-steps. Earlier (2.40 to 2.48 s) the largest changes were base wall panels and base columns (base shear) and mid-height panels 114153 to 114156 and 114161 to 114162; those are not the panels active in the failing sub-steps.

Reading: a column of wall panels at x = 15 to 16 m, y = 12 m, z = 48 to 63 m (about storeys 13 to 17) shows the largest and most repeated force changes while Newton is failing. This is a lead from force changes only. Section stress/strain state, the yielding or cracking mechanism and a causal link to the non-convergence are NOT established. Hypotheses (isolated-panel replay with other algorithms, convergence test or linear solver; smooth steel law as a test only) are not yet run. The recorder `wrap6.py` that saves node displacements and forces of these panels is prepared but not committed; comparison runs (default recovery to 3.0 s, and `BISECTION_FIRST`) were still running when this note was written, so no fix is claimed. No runner, material or solver setting was changed.

## Final result of the replay to 2.56 s (2026-12-11)

The YX baseline replay (Kobe RSN1120, dt = 0.01 s, runner unchanged, default `EARLY_ALTERNATIVES` recovery, 1e-6 `NormDispIncr`) **completed** the 2.56 s target (`TRUNCATED_DIAGNOSTIC` of the 40.94 s record; not an accepted result): 23 failed attempts, 14 bisections, 270 accepted steps, 11,390 s wall time. Every failure was recovered by line search, Krylov-Newton or bisection (smallest dt 0.0003125 s); no step was accepted with a relaxed tolerance or a nonzero return code.

Culprit ranking (34 snapshots, t >= 2.5 s, top 30 elements by absolute force change per accepted sub-step): the ten most frequent elements are 110471, 110470, 110469, 110472, 110474, 110473, 110475 (x = 15 to 16 m, y = 12 m, z = 51.7 to 63.1 m) and 110317, 110319, 110316 (x = 9 to 10 m, y = 6 m, z = 40 to 48 m). Mapped to ETABS objects through `OpenSees_ID_Lookup.html`, 285 of the 450 top-30 slots in that window (63 %) belong to the 100 lintel wall objects (bays W21, W22, W37, W42) although those are about 6 % of the 3,400 panels. Largest single-step force-norm changes were 5,400 to 6,100 with up to 4.6 times the previous force. Association, not proof: the stress/strain state of those panels and the effect of replacing them are tested by the elastic-lintel replays (`OPENSEES_LINTEL_ELASTIC_FACTOR`, see the [ETABS confirmation note](20261211_LINTEL_WALL_PANELS_ETABS_CONFIRMATION.md)); results pending.

## Literature leads for ln/h below 2 (found by web search, none read, no value used)

- Beyer and Li (2014): analytical effective-stiffness equations for conventionally and diagonally reinforced coupling beams as functions of aspect ratio and reinforcement ratios.
- A 2024 University of British Columbia thesis with a database of 51 tested diagonally reinforced coupling beams: rotation capacity of low aspect ratio beams depends on the diagonal reinforcement ratio.
- University of Kansas reports SM 138 and SM 143: chord rotation capacity and modifications to ASCE 41-17 / ACI 369.1-17 stiffness and deformation parameters for diagonally reinforced beams.
- ACI paper DOI 10.14359/9633: fifteen short coupling beams, shear span to depth 0.75, monotonic and cyclic tests.
- ASCE 41-17 Table 10-19 (plastic hinge a, b by aspect ratio and detailing): needs the standard itself; web extracts were garbled.
Each needs the full text and the lintel reinforcement type before any value is used.
