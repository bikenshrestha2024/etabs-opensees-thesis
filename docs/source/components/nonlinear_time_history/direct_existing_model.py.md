# Existing-model direct NLTHA — input validation, local execution and outcomes

**Source:** [direct_existing_model.py](../../../../components/nonlinear_time_history/direct_existing_model.py); root CLI [tools/run_existing_nltha.py](../../../../tools/run_existing_nltha.py). Full [Stage 38 runbook](../../../programs/38_DIRECT_EXISTING_MODEL_NLTHA.md).

## Direct run entry points

- `make_research_nltha_config(...)` fixes `nonlinear_walls=True`, `PHYSICAL_32`, both `XY`/`YX`, exact existing geometry, `PEER_2015_12_SINGLE_SOURCE` baseline, source scale=1.0, full record by default, research intent (not a fake `THESIS_NLTHA`). It uses `PEER_APPENDIX_EXACT` SteelMPF transition, which converts the paper's absolute `a1=18.5` to `cR1=18.5/20=0.925` per OpenSees law rather than the unstable literal 18.5 parameter (see `research_building_materials.py`).
- `preflight_existing_model(config)` rejects an interrupted ETABS model transfer using the shared import marker check before reading the exported model. It requires source V118 metadata, source topology, model/config SHA match, exact source frame mapping, distinct local ground acceleration file bytes, 32 source physical support tags and no source assembly errors. It also reconciles NBC §5.2 Table 5-1 factors, gravity vectors, totals and every nodal mass using the [assembly check](../model/load_case_purpose.py.md). This runs before case creation for both `--check-only` and solver runs. The local report records `source_gravity_profile` and `load_case_purpose_audit`. OpenSeesPy consumes these exported inputs after preflight. ETABS analysis results are independent reference evidence.
- `run_existing_model_nltha(config, check_only=False)` creates per-case JSON status and paper section audit locally; imports OpenSeesPy and launches existing `building_exploratory.run`. Only returns full exploratory numerical screen if **both** XY/YX have complete solver status. A short record is a diagnostic and exceptions write `NATIVE_NLTHA_INCOMPLETE`, not successful fake drifts.
- `main(argv=None)` handles the one-file Spyder/Windows CLI. No additional new source model family, ETABS converter or M0–M6 paper values created.

**Inputs/outputs:** local kN–m–s/OpenSees time series, two horizontal matched accelerograms, 3D nonlinear M0–M6-variant source identity, exact model/material SHA and separate output root. Relevant NBC 105:2025 §9.3.1/9.3.2 and R01/R02; model reinforcements, native P-Delta static initialization, 32 reaction transfer, calibration, all 224 records remain outside automatic numerical acceptance.

**Unit tests:** `tests/test_direct_existing_nltha_20261122.py` for nonlinear-wall XY/YX defaults, full/truncated intent, source hashes, missing motion and unknown section failures. Native Windows test requires actual model+waveform source files and OpenSeesPy/XARA available; CI's syntax/import tests cannot substitute for that.

The direct runner resolves the requested output through the shared stage owner after source preflight. In-export legacy or wrong-stage selections use a fresh `07_NONLINEAR_TIME_HISTORY/RUNS` folder with a case ID tied to the model SHA, variant, state and earthquake. The status records the actual destination. Explicit NLTHA and external destinations still require a fresh or empty run folder.

The source preflight and initial status use the [shared staged publisher](../inputs/output_contract.py.md). Subsequent status updates use atomic JSON writes. The managed case manifest records `PREFLIGHT_ONLY_NO_SOLVER_RUN` after a successful input-only report. It records `EXPLORATORY_TRUNCATED_TRIAL_ONLY` after both saved short histories pass readback, and `COMPLETED_SOLVER_ONLY` after full-pair verification. A solver failure or interruption updates the case manifest and detailed status independently. A failed evidence write is attached to the original exception.

### Excel review of saved JSON

After saving a check-only, completed or incomplete status, Module 31 exports `NLTHA_JSON_Review.xlsx` to the managed run's `03_EXCEL` folder or beside the status for a flat output. Start on **Sources** and follow **First data** to the fields of interest. A workbook error logs a warning and leaves the JSON outcome and any original solver exception intact. A preflight rejection before run creation, a failed status write or a hard process exit can leave no workbook.

