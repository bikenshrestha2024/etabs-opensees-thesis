# building_exploratory.py — Research full-building nonlinear runner

The [pinned CHS study](../../../validation/20261228_TAPER17/BraceBasis/README.md) requires the buckling option. Its material report lists the common E, G, K and product qualification status. The leg file distinguishes nominal references from design resistances.

**Python source:** [components/nonlinear_time_history/building_exploratory.py](../../../../components/nonlinear_time_history/building_exploratory.py)
**Historical review Git blob SHA:** 11d1667a2335a37ef4c33bd21c8d54aef8dd00a6
**Review status:** Source content was inspected for these specific behaviors. Physical/numerical validation not executed.

## What this file currently implements

In the [damped run](../../../validation/20261224_DAMPED_COST.md), each accepted
state owns a fresh set of global end forces shared by pier and floor cuts.
The set expires before the next trial. Energy is still evaluated last because
Rayleigh reactions replace the static reaction vector.

Copies source export to isolated_model, reads paired PEER histories, creates ULS/SLS cases and fresh XY/YX models, performs gravity preload and initial modal analysis, applies UniformExcitation, records accepted transient histories and separate failure evidence.

## Speed and step log
`main` runs one saved configuration in its own process and keeps it on the [fast cores](batch_execution.py.md). The run stores the damping of the elastic slab shells in the [faster form](damping_regions.py.md) after checking that the damping forces are the same. It writes [`Step_Performance.csv`](step_performance.py.md) with the iterations and times of every accepted step. No recorder is left out.

## Explicit assumptions and known deficiencies
Materials are explicitly research assumptions. It supports ZERO, X, Y, XY first-step diagnostics, optional Rayleigh overrides and UmfPack/SparseGeneral. A completed 0.005 s trial must be distinguished from full record; post-failure element localForce can be contaminated. Status COMPLETED_EXPLORATORY_RECORD is not accepted by the separate performance assessor as COMPLETED_FULL_RECORD.

## Required thesis engineering changes
Require identical model and record hash for each orientation; record first accepted state, dt sensitivity, solver retry changes, complete earthquake duration and finite response. Verify wall/beam/column plastic states and device outputs. Fix X-only AREA:354/482 diagnostics before M0-M6 ranking.

## Cited scientific context
R01, R02, R03, R10, R12, R13.
References are indexed in [the research source register](../../../00_RESEARCH_REFERENCES.md). Paper citations establish appropriate model context, not code validation.

## Required regression output
Unit/metadata tests, isolated material or wall benchmarks, complete solver log, model+record hashes, type-safe status, full-record duration and independent ETABS/experiment comparison. Avoid marking a case verified if any gate remains unresolved.

[Source module index](../../00_SOURCE_GUIDE_INDEX.md) · [G00–G10 acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md)

The case-summary `record_sha256` uses the shared [ground-motion identity function](seismomatch_audit.py.md). Stage 38 uses the same serialization to check the reported fingerprint against the registered Soil C inputs. The digest format and case-summary fields remain compatible with existing valid results.


## First rejected interval evidence

Each XY or YX case saves `First_Rejected_Interval.json` when the shared transient solver first rejects an attempted increment. This archive survives recovery and further rejections. The rolling `First_Step_Failure_Evidence.json` and focused wall snapshots retain their existing roles. The first archive records pre-attempt time separately from the clock and responses observed after failure. A trial that accepts all attempted steps has no first rejection archive.

## Accepted-state early failure and source provenance (2026-11-04)

During every accepted nonlinear step, `capture` validates each recorded numeric channel with `verify_numeric_accepted_row` before appending response rows. The full-duration history gate then checks timestamps, schema stability, provenance and completeness. A malformed/nonfinite row now stops a diagnostic immediately instead of being stored as a valid nonlinear result. The 0.005s X-only wall failure remains an independent native-model issue.


## 2026-11-12 numerical evidence: nonlinear modal T1 and directional Tn90

After the current gravity-preloaded **nonlinear** model is built, the exploratory runner computes 20 eigenperiods and now calls `ops.modalProperties('-return')`. It saves `Nonlinear_Initial_Modal_Audit.json` per orientation with source model SHA, every inspected period and participating-mass cumulative ratios `partiMassRatiosCumuMX` / `partiMassRatiosCumuMY`. The reported `Tn90_X_s` and `Tn90_Y_s` are each the eigenperiod of the **first mode that actually crosses 90%**, or **null** when that directional participation is not established by the inspected modes. The solver's last 20th mode is not automatically Tn90. A modalProperties error is saved as `NOT_VERIFIED`. The production `THESIS_NLTHA` intent fails closed when both directional thresholds are not demonstrated by that initial-tangent domain; exploratory diagnostics may continue with explicit warning. This does **not** replace NBC empirical/Rayleigh-period design input, independent damping calibration or dynamic model validation.

