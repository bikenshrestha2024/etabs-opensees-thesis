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
