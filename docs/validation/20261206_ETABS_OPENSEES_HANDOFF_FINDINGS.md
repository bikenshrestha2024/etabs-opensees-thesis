# ETABS to OpenSees handoff findings, 6 December 2026

The transfer workflow and export fixes are covered by regression tests. The same-source gravity investigation also reduced the worst MESH_16 support difference from 850.802 to 200.611 kN in a separate static replay. The remaining joint and section-cut differences keep ETABS equivalence open.

## Transfer, lookup and exports

- Import owns source extraction and audit. Use **Continue to OpenSees Model** to review the saved export, rebuild it or inspect the assembled mesh. Both stages use the selected case directory. The local ID lookup filters the source categories together with either exact ID field. The OpenSees preview tag and assembled solver tags have different uses. [Launcher](../source/components/ui/application.py.md) · [ID lookup](../source/components/model/id_audit.py.md)
- Generate gravity comparison evidence from the selected solved case. Its direct comparison takes priority over the legacy root copy. The archive keeps one copy of each distinct payload and records the names that refer to it in the manifest. The existing source and result files remain usable at their original paths. [Comparison archive](../source/components/gravity/comparison_bundle.py.md)

## Gravity load path and mesh refinement

The later export of the same EDB reproduced the large legacy residual when the gross-shell case was run. The original EDB, topology and all three derived mesh geometry hashes matched the checked wall-edge inputs. Independent Module 17 reruns for the later export reproduced peak differences of 199.862, 200.462 and 200.611 kN at 32 matched points. The split ETABS Excel reference exposed `Joint Reactions` in the Third Lot. Its summed vertical force was 311,367.314 kN to three decimal places.