The user's 2026-11-12 full-model exploratory trial gave initial-period list beginning **2.211471682 s, 1.540590680 s, 1.023394633 s**. These are unverified *nonlinear initial-tangent eigenperiods*, not NBC 105 §5.1.1 Rayleigh period (previously 3.8985/5.5904 s), not empirical design adopted 1.98128/1.92198 s, and **not directional Tn90** absent modalProperties evidence. Native OpenSees E-SFI nonlinear simulation needs a Windows run to verify actual cumulative participation values and Rayleigh damping ratios.

The saved `TRUNCATED_DIAGNOSTIC` `0.1/45.29 s` result with 21 finite accepted steps has **physical-time completion 0.22%**, not completed NLTHA. It is useful as a finite-state solver smoke test. It does not prove realistic cyclic behavior, peak drift, residual drift or full-record convergence. Source material selection, group identity and first-step characterization are strictly separate from code design acceptance.

## Convergence settings and failure-report safety (2026-11-24)

**Evidence:** an exploratory Kobe XY run (wall draft materials, UmfPack, 5 ms) reached t = 2.386 s of 40.94 s (488 accepted rows, about 85 min) and stopped. At the deepest subdivision (0.156 ms) Newton, NewtonLineSearch, KrylovNewton and ModifiedNewton all returned -3 against the fixed `NormDispIncr` 1e-7 / 40 test, with final norms from 1.08e-7 upward. No non-finite node or element value was found, the peak storey drift was 0.16 % and wall panel strains were about 1e-6, so the model was nearly elastic. This points to a numerical convergence floor, not a physical collapse. It is an observation of one run, not a proven cause.

**New optional RunConfig keys (defaults reproduce the previous behaviour exactly):**

| Key | Default | Meaning |
|---|---|---|
| `transient_max_iterations` | 40 | Newton iteration cap, integer 1–200 |
| `final_relaxed_tolerance` | none | If set (above 1e-7, at most 1e-5), after all four algorithms fail at the **deepest** subdivision, one more Newton attempt uses this `NormDispIncr` tolerance. Every step accepted this way is counted in `relaxed_tolerance_steps`, with `relaxed_tolerance_value` and `relaxed_tolerance_first_time_s` in the solver diagnostics. |

A run that used the relaxed tolerance is still `EXPLORATORY`; report the count with the result. Validation lives in `validate_convergence_settings` (tests: `tests/test_nltha_relaxed_final_tolerance_20261124.py`).

**Failure-report fix:** `_write_failure_report` and the failure-path messages use `_safe_print`. Previously an `OSError` ("Invalid argument") from `print` while reporting replaced the real `RuntimeError` in `INCOMPLETE.json` and crashed `run`.

**Not verified:** that the relaxed tolerance clears the 2.386 s stall. That needs a rerun to and past t = 2.386 s.

## 2026-11-25 post-Claude integration follow-up
The optional final relaxed NormDispIncr tolerance remains available to exploratory runs but is rejected for explicit THESIS_NLTHA intent at configuration validation. The strict default and all physical inputs are unchanged. Exploratory status/progress messages use the existing best-effort logger so a closed Windows stdout does not by itself abort a native run. Solver, file and validation exceptions are not suppressed. Full-duration convergence remains unverified.

## 2026-11-25 default tolerance decision
Current project policy sets `convergence_tolerance: 1e-6` and `transient_max_iterations: 40` for exploratory and reviewed NLTHA. Select **Strict tolerance (1e-7)** in the GUI or pass `--strict-tolerance` to the exploratory launcher. The equivalent settings are `convergence_tolerance: 1e-7` and `final_relaxed_tolerance: null`. A blank legacy fallback uses the current default. An exploratory fallback already covered by the base tolerance is omitted. Effective values are saved in `RunConfig.json` and diagnostics. Reviewed execution requires model readiness and rejects a separate final fallback.

## 2026-11-29 — exact exploratory diagnostic element identity

