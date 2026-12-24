# Fixed layouts M0–M6 · Guided coupling beam sensitivity

**The trial leaves 394 tension pier checks and 356 coupling beam checks above the IS shear ceiling.** [Fixed E](../20261224_FIXED_OPENINGS/README.md) remains the reference with 442 and 428 respectively. Fixed F changes the coupling panel stiffness model. It preserves the M45 concrete, wall footprint, openings, framing layouts, supports, gravity loads and mass. No additional braces were introduced. No design approval follows from this sensitivity.

| Layout | Piers over before | After | Max pier ratio | Beams over before | After | Max beam ratio |
|---|---:|---:|---:|---:|---:|---:|
| M0 | 60 | 54 | 1.480 | 60 | 56 | 1.870 |
| M1 | 54 | 50 | 1.549 | 56 | 52 | 1.952 |
| M2 | 60 | 54 | 1.482 | 60 | 56 | 1.871 |
| M3 | 60 | 56 | 1.537 | 64 | 48 | 1.941 |
| M4 | 64 | 62 | 1.500 | 56 | 44 | 1.897 |
| M5 | 72 | 58 | 1.577 | 72 | 56 | 1.987 |
| M6 | 72 | 60 | 1.510 | 60 | 44 | 1.908 |

The ratios divide nominal demand by the applicable limit. Each layout has 225 pier checks and 100 coupling beam checks. [Locations](Locations.csv) groups the same physical location across alternatives. [ShearSummary](ShearSummary.csv) separates newly exceeded and cleared checks. [ShearChanges](ShearChanges.csv) preserves the before and after cases. Of the initial pier exceedances, 52 cleared and 390 persisted. Four new exceedances occurred in M4 at 30.4–32.7 m, on both the y = 6 and 12 m wall lines, at x = 6–8 and 16–18 m. For example, in X12_Z30.4-32.7_X16-18 the minimum axial force changed from 12.30 kN compression to 3.95 kN tension. The shear fell from 1,975.4 to 1,902.2 kN but the limit halved. Verify the axial envelope near this sign change. For beams 72 cleared and none newly exceeded. Across the alternatives 74 distinct pier locations and 68 beam locations exceeded at least once. Of those, 42 pier and 44 beam locations exceeded in every layout.

## Why the governing members still exceed the limit

The supplementary project check uses IS 16700:2023 §8.5.8, printed p. 13 (project PDF p. 15), with IS 456:2000 Table 20. For M45, half the 4 MPa ceiling applies to coupling beams and piers that go into tension in any checked combination. Shear and axial extrema can come from different load cases. The [NBC 105:2025 Annex A §§5.2–5.6 and Fig. 5-1](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=99) shear, diagonal reinforcement and opening details require separate assessment. Adding steel alone cannot raise the imposed nominal stress limit.

- **M5 pier X12_Z7.6-9.9_X6-8.** The top cut reached 2,523.4 kN under the negative X stability combination with positive eccentricity. The bottom cut reached 4,365.4 kN tension under the positive Y stability combination with negative eccentricity. The 500 mm thickness and 1,600 mm effective length give a 1,600 kN ceiling. Shear would have to fall by 36.59% at fixed section. The required thickness at the current force is 789 mm, incompatible with the 500 mm maximum at L/t ≥ 4. This conflict applies to 272 pier checks. No pier exceeded the separate NBC rectangular ceiling of 4.159 MPa.
- **M5 beam X12_Z9.9_gap8-10.** The left face reached 2,981.1 kN under the positive X earthquake combination with positive eccentricity. The 500 mm seat and 1,500 mm gross depth allow at most 1,500 kN under this screen. At least 49.68% redistribution would be needed. Even using gross depth, the width required at that shear is 994 mm. The X earthquake combinations govern all 356 beam exceedances.
- **Factored gravity alone** reached at most 32.76% of the envelope ceiling for piers and 18.45% for coupling beams. The maxima for the two members above were 165.8 and 245.4 kN. The review reconciles these values against all 2,275 gravity member records. Gravity and earthquake peaks can occur at different cuts.

[Core](Core.csv) lists each controlling cut, axial case, fixed-force width requirement and shear reduction. The beam check uses the entire depth, giving an optimistic upper bound. Detail-specific effective depths, capacity shear, axial and flexural interaction, anchorage, boundary confinement and joint transfer still need design verification. The ratio and width checks hold the force fixed. A different section would redistribute demand.

## What changed in the model