The follow-up Module 17 integration reproduced the corrected static comparison on all three meshes using the same native `1. DL + LL` reference and 32 physical foundations. Module 17 now provides signed six-component joint comparisons and stores the edge-plan fingerprint with each result. The previous values below remain documented as historical controls. Use [the verified wall-edge route](../programs/10_GRAVITY.md#run-the-verified-wall-edge-meshes) for repeat runs.

The checked ETABS case was `1. DL + LL` (1.0D + 1.0L). The native reference comprised 32 physical foundation joints and 44 additional connected wall-base mesh points. The total vertical reaction was 311,367.314 kN. Earlier 3,041.266 kN gross-shell, 768.045 kN rebuilt-elastic and 750.076 kN layered-wall maxima came from separate configurations. They measure the largest joint difference even where the total reaction balances. [Earlier rebuilt-elastic audit](20261122_REBUILT_ELASTIC_768KN_RESIDUAL_AUDIT.md)

| Static OpenSees replay | Previous peak joint Fz difference (kN) | Corrected peak joint Fz difference (kN) | Corrected joint Fz RMS (kN) | Peak Fz difference at 18 common column base cuts (kN) |
| --- | ---: | ---: | ---: | ---: |
| Native ETABS mesh | — | 186.175 | 152.177 | 243.633 |
| MESH_04 | 746.791 | 199.862 | 161.177 | 257.320 |
| MESH_08 | 823.850 | 200.462 | 161.470 | 257.920 |
| MESH_16 | 850.802 | 200.611 | 161.552 | 258.069 |

The previous MESH_16 carried 104,578.766 kN through the 14 core supports. The native-mesh OpenSees replay carried 110,928.783 kN. Recovered brace ends transferred 7,706.104 kN out of the core in the previous MESH_16 and 3,401.141 kN in the native replay. Applying the 44 wall-base relations alone increased the MESH_04 peak difference to 1,044.875 kN. The verified change also restored how the slab edges transfer force to the native frame and wall mesh.

The corrected replay retained the native frame and wall topology and subdivided only the thin-plate slab interiors using `ShellDKGQ`. It carried the native edge displacement and rotation interpolation to new edge points and projected floor loads by virtual work. At intersecting edges it checked agreement between the resulting constraint operators. The replay matched diaphragm identity by storey, source ID, joint membership and centroid. Each source load pattern retained its six force and moment resultants within a numerical tolerance of 0.00001 in kN and kN·m. MESH_16 used 544 original edge relations and 16,625 additional slab-edge relations. Its core support sum was 111,026.383 kN, brace transfer out of the core was 3,436.472 kN and core vertical force closure was within 0.001 kN.

The maximum change over the 32 matched support reactions dropped from 10.600 kN between MESH_04 and MESH_08 to 2.656 kN between MESH_08 and MESH_16. The worst matched column cut difference changed by 0.749 kN and then by 0.150 kN over the same refinements. The MESH_04 ten-increment control changed a support reaction by at most 0.00002 kN relative to the single increment. These results show stabilization of the measured vertical reaction and column-cut metrics. They leave the 200.611 kN worst MESH_16 joint discrepancy and other recovered force components open.

The private run directory contains `GRAVITY_COMPARISON_SUMMARY.json`, `SUPPORT_REACTIONS_32.csv`, `COMMON_COLUMN_BASE_CUTS.csv`, `CORE_LOAD_PATH.csv` and the recovered forces. The sealed MESH_16 `VERIFIED_STATIC_MODEL_INPUTS.zip` carries `INPUT_MANIFEST.json`, which binds its source, configuration, derived model, result and edge-equation inputs. Keep the data and its replay with the source case. This static replay is an explicit research comparison. The regular assembled model, seismic mass and nonlinear analysis require their own validation. For adoption in the regular gravity path, verify the remaining joint and common section-cut differences in all six components using the same native source, load patterns and sign conventions.

## Saved nonlinear assignments

The saved audit showed 2,092 source objects across seven property groups and 14,262 solver elements. The 55 source-only unassigned beams had no solver tags. Resolve their intended source assignment or exclusion before counting them as structural members.

| Family | Check against the ETABS export and material library | Evidence required for nonlinear approval |
| --- | --- | --- |
| RC beams | Source section, dimensions, concrete material, nominal stiffness, local axes and source releases. Compare any exported longitudinal and transverse reinforcement with the section schedule. | Verified bar layout, cover, tie and confinement details, constitutive parameters, and section response checks for the assigned fiber or hinge. |
| RC columns | Source section dimensions, material, axes and design/detailing output where available. | Per-section longitudinal bars, ties and confinement, material and axial-load interaction checks, plus verified end-zone assumptions. |
| Steel braces | Source SHS geometry and steel grade. Check both end releases and the material source. The export records 112 release warnings. | Connection and effective buckling length, imperfections and cyclic buckling or fracture evidence for the selected model. Axial-only `corotTruss` with `Steel01` is exploratory. |
| RC walls | Source panel geometry, thickness, assigned concrete, openings and wall-edge connectivity. Compare assigned boundary and web details where present. | Verified web and boundary reinforcement, confinement, material calibration, and wall macro-element section and connection checks. A saved E-SFI-MVLEM-3D target records a selection only. |

Review any source joint loads, temperature, prestress or link actions separately when they are assigned. Geometric joint-volume deductions remain audit-only until the physical solids and ETABS weight conventions are reconciled. [Model acceptance gates](../00_THESIS_ACCEPTANCE_GATES.md)

## Equivalent static method and Rayleigh periods

The preliminary ULS X/Y run and export must use the same story-weight ledger, model and configuration, stiffness, support and mass basis, reviewed wall inputs, and empirical settings. The observed failure followed a silent workbook reload after both directions solved. It changed soil and behavior factors between saving the Rayleigh result and validating it. The export now checks the saved provenance against the current settings. If periods are missing or stale, it starts one preliminary run and resumes export only while the current selections still match. [ESM calculation and export](../source/components/equivalent_static/calculation_and_gui.py.md)

The saved Soil B reproduction exported all four signed ULS directions using calculated Rayleigh periods of 1.70313 s (X) and 2.40100 s (Y). Its adopted periods were 1.70313 s and 1.92198 s, respectively. The changed Soil C reproduction ran a new preliminary X/Y analysis and then exported the four cases with the displayed inputs. These are workflow verification cases. Soil class, factors, workbook identity and seismic weight require confirmation for the intended analysis. Full gravity retains the complete live load. The seismic ledger uses the applicable NBC 105:2025 Table 5-1 live-load categories.

## Acceptance

The static source and compared vertical results were checked against the saved native evidence. Static numerical convergence applies to the specific replay and reported metrics. ETABS/OpenSees equivalence, experimental calibration, seismic mass qualification and code acceptance remain open.
