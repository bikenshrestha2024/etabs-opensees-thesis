# NBC 105:2025 reference rules (Clauses 1–10, Annex A/B)

**Active owner:** `components/nbc105/` · **Python files including the package initializer:** 97 · **Status:** module navigation only; engineering acceptance requires independent evidence.

## Responsibilities and interfaces

**Inputs and authority:** Current officially adopted standard and verified project geometry/material/soil/state inputs.

**Cross-module contracts:** Reference-only calculations and clause/annex coverage evidence; not signed building approval.

**Output ownership:** 09_SOFTWARE_DIAGNOSTICS for compliance evidence; consumes verified SOURCE_INPUTS.

All modules follow [the active integration and latest-source policy](../../docs/architecture/ACTIVE_MODULE_INTEGRATION_AUDIT_20261122.md) and [the uniform output structure](../../docs/architecture/UNIFORM_OUTPUT_STRUCTURE_20261122.md). Source EDB and workbook identity require actual SHA-256 verification; source file names, modification times and passing syntax tests never establish structural equivalence. Historical V134 module indexes are compatibility history, not an authoritative current file inventory.

## Current Python source files

- [__init__.py](__init__.py)
- [__main__.py](__main__.py)
- [acceptance.py](acceptance.py)
- [anchored_detail.py](anchored_detail.py)
- [anchored_review.py](anchored_review.py)
- [p25_boundary_diagonals.py](p25_boundary_diagonals.py) · [Guide](../../docs/source/components/nbc105/p25_boundary_diagonals.py.md) · Coupling beam diagonals with a changed rise.
- [p25_boundary_review.py](p25_boundary_review.py) · [Guide](../../docs/source/components/nbc105/p25_boundary_review.py.md) · Review tables of the embedded steel trial.
- [p25_boundary_run.py](p25_boundary_run.py) · [Guide](../../docs/source/components/nbc105/p25_boundary_run.py.md) · Analyses of the embedded steel trial.
- [p25_joints.py](p25_joints.py) · [Guide](../../docs/source/components/nbc105/p25_joints.py.md) · Joints of the embedded steel trial.
- [p25_restraint.py](p25_restraint.py) · [Guide](../../docs/source/components/nbc105/p25_restraint.py.md) · Restraint of the plate edges.
- [p25_ribs.py](p25_ribs.py) · [Guide](../../docs/source/components/nbc105/p25_ribs.py.md) · Ribs of the brace tube with the design forces.
- [p25_slip.py](p25_slip.py) · [Guide](../../docs/source/components/nbc105/p25_slip.py.md) · Shear transfer coupon.
- [p28_beam_verify.py](p28_beam_verify.py) · [Guide](../../docs/source/components/nbc105/p28_beam_verify.py.md) · Beam bars and columns with one bar per tie.
- [p28_brace_path.py](p28_brace_path.py) · [Guide](../../docs/source/components/nbc105/p28_brace_path.py.md) · Other brace sections and collectors at the saved forces.
- [p28_channels.py](p28_channels.py) · [Guide](../../docs/source/components/nbc105/p28_channels.py.md) · Index of the recorded channels.
- [p28_connectors.py](p28_connectors.py) · [Guide](../../docs/source/components/nbc105/p28_connectors.py.md) · Studs between the 28 mm plate and the concrete.
- [p28_detail_report.py](p28_detail_report.py) · [Guide](../../docs/source/components/nbc105/p28_detail_report.py.md) · Report of the detail checks.
- [p28_detailing.py](p28_detailing.py) · [Guide](../../docs/source/components/nbc105/p28_detailing.py.md) · Bar and hoop schedules of all members.
- [p28_forces.py](p28_forces.py) · [Guide](../../docs/source/components/nbc105/p28_forces.py.md) · Member forces of the stiffness trials at the same cuts.
- [p28_history.py](p28_history.py) · [Guide](../../docs/source/components/nbc105/p28_history.py.md) · Finished earthquake runs, read only.
- [p28_interaction.py](p28_interaction.py) · [Guide](../../docs/source/components/nbc105/p28_interaction.py.md) · Stiffness trials for braces and plates.
- [p28_joint.py](p28_joint.py) · [Guide](../../docs/source/components/nbc105/p28_joint.py.md) · Joint study, running order and start.
- [p28_joint_audit.py](p28_joint_audit.py) · [Guide](../../docs/source/components/nbc105/p28_joint_audit.py.md) · Checks of the direct solutions of the joint study.
- [p28_joint_bars.py](p28_joint_bars.py) · [Guide](../../docs/source/components/nbc105/p28_joint_bars.py.md) · Proposed beam bars of the joint study.
- [p28_joint_report.py](p28_joint_report.py) · [Guide](../../docs/source/components/nbc105/p28_joint_report.py.md) · Report of the joint study.
- [p28_leg.py](p28_leg.py) · [Guide](../../docs/source/components/nbc105/p28_leg.py.md) · Rib options, ends and welds of the braces.
- [p28_move.py](p28_move.py) · [Guide](../../docs/source/components/nbc105/p28_move.py.md) · Run isolated P28 trials with CHS braces and deeper beams.
- [p28_move_members.py](p28_move_members.py) · [Guide](../../docs/source/components/nbc105/p28_move_members.py.md) · Check trial member forces and revised reinforcement.
- [p28_move_report.py](p28_move_report.py) · [Guide](../../docs/source/components/nbc105/p28_move_report.py.md) · Verify M0–M6 reactions and publish transfer-floor trials.
- [p28_r84_review.py](p28_r84_review.py) · [Guide](../../docs/source/components/nbc105/p28_r84_review.py.md) · Compare R84 linear results and saved earthquake windows.
- [p28_collector_trial.py](p28_collector_trial.py) · [Guide](../../docs/source/components/nbc105/p28_collector_trial.py.md) · Check steel plate key and diagonal cage options.
- [p28_linear.py](p28_linear.py) · [Guide](../../docs/source/components/nbc105/p28_linear.py.md) · Member checks with the 28 mm plate.
- [p28_pipeline.py](p28_pipeline.py) · [Guide](../../docs/source/components/nbc105/p28_pipeline.py.md) · Starts the linear study from the GUI and both Studios.
- [p28_plate_path.py](p28_plate_path.py) · [Guide](../../docs/source/components/nbc105/p28_plate_path.py.md) · Transfer at the plate edges and anchors.
- [p28_recorders.py](p28_recorders.py) · [Guide](../../docs/source/components/nbc105/p28_recorders.py.md) · Recorder inventory of the static solves.
- [p28_review.py](p28_review.py) · [Guide](../../docs/source/components/nbc105/p28_review.py.md) · Whole-building review with an offline page.
- [p28_run_index.py](p28_run_index.py) · [Guide](../../docs/source/components/nbc105/p28_run_index.py.md) · Inventory of the saved earthquake runs.
- [p28_transfer.py](p28_transfer.py) · [Guide](../../docs/source/components/nbc105/p28_transfer.py.md) · Force transfer between plate and concrete.
- [p28_window_check.py](p28_window_check.py) · [Guide](../../docs/source/components/nbc105/p28_window_check.py.md) · Shear with torsion and whole piers in saved runs.
- [r90_checks.py](r90_checks.py) — Replay of the diagonal bars of the ribbed-brace study, with separate Annex B and IS shear comparisons.
- [r90_columns.py](r90_columns.py)
- [annex_a_rc_detailing.py](annex_a_rc_detailing.py)
- [annex_b_steel_detailing.py](annex_b_steel_detailing.py)
- [clause_01_scope_definitions.py](clause_01_scope_definitions.py)
- [clause_02_general_principles.py](clause_02_general_principles.py)
- [clause_03_scope_of_analysis.py](clause_03_scope_of_analysis.py)
- [clause_04_seismic_hazard.py](clause_04_seismic_hazard.py)
- [clause_05_dynamic_characteristics.py](clause_05_dynamic_characteristics.py)
- [clause_06_equivalent_static.py](clause_06_equivalent_static.py)
- [clause_07_modal_response_spectrum.py](clause_07_modal_response_spectrum.py)
- [clause_08_elastic_time_history.py](clause_08_elastic_time_history.py)
- [clause_09_nonlinear_analysis.py](clause_09_nonlinear_analysis.py)
- [clause_10_parts_and_components.py](clause_10_parts_and_components.py)
- [compliance_coverage.py](compliance_coverage.py)
- [coverage_view.py](coverage_view.py)
- [stage_checks.py](stage_checks.py)
- [constants.py](constants.py)
- [normative_register.py](normative_register.py)
- [clause_07_missing_mass.py](clause_07_missing_mass.py)
- [linear_combination_schedule.py](linear_combination_schedule.py)
- [linear_foundation_combinations.py](linear_foundation_combinations.py)
- [annex_c_zoning.py](annex_c_zoning.py)
- [dispatch.py](dispatch.py)
- [project_prefill.py](project_prefill.py)
- [project_site.py](project_site.py)

