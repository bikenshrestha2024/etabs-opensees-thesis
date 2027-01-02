# Desktop application and results navigation

Forms 46 and 47 open [the M0 comparison](../../docs/source/components/ui/matched62.py.md) from `matched62.py`. Both use the same indexed Excel and Word reports as the Studio results catalogue. Review the selected configuration through Studio Py, Studio Tcl or Revit IFC in Form 47. The models carry geometry and member data. Acceptance and comparison figures stay in the reports.

**Active owner:** `components/ui/` · **Current Python modules:** 121 · **Status:** module navigation only. Engineering acceptance requires independent evidence.

## Responsibilities and interfaces

**Inputs and authority:** Published model/source/run manifests and module APIs; never invent or approve numerical data.

**Cross-module contracts:** Visible workflows, status, selection filters and saved-case plots/reports.

**Output ownership:** GUI is a presentation layer; each producer retains its own stage output.

All modules follow [the active integration and latest-source policy](../../docs/architecture/ACTIVE_MODULE_INTEGRATION_AUDIT_20261122.md) and [the uniform output structure](../../docs/architecture/UNIFORM_OUTPUT_STRUCTURE_20261122.md). Source EDB and workbook identity require actual SHA-256 verification; source file names, modification times and passing syntax tests never establish structural equivalence. Historical V134 module indexes are compatibility history, not an authoritative current file inventory.

## Current Python source files

- [acceptance46.py](acceptance46.py) — Verified project screens and independent evidence for Form 46.
- [acceptance_panel.py](acceptance_panel.py) — Read-only NLTHA acceptance tab and indexed reports.
- [assessment46.py](assessment46.py) — Member and building checks with evidence status for each interval.
- [strain46.py](strain46.py) — Direct concrete strain, wall panel mapping, restraint, device and transfer evidence in Form 46.
- [review55.py](review55.py) — Fixed-size routing, signed transfer, brace, device and building comparisons for 55 saved windows with a signed calculation audit.
- [section58.py](section58.py) and [wall58.py](wall58.py) — Published section pairs and corrected whole-wall envelopes for Forms 46 and 47.
- [current_detail46.py](current_detail46.py) — Latest frame, wall, opening, plate, brace and device schedules.
- [transfer_beams.py](transfer_beams.py) — Sampled coupling actions and installed anchorage geometry.
- [transfer_walls.py](transfer_walls.py) — Signed pier shear and steel force-interaction comparisons.

- [nbc_book.py](nbc_book.py) · [Guide](../../docs/source/components/ui/nbc_book.py.md) — Published NLTHA comparison and linear tables.
- [nbc_view.py](nbc_view.py) · [Guide](../../docs/source/components/ui/nbc_view.py.md) — Form 47 tables, charts and linked model views.
- [nbc_methods.py](nbc_methods.py) · [Guide](../../docs/source/components/ui/nbc_methods.py.md) — Saved gravity, ESM and MRSM arithmetic.
- [nbc_periods.py](nbc_periods.py) · [Guide](../../docs/source/components/ui/nbc_periods.py.md) — Weight allocation and periods.

