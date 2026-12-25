# R90 fixed-section review, 25 December 2026

The [interactive review](../../REPORTS/STUDIES/R90/ALL_LAYOUTS/FVD_SIZING/R90_20261225_1453/Checks.html) separates the diagonal design, the amplified adjoining-member trial, and the Indian shear comparison. The three answer different questions. Retain the existing M0–M6 sections, 350 × 350 × 16 SHS with four 90 × 14 mm ribs and Cd 5200 per fitted leg. No viscous action is credited in ESM or MRSM. This is a linear research check. Design sign-off remains open.

## Reproduce the check

Choose the R90 study, a layout and **Diagonals · Annex B · IS** in the direct GUI, or use the corresponding control in the linked dock in either Studio. The native project tree is a review model. The linked Direct OpenSeesPy workflow owns the forces. Open the results index for a read-only comparison.

For a fresh postprocessing pass, use the project conda environment in the repository and supply the R90 root, the matching linear review and a new output directory.

```powershell
D:/condaenvs/etabs_env312/python.exe -m components.nbc105.r90_checks $root "$root/Linear_review/20261225_155905_533052" "$root/Linear_review_replay"
```

The command requires the original private combination folders listed in Combinations.csv. It checks the seven model, configuration, loading and placement identities, then reads the signed actions from the retained study. It uses one gravity, 16 ULS ESM, 16 ULS MRSM, eight SLS ESM and eight SLS MRSM combinations per layout. It repeats the wall and coupling designs, the adjoining bar trials on the flagged subset and the separate shear screens. It does not repeat the original OpenSees solves or change live history inputs. Published results remain available without the private records.

## Diagonal design and fit

Government of Nepal, DUDBC, *NBC 105:2025, Seismic Design of Buildings in Nepal*, Annex A §5.5(2), printed pp. 78–79, Eq. 5.5.2(b) and Fig. 5-1. Compare the earthquake shear stress to the trigger. Design the pair of diagonals using the greater of |V| and 2|M|/L as V*. With kN and MPa, the area per group used here is

    Asd = 1000 (V* / sin α + |N| / cos α) / (1.74 fy)

The additional axial projection follows equilibrium of two diagonals. The printed equation gives the shear term. Applying the absolute axial force, including gravity, is a conservative engineering assumption for supervisor review. The beam force check is separate from wall shear and the effective-depth sensitivity.

All 700 new bar selections match [the shared schedule](20261225_COUPLING_BEAM_AND_NLTHA_CLAUSES/Coupling_Beams.csv). With both actions at the same cut of the same load pair, all 596 triggered beams were over unity with their earlier steel. The maximum fell from 1.50191 to 0.99841. CouplingReplay.csv distinguishes three calculations.

* **same_end** keeps the end and load pair together. Within a pair, each component takes its absolute envelope.
* **paired_case_max** takes each component over both ends within a pair. The maximum is 0.99877.
* **interaction** takes independent maxima over both ends and all combinations. The maximum is 0.99905. The same conservative envelope gives 1.57526 with the original 33° sizing.

Total diagonal area increases by 54.33%, counting one group per beam. This is an area comparison, not a uniform multiplier or tonnage estimate. For M0 at X6_Z2.3_gap8-10, 12 D25 becomes 12 D32 per group. At 29.25° the calculated requirement is 9,316 mm² against 9,651 mm² provided. The opening and 600 × 1500 mm beam remain unchanged. The smallest seat reserve is 200 mm after allowing for 1.5 development lengths, cover, hoop and bar radius. Intergroup space is the remainder between two cages after excluding both wall curtains. It does not guarantee clearance at every crossing. Detail the upper ends at the roof and the paths through pier confinement before approval.

## Two separate sensitivities