> This list reflects the current checked-in Python files. Do not delete, rename or relocate an active module until its importers, GUI callbacks, saved-case readers and native regression evidence have been verified together. Source-specific guides are under `docs/source/components/nbc105/` where available.

- [esm_drift_pdelta.py](esm_drift_pdelta.py) — Storey drift of every signed ESM combination, first order and with P-Delta.
- [rayleigh_check.py](rayleigh_check.py) — Rayleigh period of one model, floor by floor, with an Excel sheet of live formulas.
- [wall_section_actions.py](wall_section_actions.py) — Section forces of wall piers and coupling beams.
- [rc_section_design.py](rc_section_design.py) — Section strength and bar choice to Annex A and IS 456.
- [reinforcement_design.py](reinforcement_design.py) — Reinforcement of every member from the ULS combinations.
- [reinforcement_figures.py](reinforcement_figures.py) — Figures of that design.
- [case_check.py](case_check.py) — Table of results against NBC 105 limits.
- [common_design.py](common_design.py) — One set of bars for all layouts of a study.
- [common_design_report.py](common_design_report.py) — Excel and Word report of the common bars and their checks.
- [combination_checks.py](combination_checks.py) — Every member against every load combination.
- [member_design_table.py](member_design_table.py) — Forces, steel, percentage and cover of every designed member.
- [member_details.py](member_details.py) · [Guide](../../docs/source/components/nbc105/member_details.py.md) — Strengths, cover, bars, hoops and curves of every member of the final sizes.
- [slab_design.py](slab_design.py) — Bending, shear, deflection and vibration of the floor panels.
- [frame_quarter.py](frame_quarter.py) — Frames without walls and braces under 25% of the base shear, with and without P-Delta.
- [size480_beams.py](size480_beams.py) — One common bar schedule for the beams of all layouts.
- [size480_detail.py](size480_detail.py) — Wall cages, anchorage and sway stability of the common beam schedule.
- [size480_cages.py](size480_cages.py) — 3D cage paths, splices, foundation starters and the separate IS 16700 shear screen of the common schedule.
- [sizing_schedule.py](sizing_schedule.py) — Sizes, steel and checks of all layouts by storey.
- [member_strengths.py](member_strengths.py) — Unconfined and confined strengths of beams, columns, walls and coupling beams.
- [r90_fixed_detail.py](r90_fixed_detail.py) — Bar proposals for fixed member sizes. No change to the solver.
- [r90_followup.py](r90_followup.py) — Further checks of the fixed sizes.
- [r90_beam_review.py](r90_beam_review.py) — Checks the forces of the coupling beam elements in the written scripts of M0 to M6.
- [r90_corrective.py](r90_corrective.py) — Bar alternatives at the same member sizes. Rejected trials stay visible.
- [r90_plate_static.py](r90_plate_static.py) — Bare walls and walls with a steel plate under the same lateral forces, M0 to M6.
- [r90_plate_audit.py](r90_plate_audit.py) — Wall shear shared between concrete and steel plate in finished trials.