Stage 38 delegates to this runner, not the reviewed-model runner's four-stage focused diagnostic. Its optional `diagnostic_suspect_tags` previously coerced all entries with `int()` after loading the model and configuring transient analysis; Python reproduction showed `[True]` became `[1]` and `[110280.9]` became `[110280]`. Validate at `_run` configuration entry using the existing `failure_evidence._focus_tags` contract, preserving an empty list, positive integer and decimal-string identities, and the existing raw 16-entry cap. The shared utility deduplicates and sorts tags. Exact prior and proposed validation excerpts were executed in Python: malformed boolean and fractional tags accepted before and rejected after; valid and empty lists retained; zero/fractional string rejected and duplicates normalized. Full-module tests submitted to CI. No native run or physical assumption changed. This does not wire the separate four-stage focused diagnostic into Stage 38 or prove a historical wall failure cause.

## 2026-11-29 — opt-in Stage 38 focused transition diagnostics

Append `--first-step-focus-tags 110280 112778` to the existing Stage 38 CLI only after verifying these tags against the current model map. The default is off, with no new native queries. This explicitly enables the shared `capture_transition`, `compare_first_step_stages` and `require_accepted_focused_step` functions in the exploratory runner. Each independently built XY/YX case owns `09_SOFTWARE_DIAGNOSTICS/NLTHA_FIRST_STEP/`; a preexisting directory is rejected to avoid mixing runs. Capture after the builder returns from its gravity preload (existing gravity stack freezes loads), after eigenanalysis, before excitation commands, and on the first accepted transient increment (not the initial time-zero CSV baseline). The final gate runs before ordinary response recording. A comparison is published after each stage so earlier evidence survives later failure. In focused mode failed-attempt evidence is not cleared by successful recovery; the existing failed-attempt path may be replaced by a later failed attempt. A failed native step or rejected clock that never invokes the accepted callback cannot produce FIRST_ACCEPTED_STEP evidence. The configuration remains exploratory, no solver/physics parameters changed, and unsupported response channels are not evidence of calibration. Local isolated argparse reproduction (existing declarations) rejected the new option with exit 2 before, accepted exact tag inputs after, and default stayed off. Full CLI, configuration and existing shared diagnostic tests are submitted to CI; full native execution and four-stage sequencing are not dynamically verified locally. No original source files were uploaded.

The registered Soil C branch verifies the A/B registry identity before loading arrays, then passes each registered digest to the shared reader. The reader hashes the exact bytes it parses. The input audit checks that the current paths still match these digests. The isolated model handoff owns all optional source copies and the recorded model fingerprint comes from that staged snapshot.

## 2026-12-05 — recovered history numerical integrity (Module 27)

Before copying a saved orientation history or generating recovery plots and summary, reuse `verify_numeric_accepted_row` from the existing full-record gate to reject nonfinite values in every parsed numeric channel (including non-roof channels), not only `time_s`. Empty histories and non-increasing timestamps remain rejected. Valid finite response values, CSV input, postprocessing outputs and diagnostic status are unchanged. The recovery directory may already have been created, and earlier valid orientations may have been recovered before a later invalid one; this is not transactional multi-orientation publication. No solver, time-step, load, material or acceptance policy change. Regression: `tests/verify_v168_diagnostics.py`.

## 2026-12-08 — source-only recovery publication