* **NBC 105:2025 Annex B §6.2, printed p. 94.** Applying the full uncapped 2.75 earthquake multiplier to adjacent RC members is a steel-system sensitivity. MRSM has no remaining trial flags including the [M5 linear proposal](../../REPORTS/STUDIES/R90/ALL_LAYOUTS/FVD_SIZING/R90_20261225_1453/R90Columns.csv). ULS ESM is a comparison and still flags 34 columns and 12 beams. The trial recomputes axial and biaxial interaction at column ends and beam clear faces. It screens separated column cages capped at 4% and symmetric two-layer beam options with a nominal 2.5% gross-face area filter. The Fe550 sensitivity leaves 34 columns and 10 beams above unity. The largest ratio is 1.459 in M6. Neither grade trial constitutes a new accepted cage. Check steel ductility, effective depth, capacity shear, anchorage, joint forces and confinement before changing bars. See Annex A §§2, 3, 4.
* **Bureau of Indian Standards, IS 16700:2023, Criteria for Structural Safety of Tall Concrete Buildings**, §8.5.8, printed p. 13, and *IS 456:2000, Plain and Reinforced Concrete — Code of Practice*, Table 20. At M45 the reference is 4 MPa, halved for walls in tension and for coupling beams. The primary comparison determines tension from gravity and ULS MRSM. Including ULS ESM in the classification gives 378 MRSM pier flags in place of 350. The two counts must not be added. The archived beam comparison used gross depth. Taking d = (D + L tan α)/2 to the centre of a symmetric tension group at the face is a geometric sensitivity pending detailing. For piers retain d = 0.8 times pier length. The MRSM beam count rises from 320 to 388 and ESM from 416 to 452. Gravity has zero excesses. SLS is diagnostic. ShearChecks.csv records the reduction in shear that would reach the limit at fixed depth. Adding more bars alone cannot reduce V/(bd) at fixed force and effective area.

## Pinching control

The [R90 history guide](R90_HISTORY_LINKS.md) also documents the optional D80_FIT sensitivity and the separate limits.