[PEER Tall Buildings Initiative, Guidelines for Performance-Based Seismic Design of Tall Buildings, v2.03, 2017, Table 4-3](https://peer.berkeley.edu/sites/default/files/publications/tbi-working-group-led-by-co-chairs-ron-hamburger-and-jack-moehle_10.9.2017.pdf#page=73) supplies a comparison for flexural, shear and axial rigidity. For L = 2 m, h = 1.5 m and b = 0.5 m, the flexural multiplier is 0.09333 and the shear rigidity is 0.4 EA. Adding the two compliances for a guided transverse translation gives 583,725 kN/m. The [isolated two-panel OpenSeesPy test](../../source/components/model/wall_effective_stiffness.py.md) reproduces this stiffness at a 1 mm displacement in both mesh orientations using 0.1483477378 times gross E for both states. The previous proxy used 0.35 ULS and 0.70 SLS, adapted from the [NBC §3.4 beam flexural factors](https://ebps.kathmandu.gov.np/UploadFiles/NBC_105_2025_Sesmic_Design.pdf#page=39).

This scalar changes axial and rotational response too. It cannot also maintain full axial stiffness. The factor is specific to this mesh and end restraint. At 0.35 times gross E the two-panel patch gave 1,377,195 kN/m and a 32 × 16 mesh gave 976,126 kN/m. Actual slab and jamb restraints differ. A validated model of these connections is needed before adopting any demand reduction. The PEER reference is supplementary and does not prescribe this multiplier.

## Linear run checks

[Gravity](Gravity.csv) applies 1D + 1L to the model with 32 physical supports. The maximum absolute vertical balance error was 2.68 × 10⁻⁹ kN. [Initial](Initial.csv) gives the controlling values for 56 separate IS 16700:2023 §7.2(d) initial checks with 1.2D + 0.5L ± 1.5E, both 5% eccentricities and the NBC ULS earthquake basis. The maximum amplification ratio was 1.02607. The NBC design cases retain their own factors.

[Combinations](Combinations.csv) has 343 solved entries. The remaining 49 were marked inapplicable following project declarations for snow, liquid and earth pressure and the §4.3 vertical motion triggers. No combination is pending in this schedule. The member shear comparison uses factored gravity and 16 MRSM ULS envelopes. Component peaks need not be concurrent. Wind and a separate Indian spectrum were outside this run. ESM is a diagnostic reference for this 95 m building. The linear cases omit stiffness of the 20, 20 and 40 replaced host braces in M2, M4 and M6 and take no added viscous damping credit. This comparison cannot rank damper performance.

[Direct](Direct.csv) includes both axes in both states. All 700 [storey rows](Storeys.csv) reproduce the 28 pairs of peaks. Minimum reported participating mass was 93.42%. M2 Y governed both methods. Its SLS drifts were 0.2990% ESM and 0.1637% MRSM. ULS reached 1.9619% ESM and 0.8716% MRSM. All passed their drift screens. The stiffness sensitivity changes global response. In M5 SLS X, ESM base shear fell from 26,159 to 23,987 kN while MRSM drift rose from 0.1060% to 0.1242%.

[Progress](Progress.csv) reports numerical completion separately from engineering flags. The local audit found 2,415 distinct, nonempty recorders and 40 design tables. The trial brace, column and joint tables showed no flags. Diagonal detailing was triggered on 576 beams. These checks do not establish as-built capacities or full code compliance.

## Speed and verification

The guided workflow assembles gravity and solves modes once for X and Y within each state. Each direction still has its own centred and ±5% eccentric responses. No reuse crosses a model, state or process. The **MRSM verification run** checkbox or `--independent-axes` restores separate solves. The recorder averages four-point responses in bounded blocks, retaining each shell and the original point order. It refreshes reactions first.

| Direct MRSM | Original independent (s) | Independent repeat (s) | Shared only (s) | Shared and batched (s) | Matching result CSVs per repeat |
|---|---:|---:|---:|---:|---:|
| M3 ULS | 198.539 | 256.415 | 211.284 | 140.701 | 95/95 |
| M3 SLS | 260.828 | — | 212.681 | 202.629 | 95/95 |
| M5 ULS | 192.698 | 210.054 | — | 193.321 | 95/95 |

The M5 independent repeat also used batched recording. [Benchmarks](Benchmarks.csv) records the timings and manifest digests. Each digest hashes compact sorted JSON mapping relative POSIX paths to hexadecimal SHA-256 file hashes. Each repeat matched every original relative CSV filename and SHA-256 digest in the corresponding numerical results tree, excluding processing metadata. This includes mode shapes, member and shell actions, reactions and drifts. These times cover the direct MRSM stage, including reports. Background work varied. M3 took 29% and 22% less time than the first controls. M5 was essentially unchanged from the first control. Do not extrapolate these differences to the entire batch or time histories.

M1 first ran out of memory in SLS combinations. The implicit profile matrix requested 753,806,517 doubles, about 5.62 GiB, for 39,090 equations. The [combination routine](../../source/components/nbc105/linear_foundation_combinations.py.md) now selects sparse storage after clearing analysis objects. The M1 retry completed SLS combinations and repeated the check. Its first failure log remains local. An independent M3 SLS comparison matched all 48 combination CSVs. The seven cases were run in stages during development. M0, M1, M3 and M5 used independent direct modes in the first batch. M2, M4 and M6 used the shared basis. All seven local launchers were refreshed for subsequent runs.

## Rerunning the comparison

Follow the [fixed opening commands](../../source/components/model/core_trial.py.md) using fresh folders. In the [shared GUI](../../source/components/ui/opensees_studio_run_all.py.md) choose **Run all checks** and **Piers, loads & recorders**. Use **Compare guided shells with NBC beam trial** to select the reference parent directory and restore all paired results. Use the linked OpenSeesPy controls in either Studio. Their native Run commands use each application's own representation. The private case files, detailed recorders and Studio projects stay local. These tables omit file paths. Confirm native ETABS equivalence and governing amendments separately. No new LTHA or NLTHA was run in this comparison.