This is a private snapshot taken before any optional response package publication. For older runs, later diagnostics or updated input copies, use the [JSON review command](../model/case_review_workbook.py.md#debug-nltha-inputs-and-results) with a new output name. Excel edits have no effect on model inputs, status or acceptance. The integration regressions in `tests/test_nltha_full_duration_result_verification.py` use synthetic evidence and exercise both managed and flat destinations.

Stage 38 passes `--recovery-strategy` to the existing exploratory solver. `EARLY_ALTERNATIVES` remains the default. `BISECTION_FIRST` runs the bounded subdivision policy at the same convergence tolerance, motion, model and intended duration.

## 2026-11-22 — strict first-completed-case acceptance screen

The direct native executor now calls `verify_full_duration_pair_outputs(output_dir,config,cases)` **only when its underlying OpenSees runner reports two exploratory full records**. It requires two real on-disk `XY/` and `YX/` histories (`Building_Nonlinear_history.csv`), saved `Case_Summary.json`, and `Accepted_History_Completion_Gate.json`. Every history numeric channel and accepted time is streamed and checked for finiteness, strictly increasing times, exact recorded step count and final physical time. The two case summaries must identify the same 64-hex model and paired-input SHA, original event/variant/state and bidirectional excitation; their on-disk evidence must agree with the returned solver case. It then additionally compares the case model SHA to the source model byte hash collected at preflight.

`DIRECT_EXISTING_NLTHA_STATUS.json` includes byte hashes of both histories, saved completion gates and per-case summaries under `independently_checked_case_histories`. The status remains **`EXPLORATORY_FULL_DURATION_NUMERICAL_SCREEN`**, which explicitly does not certify project detailing, materials, source reactions or NBC compliance. A successful solver return without the files/gates now results in `NATIVE_NLTHA_INCOMPLETE`. An existing nonempty output directory is rejected **before** any status/config file can overwrite a prior run.

**Regression:** `tests/test_nltha_full_duration_result_verification.py`; tests are synthetic file metadata, not the full native building. Verified on connected GitHub's headless pytest for commit `72fff02649dc87cf035dea9482187b8489033670` before output collision guard, with final-head verification separately required.

- By default the direct M0–M6 research run now sets `soil_c_primary_nltha=True`: `preflight_existing_model` checks actual A/B matched record SHA256 against the canonical eight-pair Soil-C register BEFORE loading the large existing building model. Original SeismoMatch scaling-factor logs, ground-motion selection, site Vs30, spectral-period window and material testing remain separately unverified. Gorkha and Loma Prieta require the existing documented reviewer/endpoint gates.


## Input-command proof for the first complete numerical case

The runner's `OpenSees_Bidirectional_Input_Commands.json` per `XY/` or `YX/` is now included in `verify_full_duration_pair_outputs`. An independently saved `Case_Summary.json` with a correct orientation string is insufficient. The verified command file must show simultaneous DOF1+DOF2 acceleration with source component A/B for XY, B/A for YX, original source path identity, 900001/900002 UniformExcitation/path-series IDs and one source-unit conversion (`Acc(g)` → `g * 9.81 m/s²`) with `source_records_already_scaled=True` and additional scale 1.0 for registered Soil C. Its file SHA is included with the accepted history in the direct-run status. This is input-command provenance, **not** proof of the physical solver state, material calibration or original SeismoMatch processing.

Canonical numbered launch alias: `31_DIRECT_EXISTING_NLTHA.py`. This is equivalent to `tools/run_existing_nltha.py` and imports the **same** `main` function. No second NLTHA implementation is introduced.

Sources: OpenSees UniformExcitation official documentation https://opensees.github.io/OpenSeesDocumentation/user/manual/model/pattern/uniformExcitationPattern.html and NBC 105:2025 §§9.3.2.2–9.3.2.3. The 25-storey original source config has no reliable M0–M6 source-state identifier; keep `--variant-id UNVERIFIED` until independently source-attributed.

## 2026-11-25 default tolerance decision
Stage 38 now uses explicit exploratory convergence_tolerance 1e-6, or 1e-7 with --strict-tolerance. The reviewed-production route is unchanged.

## 2026-11-29 — paired completion metadata consistency

Stage 38 now requires an actual integer accepted-state count (no truncation or numeric-string coercion), finite positive nonboolean durations in both saved summary and completion gate, and equal declared full-record durations for both XY/YX orientations of the same source pair. The independent result record includes the declared duration. The existing on-disk CSV sample count, strict time ordering, finite channels, matching source fingerprints and endpoint checks remain unchanged. A local Python replay of the exact numeric-gate excerpt reproduced four invalid metadata inputs accepted by the old excerpt and rejected all four after correction; the valid 0.01 s/three-state example was unchanged. This replay does not exercise full saved-summary checks, which may already reject some malformed values, or native analysis. Added full-function synthetic file regressions for counts, booleans and differing orientation duration; CI pending. No structural assumptions or convergence settings changed.

## 2026-11-29 — full-record timing tied to source waveforms

The production Stage 38 Soil C path now obtains timing from the strict existing SeismoMatch waveform parser and register, derives the runtime duration from sample count and digitization (including only the existing reviewed one-sample Loma endpoint policy), and passes that source evidence to the independent XY/YX saved-result screen. Both cases must reach the verified duration, match the applied digitization, and preserve original waveform hashes through the end of the run. The optional standalone metadata-only verifier remains limited when no source_pair is supplied. Non-Soil-C paths are not newly source-timing-verified by this patch. Local replay of the retrieved prior numeric conditions accepted a 0.01 s example despite the registered Kobe endpoint of 40.940 s; new timing guard rejected shortened duration and inconsistent digitization, accepted matching values. This was an isolated boundary test, not a native run. Actual waveform checks and full-function regressions on synthetic temporary inputs are submitted to CI. No waveform, physical model, damping, convergence or engineering acceptance setting changed.

## 2026-11-29 — complete source-set binding

Stage 38 preflight previously hashed four of six mandatory model source files, and the engine bound only the primary model-data digest when staging. An optional override, story master or element map left in a previously used destination could survive even when absent from the selected source. Capture every required and present optional source hash via one shared helper, recheck the set after preflight reads, pass the complete fingerprint map to the existing staging function, and reject changed sets or unselected optional files before copying. Preserve exact-copy reuse when all selected bytes match; never delete or modify historical evidence. Actual local Python replay of the retrieved staging functions with temporary files: three stale-file assertion failures and ten unexpected-keyword errors before adding the binding API; all three test methods passed after (0.024 s); both versions compiled. The new production test also checks removal of an optional source and helper equality, which are pending CI. Direct preflight and engine integration reviewed by source, not locally executed. The check is not an atomic filesystem transaction or native solver verification. No material, load, support or solver changes. Other external registered source files and source mutation after staging remain separate.

## 2026-11-30 — independently verified accepted increments

Stage 38 now requires the complete numerical gate metadata written by `full_record_gate.py`: requested duration, finite/monotonic flags, initial time and minimum/maximum accepted increments. The streaming CSV reader recomputes both increment bounds, rejects any increment exceeding the configured integration or input digitization interval (with the existing committed-clock roundoff allowance), and reports the actual bounds. Valid subdivisions and final remainder steps remain permitted. Existing incomplete saved metadata cannot qualify as a fresh full-record screen. This is not a modal-period dt check, constitutive validation or native full-building solve. No physics, solver tolerances, supports, loads or source files changed. Synthetic file regressions are in `tests/test_nltha_full_duration_result_verification.py`.

## 2026-12-04 — bind completed histories to registered A/B inputs

`verify_full_duration_pair_outputs` re-derives `record_sha256` from the verified Soil C pair supplied by preflight. It shares the solver's existing digest format and compares the exact expected value to the saved XY and YX case identities. Each applied command manifest must identify the sources as already matched and use scale 1.0. The standalone verifier with no `source_pair` checks consistency among the supplied files and solver summaries.

The streamed CSV scan validates each row's width against the unique header before converting every field to a finite float. It retains the channel names for diagnostics and uses the original time, accepted-state count, increment and file-hash checks. The full and trial return statuses both require matching outcomes in XY and YX. See the [Stage 38 program guide](../../../programs/38_DIRECT_EXISTING_MODEL_NLTHA.md) for run modes and error handling.

## 2026-12-04 — matrix config handoff

`load_stage36_research_config` consumes one exact Stage 36 research JSON schema using duplicate-key and nonfinite-constant rejection; checks variant, event, pair, state, paths, time step, fixed research inputs and explicit motion-review declarations; delegates native configuration defaults to `make_research_nltha_config`. It records the exact consumed JSON SHA-256 and passes the selected case to the existing preflight/runner. The original plan is never rewritten. The full-run `null` duration maps to the direct runner's zero sentinel. The declared target workbook digest is not verified as a site/design source. The matrix CLI accepts `--matrix-config`, `--output-dir`, `--check-only` and the response export options below. Advanced solver options use the explicit source CLI. Check-only requires a separate output directory. Regression generates all 112 synthetic plans and checks actual config mapping, CLI dispatch and rejection.

## 2026-12-05 — independent applied-command evidence integrity (Module 31)

The independent saved-history verifier now requires the applied-command manifest's existing integer 3D model declaration, explicit false vertical-DOF flag, integer horizontal direction and command DOF identifiers, and non-Boolean scalar scale, unit factor and sampling interval. These are checks of the existing manifest schema written by `applied_motion_manifest`, not new physical restrictions or solver commands. Finite numeric strings remain compatible for scalar values; valid input conversion, mapping, numerical tolerance, source fingerprint, completion checks and engineering flags remain unchanged. Older incomplete or contradictory saved manifests cannot qualify as verified command evidence. Regression: `tests/test_nltha_full_duration_result_verification.py`. The local replay covered 11 JSON predicate fixtures, 3/11 baseline and 11/11 corrected; production CI and actual native execution remain separate.

## 2026-12-06 — source-bound wall openings and paired short-run verification

`--wall-openings-manifest` accepts nonempty geometry declarations bound to the selected assembled model SHA-256. Preflight checks shell occupancy and records the declaration digest. The native run rechecks the digest before reporting the mesh geometry. The declarations do not alter elements, wall constitutive inputs, or gravity and seismic weights.

The short XY/YX path now shares the saved-history verification used for whole records. It requires matching summaries, excitation manifests, finite numeric channels, recorded step sizes, the requested trial endpoint, and the verified source-record duration. Both histories carry distinct trial status even when both reach the complete trial window.

## 2026-12-07 component histories

The direct runner defaults to one source-identified representative in each available component category. Choose `--component-history all` for every eligible frame and wall panel or `off` for the legacy recorder set. The full-history gates and research material scope still apply. [Outputs and force conventions](component_response.py.md) · [Compare completed conventional/FVD/BRB lots](lot_comparison.py.md)

## Response package handoff

Selecting the transfer root for both `--model-folder` and `--output-dir` creates a fresh managed run beneath the NLTHA stage. Stage 38 checks a colocated ETABS import completion receipt against the selected assembly report before creating output or starting the solver. The managed case manifest records the worker's EDB digest when available. The preflight and status JSON carry the verified receipt and report digests. Older isolated exports retain their source-file checks. [Transfer receipt contract](../inputs/project_output_layout.py.md) · [Full Kobe command](../../../programs/38_DIRECT_EXISTING_MODEL_NLTHA.md#publish-one-run-and-its-response-package-together)

`--response-package OUTPUT.zip` checks the destination and selected source lot before the native solver starts. The conventional lot is the default. `--response-lot fvd` and `--response-lot brb` require corresponding active source brace replacements. `--study-role-review` selects all component recorders and checks the complete source role inventory. Input-only preflight is available separately through `--check-only`.

`--response-package auto` with a managed Stage 38 run uses `07_EXPORT_ZIP/NLTHA_Response.zip` beside the run's `02_RESULTS`. On a new run select the ETABS transfer root as `--output-dir`. To package existing managed results, use `--package-results RESULTS --response-package auto`. The publication checks the layout and compares the case manifest's model digest with the saved completed solver status before writing the archive. Use an explicit ZIP path for a custom destination.

`--brace-role-candidates` uses Module 33's source SHA and ordered connectivity checks for provisional role reporting. It is exclusive with `--study-role-review`. `--include-wall-base-cut` checks the source base-edge geometry and requests all component histories for a new run. The publication path reuses the same Module 33 writer for a new or saved run. The new run configuration records the requested candidate CSV digest, and publication checks the digest before handing the file to Module 33.

The CLI uses the actual solver destination returned by Stage 38 to publish with the existing Module 33 reader. The publisher independently verifies the saved XY/YX outcomes. A short run automatically uses Module 33's diagnostic scope. The local receipt `NLTHA_Response_Package.json` binds the ZIP digest to the saved solver-status digest. `--package-results RESULTS --response-package OUTPUT.zip` runs the same publication against completed saved histories without invoking OpenSees. Both paths reject an existing receipt before exporting. They stage the archive and receipt beside their final destinations, recheck the solver-status digest, and publish the receipt last. A failed receipt write leaves the destination available for retry. If final receipt publication fails, rollback checks the identity of the ZIP before removing it. The receipt and archive SHA-256 together identify a completed publication. [Module 33 package](lot_comparison.py.md#export-all-checked-response-tables)

`--verify-package-results RESULTS [--response-package ARCHIVE.zip]` uses Module 33 to check the published receipt, archive, and saved paired endpoints without starting OpenSees or writing result files. Give the archive's current location after a transfer. The reported scope distinguishes a truncated diagnostic from a full-record numerical screen. [Transferred ZIP verification](lot_comparison.py.md#verify-a-transferred-stage-38-zip)

## 2026-12-09 — Module 31 review

Software review at `72f56a485c86cc9f9623ac265c0c2a3ed273512f`. Source coverage below is tied to baseline Git blobs. The launcher and runner had complete line coverage. Dependencies are listed only for inspected ranges.

| Path | Git blob | Lines and observed role |
|---|---|---|
| `31_DIRECT_EXISTING_NLTHA.py` | `d46647664815b31e64a269de93f1c259ed8e215d` | 1–14, imports the existing CLI owner. |
| `components/nonlinear_time_history/direct_existing_model.py` | `c4dff27e946305f60151ee5d8cbaf8002c1aa3f7` | 1–1051, configuration, six-file and record preflight, native execution boundary, saved paired evidence and package publication. |
| `components/nonlinear_time_history/source_model_handoff.py` | `e7aa94a9c62f5674b3408627d7e6471bce21d52b` | 20–88, required and optional source files, fingerprint binding and isolated copy. |
| `components/nonlinear_time_history/soil_c_nltha_suite.py` | `359a4af1294974702f62e417bc888c23b24f01c4` | 259–323, ordered SHA-256 pair lookup, named review gates, sampling and runtime duration. |
| `components/nonlinear_time_history/soil_c_run_matrix.py` | `a0e6c66fa23649ca17570141dbee9c9649482641` | 153–208, distinct output and config paths, no solver call at generation, planned case identities and fixed input policy. |
| `components/nonlinear_time_history/building_exploratory.py` | `5e56ce2c82cdbed4b436383ffd562b36ae1577ae` | 770–848, 909–976, 1100–1153, 1280–1348, gravity and model signatures, structural damping, input commands, committed recording, completion and outputs. |

The saved-result check binds the ordered A/B inputs and source timing to both case identities. It requires the excitation manifest for each orientation, times increasing from zero with finite numeric channels, and matching counts and endpoint. The recorded acceleration conversion is applied once at the Path time series, with additional spectral scale 1.0. The matrix adapter fingerprints the exact plan bytes and uses the same runner. Its declared target workbook SHA does not establish actual spectral compatibility. Research gravity and damping evidence still require comparison with the NBC initial-state, model mass and design period evidence.

The tracked Kobe checkout passed the runner's actual registered waveform gate at 4,095 samples per component, 0.010 s sampling and 40.940 s per orientation. Raw Git blob bytes failed the same gate. The tracked runbook uses checkout attributes when recovering these files. Focused regressions passed with 136 tests and 185 subtests, including synthetic histories and Excel readback. The current 25-storey model, accepted full native histories, all dependency lines and all response equations were not reviewed or verified here. [Matched source checkout](../../../ground_motions/seismomatch_20261104/RUNBOOK.md#tracked-waveform-checkout) · [Native execution sheet](../../../validation/20261204_WINDOWS_NATIVE_RUN_SHEET.md)

## Lintel case identity

Use `--expect-outrigger-storey 13` for the [Storey 13 case](../../../validation/OUTRIGGER_STOREY_DATA_REGISTER.md#storey-13-lintel-case). When TBI or Naish conversion is enabled, check-only also validates the selected demand against the actual model, independently of any expected storey. The archived V156 data carry Storey 23. A previous exploratory run on a rebuilt scratch copy used the Storey 13 envelope there. It was interrupted during the first XY transient, marked incomplete and excluded from the study. Preload equilibrium and modal coverage do not correct this source mismatch. The current preflight rejects that pairing before solver startup.

## Storey 13 review

The optional two-level workbook binds its hash and active solver tags to preflight. See the Storey 13 and cap command in the Stage 38 guide. [Placement checks](../sections/fvd_placement.py.md)
