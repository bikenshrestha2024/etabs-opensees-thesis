# M0–M6 connection and load path review

**Engineering hold.** Snapshot of Common550_CHS406x20_P36 design 20261226_235303. Eight earthquake pairs remain outside this evidence set. No approval to fabricate, install or procure is implied. Retain the fixed openings. Check the reference hashes before applying any numbers to a newer assembly.

## What changed at 23:53:03

All seven schedules, models and seismic-weight ledgers match the hashes in the updated review. The [verification table](Verified.csv) covers 343 signed case receipts. The damper checks use the corresponding elastic member records dated 23:54:46 for M2, 23:55:22 for M4 and 23:55:58 for M6. They confirm the elastic cases exclude active damper response. The force and travel estimates still come from the earlier reduced damper study.

The updated design changed the middle hoops on eight beams in each layout. Beams 380, 388, 396 and 404 at level 12 now use four Ø10 legs at 75 mm. Beams 508 to 511 at level 24 now use four Ø12 legs at 125 mm. [Current details](MiddleHoops.csv) identify all 56 layout-specific entries. None of the eight beams hosts a CHS apex. Their end joints still merit coordination. [Related joints](RelatedJoints.csv) identifies 48 work points at level 12 and 16 at level 24 across the layouts. These are proximity checks. No clash is inferred from shared connectivity.

Recalculating the brace, wall, damper and joint tables produced the same numerical results as the earlier 23:09:21 tables. The [comparison](Comparison.csv) covers 13,776 records in 29 tables, including repeated case and provenance records. Only archive IDs and schedule digests differed. Unchanged force checks do not clear concrete breakout, confinement, roof development, composite restraint or the 19 mm weld shortfall. The original screen identified an M6 code-version discrepancy. Schedule identity does not certify which program produced every upstream action.

Connection diagrams (local package) and the Excel register (local package) show the current schedule. No building analysis, element test or nonlinear history was rerun. Bench contains prior component-only evidence, unchanged and outside the 29-table comparison.

## Use the review

1. [Wall web, floor collectors, boundaries and continuity](Plate/README.md) covers the centred plate and upper storeys. The web lies in a **vertical wall plane**, with vertical and horizontal boundary elements. A horizontal collector at a floor does a different job. The web thickness is normal to its wall plane. Plate rolling direction is a separate material specification. Do not extend the web across a door or through the slab as a substitute for a developed diaphragm collector. See [NIST GCR 16-917-42, §§3 and 6](https://nvlpubs.nist.gov/nistpubs/gcr/2016/NIST.GCR.16-917-42.pdf) and [AISC 341-22 §H6 and Fig. C-H6.2](https://www.aisc.org/globalassets/aisc/publications/standards/a341-22w.pdf#page=455).
2. [Brace ends, apex and node alternatives](Brace/README.md) documents actual forces and independent resistance scenarios. Any added steel has to enter both stiffness and mass. The 106 kN per bay bypass option needs a new model.
3. [FVD pins and shared points](FVD/README.md) describes inactive hosts, bidirectional placement, rating sensitivities and the supplier data required. Preserve the target damping law when asking for a different force rating.
4. [Joint register](Joints.csv) and [member ends](Legs_and_pins.csv) count 364 work points and 752 ends. [Counts](Joint_counts.csv) distinguish beam, wall and column joints. Identify a point by model hash, layout and node. The same numeric ID can change function between layouts.

## Reconcile forces

The sign convention in the register assumes positive tension acting from each node toward the opposite end. For a work point O resolve each member end force into global coordinates, then sum F and M + (r − O) × F. Include the floor, upper and lower columns, slab, wall web and RC, coupling beam, local gravity, inertia and constraint actions at each accepted time. Do not add both a dependent-node force and the same force recovered from its retained node.

The columns beginning with nonconcurrent bound all combinations of archived member axial maxima and signed reduced FVD force. Those beginning with absolute_target permit either sign of the listed connection target or provisional damper rating. R is the maximum resultant from one enumerated sign assignment. Its components need not coincide with the separate X, Y and Z maxima. No row in either set establishes simultaneous demand, and neither includes reactions from hypothetical bypass members. Use signed force sets in Brace/Joints.csv for the static cases. Modal component bounds and histories must stay separate. The 10.362 MN difference between the two pier cuts cannot be assigned to one tie.

## OpenSees representation

- Model the plate and net concrete once each. A shared-node overlay enforces perfect compatibility at those nodes. It cannot measure connector slip or local separation. Use separate nodes in a local model for calibrated in-plane shear-slip and normal opening/contact. Match mesh and actual stud groups. Preserve offsets. Do not tie a translation with equalDOF or a diaphragm constraint across a spring intended to slip. Check the spring density per tributary area under mesh changes.
- Represent the gusset rotation, axial slip and eccentric brackets using actual local axes, a component spring law from reversed cyclic tests and compatible rigid end offsets. Check restraint to avoid an unintended mechanism. A centreline truss cannot demonstrate local slot fracture or plate buckling.
- Connect the FVD terminal pins with an axial link. Model the selected brace replacement exactly once. Do not count support compliance in the Maxwell spring and again in an explicit support. Include clearances only when tested. Exclude the device from unintended Rayleigh damping. Use separate numeric force, velocity, total pin travel, piston travel and energy signals.
- Check welds, pin bearing, fatigue, concrete splitting, breakout, anchorage, local imperfections and cage clearances independently. Use a validated detailed FE model or qualification tests if the force path relies on local instability or contact. The demonstrations only test the element commands.

[OpenSees zeroLength](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/zeroLength.html) · [OpenSeesPy twoNodeLink](https://openseespydoc.readthedocs.io/en/latest/src/twoNodeLink.html) · [ViscousDamper](https://opensees.github.io/OpenSeesDocumentation/user/manual/material/uniaxialMaterials/ViscousDamper.html)

## Previously recorded component verification

The check created three independent components with synthetic excitation and no building or earthquake. Both local Tcl engines and OpenSeesPy 3.8.0 completed 400 steps. The launcher used a real log file and closed input after redirected console handles caused an exit error on the first attempt. Both clean exits were verified. [Native Tcl comparison](Bench/Result.json) and [Conda executable comparison](Bench/Library_OpenSees.json) retain hashes and maximum differences. The elastic slip and bilinear moment spring parameters are illustrative only.

For the [series sensitivity](Bench/Connection_sensitivity.csv), the assumed missing support compliance is 2/k_end. Add it to 1/K only if the original K excludes it. At ±30 mm, 0.5 Hz and 500 kN/mm per end the sixth steady cycle dissipates 167.25 kJ versus 203.38 kJ with rigid ends. Peak force decreases 1.4% and energy 17.8%. This result cannot be extrapolated directly to any building. Use supplier curves at both property limits. For a gapless linear series spring, signed piston travel is terminal travel minus F/K. Track work by trapezoidal integration at every accepted time and subtract the change in stored elastic energy. Never add the same work twice.

The downloadable research package includes nine diagrams and checks, the filtered workbook, case checksums and standalone scripts. Scripts expect the verified study directory alongside Slab_Transfer_550, with Connections235303 inside Slab_Transfer_550. Use a copy to reproduce. Do not import the demonstration materials into production.
