# Thesis viva · Damped outriggers in a 95 m building

**Why did the same beam apparently gain 708 kN?** [Reconstruct beam 379](../docs/validation/P28_MOVE.md#why-two-reported-strengths-or-forces-differ). The old nonlinear report inferred the wrong effective depth by omitting brace pull. Explain why this changes the reported limit without changing a single bar. Discuss which force comparisons require the same time step and why the M5 record maximum exceeds the eight-pair average.

**Should the deeper beams move with the outrigger?** [Compare the two schedules](../docs/validation/P28_MOVE.md). Explain why changing both position and beam stiffness confounds the result. Distinguish drift limits, a simultaneous signed force check, an envelope and a partial history. Describe how losing the wall plate perimeter path increases connector demand.

**Why can the proposed bars clear 25 linear force sets while beam 379 exceeds the saved motion screen?** [Compare the evidence](../docs/validation/P28_DETAIL.md). Explain the difference between sampled simultaneous shear and torsion and component-wise maxima. Trace the load from brace to collector to the wall, then identify which changes to mass and stiffness invalidate the original response.

**Why does M2 govern even though it has no steel leg?** [Compare the stiffness trials](../docs/validation/P28_JOINT.md). Explain the effect of the wall plate on beam demand. Use M6 to distinguish the axial force, beam moment and pier shear at fixed cuts from simultaneous joint forces. Discuss why neither a drift pass nor a clear IFC view establishes connection capacity.

**Why can a brace improvement increase beam demand?** Trace [M1 brace 1239, beam 332, column 230 and the plated core](../docs/validation/P28_LINEAR.md). Explain why equal rib area leaves the pin-ended linear response unchanged and why the nonlinear windows do not establish full-record acceptance.

**Can I call the 25 mm or 28 mm wall final?** No. [Compare the two models](../docs/validation/P25_BOUNDARY.md). Explain how a nearly full beam ratio, a blocked anchorage and an estimated nonlinear pier response answer three different questions. [Open the IFC layers for one model at a time](../docs/validation/R90_REVIT.md).

[Why 25 mm plates and four 90 × 14 ribs?](../docs/validation/P25_BOUNDARY.md) · [Force checks and remaining conflicts](../REPORTS/STUDIES/R90/Standalone/Plate25/Boundary/README.md)

**Plate defence** · [Practice questions and numbers](12_PLATE_DEFENCE.md) · [Verification and remaining design issues](../docs/validation/P25_H6.md)

**Research question**
When a concrete core and frame work with an outrigger, how does changing the path between the core and perimeter columns affect drift, acceleration, member forces and the work dissipated by the devices?

Start your answer with the physical mechanism. Then show the comparison, identify the controlling demand and say what the evidence can support.

## Rehearsal plan

| Time available | What to practise | Evidence to bring |
|---|---|---|
| 3 minutes | [Opening and closing statements](01_PRESENTATION.md) | One elevation and one table of audited results |
| 15 minutes | [Slide plan and speaker notes](01_PRESENTATION.md) | A traceable run ID on every results slide |
| 30 minutes | [Identify every layout](02_LAYOUTS.md) and [work through the linear calculations](03_LINEAR_AND_CODES.md) | Pen, section sketch, calculator and signed load cases |
| 45 minutes | [Trace the nonlinear analysis](04_NLTHA_AND_RECORDERS.md) and [defend the members](05_MEMBERS_AND_DETAILS.md) | An actual record pair, time-step comparison and critical cut |
| 60 minutes | [FVD and future BRB comparison](06_DEVICES_AND_BRB.md), then [mock defence](07_EXAMINER.md) | Test or supplier data for every performance claim |
| Wall-shear questions | [Defend the nonlinear acceptance basis](11_NONLINEAR_ACCEPTANCE.md) | Bring separate RC, plate and NBC diagnostic rows with the exact force cut |
| Before submitting | [Plated results and outstanding checks](PLATED_RESULTS.md), [primary references and discrepancies](08_REFERENCES.md) | Final evidence register with version, date, assumptions and open items |

## Four different claims to keep separate

1. **The domain matches the intended layout.** Count physical members, active elements, device host removals, supports and constraints. A valid topology alone gives no force capacity.
2. **The analysis has completed.** Check the recorded end time, convergence, reaction balance, modes, units and missing data.
3. **A named check is within its limits.** State the demand, resistance, load combination and the version of the member and model. A rounded ratio of 1.00 needs its full precision.
4. **The design is approved.** That requires a coordinated design basis, all applicable checks and professional review. This folder is a study and presentation aid.

## The result you should never combine

The [reference force report](../REPORTS/STUDIES/R90/Standalone/Explicit/README.md), its [fixed-force plate comparison](../REPORTS/STUDIES/R90/Standalone/Explicit/Plate_static.csv), a reanalysed plated model and a completed nonlinear time history answer different questions. Keep a separate row for each. The [evidence card](09_EVIDENCE_CARD.md) is a reusable template. Never quote an earlier trial as the current tower's response.

All numerical demonstrations below use kN, m and s unless a row explicitly uses mm, MPa or another unit. Code references are keyed to [the source notes](08_REFERENCES.md). Figures and equations are explanatory sketches and calculations. Use verified project exports for actual plans and elevations.

- [Shared review of 26 papers, model decisions and nonlinear evidence](14_EVIDENCE.md) · [24 journal DOIs](14_DOIs.txt)
- [Prioritized paper list](13_READING_LIST.md) and [19 DOIs for import](13_DOIs.txt)

- [Record selection, Rayleigh damping and damper brace flexibility](15_MOTIONS.md) · [What the revised bars and connectors can carry](../docs/validation/CHS457_DETAIL.md)

- [Why a gross wall check can clear while transfer and anchorage stay open](../docs/validation/CHS457_RECHECK.md)

- [Why base reactions differ from pier cuts](../docs/validation/CHS457_REACTIONS.md) · [Wall axial load, bending and confinement](../docs/validation/CHS457_VERTICAL.md)

[Why common M45 steel can reduce with height, and where it cannot](../docs/validation/CHS457_BARS.md)

## M45 net wall study and 20 mm controls

[Study and governing assumptions](../docs/validation/CHS406.md) · [Schedules and force comparisons](../REPORTS/STUDIES/CHS406/README.md)

Use the 19.05 mm CHS406.4 net-wall results for the matched seven-layout run. Keep the 20 mm first-order archive, the 20 mm P-Delta controls and previous CHS457 runs separate. Brace 1232 depends on both the force basis and the unsupported length. For M3 storey 13 report concrete shear, steel shear and the total at the same cut. The plate share requires connection verification. Research only, with open detailing. Claude retains the nonlinear tower runs.
