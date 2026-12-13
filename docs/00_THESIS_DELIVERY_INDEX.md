# Thesis workflow and evidence index

Use this page to trace the Storey 3/25 reference model from its saved ETABS transfer to an OpenSeesPy response package and a conventional/FVD/BRB comparison. For other models or analysis stages, use the numbered workflow below. The acceptance register governs engineering claims across all M0–M6 variants. [Program index](programs/00_PROGRAM_INDEX.md) · [Engineering acceptance](00_THESIS_ACCEPTANCE_GATES.md)

NLTHA run path and review package: [workflow hub](00_NLTHA_WORKFLOW_HUB.md).

## Repository workflow

| Folder | Start here | Evidence to carry forward |
|---|---|---|
| 01 ETABS | [Source and export](../01_ETABS/README.md) · [ETABS input provenance](../REVIEW_MAIN/00_INPUT_PROVENANCE/REVIEW.md) | EDB and workbook identities, load and mass basis, and the export completion record. |
| 02 OpenSees | [Run and saved output](../02_OPENSEES/README.md) | Selected model, motion pair, solver state, accepted histories and response package. |
| 03 Integration | [Transfer and comparison](../03_INTEGRATION/README.md) | Bind each comparison to its source and document compatible state, units and scope. |
| 04 Python | [Active code and verification](../04_PYTHON/README.md) | Active launcher, implementation guide and executed reproducibility checks. |
| 05 Repository discovery | [Find source and dependencies](../05_AI_TOKEN_SAVING/README.md) | Use the tracked inventory and verified report bundle to locate the active owner. |
| 06 Research | [Literature and modelling basis](../06_RESEARCH/README.md) | Reading evidence, citation coverage, verified parameters and their limits of application. |
| 07 Review | [Discrepancies and review outputs](../07_REVIEW_MAIN/README.md) | Manifested saved-case review, issue history and engineering decisions. |

## Current evidence and next milestone

