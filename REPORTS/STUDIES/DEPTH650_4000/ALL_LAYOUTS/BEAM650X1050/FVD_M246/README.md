# M2, M4 and M6 damper selection

[Excel calculations](FVD_M246.xlsx) and [Word review](FVD_M246.docx) cover the common Trial 1 frame, the earlier P36 intervals and the separate full-motion model. [Methods and reproduction](../../../../../../docs/validation/20261230_FVD_M246/README.md) describe the limits of each comparison.

**Use Cd 5,200 kN(s/m)^0.4, α 0.4 and series stiffness 362,478.46 kN/m per device for the revised-frame tests.** Apply the same law to both M6 levels. The research screens are 3,000 kN and ±125 mm per leg. The revised frame still needs nonlinear verification.

| Layout and level | Devices / braces | Earlier force with margins | Earlier travel with margins | Governing force / travel |
|---|---:|---:|---:|---|
| M2 at 13 | 20 / 0 | 2,684.40 kN | 48.89 mm | Kocaeli XY / Gorkha XY |
| M4 at 13 | 20 / 36 | 2,473.76 kN | 43.15 mm | Kocaeli XY / Gorkha XY |
| M6 at 13 | 20 / 36 | 2,269.71 kN | 41.25 mm | Loma Prieta XY / Loma Prieta XY |
| M6 at 25 | 20 / 36 | 2,423.25 kN | 38.00 mm | Loma Prieta XY / Gorkha XY |

The [20 nonlinear windows](Summary.csv) use P36. Each of the 520 [device histories](Replay.csv) satisfies both screens. The largest energy estimate is 171.08 kJ per leg for M2 Loma Prieta YX. At 260 [paired apex locations across intervals](Apex.csv), the maximum horizontal resultant is 2,497.17 kN during M2 Kocaeli XY. The largest vertical resultant is 602.46 kN during M2 Loma Prieta XY. These are synchronized, unfactored force components. End travel includes the series spring. Dashpot movement is reconstructed from simultaneous displacement and force. The recorder labels the sign unverified.

### Which motions to use

**Kocaeli XY and YX belong in the revised test set for all three layouts.** XY gave the highest measured short-window force. Both orientations are missing for M6 and YX is missing for M2 and M4. The [96-mode comparison](Reduced.csv) across eight full motion pairs identifies Kocaeli YX for M4 and M6 peak piston speed and Kobe YX for M2. [Half-step results](Refined.csv) include both Kocaeli directions. [Selected results](Selected.csv) cover three property factors at Cd 5,200. Use Gorkha XY for travel and Loma Prieta XY for M6. The [57 registered tests](Tests.csv) show the combined testing priorities and original queue sequence. They do not schedule any work.

A drift-only selection from the 864 reduced cases favors Cd 5,800. Worst nominal drift improves from 0.9160% to 0.9103%. At the same recorded end motions, [5,800](DriftChoice.csv) increases the largest force with project margins to 2,980.07 kN. Only 19.93 kN remains. The [sensitivity data](Sensitivity.csv) separate changes in Cd from two M6 Loma Prieta runs with full beam axial stiffness. The ±15% property variations are alternatives. The design margins are applied once to the nominal response. No force replay predicts a change in building motion.

### Trial 1 evidence

The [assignment cross-check](Assignments.csv) covers all 80 devices and 108 retained braces in three IFCs and six Studio projects. [Member checks](Members.csv) separate the Trial 1 elastic results from 732 P36 nonlinear checks. These include 406 screens within limits, 97 comparisons within reference, 200 comparisons needing review, 22 data gaps and 7 absent-family rows. The count excludes 209 gravity, equivalent static, modal and independent frame checks. See [the original evidence](../REVIEW_45/ReviewChecks.csv). The revised system has no independent nonlinear plate clearance. The primary elastic cases are within unity, with M6 beam 517 at 0.99661. The zero residual brace and amplified column sensitivities are listed separately in [Trial 1](../TRIAL1_M0_M6/Upper_Case.csv).

The [M2 leg summary](Trial.csv) covers 4.55 of 5.50 seconds of Loma Prieta XY. The [same-time comparison](Comparison.csv) gives 4.64% less peak force and 12.67% less terminal travel. The modal basis and frame changed together. M4 and M6 have no completed common Trial 1 intervals at this snapshot. The common queue and L5R40 hold remain separate. This review leaves them unchanged.
