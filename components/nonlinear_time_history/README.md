# Nonlinear time-history analysis and M0–M6 investigations

**Active owner:** `components/nonlinear_time_history/` · **Current Python modules:** 80 · **Status:** module navigation only. Engineering acceptance requires independent evidence.

## Responsibilities and interfaces

**Inputs and authority:** Verified gravity state, nonlinear constitutive models, damping and native motion records.

**Cross-module contracts:** NLTHA responses, convergence diagnostics, device and energy evidence.

**Output ownership:** 07_NONLINEAR_TIME_HISTORY; first-step X-wall and full-duration acceptance remain open.

All modules follow [the active integration and latest-source policy](../../docs/architecture/ACTIVE_MODULE_INTEGRATION_AUDIT_20261122.md) and [the uniform output structure](../../docs/architecture/UNIFORM_OUTPUT_STRUCTURE_20261122.md). Source EDB and workbook identity require actual SHA-256 verification; source file names, modification times and passing syntax tests never establish structural equivalence. Historical V134 module indexes are compatibility history, not an authoritative current file inventory.

## Current Python source files

- [batch_execution.py](batch_execution.py)
- [composite_shear.py](composite_shear.py) recovers signed RC and embedded plate forces from existing P36 window histories.
- [damped_outrigger.py](damped_outrigger.py)
- [depth650_cache.py](depth650_cache.py)
- [depth650_sections.py](depth650_sections.py)
- [pardiso_system.py](pardiso_system.py)
- [concretecm_correction.py](concretecm_correction.py) corrects two errors in the OpenSees wall concrete before each run.
- [peak_window.py](peak_window.py)
- [record_demands.py](record_demands.py)
- [bar_pack.py](bar_pack.py) gives a verified bar pack the beam and column rows of a bar design.
- [joint_shear.py](joint_shear.py) checks the shear of the beam-column joints with the saved forces of a run.
- [run_page.py](run_page.py) writes the published page of one finished run.
- [set_report.py](set_report.py) puts all layouts of one earthquake side by side, with gravity, ESM, MRSM and NLTHA.
- [wall_coupling_checks.py](wall_coupling_checks.py)
- [aci_wall_shear.py](aci_wall_shear.py) checks the wall shear of nonlinear runs by ACI 318-25 Appendix A in SI units.
- [wall_steel_plates.py](wall_steel_plates.py) puts steel plates into the concrete walls, in the elastic and the nonlinear model, and checks them.
- [full_recorders.py](full_recorders.py)
- [member_histories.py](member_histories.py) saves the response of every member for hysteresis loops.
- [member_loops.py](member_loops.py) · [Guide](../../docs/source/components/nonlinear_time_history/member_loops.py.md) reads the recorded loop of one member of a finished run.
- [damper_response.py](damper_response.py) · [Guide](../../docs/source/components/nonlinear_time_history/damper_response.py.md) gives force, stroke, speed and energy of the dampers of one finished run, and their loops.
- [layout_effects.py](layout_effects.py) · [Guide](../../docs/source/components/nonlinear_time_history/layout_effects.py.md) gives the change by outrigger, belt, cap and dampers from finished runs with the same earthquake, seconds and bars.
- [member_states.py](member_states.py) checks that every member is nonlinear and confined, and lists what yielded.
- [material_states.py](material_states.py) follows cover, confined core and bars from elastic to crushed.
- [run_report.py](run_report.py) writes the Excel and Word report with [report_tables.py](report_tables.py) and [report_figures.py](report_figures.py).
- [result_book.py](result_book.py)
- [buckling_braces.py](buckling_braces.py)
- [rejected_steps.py](rejected_steps.py)
- [step_performance.py](step_performance.py)
- [active_timing.py](active_timing.py)
- [run_health.py](run_health.py)
- [designed_reinforcement.py](designed_reinforcement.py)
- [building_exploratory.py](building_exploratory.py)
- [component_response.py](component_response.py)
- [damped_nltha_input_register.py](damped_nltha_input_register.py)
- [direct_existing_model.py](direct_existing_model.py)
- [damping_regions.py](damping_regions.py)
- [device_recording.py](device_recording.py)
- [member_energy.py](member_energy.py) — Work of each member and member kind.
- [energy_balance.py](energy_balance.py)
- [equilibrated_sparse.py](equilibrated_sparse.py) provides an opt-in tangent solver.
- [failure_evidence.py](failure_evidence.py)
- [first_step_transition.py](first_step_transition.py)
- [full_record_gate.py](full_record_gate.py)
- [headless_run_tab.py](headless_run_tab.py)
- [ground_acceleration.py](ground_acceleration.py)
- [literature_demo.py](literature_demo.py)
- [literature_materials.py](literature_materials.py)
- [lot_comparison.py](lot_comparison.py)
- [material_draft.py](material_draft.py)
- [wall_material_review.py](wall_material_review.py) reconciles saved draft and run material values against the printed source register.
- [material_source_sets.py](material_source_sets.py)
- [source_purity.py](source_purity.py)
- [nbc105_2025_audit.py](nbc105_2025_audit.py)
- [nbc105_horizontal_input.py](nbc105_horizontal_input.py)
- [one_storey_wall_probe.py](one_storey_wall_probe.py)
- [coupling_beam_probe.py](coupling_beam_probe.py)
- [coupled_wall_history.py](coupled_wall_history.py)
- [core_wall_history.py](core_wall_history.py)
- [outrigger_rom.py](outrigger_rom.py)
- [pilot_recording.py](pilot_recording.py) records synchronized FVD, storey, connection and support demands.
- [paper_specimen_sources.py](paper_specimen_sources.py)
- [reduced_fvd_reference.py](reduced_fvd_reference.py) — coupled Ritz/Maxwell research reference; not a production NLTHA path.
- [pilot_control.py](pilot_control.py)
- [replay_prefix.py](replay_prefix.py)
- [research_building_materials.py](research_building_materials.py)
- [runner_and_gui.py](runner_and_gui.py)
- [seismomatch_audit.py](seismomatch_audit.py)
- [soil_c_nltha_suite.py](soil_c_nltha_suite.py)
- [soil_c_physics_preflight.py](soil_c_physics_preflight.py)
- [soil_c_run_matrix.py](soil_c_run_matrix.py)
- [source_model_handoff.py](source_model_handoff.py)
- [taylor_native_research.py](taylor_native_research.py)
- [taylor_uls_pilot.py](taylor_uls_pilot.py)
- [steel02_carreno_reference.py](steel02_carreno_reference.py)
- [thesis_quality.py](thesis_quality.py)
- [variant_comparison.py](variant_comparison.py)
- [wall_boundary_mapping.py](wall_boundary_mapping.py) — explicit source-bound wall macro-fiber regions (research only)
- [wall_diagnostics.py](wall_diagnostics.py)
- [wall_topology.py](wall_topology.py)
- [window_study.py](window_study.py)
- [member_windows.py](member_windows.py)
- [member_windows_report.py](member_windows_report.py)
- [taylor_case.py](taylor_case.py)

> This list reflects the current checked-in Python files. Do not delete, rename or relocate an active module until its importers, GUI callbacks, saved-case readers and native regression evidence have been verified together. Source-specific guides are under `docs/source/components/nonlinear_time_history/` where available.


## Direct full-model NLTHA from saved OpenSees export

The [numbered launcher 31](../../31_DIRECT_EXISTING_NLTHA.py) delegates to [tools/run_existing_nltha.py](../../tools/run_existing_nltha.py). The CLI selects an existing exported model and actual matched A/B records, routes XY/YX to [direct_existing_model.py](direct_existing_model.py) and the shared [building_exploratory.py](building_exploratory.py) solver, stages topology and writes literature-section provenance through [source_model_handoff.py](source_model_handoff.py). Apply the read-first engineering contract and verify project rebar, FSAM walls, P-Delta and M0–M6 completion independently. See the [full existing-model NLTHA workflow](../../docs/programs/38_DIRECT_EXISTING_MODEL_NLTHA.md).

Review the [component outputs](../../docs/source/components/nonlinear_time_history/component_response.py.md) and [three-lot comparison](../../docs/source/components/nonlinear_time_history/lot_comparison.py.md) for completed conventional, FVD and BRB runs.