- [application.py](application.py)
- [assembled_mesh_view.py](assembled_mesh_view.py)
- [assignment_geometry.py](assignment_geometry.py) — Match saved P36 and Taper17 geometry to the review schedules.
- [assignment_tabs.py](assignment_tabs.py) — Explore reinforcement cages, plates and active device assignments inside Studio.
- [building_exploratory_gui.py](building_exploratory_gui.py)
- [case_selection.py](case_selection.py)
- [element_sizes.py](element_sizes.py)
- [etabs_grid_display.py](etabs_grid_display.py)
- [exploratory_options.py](exploratory_options.py)
- [history_inspection.py](history_inspection.py)
- [history_results.py](history_results.py)
- [history_review_tools.py](history_review_tools.py)
- [literature_demo_gui.py](literature_demo_gui.py)
- [nbc105_part1.py](nbc105_part1.py)
- [nbc105_part2.py](nbc105_part2.py)
- [nbc105_reference.py](nbc105_reference.py)
- [nbc105_section3.py](nbc105_section3.py)
- [nbc105_section4.py](nbc105_section4.py)
- [nbc105_section5.py](nbc105_section5.py)
- [nbc105_section6.py](nbc105_section6.py)
- [nbc105_section7.py](nbc105_section7.py)
- [nbc105_section8.py](nbc105_section8.py)
- [nbc105_section9.py](nbc105_section9.py)
- [nbc105_section10.py](nbc105_section10.py)
- [nbc105_annex_a.py](nbc105_annex_a.py)
- [nbc105_annex_b.py](nbc105_annex_b.py)
- [nbc105_annex_c.py](nbc105_annex_c.py)
- [nbc105_settings_panel.py](nbc105_settings_panel.py)
- [nltha_batch_gui.py](nltha_batch_gui.py)
- [opensees_studio.py](opensees_studio.py)
- [opensees_studio_case.py](opensees_studio_case.py)
- [opensees_studio_cases.py](opensees_studio_cases.py) — earthquake cases, combinations and sized dampers.
- [opensees_studio_direct_history.py](opensees_studio_direct_history.py)
- [opensees_studio_inputs.py](opensees_studio_inputs.py)
- [opensees_studio_pilot.py](opensees_studio_pilot.py)
- [opensees_studio_outrigger.py](opensees_studio_outrigger.py)
- [opensees_studio_wall_sets.py](opensees_studio_wall_sets.py)
- [opensees_studio_sequence.py](opensees_studio_sequence.py)
- [opensees_studio_nbc_coverage.py](opensees_studio_nbc_coverage.py)
- [opensees_studio_module.py](opensees_studio_module.py)
- [opensees_studio_project.py](opensees_studio_project.py) — Installed Studio handoff with literature materials and source-bound FVDs.
- [opensees_studio_runs.py](opensees_studio_runs.py) — Shared case and result links for both Studio editions.
- [opensees_studio_exchange.py](opensees_studio_exchange.py) — Local native project revisions and solver results linked to the converted assembly.
- [opensees_studio_native.py](opensees_studio_native.py) — Thesis analysis and result panels inside the linked Studio windows.
- [opensees_studio_fvd.py](opensees_studio_fvd.py)
- [opensees_studio_view.py](opensees_studio_view.py)
- [organized_results.py](organized_results.py)
- [output_folder.py](output_folder.py)
- [p25_boundary_ifc.py](p25_boundary_ifc.py) · [Guide](../../docs/source/components/ui/p25_boundary_ifc.py.md) · IFC model of the embedded steel trial.
- [p25_rise_ifc.py](p25_rise_ifc.py) · [Guide](../../docs/source/components/ui/p25_rise_ifc.py.md) · IFC model of the changed diagonal rise.
- [p28_anchorage.py](p28_anchorage.py) · [Guide](../../docs/source/components/ui/p28_anchorage.py.md) · Anchorage of the bars beside the plate.
- [p28_joint_ifc.py](p28_joint_ifc.py) · [Guide](../../docs/source/components/ui/p28_joint_ifc.py.md) · IFC models of the joint study.
- [p28_panel.py](p28_panel.py) · [Guide](../../docs/source/components/ui/p28_panel.py.md) · Comparison window of the 28 mm plate study.
- [p28_stub_ifc.py](p28_stub_ifc.py) · [Guide](../../docs/source/components/ui/p28_stub_ifc.py.md) · IFC envelopes of the beam ends.
- [plot_utilities.py](plot_utilities.py)
- [common_revit.py](common_revit.py) · [Guide](../../docs/source/components/ui/common_revit.py.md) · Complete Revit files of M0 to M6 with the common sizes.
- [progress_board.py](progress_board.py) · [Guide](../../docs/source/components/ui/progress_board.py.md) · 3D page with the size and use of every member, the state of all checks and runs, and who does what.
- [r90_plated_ifc.py](r90_plated_ifc.py) · [Guide](../../docs/source/components/ui/r90_plated_ifc.py.md) · IFC overlay of the plated walls.
- [reference_documents.py](reference_documents.py)
- [response_viewer.py](response_viewer.py)
- [results.py](results.py)
- [saved_view_refresh.py](saved_view_refresh.py)
- [source_view_compaction.py](source_view_compaction.py)
- [studio_device_workflow.py](studio_device_workflow.py) — Common inverted-V sizing, registered motion selection and prefix comparisons.
- [live_nltha.py](live_nltha.py) — Read partial response peaks in the background without changing active runs.
- [queue_pace.py](queue_pace.py) · [Guide](../../docs/source/components/ui/queue_pace.py.md) — Active solving time and completed intervals in the shared Depth650 run form.
- [queue_control.py](queue_control.py) · [Guide](../../docs/source/components/ui/queue_control.py.md) — Pause all, resume all and the number of parallel runs of a working queue.
- [trial_runs.py](trial_runs.py) — Runs of trial buildings outside the M0 to M6 folders, for the run form and the command line.
- [run_queue.py](run_queue.py) · [Guide](../../docs/source/components/ui/run_queue.py.md) — The run queue tab: all earthquakes in XY and YX, order, pauses and the data of each run.
- [run_order.py](run_order.py) · [Guide](../../docs/source/components/ui/run_order.py.md) — Order, removed runs and pauses that the form and the queue program share.
- [member_details_tab.py](member_details_tab.py) · [Guide](../../docs/source/components/ui/member_details_tab.py.md) — The members tab: strengths, cover, bars, drawings and loops of one member.
- [size_results.py](size_results.py) · [Guide](../../docs/source/components/ui/size_results.py.md) — The results tab: drift, top displacement, base shear and D/C ratios of every run, and the decision about each size.
- [layout_comparison.py](layout_comparison.py) · [Guide](../../docs/source/components/ui/layout_comparison.py.md) — M0 to M6 side by side: what the outrigger, the belt, the cap and the dampers change, and the proposed layout.
- [run_checks.py](run_checks.py) · [Guide](../../docs/source/components/ui/run_checks.py.md) — Interaction and joints, and dampers: every check of all finished runs in one table with its clause.
- [damper_results.py](damper_results.py) · [Guide](../../docs/source/components/ui/damper_results.py.md) — The dampers of M2, M4 and M6: force and stroke side by side, with their hysteresis curves.
- [response_curves.py](response_curves.py) · [Guide](../../docs/source/components/ui/response_curves.py.md) — Every curve and value of one nonlinear run, and the list of results that codes and papers ask for.
- [table_filters.py](table_filters.py) · [Guide](../../docs/source/components/ui/table_filters.py.md) — The filters above the tables of the run form.
- [member_drawings.py](member_drawings.py) · [Guide](../../docs/source/components/ui/member_drawings.py.md) — Section, side view, 3D bars, stress and strain and hysteresis of a member.
- [matched62.py](matched62.py) · [Guide](../../docs/source/components/ui/matched62.py.md) — Independent check of the M0 to M6 comparison in Forms 46 and 47: matched windows, larger direction and weights of the goals.
- [member_ifc.py](member_ifc.py) · [Guide](../../docs/source/components/ui/member_ifc.py.md) — Strengths, cover and bars as properties in the Revit files.
- [trial_review.py](trial_review.py) — Member screens, references and concurrent sampled column results matched to the selected trial.
- [trial_sizes.py](trial_sizes.py) — Saved model sections and reinforcement for each trial, with storey filters and side-by-side comparisons.
- [trial_t3_reports.py](trial_t3_reports.py) — Validate local Trial 3 completion receipts, motion identity and rounded member checks. See [Review 58](../../docs/validation/20261231_REVIEW58/README.md) for M4 and [Review 59](../../docs/validation/20261231_REVIEW59/README.md) for M2, M5 and M6 at full precision. The shared saved reports list includes the reviewed Word copies and original workbooks. [Review 60](../../docs/validation/20261231_REVIEW60/README.md) covers M0 recovery and confinement in all seven layouts. Refresh to find local reports after a solver exits. The T3 receipt count is independent of the saved controller snapshot.
- [trial_comparison.py](trial_comparison.py) — The live table of sizes, per-storey quantities and reinforcement changes across all active trials.
- [trial_evidence62.py](trial_evidence62.py) — Compare the seven original critical Trial 3 XY windows in Earlier trials. [Review 63](../../docs/validation/20261231_REVIEW63/README.md) separates the project checks, confined interaction methods and conditional joint bounds. Review 62 keeps the original five-window snapshot.
- [trial_gorkha.py](trial_gorkha.py) — Side-by-side M5 Gorkha XY sizes, sampled member histories and completed interval checks for B21, both Trial 1 cases and L5R40.
- [damper_review.py](damper_review.py) — The M2, M4 and M6 damper comparison in Live trials. See the [guide](../../docs/source/components/ui/damper_review.py.md) for the P36 and Trial 1 evidence.
- [size_strengths.py](size_strengths.py) — Sizes with unconfined and confined values on the run form.
- [member_checks.py](member_checks.py) — Separate gravity, ESM, MRSM, frame-only and NLTHA screens from reference comparisons by location for Depth650.
- [studio_damped_nltha.py](studio_damped_nltha.py) — Start, queue, pause, stop and review damped-outrigger NLTHA runs.
- [studio_hibernate.py](studio_hibernate.py) · [Guide](../../docs/source/components/ui/studio_hibernate.py.md) — Confirm hibernation of the Windows PC.
- [studio_own_checks.py](studio_own_checks.py) — My own checks tab.
- [studio_results.py](studio_results.py) — Reports and sources tab.
- [studio_outrigger_study.py](studio_outrigger_study.py) — Outrigger storey sweep and damper review tab.
- [studio_kobe_replay.py](studio_kobe_replay.py) — Supplemental Kobe SLS replay and edge-drift verification.
- [studio_workflow.py](studio_workflow.py)
- [view_controls.py](view_controls.py)
- [window_manager.py](window_manager.py)
- [taylor_design.py](taylor_design.py)