## P25 linear study

[Calculation and checks](../../docs/validation/P25.md) · [Interpretation](../../VIVA/PLATED_RESULTS.md)

- [p25.py](p25.py) · [Guide](../../docs/source/components/nbc105/p25.py.md)
- [p25_coupling.py](p25_coupling.py) · [Guide](../../docs/source/components/nbc105/p25_coupling.py.md)
- [p25_dashboard.py](p25_dashboard.py) · [Guide](../../docs/source/components/nbc105/p25_dashboard.py.md)
- [p25_members.py](p25_members.py) · [Guide](../../docs/source/components/nbc105/p25_members.py.md)
- [p25_parity.py](p25_parity.py) · [Guide](../../docs/source/components/nbc105/p25_parity.py.md)
- [p25_review.py](p25_review.py) · [Guide](../../docs/source/components/nbc105/p25_review.py.md)
- [p25_schedule.py](p25_schedule.py) · [Guide](../../docs/source/components/nbc105/p25_schedule.py.md)
- [p25_tcl.py](p25_tcl.py) · [Guide](../../docs/source/components/nbc105/p25_tcl.py.md)
- [p25_detail_report.py](p25_detail_report.py) · [Guide](../../docs/source/components/nbc105/p25_detail_report.py.md)
- [p25_h6.py](p25_h6.py) · [Guide](../../docs/source/components/nbc105/p25_h6.py.md)
- [p25_piers.py](p25_piers.py) · [Guide](../../docs/source/components/nbc105/p25_piers.py.md)
- [p25_roof.py](p25_roof.py) · [Guide](../../docs/source/components/nbc105/p25_roof.py.md)
- [p25_sensitivity.py](p25_sensitivity.py) · [Guide](../../docs/source/components/nbc105/p25_sensitivity.py.md)
- [r90_plate_detail.py](r90_plate_detail.py) · [Guide](../../docs/source/components/nbc105/r90_plate_detail.py.md)
- [p28_material_card.py](p28_material_card.py) · [Guide](../../docs/source/components/nbc105/p28_material_card.py.md)
- [p28_force_alignment.py](p28_force_alignment.py) · [Guide](../../docs/source/components/nbc105/p28_force_alignment.py.md)
- [chs457.py](chs457.py) · [Guide](../../docs/source/components/nbc105/chs457.py.md)
- [chs457_forces.py](chs457_forces.py) · [Guide](../../docs/source/components/nbc105/chs457_forces.py.md)
- [chs457_modes.py](chs457_modes.py) · [Guide](../../docs/source/components/nbc105/chs457_modes.py.md)
- [chs457_report.py](chs457_report.py) · [Guide](../../docs/source/components/nbc105/chs457_report.py.md)
- [chs457_connections.py](chs457_connections.py) · [Guide](../../docs/source/components/nbc105/chs457_connections.py.md)
- [chs457_history.py](chs457_history.py) · [Guide](../../docs/source/components/nbc105/chs457_history.py.md)
- [chs457_walls.py](chs457_walls.py) · [Guide](../../docs/source/components/nbc105/chs457_walls.py.md)
- [chs457_brace.py](chs457_brace.py) · [Guide](../../docs/source/components/nbc105/chs457_brace.py.md)
- [chs457_plate.py](chs457_plate.py) · [Guide](../../docs/source/components/nbc105/chs457_plate.py.md)
- [chs457_coupling.py](chs457_coupling.py) · [Guide](../../docs/source/components/nbc105/chs457_coupling.py.md)
- [chs457_frame.py](chs457_frame.py) · [Guide](../../docs/source/components/nbc105/chs457_frame.py.md)
- [chs457_net.py](chs457_net.py) · [Guide](../../docs/source/components/nbc105/chs457_net.py.md)
- [chs457_recheck.py](chs457_recheck.py) · [Guide](../../docs/source/components/nbc105/chs457_recheck.py.md)
- [chs457_end.py](chs457_end.py) · [Guide](../../docs/source/components/nbc105/chs457_end.py.md)
- [brace_end.py](brace_end.py) · [Guide](../../docs/source/components/nbc105/brace_end.py.md) · Gusset, welds, side plates and studs of a round brace, and the welds and studs of the wall plate.
- [chs457_hooks.py](chs457_hooks.py) · [Guide](../../docs/source/components/nbc105/chs457_hooks.py.md)
- [chs457_split.py](chs457_split.py) · [Guide](../../docs/source/components/nbc105/chs457_split.py.md)
- [chs457_transfer.py](chs457_transfer.py) · [Guide](../../docs/source/components/nbc105/chs457_transfer.py.md)
- [chs457_reactions.py](chs457_reactions.py) · [Guide](../../docs/source/components/nbc105/chs457_reactions.py.md)
- [chs457_vertical.py](chs457_vertical.py) · [Guide](../../docs/source/components/nbc105/chs457_vertical.py.md)
- [chs457_horizontal.py](chs457_horizontal.py) · [Guide](../../docs/source/components/nbc105/chs457_horizontal.py.md)
- [chs457_beam_bars.py](chs457_beam_bars.py) · [Guide](../../docs/source/components/nbc105/chs457_beam_bars.py.md)
- [chs457_column_bars.py](chs457_column_bars.py) · [Guide](../../docs/source/components/nbc105/chs457_column_bars.py.md)
- [chs457_coupling_bars.py](chs457_coupling_bars.py) · [Guide](../../docs/source/components/nbc105/chs457_coupling_bars.py.md)
- [chs457_wall_bars.py](chs457_wall_bars.py) · [Guide](../../docs/source/components/nbc105/chs457_wall_bars.py.md)
- [chs457_bars.py](chs457_bars.py) · [Guide](../../docs/source/components/nbc105/chs457_bars.py.md)
- [chs406.py](chs406.py) · [Guide](../../docs/source/components/nbc105/chs406.py.md)
- [chs406_anchors.py](chs406_anchors.py) · [Guide](../../docs/source/components/nbc105/chs406_anchors.py.md)
- [chs406_compare.py](chs406_compare.py) · [Guide](../../docs/source/components/nbc105/chs406_compare.py.md)
- [chs406_ends.py](chs406_ends.py) · [Guide](../../docs/source/components/nbc105/chs406_ends.py.md)
- [chs406_fvd.py](chs406_fvd.py) · [Guide](../../docs/source/components/nbc105/chs406_fvd.py.md)
- [chs406_isolation.py](chs406_isolation.py) · [Guide](../../docs/source/components/nbc105/chs406_isolation.py.md)
- [chs406_report.py](chs406_report.py) · [Guide](../../docs/source/components/nbc105/chs406_report.py.md)
- [chs406_thickness.py](chs406_thickness.py) · [Guide](../../docs/source/components/nbc105/chs406_thickness.py.md)
- [chs406_transfer.py](chs406_transfer.py) · [Guide](../../docs/source/components/nbc105/chs406_transfer.py.md)
- [net20_beam_options.py](net20_beam_options.py) · [Guide](../../docs/source/components/nbc105/net20_beam_options.py.md)
- [net20_ends.py](net20_ends.py) · [Guide](../../docs/source/components/nbc105/net20_ends.py.md)
- [net20_equilibrium.py](net20_equilibrium.py) · [Guide](../../docs/source/components/nbc105/net20_equilibrium.py.md)
- [net20_frames.py](net20_frames.py) · [Guide](../../docs/source/components/nbc105/net20_frames.py.md)
- [net20_plate.py](net20_plate.py) · [Guide](../../docs/source/components/nbc105/net20_plate.py.md)
- [net20_slab.py](net20_slab.py) · [Guide](../../docs/source/components/nbc105/net20_slab.py.md)
- [net20_slab_control.py](net20_slab_control.py) · [Guide](../../docs/source/components/nbc105/net20_slab_control.py.md)
- [net20_supports.py](net20_supports.py) · [Guide](../../docs/source/components/nbc105/net20_supports.py.md)
- [net20_tangent.py](net20_tangent.py) · [Guide](../../docs/source/components/nbc105/net20_tangent.py.md)
- [net20_tcl.py](net20_tcl.py) · [Guide](../../docs/source/components/nbc105/net20_tcl.py.md)
- [net550_floor.py](net550_floor.py) · [Guide](../../docs/source/components/nbc105/net550_floor.py.md)
- [net550_screen.py](net550_screen.py) · [Guide](../../docs/source/components/nbc105/net550_screen.py.md)
- [slab550_path.py](slab550_path.py) · [Guide](../../docs/source/components/nbc105/slab550_path.py.md)
- [slab550_setup.py](slab550_setup.py) · [Guide](../../docs/source/components/nbc105/slab550_setup.py.md)
- [slab550_wall_check.py](slab550_wall_check.py) · [Guide](../../docs/source/components/nbc105/slab550_wall_check.py.md)
- [slab_transfer_550.py](slab_transfer_550.py) · [Guide](../../docs/source/components/nbc105/slab_transfer_550.py.md)
