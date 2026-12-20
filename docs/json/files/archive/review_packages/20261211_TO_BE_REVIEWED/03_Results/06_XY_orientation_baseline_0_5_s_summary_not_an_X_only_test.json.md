# archive/review_packages/20261211_TO_BE_REVIEWED/03_Results/06_XY_orientation_baseline_0_5_s_summary_not_an_X_only_test.json

**Source:** [archive/review_packages/20261211_TO_BE_REVIEWED/03_Results/06_XY_orientation_baseline_0_5_s_summary_not_an_X_only_test.json](../../../../../../../archive/review_packages/20261211_TO_BE_REVIEWED/03_Results/06_XY_orientation_baseline_0_5_s_summary_not_an_X_only_test.json)
**Classification:** RUN_RESULT_OR_REPORT
**SHA-256 (source bytes):** 3c355f9c9d6b1798c4e579482c1bdd7d29fb3105756dac73599855c0e71d7d27
**Size:** 11273 bytes
**Root JSON type:** object
**Content inspection:** Directly parsed from checkout; value units and validation status are NOT inferred.

## Fields actually present

| JSON path | Observed type |
|---|---|
| $.cases | array |
| $.cases[] | object |
| $.cases[].completion_gate | object |
| $.cases[].completion_gate.accepted_channels_finite | boolean |
| $.cases[].completion_gate.accepted_states | integer |
| $.cases[].completion_gate.achieved_time_s | number |
| $.cases[].completion_gate.device_qualification_verified | boolean |
| $.cases[].completion_gate.experimental_materials_validated | boolean |
| $.cases[].completion_gate.first_time_s | number |
| $.cases[].completion_gate.full_record_completed | boolean |
| $.cases[].completion_gate.full_record_duration_s | number |
| $.cases[].completion_gate.max_accepted_step_s | number |
| $.cases[].completion_gate.min_accepted_step_s | number |
| $.cases[].completion_gate.model_verification_complete | boolean |
| $.cases[].completion_gate.requested_duration_s | number |
| $.cases[].completion_gate.status | str |
| $.cases[].completion_gate.time_monotonic | boolean |
| $.cases[].component_history_mode | str |
| $.cases[].diagnostic_excitation | str |
| $.cases[].diagnostic_mass_damping | boolean |
| $.cases[].diagnostic_zero_damping | boolean |
| $.cases[].diagnostics | object |
| $.cases[].diagnostics.accepted_steps | integer |
| $.cases[].diagnostics.algorithm_Newton | integer |
| $.cases[].diagnostics.attempts | integer |
| $.cases[].diagnostics.convergence_max_iterations | integer |
| $.cases[].diagnostics.convergence_tolerance | number |
| $.cases[].diagnostics.early_algorithm_fallback | boolean |
| $.cases[].diagnostics.efficient_recovery | boolean |
| $.cases[].diagnostics.element_map_path | str |
| $.cases[].diagnostics.evidence_output_path | str |
| $.cases[].diagnostics.final_relaxed_tolerance | null |
| $.cases[].diagnostics.first_accepted_step | object |
| $.cases[].diagnostics.first_accepted_step.accepted_dt_s | number |
| $.cases[].diagnostics.first_accepted_step.algorithm | str |
| $.cases[].diagnostics.first_accepted_step.convergence_tolerance | number |
| $.cases[].diagnostics.first_accepted_step.end_time_s | number |
| $.cases[].diagnostics.first_accepted_step.previous_failed_attempts | integer |
| $.cases[].diagnostics.first_accepted_step.relaxed_tolerance | boolean |
| $.cases[].diagnostics.first_accepted_step.requested_dt_s | number |
| $.cases[].diagnostics.first_accepted_step.start_time_s | number |
| $.cases[].diagnostics.first_accepted_step.status | str |
| $.cases[].diagnostics.first_accepted_step.subdivision_depth | integer |
| $.cases[].diagnostics.first_rejection_output_path | str |
| $.cases[].diagnostics.last_accepted_time_s | number |
| $.cases[].diagnostics.max_convergence_iterations | integer |
| $.cases[].diagnostics.max_subdivision_depth | integer |
| $.cases[].diagnostics.minimum_accepted_dt_s | number |
| $.cases[].diagnostics.preserve_first_step_failure_evidence | boolean |
| $.cases[].diagnostics.recovery_strategy | str |
| $.cases[].diagnostics.relaxed_tolerance_first_time_s | number |
| $.cases[].diagnostics.relaxed_tolerance_steps | integer |
| $.cases[].diagnostics.relaxed_tolerance_value | number |
| $.cases[].diagnostics.report_recovery | boolean |
| $.cases[].diagnostics.suspect_tags | null |
| $.cases[].elapsed_s | number |
| $.cases[].energy_balance_status | str |
| $.cases[].final_frame_actions | object |
| $.cases[].final_frame_actions.recorded_frame_count | integer |
| $.cases[].final_frame_actions.time_s | number |
| $.cases[].final_frame_actions.unavailable_frame_tags | array |
| $.cases[].final_frame_actions.unavailable_frame_tags[] | integer |
| $.cases[].frame_model | str |
| $.cases[].full_record_duration_s | number |
| $.cases[].gravity_system | str |
| $.cases[].inherent_damping_ratio | number |
| $.cases[].initial_damping_ratios | array |
| $.cases[].initial_damping_ratios[] | number |
| $.cases[].limit_state | str |
| $.cases[].material_overrides | object |
| $.cases[].material_overrides.brace.b | number |
| $.cases[].material_overrides.brace.fy_mpa | number |
| $.cases[].max_floor_edge_drift_X | number |
| $.cases[].max_floor_edge_drift_Y | number |
| $.cases[].max_story_drift_X | number |
| $.cases[].max_story_drift_Y | number |
| $.cases[].model_sha256 | str |
| $.cases[].orientation | str |
| $.cases[].pair_id | str |
| $.cases[].peak_base_shear_X_kN | number |
| $.cases[].peak_base_shear_Y_kN | number |
| $.cases[].peak_floor_relative_accel_X_m_s2 | number |
| $.cases[].peak_floor_relative_accel_Y_m_s2 | number |
| $.cases[].peak_roof_UX_m | number |
| $.cases[].peak_roof_UY_m | number |
| $.cases[].peak_roof_torsion_rad | number |
| $.cases[].periods_inspected_s | array |
| $.cases[].periods_inspected_s[] | number |
| $.cases[].physical_time_s | number |
| $.cases[].rayleigh_alphaM | number |
| $.cases[].rayleigh_betaKcomm | number |
| $.cases[].rayleigh_scope | str |
| $.cases[].record_sha256 | str |
| $.cases[].residual_roof_UX_m | null |
| $.cases[].residual_roof_UY_m | null |
| $.cases[].response_artifacts_sha256 | object |
| $.cases[].response_artifacts_sha256.Concurrent_Final_Frame_Actions.csv | str |
| $.cases[].scope | str |
| $.cases[].status | str |
| $.cases[].terminal_roof_UX_m | number |
| $.cases[].terminal_roof_UY_m | number |
| $.cases[].transient_system | str |
| $.cases[].variant_id | str |
| $.cases[].wall_model | str |
| $.elapsed_s | number |
| $.scope | str |

## Interpretation and provenance

- Source of truth: the original JSON file at the path above. This generated reference never changes original data.
- This is an OBSERVED FIELD INVENTORY, not a formal JSON Schema or proof every nested record has identical keys.
- Original units, code edition, specimen/ETABS source, record ID, solver version and experimental status must be checked within the source file or linked manifest.
- A value without documented units/source must be classified UNVERIFIED, not automatically assumed kN-m-s.
- For historical outputs do not use to populate current run configuration or calibrated material parameters.
- Material/source specimens are not project-approved RC bar schedules or manufacturer-qualified dampers.
- External data may be private. This script runs offline and does not upload file contents.

## Validation requirements

- Confirm valid UTF-8 JSON and expected field/type/units against the producing program.
- Verify hashes, compare input and output manifests, and preserve experiment/case identity.
- For nonlinear runs check G00–G10 acceptance gates and explicit failure/incomplete statuses.

[All JSON files](../../../../../00_ALL_JSON_FILES.md) · [Research citations](../../../../../../00_RESEARCH_REFERENCES.md)