> This list reflects the current checked-in Python files. Do not delete, rename or relocate an active module until its importers, GUI callbacks, saved-case readers and native regression evidence have been verified together. Source-specific guides are under `docs/source/components/ui/` where available.

- [opensees_studio_run_all.py](opensees_studio_run_all.py) — Run all checks window for the main GUI and both Studios.
- [r90_revit.py](r90_revit.py) — Coordination model (IFC) of the seven layouts for Revit.
- [studio_line_beams.py](studio_line_beams.py) — Coupling beam centre lines in both Studio projects.
- [studio_member_groups.py](studio_member_groups.py) — Member size groups in both Studios.
- [chs457_export.py](chs457_export.py) · [Guide](../../docs/source/components/ui/chs457_export.py.md)
- [chs457_detail_ifc.py](chs457_detail_ifc.py) · [Guide](../../docs/source/components/ui/chs457_detail_ifc.py.md)
- [chs457_material_ifc.py](chs457_material_ifc.py) · [Guide](../../docs/source/components/ui/chs457_material_ifc.py.md)
- [chs457_material_studio.py](chs457_material_studio.py) · [Guide](../../docs/source/components/ui/chs457_material_studio.py.md)
- [chs406_views.py](chs406_views.py) · [Guide](../../docs/source/components/ui/chs406_views.py.md)
- [revit406.py](revit406.py) · [Guide](../../docs/source/components/ui/revit406.py.md)
- [plate_batch.py](plate_batch.py) · [Guide](../../docs/source/components/ui/plate_batch.py.md)
- [plate_comparison.py](plate_comparison.py) · [Guide](../../docs/source/components/ui/plate_comparison.py.md)

[Review 61](../../docs/validation/20261231_REVIEW61/README.md) separates the M45 cube grade from the material peaks. The two Studios list verified reports for matched Trial 3 cases. The sizes window links to the five completed intervals, full precision comparisons and proposed beam support positions.