In the linked damped-outrigger form, choose nonlinear RC and HINGE. The control **Hinge pinching** starts at TESTED, the [pinching of a tested short beam](../source/components/sections/coupling_beam_hinge.py.md#pinching) that all current trials use. NONE (1, 1) repeats older runs and is called REFERENCE in PinchingLoop.csv. TRIAL (0.8, 0.2) is the illustration below. The CLI option is `--hinge-pinching TRIAL`. The mode is part of the job identity, model labels and run configuration.

The [OpenSees Hysteretic material](https://opensees.github.io/OpenSeesDocumentation/user/manual/material/uniaxialMaterials/Hysteretic.html) uses pinchX for deformation and pinchY for force on reloading. The [OpenSees example](https://opensees.berkeley.edu/OpenSees/manuals/usermanual/4052.htm) motivates an illustrative sensitivity only. No coupling-beam test calibration is claimed. Keep the same backbone and zero damage parameters. A 360-step isolated material check to ±52.73 mm produces the same first peak, 3,124.8 kN, and different unloading and reloading loops. PinchingLoop.csv contains the full path. This does not establish building rotation, damper performance or NLTHA acceptance. The nonlinear runs remain under Claude’s control.

## Recheck the common R90 bars from the GUI

Choose a retained layout in Direct OpenSeesPy. In the linked checks window select **More tools → M0–M6 member checks**. Both Studio companions use this window. Open **Members.html** in the new report folder and clear **Show only rows with flags** to see every group. The analysis, Studio export and member review are separate operations. This check reads the working case folders. A new standalone run does not replace the signed actions there.

From the repository in the project conda environment, the equivalent command is

```powershell
python -m components.nbc105.r90_checks "<study>" "<study>/REPORTS/ALL_LAYOUTS/Member_review/new_run" --common
```

Use a fresh output path. The review checks the retained model, configuration and load identity for each layout, requires common reinforcement and reads 49 signed records per layout. It pairs positive and negative directions into 25 demand envelopes including factored gravity. Full D + L is the separate reaction benchmark. The checks compare recorded actions with the saved reinforcement. They do not re-size it.

* **Combinations.csv** covers beam zones, columns, piers, coupling beams and active braces. It shows the controlling member in each group and the number within the force limit. A member can occur in multiple rows. SLS strength comparisons do not verify cracks or long-term deformations.
* **Details.csv** checks beam and column dimensions, steel areas and transverse spacing, wall steel assuming two curtains, boundary cages, diagonal development length and plan seat. It includes joint and slab schedule results, inverted-V slenderness and the reduced damper checks only where present. Common schedules use an envelope across layouts. Scopes overlap. A common detail repeated seven times is one scheduling decision.
* **Annex_B.csv** applies the separate full adjacent-member amplification. The comparison uses the same common bars in every layout. It does not determine whether the steel-frame clause applies to a concrete dual system or qualify rib welds and brace connections.
* **IS_shear.csv** uses the any-combination tension classification for the summary. It includes both methods and both states in the tension test, with service shear reported for information. Compare the alternative gravity plus ULS MRSM and all-ULS classifications in the same row. Do not add them. Coupling beams always take the reduced limit. Effective depth is a geometric estimate.
* **Openings.csv** estimates the additional vertical area per jamb and horizontal area per top or bottom edge. Envelop the two adjacent web grids, using the ceiling of opening dimension divided by spacing, times bar area. With two curtains and half of the interrupted steel assigned to each edge, the two factors cancel. Confirm cut bars on the drawings, full-storey vertical trim, developed horizontal ends and critical-plane forces. IS §8.5.2(c) sets a 12 mm minimum trim bar. No automatic credit is taken for existing bars.
* **IS_faces.csv** gives the Table 7 limit at each top and bottom face. The separate D36 face proposal supplies both face areas without counting diagonal bars. The active design remains unchanged.

### Design boundaries and sources

Government of Nepal, DUDBC, *NBC 105:2025, Seismic Design of Buildings in Nepal*, §3.6.1 pp. 19–20, Annex A §§4.1–4.4 pp. 60–72, Table 4.3 p. 74, §§5.1–5.6 pp. 76–79, Fig. 5-1 and Annex B §§6.1–6.2 pp. 93–94. Beam end link limits apply in the designated end zones. Middle zones use half the effective depth. The column size screen conservatively uses the largest scheduled beam bar. Wall proportions use the continuous line with the short-pier interpretation shown separately. End confinement is checked on the pier cage. Confirm the effective wall segment and boundary extent at each opening. The 4% end steel value is practical guidance within the 0.8–6% range. A straight plan seat does not verify vertical anchorage, congestion or anchorage into a foundation.

Bureau of Indian Standards, *IS 16700:2023, Criteria for Structural Safety of Tall Concrete Buildings*, §§8.4–8.5 pp. 13–14, especially §§8.5.1, 8.5.8 and 8.5.11 Table 7. The thickness screen uses 3,800 mm storeys. At span/depth 1.333 and 600 × 1,500 mm, the face limit is 10,800 mm² per face. For the conditional §8.5.10 screen, assume individual uncoated Fe500 deformed bars conforming to IS 1786. IS 456:2000 §§26.2.1–26.2.1.1 pp. 42–43 gives a design bond stress of 1.9 × 1.6 MPa for M40 and above. At fy the yielding check uses 1.25 × db × fy / (4 × 3.04). For 32 mm bars the required length is 1,645 mm rounded up. The NBC diagonal schedule uses 1,728 mm. Verify the coating, bond, yielding locations and actual anchorage path. Opening trim and cut-bar replacement, connection design, supported gravity, foundations and the referenced IS 13920 detailing remain outside the verified results. These standards have no DOI listed in the supplied editions.

## Updated common R90 comparison

The [fixed section review](../source/components/nbc105/r90_fixed_detail.py.md) and [current counts](../../REPORTS/STUDIES/R90/Standalone/README.md) use the common saved reinforcement and all signed pairs. Earlier trial counts above refer to other bar schedules or tension classifications. Use Outcome.csv for the common comparison, Schedule.csv for individual openings and Short_piers.csv for cut envelopes. The proposed face rows reduce effective depth. The IS shear comparison therefore needs a separate recalculation.

## Explicit coupling beam rerun

See [the M0–M6 report](../../REPORTS/STUDIES/R90/Standalone/Explicit/README.md) for the common wall areas, signed end recorders, distinct gravity and member checks and updated two-layer opening proposal. The original shell results remain archived. Use the linked beam runner in the GUI or either Studio.