`recover_saved_report(source, project=export)` publishes a fresh `SAVED_TRIAL_RECOVERY` diagnostics case. The saved configuration supplies the orientation list, requested trial duration, and tracked member. The isolated model supplies the roof storey, and the scope comes from the saved assumptions. Recovery hashes the three input JSON files and each byte-preserved CSV copy. Every configured orientation with a saved CSV is staged and checked for a unique header, finite rectangular rows and a nonnegative, strictly increasing clock. A missing orientation is listed in the bundle summary. A malformed history or plot failure prevents publication of the summary and marks the manifested case `FAILED`. The relative result folders are described in the [Module 27 guide](../../../programs/15_BUILDING_NONLINEAR_TRIAL.md#recover-a-saved-trial).

The positional `recover_saved_report(source, output_dir)` call retains the flat output filenames and requires a new directory. Both paths publish the summary after the case results and plots. Recovery verifies saved data and measures the reported trial extent under the `PREFLIGHT_ONLY_NO_SOLVER_RUN` manifest status. The historical V140 archive describes the original reporting interruption and the limits of its evidence. [V140 archive](../../../../Recovered_1s_Trial_V140/README.md)

## 2026-12-08 — final frame-action publication

The exploratory runner packages the final local frame actions, recorder index and case summary in the existing orientation directory. It verifies the native clock against the last accepted history sample and checks each twelve-component force vector for finite values. The CSV retains the native order of N, Vy, Vz, T, My and Mz for ends I and J. The case summary records availability for the requested frame tags, and its response-artifact digests include the CSV when present. The runner stages all three files before publishing them in that order. The run summary is written atomically after the orientation summaries and quality report. [Module 27 outputs](../../../programs/15_BUILDING_NONLINEAR_TRIAL.md#review-a-finished-trial)

The accepted-step callback can stream [source-identified component histories](component_response.py.md) without changing the transient solver settings. The recorder uses the same committed time as the existing floor response. The direct runner enables representative capture and can capture all frame/wall tags by request.
## Kobe convergence comparison

Set `recovery_strategy` to `SMART_ANALYZE` for a fixed-criterion recovery trial. Keep `final_relaxed_tolerance` null. Use `convergence_tolerance: 1e-6` to match the saved Kobe XY trial. The existing stricter displacement setting is `1e-7`. Use fresh output directories and the same builder hash, motion pair, 0.005 s requested step, solver, damping and model settings. A trial ending at 2.605 s brackets the reported stall. Its status describes a shortened exploratory history.

For a separate trial, add `diagnostic_energy_incr_tolerance: 0.0005` and retain the other settings, including the iteration limit. The runner records `active_convergence_test` and `active_convergence_tolerance` in `RunConfig.json` and the actual criterion in the summary and first-rejection report. The numerical value in this trial is interpreted in the active model system. OpenSees `EnergyIncr` checks an algebraic work increment, whose usually work-like units and magnitude depend on the integrator and constraints. `NormDispIncr` checks the solution-increment norm. They have no universal conversion or accuracy ordering. The suggested number also appears in Yadav and Shrestha's example input under a different model and unit basis. [OpenSees EnergyIncr](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/test/NormEnergyIncr.html) · [OpenSees NormDispIncr](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/test/NormDispIncr.html) · [Yadav and Shrestha example](https://github.com/nirajkyadav/Framework_for_Seismic_Assessment_of_RC_Buildings/blob/main/Final_Codes/NBC_105_2020/NBC_105_2020_parallel_runs.py#L1014-L1021)

Compare elapsed solver time at the same accepted analysis time, failed attempts, bisections, peak drifts, base shears and absolute floor accelerations. Use the native response histories and record whether the accepted time reaches the planned endpoint. An energy-based trial requires a short requested duration before the record end. This trial provides no basis for production approvals.

For a matched looser displacement-norm trial, keep the original 1e-6 base setting in the configuration and set diagnostic_norm_disp_incr_tolerance to 1e-5. The solver uses 1e-5 for each attempt and the run captures it as active_convergence_tolerance. This requires an explicit trial duration and excludes thesis intent, an EnergyIncr override, and a separate final fallback. Use common accepted time points and compare displacements, forces and accelerations. Faster acceptance alone is insufficient to adopt a new tolerance.

In an isolated OpenSeesPy 3.8.0 bilinear oscillator, all profiles completed the same 160 increments of 0.005 s. The fixed-displacement profiles at `1e-6` and `1e-7` produced identical peak displacement and acceleration for the selected pulse. At `EnergyIncr 5e-4`, peak displacement changed from 0.026669 m to 0.026662 m, and the largest difference over the accepted history was 6.74 × 10⁻⁶ m. This isolated test verifies native command dispatch and comparative reporting. It does not establish building-level response equivalence.

## Taylor scenarios and model review

Recheck staged devices before building and check the live solver links after gravity. Save the conditional wall and header audit and per-orientation damper demand comparisons independently of the full-record verdict. See the [workflow](../nonlinear_time_history/taylor_case.py.md).

## Kobe XY W42 trial

In a fresh copy of the exploratory full-wall replay configuration, select the same paired records, source model, gravity, support case and material assignment. Use a separate empty output directory per run. Merge the following keys for the half-step trial. Run `python tools/run_nltha_headless.py run Replay_Config.json` from the repository root.

```json
{
  "diagnostic_w42": true,
  "orientations": ["XY"],
  "diagnostic_excitation": "XY",
  "nonlinear_walls": true,
  "component_history": "off",
  "gravity_system": "UmfPack",
  "transient_system": "UmfPack",
  "dt_s": 0.005,
  "duration_s": 2.605,
  "transient_max_iterations": 40,
  "max_subdivision_depth": 5,
  "recovery_strategy": "LINE_SEARCH_ON_SUBDIVISION",
  "convergence_tolerance": 1e-6,
  "final_relaxed_tolerance": null,
  "diagnostic_refine_from_s": 2.50,
  "diagnostic_refine_divisions": 2
}
```

- Remove both refinement keys to replay the coarse control. Use 4 divisions for the quarter-step sensitivity. These options require a bounded research run.
- For the looser comparison only, add `"diagnostic_norm_disp_incr_tolerance": 1e-5`. With refinement, this sets the **base** tolerance. [The stepper](runner_and_gui.py.md) tightens it on each reduced step, including cutbacks. Read the actual step and test from the history.
- Review `W42_Elements.json`, `NLTHA_Resolved_Integration_Step.json`, `Building_Nonlinear_history.csv`, `W42_Kinematics.json` and the case summary. Storey acceleration is relative under [UniformExcitation](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/pattern/uniformExcitationPattern.html). The absolute recorder adds simultaneous applied ground acceleration. Cross-check both horizontal axes at each accepted time against the velocity and displacement identities. Mixed solver RHS norms are diagnostics only.
- Compare common physical times. Include extrema from unmatched substeps separately. A retry calls for an independent replay from gravity with a smaller step before the first failed interval. Kinematic consistency alone cannot qualify a response.

[W42 case assumptions and observations](coupling_beam_probe.py.md)

### Replaying the first rejected interval

Set `diagnostic_line_search_from_s` only with W42 and `LINE_SEARCH_ON_SUBDIVISION`. At the first nominal step starting at or after this time, the runner tries [NewtonLineSearch](https://opensees.github.io/OpenSeesDocumentation/user/manual/analysis/algorithm/NewtonLineSearch.html) first. Retries keep the same test. The stepper does not split the mesh of time points at this switch. The case diagnostics record the actual start in `w42_line_search_started_s`.

For the fixed 5 ms Kobe control, remove both refinement keys and set this switch to 2.565 s. For the 1.25 ms control, retain 4 divisions from 2.50 s and switch at 2.590 s. These switch times come from the first rejected intervals in the original W42 tests. They are case-specific diagnostic settings. Run each replay in a fresh domain from gravity, with the full input prefix, never from a failed native state.

## Supplemental outrigger FVDs

`supplemental_fvd` takes the device list and host policy from the [damped-outrigger runner](damped_outrigger.py.md). The links are added before gravity, recorded with the other active devices and excluded from Rayleigh damping. It needs `expected_model_sha256` and is refused for `THESIS_NLTHA`. `Supplemental_FVD_Installation.json` lists the links and the removed host elements.

## Wall and coupling-beam recorders

`wall_coupling_checks` starts the peak recorders of [the wall and coupling-beam checks](wall_coupling_checks.py.md) after the model is built.

`full_recorders` starts the [full recorder set](full_recorders.py.md) after gravity. `beam_core_confinement` selects the beam core option of [the material module](research_building_materials.py.md). Both are off by default.

With `full_recorders` the damper and energy tables are written during the run, and [member states](member_states.py.md) takes stock of the nonlinear members before the first step. `all_members_nonlinear` stops the run when a member is elastic or unconfined. `member_histories` saves [the response of every member](member_histories.py.md). When a run ends or fails, each recorder is closed on its own, so one file that cannot be written does not cost the others.

## Rejected steps in models with FVDs

After a rejected step OpenSees returns to the last accepted state with a zero time increment. Each `ViscousDamper` then divides by zero and reports NaN until the next positive step. Its accepted history is intact. When FVDs are present, the runner now passes their tags and a rebuild step to [the stepper](runner_and_gui.py.md). The analysis objects are rebuilt and the step is tried again. The run still stops if any other element or joint is not finite, or if a damper force is not finite after the next accepted step.

## Wall concrete

Runs with nonlinear walls first call [the ConcreteCM correction](concretecm_correction.py.md). `concretecm_correction` is `REQUIRED` by default. `OFF` repeats older runs with the original concrete. The evidence is saved as `wall_concrete_library`.

## Beams and material states

`beam_axial_stiffness_ratio` in the run settings selects [the axial release of the beams](../model/beam_axial_release.py.md). The nonlinear member inventory counts the released beams and stops the run when the model differs from the setting. At the end of a run with member histories, [material states](material_states.py.md) writes when each beam, column and wall passed each limit of its cover, core and steel.

`record_start_s` begins the ground motion at a later second of both components. It needs `duration_s`. The completion gate still compares with the whole record, so such a run stays a truncated trial. The saved OpenSeesPy script holds the same piece. See [peak window](peak_window.py.md).

## Controlled comparison

The damped runner assigns a fresh Control path per output folder. Only pause between accepted intervals. Keep partial output separate from verified full-duration records.

### Frame material identity

For a selected reinforcement file the runner verifies the installed design hash, frame count, core laws and bar yield stress before stepping. The result label lists the actual frame core materials and bar grade. Profiles using the original templates retain their previous labels. The label does not establish capacity or calibration.
