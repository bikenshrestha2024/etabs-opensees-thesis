# Conventional, FVD and BRB NLTHA comparison

## Existing project evidence recheck

The repository has real ETABS results and part of the OpenSees evidence. The checks below used the actual Git LFS workbook, tracked exports and CSV histories, relevant GitHub branch trees and pull requests, the Actions artifact inventory, and accessible workspace and Google Drive files. The exact current native export and complete direct-integration results may be stored outside those locations.

| Item | Verified in the accessible evidence | Requirement for the three-lot comparison |
|---|---|---|
| ETABS reference workbook | Recovered the 530,969,448-byte third-storey ULS export from Git LFS and checked its SHA-256 against the pointer. Its 164 worksheets include separate Kobe XY/YX assignments and reported roof/storey displacement, drift, base and joint reactions, frame forces and pier forces. Both case definitions use nonlinear modal FNA with 2,047 output steps at 0.020 s. The inspected Kobe result rows carry Max/Min and blank step numbers. | Use these as ETABS reference envelopes with their native units, locations and signs. Use Stage 38 accepted samples for force–displacement and simultaneous demand. |
| Beam/column/brace forces | The 1,048,576-row beam worksheet covers 330 of 750 source beam objects for Kobe XY and 329 for YX, with the same object counts at Max and Min. Both envelopes in both orientations cover all 450 source columns and 112 source braces. | Recover the already audited beam shards for all-member ETABS reference checks. Their union also contains envelopes. [Beam shard audit](20261128_ETABS_BEAM_FORCE_SHARDS_AUDIT.md) |
| Brace roles and device placement | Both inspected source workbooks identify 112 brace objects, 56 on Storey3 and 56 on Storey25. The recovered workbook defines a Conventional Outrigger group but has no matching brace-object membership in Group Assignments. It contains exponential damper and BRB link properties, without an exported link assignment or connectivity table. | Bind CO/BT/CT and FVD/BRB placements to reviewed ETABS unique object IDs or to matching source-bound device overrides. The definitions supply candidate parameters for review with L011, L012, the actual connection basis and testing evidence. |
| Current OpenSees source | `Saved_Project_V156` contains six Stage 38 inputs. Its model data pins the configuration saved in both V138 startup folders. The adjacent V156 configuration adds `floor_subdivisions: 4` and fails that hash check. An isolated copy assembled with the pinned configuration and recovered Kobe files passed Stage 38 `--check-only`. It reports 97 original restrained points, selects 32 physical supports for analysis, and leaves native wall-mesh transfer unverified. | Locate the export used by the source-bound trial or its current equivalent. Bind the EDB, model, topology and roles to the same source before accepting the three lots. Keep the 32 physical supports and 44 wall-mesh points distinct. [Source-bound trial record](https://github.com/bikenshrestha2024/etabs-opensees-thesis/pull/526) |
| Kobe matched input | All 4,095 acceleration ordinates per component in the ETABS workbook equal the corresponding packaged samples. Both use 0.010 s digitization and end at 40.940 s. Restoring CRLF line endings recovers the exact registered SHA-256 for all 16 Soil C motion files in both tracked copies. The original matched-file verifier passed all 16 source checks and retained the existing Loma Prieta endpoint review. | Use the recovered registered A/B bytes. Preserve the matched scale, distinguish the solver step from digitization, and retain the separate NBC spectrum and scaling review. [Checkout and verification](../ground_motions/seismomatch_20261104/RUNBOOK.md#tracked-waveform-checkout) |
| OpenSees Lot 1 conventional | The published record describes a matched 0.100 s XY/YX trial and a later XY attempt through 2.62125 s. Tracked raw examples include 0.050 s in both orientations and a recovered 1.0 s XY diagnostic. The available cases have partial durations and separate histories. | Locate a full, source-bound Stage 38 XY/YX result set ending at 40.940 s. |
| OpenSees Lot 2 FVD and Lot 3 BRB | Literature cards, ETABS property definitions, test fixtures and independent device benchmarks exist. The accessible inventory contained no complete project XY/YX result folders for either replacement lot. | Locate the completed Stage 38 result folders with source and device assignment fingerprints. Match variant, event, orientations and limit state before comparison. |

The recovered Kobe roof, drift and horizontal base-reaction envelope targets agree with the earlier six-workbook audit once the roof unit is normalized from millimetres to metres. That six-lot label refers to partitions of the ETABS reference export. The three study lots refer to structural device configurations. The private reference workbook retains case type, signed source rows, units, coverage, brace IDs and candidate link properties. It contains no fabricated accepted-time history. [Earlier ETABS envelope audit](20261128_ETABS_LOT_CONSISTENCY_AUDIT.md) · [Module 33 comparison guide](../source/components/nonlinear_time_history/lot_comparison.py.md)

## Storey 3 ETABS source and brace assignment

The study owner confirmed the compressed ETABS Storey 3 export as the reference. It places the conventional outrigger and belt truss at Storey 3 and the cap truss at Storey 25. The recovered 530,969,448-byte workbook identifies ETABS 23.2.0 and matches Git LFS SHA-256 `9ca7f5c146ca8247e2b228c7995e766791486b87dc87c81d7b099090c779c191`. Keep the original FNA operating conditions and Max/Min rows with their export units. The Kobe cases list 2,047 output steps at 0.020 s and the verified matched acceleration records end at 40.940 s. The response envelopes carry blank step numbers, which prevents reconstruction of a synchronized force–displacement history from those rows.

| Study role | ETABS brace objects | Evidence |
|---|---:|---|
| Storey 3 conventional outrigger (CO) | 20 | One end shares an exact joint with a core wall. The other shares a perimeter-column joint. Two Storey 3 slab objects share the projected brace span. |
| Storey 3 belt truss (BT) | 36 | Both ends share perimeter-column joints and the projected brace span follows an edge of a single Storey 3 slab object. |
| Storey 25 cap truss (CT) | 56 | The study owner designated the rooftop braces as the cap truss. |

The object-level review joins the workbook's Brace, Point, Column, Wall and Floor Object Connectivity worksheets. All 56 Storey 3 diagonals use the same `350*350*16 SHS` section and carry no distinguishing frame-group assignments. The topology determines their proposed CO/BT assignment. The local Excel review retains the exact brace and joint IDs, slab and column bays, and the evidence for each role. L042 §§2 and 4 provide the outrigger and belt-truss load-path basis. [Systematic outrigger review L042](https://doi.org/10.1155/2020/2589735)

The archived Stage 38 model places 56 generic braces at Storey 23 and 56 at Storey 25 and its saved role review records all 112 as `BR`. The ETABS and archive brace ID sets share exactly the 56 Storey 25 entries. The ETABS-only 56 are on Storey 3 and the archive-only 56 are on Storey 23. The source-bound archive therefore supplies workflow diagnostics for a different model. Apply the ETABS role review to the corresponding frozen Storey 3 source IDs and retain the existing load-transfer, support and material checks.

The accessible evidence contains the ETABS reference, the archived conventional short histories, and device benchmark and property data. The study still needs a Stage 38 handoff from the Storey 3 ETABS model, verified FVD and BRB placements with project parameters, and complete XY/YX direct-integration histories for all three lots. The compressed workbook has property definitions for the devices. The inspected export supplied no device connectivity or assignment evidence. Use the existing source handoff and retain 32 physical supports and 44 wall-mesh points, with gravity and NBC seismic-weight bases recorded independently. [Stage 38 source handoff](../source/components/nonlinear_time_history/source_model_handoff.py.md) · [Material and device provenance](20261207_COMPONENT_LITERATURE_INTEGRATION.md)

## Short-run hysteresis checks

These checks used OpenSeesPy 3.8.0. The beam, column, and ordinary brace were isolated displacement-controlled tests. The FVD and BRB used the existing two-second harmonic-force benchmark. The checks did not execute Kobe or assign any of the 112 project brace IDs to CO, BT or CT.

| Component | Accepted observations | Interpretation |
|---|---|---|
| RC beam 600 × 800 mm | 270 increments of lateral cycling on a 1.5 m archived beam segment, using the L006 research material transfer. Signed end shear and moment plus section force, curvature and bar strains were available. The monitored section first crossed the nominal steel strain 0.002014 at increment 137. | Force–displacement and moment–curvature loops with inelastic steel response in the isolated cantilever. |
| RC column 1100 × 1100 mm | 270 increments on a 3.8 m cantilever with the same research material and no axial preload. The monitored section first crossed the nominal steel strain at increment 141. | Inelastic flexural response in the prescribed test. Project column axial force, confinement and reinforcement still require source checks. |
| Ordinary SHS brace 350 × 350 × 16 mm | 210 increments of axial cycling on the archived 7.102 m segment with the existing nominal 345 MPa Steel01 input. The first nominal crossing was increment 83 at `Fy/E = 0.001643` and the native axial force agreed with material stress times area. | Axial hysteresis and steel yielding. CO, BT and CT remain separate source roles that must be identified by their actual project assignments. |
| RC shear wall | The 0.050 s low-amplitude E-SFI-MVLEM-3D patch smoke test completed all ten steps. A separate patch test with 600 kN axial preload accepted its first 30 displacement-controlled loading increments, then returned `-3` at the first unloading increment. A 0.20 s cyclic transient attempt on the same patch basis also stopped before a full reversal under both sparse and dense system choices. | The accepted load branch supports recorder verification. Wall hysteresis and material onset remain unresolved in these runs. Use L006 for the web card and L007 for formulation identity. |
| FVD | All 1,000 increments through 2.000 s. Opposite stroke directions differed by 9.187 kN at zero stroke. | Viscous hysteresis for the illustrative Maxwell device. Project parameters still need L011 and project test/assignment evidence. |
| BRB | All 1,000 increments through 2.000 s. First accepted nominal crossing at 0.172 s, at 1.771 mm and 350.041 kN, with observed peak absolute core strain 0.04729. The maximum absolute deviation from `stress/E0` was 0.04510. The zero-stroke force gap was 692.979 kN. | Inelastic Steel02 core response in the isolated model. Use L012 and project qualification evidence when selecting and assessing the actual device. |

The archived building input preflight passed, then the Northridge transient launcher rejected its saved mass ledger before gravity. All 11,072 archived node masses reconcile using 9.80665 m/s². The current build uses 9.81 m/s². Reassembling the archived connectivity, section, load and metadata audits in a fresh folder regenerated the ledger and passed the current mass verification. This preserved the classified seismic weight of 286,447.789 kN. The current reconstruction reports 76 source restraint entries and the run selects 32 physical foundations. Verification of native wall-mesh transfer still requires the corresponding ETABS case. [Non-Kobe trial workflow](../programs/38_DIRECT_EXISTING_MODEL_NLTHA.md#4-running-nltha-immediately-on-the-existing-exported-model) · [Device benchmark evidence](../programs/29_NATIVE_FVD_BRB_RECORDER_VALIDATION.md#short-cyclic-response-review)

The archived reconstruction's Northridge ULS trial completed **0.050 s in both XY and YX** at the requested 0.005 s integration step. Stage 38 independently read back the ordered, finite histories and confirmed 11 states per orientation, including frozen gravity. Each orientation published 150 directional storey extrema and 44 synchronized component rows spanning a beam, column, generic ordinary brace and E-SFI wall panel. Both directions recorded the six summed support reaction channels. The full-duration comparator rejected the short trial as intended.

| Absolute peak | XY | YX |
|---|---:|---:|
| Roof X displacement (mm) | 0.00601 | 0.09983 |
| Roof Y displacement (mm) | 0.09983 | 0.00601 |
| X interstorey drift (%) | 0.00003346 | 0.00060081 |
| Y interstorey drift (%) | 0.00063451 | 0.00003763 |
| X base shear (kN) | 35.51 | 754.47 |
| Y base shear (kN) | 626.76 | 31.01 |

All four roof-displacement traces were monotonic over the short interval, so the base-shear curves show no reversal or hysteresis loop. The maximum section-1 steel strain bounds in the selected beam and column were 0.000226 and 0.000104 in both orientations, against nominal `Fy/E0 = 0.002014`. The bound sums the absolute axial strain and both extreme-fiber curvature terms. The generic brace reached 2.13% of nominal `Fy A`. This screens for nominal steel yield at the monitored locations. The wall panel histories give composite stresses and strains. Concrete cracking, wall constitutive state and unmonitored members require their own evidence. The building run used the archived conventional layout. FVD and BRB were checked in isolated models, and the three-lot building comparison still needs documented placements and matched histories.

### Common short pulse and wall reversal follow-up

Three native one-degree-of-freedom device fixtures received the same 1.000 s, 4 Hz force pulse, a `520 sin(2π × 4t) sin²(πt)` kN load. The mass was 0.5 kN·s²/m and the parallel elastic spring was 12,000 kN/m in each fixture. All three accepted 1,001 states at 0.001 s spacing, including time zero. The force balance residual remained below `0.000002 kN` at the saved states.

The two steel specimens used a 1.000 m gauge length, 0.001 m² cross-section, 200 GPa initial modulus and 0.01 hardening ratio. Their nominal yield stresses were 345 MPa for Steel01 and 350 MPa for Steel02. The illustrative Maxwell link used `K = 2000 kN/m`, `C_d = 20 kN·(s/m)^0.3` and `α = 0.3`. The tapered force and parallel spring supplied the same boundary condition in each test.

| Isolated device law | Peak stroke (mm) | Peak device force (kN) | Opposite-direction force gap at zero stroke (kN) | First accepted nominal yield crossing (s) |
|---|---:|---:|---:|---:|
| Conventional Steel01 | 15.661 | 372.872 | 683.100 | 0.410 |
| FVD Maxwell link | 41.737 | 20.921 | 40.906 | Viscous response |
| BRB Steel02 core | 14.502 | 375.503 | 652.867 | 0.310 |

These checks compare the illustrative laws under the same load and oscillator. The CO, BT and CT frame assignments and device stiffnesses for the real building still require the corresponding ETABS IDs and project evidence. L042 supports the conventional system load paths. L011 and L012 frame the FVD and BRB evidence requirements and remain separate from these fixture parameters.

The E-SFI-MVLEM-3D wall patch used the L006 web material, the L007 element, the same 600 kN initial axial preload, and four transverse stroke amplitudes from 0.0001 to 0.075 mm. With free or guided top rotation, every dense-solver replay accepted the 20 loading increments and returned `-3` on the first unloading increment, with nonfinite values in the native convergence test. A separate SFI-MVLEM-3D formulation control also stopped without a full cycle. These failures occurred even for the smallest stroke and establish a numerical reversal issue in the tested configuration. They leave wall hysteresis and yielding unresolved.

A follow-up in OpenSeesPy 3.8.0 prescribed both top-node translations of the small wall patch. It held 0.100 mm of vertical shortening while cycling the top horizontally through ±0.100 mm. This tests the element and FSAM response with a fixed vertical deformation. The native output recorded the first crack angle at +0.100 mm, the peak monitored reinforcing strain was 0.0003333, and the first cycle through its return to zero produced 51 finite states including the initial state. The maximum matched-stroke shear gap was 328.25 kN. The next increment returned a nonfinite element response despite a successful solver return. This shows a force–displacement loop and concrete cracking for the prescribed patch. It leaves repeat-cycle stability and the force-controlled wall response unresolved.

The patch also verified that the first two `panel_strain` components agree with `strain_stress_steelX` and `strain_stress_steelY` for this aligned-reinforcement FSAM implementation. A separate low-amplitude loading branch confirmed the correspondence in 40 native samples across two fibers. The OpenSees 3.8.0 FSAM source fixes the reinforcing axes and returns committed values for those queries. L007 §4.2 uses force control for specimen TUC and displacement control for the squat box tests, with specimen-specific load, mesh and reinforcement plus current-to-initial tangent recovery. Its Table 1 reports the percentage of increments converging with the current tangent on RW-A15-P10-S78. Use its reported cycles and local strain comparisons only on their documented specimen basis. [L007](https://doi.org/10.1016/j.engstruct.2023.116700) · [OpenSees 3.8.0 FSAM implementation](https://github.com/OpenSees/OpenSees/blob/v3.8.0/SRC/material/nD/FSAM.cpp) · [Author's element documentation](https://github.com/kkolozvari/E-SFI-MVLEM-3D/tree/dc333299ecc667cdbaebace231159f7727da401b)

The original Northridge conventional evidence passed Module 33's short-lot reader with 11 states and 77 curve rows per orientation. Legacy evidence remains usable because its solver-generated map was not a source input. New runs write their generated maps into the orientation folder. Module 33's `--short-trial` path was checked with a three-lot evidence fixture and rejects mixed scopes and unequal endpoints. [Short-trial comparison](../source/components/nonlinear_time_history/lot_comparison.py.md#compare-a-short-diagnostic-window)

## Why the archived Kobe run ended early

The archived studies record distinct attempts. The early X-only run rejected its first 0.005 s increment. The 29 November XY trace advanced to 2.575 s before its first rejected Newton step at the attempted 2.580 s endpoint. Recovery advanced that trajectory to about 2.620 s. A separate later attempt preserved 531 finite XY samples through 2.62125 s of 40.940 s and has no recorded terminal reason or YX completion. The 0.100 s paired Kobe diagnostic did reach its planned endpoint. Post-failure wall outputs from the early trace help locate the numerical problem. They do not establish the cause of the later process exit or a particular material failure. [First rejected increment](../review/ledger/20261130_7FE190C_NLTHA_FIRST_REJECTION.md) · [Saved recovery evidence](../review/ledger/20261129_0245F90_WINDOWS_WORKFLOW_AND_NATIVE_EVIDENCE.md) · [Short paired run](https://github.com/bikenshrestha2024/etabs-opensees-thesis/pull/526)

## Short non-Kobe recorded-motion windows

The isolated biaxial OpenSeesPy 3.8.0 probe used the seven registered non-Kobe A/B pairs in both orientations with each of the conventional Steel01, FVD and BRB laws. It used the same two-axis 150 kN·s²/m mass and parallel elastic springs of 12,000 and 18,000 kN/m in each scenario. The steel elements were 1 m long with 0.001 m² area, 200 GPa initial modulus and 0.01 hardening. The nominal yield stresses were 345 MPa and 350 MPa, respectively. The illustrative FVD used `K = 2000 kN/m`, `C_d = 20 kN·(s/m)^0.3` and `α = 0.3`. No Kobe run was started.

All 42 probe cases completed the first 0.050 s at a 0.001 s step. Neither steel law crossed its nominal yield strain in that first window. The largest interpolated force gap on opposite branches was about `2.22 × 10⁻¹¹ kN`. A second 0.500 s window was centered on each time series pair's maximum vector acceleration where the common recorded span permitted. Each case started from rest with virgin material and used the source acceleration at its local start. The time step was 0.001 s. The maximum checked equilibrium residual across both sets was below `1.9 × 10⁻⁷ kN`. The original file hashes and timestamps were retained. The probe did not add or alter a source sample, including Loma Prieta's unmatched last sample.

| Record | First nominal Steel01 crossing (s) | First nominal BRB crossing (s) | Largest FVD force gap at matched stroke (kN) |
|---|---:|---:|---:|
| Gorkha | 0.181 | 0.182 | 26.985 |
| Landers | 0.049 | 0.050 | 26.784 |
| Northridge | 0.126 | 0.126 | 25.707 |
| Kocaeli | 0.058 | 0.059 | 25.699 |
| Chi-Chi | 0.119 | 0.122 | 26.499 |
| Hector Mine | 0.060 | 0.061 | 25.225 |
| Loma Prieta | 0.068 | 0.069 | 25.757 |

These crossing times are measured from the start of the peak-centered isolated window and take the first observed axis/orientation for each device. They cannot establish onset on the continuing building trajectory. Stage 38 still blocks Gorkha pending an explanation of the 120 s original duration versus the 322.94 s matched duration. It independently blocks Loma Prieta pending review of the 0.005 s end-time difference. The isolated probe used the recorded common span for diagnostics. L042, L011 and L012 support the conventional, viscous and BRB comparison methods. The measured curves and illustrated parameter values remain distinct from a calibrated building model. [Waveform review requirements](../ground_motions/seismomatch_20261104/RUNBOOK.md)

### Paired conventional building checks through 0.050 s

Stage 38 completed XY and YX for Landers, Northridge, Kocaeli, Chi-Chi and Hector Mine on the archived conventional reconstruction. The Northridge pair was reused from the previous diagnostic. The other four pairs ran in separate output folders on solver baseline `b74baeb71114713cab53df477d5901c3f9143d65`. The five pairs use the same serialized model SHA-256 `87b1d859cda13429d71fe1716ef20779f59d65e56ae2c7316ad5971209b3460c` and their respective registered input files. The 0.005 s integration step yielded 11 accepted states per orientation including frozen gravity. The initial Landers process exited under machine memory pressure and the concurrent Hector Mine attempt was stopped to reduce memory use. Both ran to the diagnostic endpoint after retry in fresh folders. Gravity and modal setup run separately for each orientation and account for most of the elapsed time.

| Earthquake | Roof X / Y, XY (mm) | Roof X / Y, YX (mm) | Largest directional drift (%) | Largest directional base shear (kN) |
|---|---:|---:|---:|---:|
| Landers | 0.02556 / 0.00860 | 0.00860 / 0.02556 | 0.00014523 | 160.15 |
| Northridge | 0.00601 / 0.09983 | 0.09983 / 0.00601 | 0.00063451 | 754.47 |
| Kocaeli | 0.00596 / 0.07353 | 0.07353 / 0.00596 | 0.00042757 | 486.11 |
| Chi-Chi | 0.00066 / 0.02770 | 0.02770 / 0.00066 | 0.00015770 | 174.31 |
| Hector Mine | 0.02513 / 0.02588 | 0.02588 / 0.02513 | 0.00015380 | 175.39 |

The review workbook retains storey displacement, interstorey displacement and drift, the six gravity-relative reaction sums, all recorded actions of the selected beam, column, ordinary brace and wall panel, signed force–displacement data, and section moment–curvature. Nodal reaction moments are summed over the 32 physical foundations. A common-origin overturning moment also needs the corresponding force lever arms. The one-element-per-category setup checks recorder execution and leaves the role-resolved coverage of all 112 braces open.

All 20 roof-to-base-shear traces had no measured displacement reversal in the short interval. Some beam and column moment–curvature traces and some column and wall force–displacement traces had small local reversals. The maximum beam and column section steel strain bounds were 0.000226 and 0.000104, against nominal yield strain 0.002014. The selected ordinary brace reached 2.13% of nominal axial yield force. These are member-level nominal-yield screens.

For the selected building wall macro-fiber, the aligned-steel strain screen reached 3.10% of nominal yield. The maximum principal tensile strain was 4.82e-08, against the modeled concrete tensile peak strain of 8e-05. Panel strains matched the checked building history at each accepted time. Earlier gravity states and other wall fibers require their own evidence.

The Gorkha matched tails contain 40,588 samples per direction after 120.000 s and peak at 0.06080 g and 0.08139 g. The tail accounts for 9.99% and 6.78% of each component's total sum of squared ordinates. Loma Prieta's matched files contain 7,996 and 7,997 samples, and the original files also differ by one sample. Both Stage 38 preflights stopped at the existing source review gate. Verify the original Gorkha matching-session export and document the Loma Prieta endpoint disposition with the reviewer before using the pair in Stage 38. The seven-record isolated check preserves the common recorded segments and every original file.

For the initial implementation of Lots 2 and 3, review the source-bound replacement objects before running FVD and BRB cases. Distinguish CO, BT and CT by their actual assignments. Use the same A/B pair, axes, source geometry, seismic mass and window for each lot, then compare the accepted results using Module 33. The isolated device evidence above remains the available FVD/BRB evidence for this short building study. [Stage 38 procedure](../programs/38_DIRECT_EXISTING_MODEL_NLTHA.md#4-running-nltha-immediately-on-the-existing-exported-model) · [Module 33](../source/components/nonlinear_time_history/lot_comparison.py.md#compare-a-short-diagnostic-window)

## Follow-up on the matched Gorkha and Kobe records

The private staged records and freshly exported Git copies both matched the registered Gorkha A/B pair. Each component contains 64,589 samples at 0.005 s and ends at 322.940 s. The recorded peak acceleration is 0.29540 g for A and 0.36868 g for B. The corresponding registered original endpoints are 120.000 s. A fresh Stage 38 `--check-only` request stopped at the source-processing review. The file identity and synchronized matched axes are verified. The 202.940 s duration extension still needs its source processing or an approved review of this exact pair. No native Gorkha building analysis began.

The Kobe matched A/B pair contains 4,095 samples per component at 0.010 s, ends at 40.940 s and matches the registered hashes. The fresh archived-model Stage 38 diagnostic used a 0.005 s integration step. Both XY and YX completed the requested 0.050 s with 11 accepted states, including frozen gravity. The independent readback checked the source pairing, saved histories, finite channels and attained endpoint. The full-record Kobe exit cause documented above remains unresolved.

| Kobe orientation | Absolute peak roof X / Y (mm) | Absolute peak interstorey drift X / Y (%) | Absolute peak base shear X / Y (kN) |
|---|---:|---:|---:|
| XY | 0.06051 / 0.02402 | 0.00033621 / 0.00014185 | 403.10 / 131.41 |
| YX | 0.02402 / 0.06051 | 0.00013348 / 0.00035730 | 160.04 / 331.01 |

The four roof-to-base-shear curves showed no measured displacement reversal. The selected beam and column section steel strain bounds were 0.000226 and 0.000104 against nominal yield strain 0.002014. The selected ordinary brace reached 2.13% of its nominal axial yield force. The recorded wall response and aligned-fiber strains cover one local portion of the conventional model.

Both registered motions also ran independently in the same illustrative biaxial device setup used for the earlier suite. In each first 0.050 s window, the conventional steel and BRB stayed below nominal yield. For peak-centered 0.500 s windows starting from rest, the measured fixture results were as follows.

| Record | Source window start (s) | First nominal steel crossing, conventional (s) | First nominal steel crossing, BRB (s) | Largest viscous branch gap at equal travel (kN) |
|---|---:|---:|---:|---:|
| Gorkha | 46.365 | 0.181 | 0.182 | 26.985 |
| Kobe | 5.700 | 0.083 | 0.086 | 25.750 |

The crossing times are relative to the fixture window. The three device laws remain separate from the project lot qualification and actual brace placement review. [Matched source workflow](../ground_motions/seismomatch_20261104/RUNBOOK.md) · [Managed Stage 38 output contract](../source/components/nonlinear_time_history/direct_existing_model.py.md)

## Literature and source identity

Both Markdown converter reports reconcile to the local originals by SHA-256. The root report has 47 conversions and the second report has 14. The outputs cover 54 distinct input digests. Six groups repeat the same original and produced identical Markdown. The converted coverage leaves 11 source digests without a Markdown copy, including L032, L045 and L073. The root report identifies blank L009/L060 OCR pages and warnings about cached spreadsheet values. The source catalog remains the authority for publication versions and reading scope. [Supplied original file inventory](20261207_SUPPLIED_LITERATURE_FILE_INVENTORY.md) · [Material provenance review](20261207_COMPONENT_LITERATURE_INTEGRATION.md)

| Component | Supporting source and use for comparison | Project evidence still needed |
|---|---|---|
| RC beams | L006 Appendix B.3 wall-specimen concrete peak and web steel supply the research transfer into fiber sections. L015 §§5.1, 5.3 and 6.2–6.3 are benchmarks for coupling beams and connected walls. Capture concurrent local shear, end moments, axial force, and matching section force/deformation. | Actual bar schedules, concrete calibration and local shear/failure basis. |
| RC columns | The same L006 material basis applies to unconfined research fibers. L031/L032, L060 and L062–L064 support separate confinement or cyclic comparison. Use L077/L078 to check supplemental bar and detailing rules. Capture biaxial moment, shear and axial force with the section deformation vector. | Verified core and cover, axial load, reinforcement and confinement details. |
| Conventional outrigger braces | L042 §§2 and 4 and Tables 1 and 5 show RC-core/steel-outrigger load paths. The L034 OR1 model supports a system-level comparison. L053 Figure 4.11 is a complete round-pipe cyclic benchmark and L090 Table 1 describes rectangular-HSS materials and fatigue. Capture axial force versus displacement along the actual member. | ETABS source group and core-to-perimeter connections for `CO`, SHS grade and cyclic properties, effective length and gussets. |
| Belt-truss braces | Use L042 load-path discussion for the perimeter belt. Track each sourced `BT` segment's axial history and compare its concurrent demands with the connected columns. | ETABS group and perimeter connectivity at the belt level. |
| Cap-truss braces | Use L042 as system context. Follow the study owner's Storey 25 `CT` designation and track the axial histories and transfer. | Carry the 56 exact ETABS brace IDs into the matching OpenSees export and review the connected chords separately. |
| RC walls | Use L006 Appendix B.3 as one research material card and L007 as the E-SFI-MVLEM-3D formulation. L015, L016, L094 and L107 supply distinct benchmarks. Compare panel resultant and deformation histories and review the mapped openings. | Project boundary reinforcement, coupling beam details, axial forces and a verified common cut for aggregated pier/core resultants. |
| FVD | Lot 2 keeps nonreplaced beams, columns, braces and walls on the same basis. L011 Table 6 gives the Taylor 17170 damper/extender reference. Compare signed force-displacement, force-velocity, stroke, and device work. | Reviewed replacement IDs, project-calibrated link and series connection values, weight and deformation limits. |
| BRB | Lot 3 records its own replacement locations. Matching Lot 2 locations supports a controlled device comparison. L012 Tables 4–5 give the numerical Steel02 case. Capture axial force/displacement, native core strain and fatigue only when the implemented yielding segment and material support them. | Actual core/connection dimensions, qualification and applicable cyclic or fatigue data. |

The original third-storey steel export listed generic braces. The Storey 3 connectivity split and Storey 25 cap designation are now available for review against the matching OpenSees export. The archived model uses 3,300 beam segments, 450 column segments and 3,400 wall panels. Its 350 × 350 × 16 SHS research trusses use nominal steel and an axial law. The geometry check corroborated 100 wall opening declarations. Material and native load-transfer verification remain separate acceptance checks.

## Execution order and evidence

1. Run the conventional steel case with the selected registered pair acting simultaneously in XY and YX. Start with a short numerical and recording check. A full-record comparison requires both orientations to reach that pair’s verified duration. A fresh run starts at zero because the CSV stores responses and the committed solver state needs a separate checkpoint.
2. Run the reviewed FVD and BRB replacements as distinct cases using the same source geometry, mass, foundation, record pair, scaling, limit state and equivalent analysis settings. Compare numeric full-record results by orientation. Use identical replacement locations to isolate the device-type effect. A partial-FVD versus all-BRB comparison changes placement or coverage as well as the device technology. Preserve the actual locations and law in either comparison.
3. Use the summary table for global peaks and the `--table envelopes` option for signed extrema at matching source locations. Use the accepted histories and synchronized curves to interpret individual cases. Peak channels can occur at different times. For a coincident demand, read all desired components from the same time and matching source cut. Independently review numerical duration, coverage and project qualification.

[Component channels and units](../source/components/nonlinear_time_history/component_response.py.md) · [Three-lot comparison command](../source/components/nonlinear_time_history/lot_comparison.py.md) · [PEER 2008/08](https://peer.berkeley.edu/publications/2008-08) · [Systematic outrigger review L042](https://doi.org/10.1155/2020/2589735) · [NBC 105:2025](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf)

## Native recorder trial

The new component recorder ran on the exact conventional Kobe ULS research source with simultaneous matched XY and YX orientations. Each reached 0.100 s with 21 accepted states including frozen gravity. Each recorded 84 synchronized component states (beam, column, generic SHS brace and wall panel) and 150 directional storey extrema. The inspected wall returned all 24 native global force components. Beam and column shear and moment channels were finite. The force-displacement figures were generated from the saved responses and checked in both orientations.

| Orientation | Absolute peak roof X / Y (mm) | Absolute peak base shear X / Y (kN) |
|---|---:|---:|
| XY | 0.264 / 0.105 | 702.9 / 226.1 |
| YX | 0.105 / 0.265 | 278.9 / 569.9 |

This trial exercises the recorder only over the first 0.100 s. The saved direct-run status classifies it as truncated. The trial contains no FVD or BRB replacements and does not close project calibration or full-record comparison requirements.


## Uniform comparison exports

Module 33 now reads the three completed Stage 38 lots using the same source and duration gates and produces a comparison workbook. The signed envelope table joins exact source IDs and reports signed support-reaction, storey and member extrema with their accepted times. The coverage sheet identifies missing member roles and disabled or absent recorders. The force–displacement export keeps the accepted clocks of the three lots and refuses a bound curve whose clock or component/device identity disagrees with the case. [Module 33 export guide](../source/components/nonlinear_time_history/lot_comparison.py.md)

Module 33 also exports one verified lot independently. Its workbook supplies building, component and device histories as well as coverage, force–displacement and device demand. Add `--include-histories` to a three-lot XLSX for the same detailed tables. Six saved 0.050 s archived conventional trials were exported through the one-lot command for Kobe, Northridge, Landers, Kocaeli, Chi-Chi and Hector Mine. The workbook rows preserve source and run scope and carry the accepted XY and YX clock of each case. The matched Gorkha 322.940 s file identity is verified, and its building preflight still requires the independent duration-extension processing review.

For beam and column bending and shear, compare local I/J actions in the same section convention and use the native section vectors for force/deformation interpretation. For ordinary axial trusses, the physically available response is axial force and extension. For walls, compare the recorded panel resultants at the same edge and source element. Whole-core shear or overturning needs an independently verified common cut. For FVDs and BRBs, keep the link and yielding-core displacement definitions associated with the actual model, and retain the source brace role and replacement tags. None of these reporting changes establishes a qualified project material or device.

The source intake and component review linked above supply the paper-to-implementation crosswalk. The canonical index records 107 sources, with 68 carrying prior full-reading markers and 39 pending. The comparison export reads saved native histories. The short runs documented above supply its diagnostic evidence. [Literature coverage](../../LITERATURE/REMAINING_VERIFICATION_LIST.md) · [Citation-to-code map](../../LITERATURE/NLTHA_LITERATURE_USE_MAP.md)

The public PEER report recovered for this update matches the registered L006 SHA-256 `c330b74010537c15dbf0d2feea667049f257315927a8e441924b246d31c2a152`. Appendix B.3, printed pages 89–91, defines a planar wall specimen and separate web and boundary material cards. Its inputs support the existing specimen reference and explicitly tagged research transfer. L007 supplies the distinct three-dimensional formulation. Crossref confirmed the titles, first authors and publication years of L010, L011, L034 and L091. For L012, the recovered author manuscript confirms the distinct experimental specimens in Table 2 and numerical frame inputs in Tables 4–5. The reported work-based cumulative ductility uses experimental average yield values. Preserve that basis when interpreting signed work and BRB normalized demand. No broad full-text review claim follows from these targeted checks. [PEER 2015/12](https://peer.berkeley.edu/publications/2015-12) · [BRB paper](https://doi.org/10.1016/j.soildyn.2025.109700) · [Material and device provenance](20261207_COMPONENT_LITERATURE_INTEGRATION.md)
