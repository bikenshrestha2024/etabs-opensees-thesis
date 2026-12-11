# FVD lot 2, Kobe 0 to 10 s: both orientations failed (2026-12-11)

**EXPLORATORY. Result: INCOMPLETE. No damper-performance conclusion can be drawn.**

Setup as in the [0.5 s run](../../docs/validation/20261211_FVD_LOT2_0P5S_KOBE_RESULT.md), `duration_s` 10, dt 0.01 s, XY and YX as separate parallel runs.

| Orientation | Last accepted step | Failed at | Cause |
|---|---|---|---|
| XY | t = 2.57 s | 2.58 s | Newton failed to converge (40 iterations), then non-finite trial response |
| YX | t = 2.49 s | 2.50 s | same |

Evidence ([JSON](../../docs/validation/20261211_FVD_LOT2_10S_FAILURE_EVIDENCE.json)): at the failure the scan of 14,262 elements and 11,097 nodes finds **non-finite values only in the 20 FVD diagonals** (tags 103809 to 103862). All nodes and all wall, beam, column and brace elements were finite. So the divergence starts in the damper elements, not in the walls. The runner raises at once on a non-finite state (`depth=0/5`), so its step subdivision never got a chance.

What this does and does not show:
- It does not show that the walls fail; the earlier "first-step wall failure" (X-only excitation) is a different event and has not been retested with `diagnostic_excitation X`.
- It does not show the cause inside the damper. Candidates, none tested: the `ViscousDamper` material's internal iteration at the very large Cd (about 7e5 kN s/m) with dt 0.01 s; the series stiffness K; the "assumed verified" theoretical Cd being unrealistically stiff. A standalone single-element check I tried was inconclusive (the harness recorded zero force) and proves nothing.
- The 0.5 s run only reached 0.19 mm of damper stroke, so these runs are the first to load the dampers, and they fail early in the strong motion (the record peaks near 4.7 s).

Roof displacement before the failure (figure 4 of the review package, `TO_BE_REVIEWED/visuals/fig4_fvd_10s_roof_before_failure.png`): both orientations are smooth to about 2 s (peaks 17 mm XY, 31 mm YX), then fall by about 60 mm (XY) and 80 mm (YX) in the last 0.4 s before the solver fails. This is a fast one-sided excursion, not obviously a numerical blow-up, so a real strong-motion pulse loading the dampers is possible; the damper force at that moment was not recorded because the device history is only written on accepted steps that completed.

Next steps, in order of cost:
1. Reproduce on one damper plus a rigid-mass model with the Kobe velocity history, to see whether the material itself diverges (minutes, not hours).
2. If so, test smaller dt (0.005, 0.0025) and the material's tolerance arguments, or a documented reduced-Cd sensitivity (the literature optimum is a theoretical value, not a buildable device).
3. Let the runner revert to the last committed state on a non-finite response so that subdivision can act.

Hub: [workflow hub](../../docs/00_NLTHA_WORKFLOW_HUB.md).

## Single-damper reproduction (2026-12-11): the failure did NOT reproduce
Tool: `tools/repro_single_damper.py` (SDOF with T1 2.4 s, assumed modal mass 20,000 kN s2/m, one `ViscousDamper` `twoNodeLink` with the lot-2 X values K 467,993 kN/m, Cd 734,889 kN s/m, alpha 1; same Newmark 0.5/0.25, Newton, NormDispIncr 1e-6 with 40 iterations, dt 0.01 s, full Kobe X record, 10 s).

| Case | Result |
|---|---|
| N = 1, 4, 8 parallel copies, Cd x1 | OK, 10 s, no non-finite value |
| N = 8, 20, 50; Cd x1, x10, x100; K x1, x10 (18 combinations) | all OK |
| N = 8, record x3, x10, x30 | all OK; force scales linearly |
| Independent solution (scipy Radau, 0.5 ms) of the same linear Maxwell + SDOF | peak force 159.5 MN against 173.5 MN in OpenSees (+9 %) for N = 8 Cd x1; 156.8 against 159.8 MN (+2 %) for N = 20; 245.8 against 289.7 MN (+18 %) for N = 8 Cd x10. The gap is the 0.01 s step against 0.5 ms, not instability. |

Reading:
- The `ViscousDamper` material is numerically robust in this setting and agrees with an independent solution. **The single damper is not the cause by itself.** My earlier candidates (large Cd, dt 0.01 s) are not supported.
- The SDOF is a stand-in only (assumed mass and period, parallel scaling), so it excludes only an intrinsic material instability. It does not model the 3D coupling to walls, braces and the outrigger.
- Peak forces of 100 to 300 MN appear in this SDOF because the stand-in mass is attached to the whole lot with no brace flexibility. They are not predictions for the building.

Revised next test (running): the same building model **without dampers** to 3 s, XY and YX (`base3_XY`, `base3_YX`). If it also fails near 2.5 s, the cause is the walls or frames, and the dampers only show it first. If it passes, the cause is the damper coupling to the 3D model.
