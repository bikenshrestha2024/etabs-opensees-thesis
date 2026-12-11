# FVD lot 2, Kobe 0 to 10 s: both orientations failed (2026-12-11)

**EXPLORATORY. Result: INCOMPLETE. No damper-performance conclusion can be drawn.**

Setup as in the [0.5 s run](20261211_FVD_LOT2_0P5S_KOBE_RESULT.md), `duration_s` 10, dt 0.01 s, XY and YX as separate parallel runs.

| Orientation | Last accepted step | Failed at | Cause |
|---|---|---|---|
| XY | t = 2.57 s | 2.58 s | Newton failed to converge (40 iterations), then non-finite trial response |
| YX | t = 2.49 s | 2.50 s | same |

Evidence ([JSON](20261211_FVD_LOT2_10S_FAILURE_EVIDENCE.json)): at the failure the scan of 14,262 elements and 11,097 nodes finds **non-finite values only in the 20 FVD diagonals** (tags 103809 to 103862). All nodes and all wall, beam, column and brace elements were finite. So the divergence starts in the damper elements, not in the walls. The runner raises at once on a non-finite state (`depth=0/5`), so its step subdivision never got a chance.

What this does and does not show:
- It does not show that the walls fail; the earlier "first-step wall failure" is a different, still unreproduced event.
- It does not show the cause inside the damper. Candidates, none tested: the `ViscousDamper` material's internal iteration at the very large Cd (about 7e5 kN s/m) with dt 0.01 s; the series stiffness K; the "assumed verified" theoretical Cd being unrealistically stiff. A standalone single-element check I tried was inconclusive (the harness recorded zero force) and proves nothing.
- The 0.5 s run only reached 0.19 mm of damper stroke, so these runs are the first to load the dampers, and they fail early in the strong motion (the record peaks near 4.7 s).

Roof displacement before the failure (figure 4 of the review package, `TO_BE_REVIEWED/visuals/fig4_fvd_10s_roof_before_failure.png`): both orientations are smooth to about 2 s (peaks 17 mm XY, 31 mm YX), then fall by about 60 mm (XY) and 80 mm (YX) in the last 0.4 s before the solver fails. This is a fast one-sided excursion, not obviously a numerical blow-up, so a real strong-motion pulse loading the dampers is possible; the damper force at that moment was not recorded because the device history is only written on accepted steps that completed.

Next steps, in order of cost:
1. Reproduce on one damper plus a rigid-mass model with the Kobe velocity history, to see whether the material itself diverges (minutes, not hours).
2. If so, test smaller dt (0.005, 0.0025) and the material's tolerance arguments, or a documented reduced-Cd sensitivity (the literature optimum is a theoretical value, not a buildable device).
3. Let the runner revert to the last committed state on a non-finite response so that subdivision can act.

Hub: [workflow hub](../00_NLTHA_WORKFLOW_HUB.md).