| Evidence | What is available | What closes the next step |
|---|---|---|
| Source transfer | The Windows ETABS model-only transfer completed. The completion marker binds the reference EDB to the assembly report. Stage 38 passed input preflight for the registered Kobe pair with the fresh load audit. The ETABS workbook itself reports FNA envelopes. | Reuse this completed transfer and its fingerprints. Keep FNA Max/Min rows as reference envelopes. [Windows transfer and recorder evidence](validation/20261207_NLTHA_COMPONENTS_AND_THREE_LOTS.md#windows-transfer-and-independent-openseespy-run) |
| Conventional short runs | Both orientations completed on the transferred model for all eight registered motions. Kobe reached 0.100 s per orientation, and the other seven reached 0.050 s. The published histories and curves support startup and recorder checks. | Compare local force/deformation and material or section response on the same accepted clock before assigning yielding. [Eight-motion checks](validation/20261207_STOREY3_NLTHA_SHORT_EARTHQUAKES.md#conventional-building) · [Literature-mapped Kobe diagnostic](validation/20261207_STOREY3_LITERATURE_KOBE.md) |
| Full conventional Kobe run | The Windows power transition ended the conventional XY attempt at **1.870 s** after 374 accepted steps. A fresh Stage 38 run passed transfer, waveform, brace-group and wall-cut preflight. | Verify saved XY and YX histories through **40.940 s each**, then verify the grouped response ZIP using the Stage 38 receipt. [Native interruption and restart](validation/20261207_STOREY3_LITERATURE_KOBE.md#full-record-kobe-interruption-and-restart) |
| Brace assignments | The source-bound topology review identifies 20 conventional outrigger and 36 belt-truss candidates at Storey 3, plus 56 cap-truss candidates at Storey 25. The transferred EDB has zero link objects. | Confirm the role map against actual ETABS object IDs. Bind installed replacements, connection evidence and device parameters for both additional lots. [Storey 3/25 brace review](validation/20261207_NLTHA_COMPONENTS_AND_THREE_LOTS.md#storey-3-etabs-source-and-brace-assignment) |
| Engineering qualification | The source checks, paired diagnostics, component benchmarks and reporting tools have their own documented scope. | Close the separate gravity and wall-edge transfer, material and device calibration, NBC motion/preload/damping, and engineering review gates. [Acceptance register](00_THESIS_ACCEPTANCE_GATES.md) · [Code-purpose matrix](../KNOWLEDGE_BASE/06_COORDINATED_RUNBOOK/NBC105_GOVERNING_CODE_MATRIX.md) |

The intended base model has 32 physical supports and 44 connected wall-mesh points. Keep the `1.0D + 1.0L` full-gravity benchmark, NBC 105:2025 Table 5-1 seismic weight, and the transient starting state identified by purpose. [Physical model contract](../engineering/rules/READ_FIRST_PHYSICAL_MODEL_CONTRACT.md)

## Run and verify one full pair

1. **Identify the saved transfer.** Match `01_ETABS_EXPORT/00_MANIFEST/IMPORT_COMPLETION.json`, the assembled model and its six Stage 38 source files. Keep the load conversion audit, source metadata and element connectivity with that model. The reference EDB and workbook stay in the private project workspace. [Transfer and six-file handoff](programs/38_DIRECT_EXISTING_MODEL_NLTHA.md#3-required-local-source-files-and-internal-handoffs)
2. **Identify the earthquake inputs.** Use the registered Soil C A/B pair in its original order and let Stage 38 apply the two simultaneous XY/YX orientations. Recover the checked bytes from the Git index if checkout line endings differ. Kobe has 4,095 samples per component at 0.010 s. Gorkha's registered matched endpoint is 322.940 s, with separate review of the duration extension from the original record. Loma Prieta has a documented one-sample endpoint issue. [Matched waveform runbook](ground_motions/seismomatch_20261104/RUNBOOK.md) · [Gorkha and Loma Prieta review](validation/20261207_STOREY3_NLTHA_SHORT_EARTHQUAKES.md#gorkha-and-loma-prieta-source-review)
3. **Check the native configuration.** Use the Windows OpenSeesPy environment and a fresh destination for `--check-only`. Follow the Stage 38 source and material basis for the actual variant, load state and verified opening manifest. A short diagnostic can confirm recorder coverage and the startup response. [Windows OpenSeesPy commands](programs/38_DIRECT_EXISTING_MODEL_NLTHA.md#4-running-nltha-immediately-on-the-existing-exported-model)
4. **Complete the conventional run.** Check the existing Windows attempt first. For a new full run, omit `--trial-duration-s` and use a new managed case. Keep the native log and last accepted state if the solver stops. Confirm that both histories reach the requested endpoint with finite responses, a strictly increasing accepted clock and matching source fingerprints. [Native completion checks](programs/38_DIRECT_EXISTING_MODEL_NLTHA.md#native-run-completion-conditions--evidence-gate-update-2026-11-22)
5. **Publish and verify.** Use `--response-package auto` at launch or `--package-results RESULTS --response-package auto` with a completed managed `02_RESULTS` folder. Retain `DIRECT_EXISTING_NLTHA_STATUS.json` and `NLTHA_Response_Package.json` beside the saved solver histories. Use `--verify-package-results RESULTS` to check the published archive and linked receipt. [Publication and retry](programs/38_DIRECT_EXISTING_MODEL_NLTHA.md#publish-a-completed-run-from-saved-results)

## Read and compare the outputs

| Response | Use these records |
|---|---|
| Building | Signed roof and storey displacement, interstorey displacement and drift, and six support-reaction resultants in `building_history`. Preserve orientation, axis, units, and the reference state. |
| Beam and column | Local I/J shear and bending moment with source element, end and axis. Read paired section force and deformation for moment–curvature and use compatible material evidence for inelastic onset. |
| Conventional outrigger, belt and cap truss | Source-bound role and member ID, signed axial force and extension for axial trusses. Use `--brace-role-candidates` for the topology screen or `--study-role-review` for the reviewed assignments. |
| Shear wall | Panel edge forces and moments, and a signed common-origin wall-base cut when complete panels and channels were recorded. Keep the wall cut and the building support-reaction sum identified by their own definitions. |
| FVD and BRB | Use installed-device recordings at source-bound replacement locations. Read FVD force, link travel, velocity and work using their stated sign convention. Read BRB axial force–deformation and available demand metrics with the documented yielding and qualification basis. |

Module 33 compares one conventional lot, one FVD lot and one BRB lot for the same variant, event, state, accepted scope and controls. Keep device placement compatible for a controlled device comparison. Use `coverage` to find missing channels and `response_curves` for synchronized Excel XY plots. Check coincident demands at one accepted time. Use XLSX for summaries and ZIP/CSV for large histories. [Module 33 comparison and export](source/components/nonlinear_time_history/lot_comparison.py.md) · [Recorder axes and units](source/components/nonlinear_time_history/component_response.py.md) · [Output layout](OUTPUT_FOLDER_STANDARD.md)

Follow the transfer and saved-run evidence through [`03_INTEGRATION`](../03_INTEGRATION/README.md#trace-an-nltha-comparison-to-the-model-transfer) when reviewing an NLTHA comparison.

## 2026-12-09 execution checkpoint

Review of the supplied S0–S15 sequence at `72f56a485c86cc9f9623ac265c0c2a3ed273512f`. These labels describe the supplied execution sequence. Use the existing V&V register, managed case manifests and private workbook to track actual run evidence. Planned scope is **112 configurations and 224 orientations**. This Linux session completed and qualified **0/224** native matrix orientations. All 224 remain blocked for execution in this environment. The saved Storey 3/25 interruption and diagnostic pairs retain their historical scopes. [V&V register](validation/20261202_NLTHA_VV_REGISTER.md) · [Ordered prompt review](review/20261209_ROOT_FOLDER_REVIEW.md#current-main-recheck)

| Supplied stage | Verified evidence and next condition |
|---|---|
| S0 Environment | In the separate Linux OpenSeesPy test environment, Studio B01 passed all four reaction and moment checks. B03 matched the analytical axial displacement (0.00036 m) and anchor reaction (−120 kN). Windows ETABS v23 COM, the thesis Conda prefix, XARA and model-specific native capabilities remain unverified. [Native run sheet](validation/20261204_WINDOWS_NATIVE_RUN_SHEET.md#0-do-once-before-any-gate) · [Verification Studio](programs/35_VERIFICATION_STUDIO.md) |
| S1 Inventory | Rechecked the 36-launcher registry, ETABS gateway and direct NLTHA path at the pinned revision. The 994-file static inventory identifies the work queue. Continue the semantic review folder by folder. |
| S2 Source transfer | A saved Windows transfer already exists. Reuse it only after matching the private EDB and workbook, the six-file transfer and the receipt. Keep ETABS FNA Max/Min as reference envelopes. |
| S3 Materials, devices and walls | Existing library values and experiments support their recorded research or benchmark scope. No new primary paper or workbook was supplied. Match the project reinforcement, wall-boundary mapping and FVD/BRB installation sources before production qualification. |
| S4 Gravity and reactions | Match full gravity including assigned roof live, the 32 physical supports, the 44 transfer points and six resultants about a common origin. Reconcile the saved 768.045 kN rebuilt residual with the same EDB and load case. Keep the separate 3,041.266 kN gross-shell case identifiable. |
| S5 Modal | Source-matched ULS/SLS periods, MAC, translational and rotational participation and Rayleigh validity require native mass and stiffness evidence. |
| S6 NBC analyses | Use the governing code-purpose matrix and clause register to reconcile ESM, MRSM, drift, irregularity, scaling and the signed initial P-Delta cases with the same model and limit state. |
| S7 Ground motions | All 16 tracked matched components passed file integrity for eight pairs. Loma Prieta has the documented one-sample endpoint mismatch. The Gorkha extension, original matching/session factors and model-specific period band require their own reviewed evidence. [Source and pair verification](ground_motions/seismomatch_20261104/RUNBOOK.md#01--matched-file-verification) |
| S8 LTHA | An optional comparison with compatible damping, load state, clocks and response channels. The verified paired NLTHA dependency is governed by the existing runbook. |
| S9 Readiness | Keep G00–G10 open until the corresponding model and source evidence passes. Reproduce the first-step wall problem in fresh same-source probes, using the live mapping to identify tags 110280 and 112778. |
| S10 Full Kobe pair | Inspect the latest saved Windows attempt. The indexed interrupted XY reached 1.870 s. On a fresh attempt run preflight, the separate 1 s diagnostic, then both full 40.940 s orientations. Verify finite accepted histories, source identities and the linked package. [Reference commands](validation/20261204_WINDOWS_NATIVE_RUN_SHEET.md#command-trios-for-the-gates-that-run-the-nltha) |
| S11 Matrix | Module 30 writes the 112 plans. Module 31 consumes one at a time. Start native production after the representative full-pair gate and the M0–M6 source mappings clear. |
| S12 Comparison and statistics | Existing readers and workbook publication were exercised with fixtures. Use source-compatible, qualified XY/YX results for coincident demands, energy and paired statistics. Keep missing and failed cases visible in the denominator. |
| S13 Parameter and location studies | Proceed after the primary matrix qualifies. Validate the objective functions and the studied ranges before drawing engineering conclusions. |
| S14 Figures and Excel | The existing private workbook exporter and readback passed synthetic checks. Regenerate through the current exporter when verified evidence is available. Keep large histories in linked archives. |
| S15 Thesis chapters | Retain scope and limitations until verified results support the comparison, discussion and conclusions. |

## Find supporting resources

Build the private Excel delivery register from the evidence root and any supplied research folder. Use **Saved runs** for Stage 38 statuses, **Managed runs** for checked case manifests, and the matching **Files → Run path** filter for the workbook, figure, log, or report from one run. The same workbook includes the matched-record and literature registers. Pass `--verify-response-packages` to recheck the local archives and show their verified scope. [Excel register generator](source/tools/build_thesis_delivery_workbook.py.md) · [OpenSees evidence navigation](../02_OPENSEES/README.md#review-saved-runs-and-response-packages)

| Resource | Start here |
|---|---|
| Supplied research material | [PDF, workbook and supplement inventory](validation/20261207_SUPPLIED_LITERATURE_FILE_INVENTORY.md), [canonical bibliography](../LITERATURE/MASTER_LITERATURE_INDEX.csv) and [remaining reviews](../LITERATURE/REMAINING_VERIFICATION_LIST.md). The supplied-file inventory is a dated intake snapshot. |
| Literature to model and measurements | [Component evidence and limitations](validation/20261207_COMPONENT_LITERATURE_INTEGRATION.md), [citations in active NLTHA code](../LITERATURE/NLTHA_LITERATURE_USE_MAP.md) and [verified source values](../LITERATURE/Components/VERIFIED_SOURCE_VALUES.md). |
| Independent benchmarks | [Verification Studio](programs/35_VERIFICATION_STUDIO.md), [device recorder benchmarks](programs/29_NATIVE_FVD_BRB_RECORDER_VALIDATION.md) and [managed V141 slab reproduction](../Reproducibility_Checks_V141/README.md). |
| Readiness and Excel | [Readiness workflow](NLTHA_READINESS_WORKFLOW.md), [evidence dashboard](programs/37_THESIS_EVIDENCE_DASHBOARD.md) and [workbook index](../excel/README.md). |
| All variants and historical runs | [Soil C research runbook](programs/35_SOIL_C_PRIMARY_NLTHA_RUNBOOK.md), [M0–M6 run matrix](programs/36_SOIL_C_M0_M6_RUN_MATRIX.md), [engineering dependency map](review/00_CANONICAL_RUN_ORDER_AND_NAMING.md), [review archive](../REVIEW_MAIN/README.md) and [Saved Project V156 evidence](validation/20261208_SAVED_PROJECT_V156_OUTPUT_REVIEW.md). |
