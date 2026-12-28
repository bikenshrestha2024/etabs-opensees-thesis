# Structural model and physical load assembly

**Active owner** `components/model/` · Engineering acceptance requires independent evidence.

## Responsibilities and interfaces

**Inputs and authority:** Source model geometry, sections, material modifiers, loads, offsets, diaphragms, supports and EDB identity.

**Cross-module contracts:** Gravity, Modal, ESM, MRSM, LTHA, NLTHA and validation consumers.

**Output ownership:** 02_MODEL; model/config/source files must retain immutable identity.

All modules follow [the active integration and latest-source policy](../../docs/architecture/ACTIVE_MODULE_INTEGRATION_AUDIT_20261122.md) and [the uniform output structure](../../docs/architecture/UNIFORM_OUTPUT_STRUCTURE_20261122.md). Source EDB and workbook identity require actual SHA-256 verification; source file names, modification times and passing syntax tests never establish structural equivalence. Historical V134 module indexes are compatibility history, not an authoritative current file inventory.

## Current Python source files

- [active_model_selection.py](active_model_selection.py)
- [analysis_basis.py](analysis_basis.py)
- [anchored480.py](anchored480.py)
- [assembly.py](assembly.py)
- [model_data_workbook.py](model_data_workbook.py)
- [case_review_workbook.py](case_review_workbook.py) exports the analysis-stage JSON index, model areas and material review to one workbook.
- [case_runtime.py](case_runtime.py) updates the analysis code bundled in a saved case and archives the old copy.
- [load_audit_review.py](load_audit_review.py) compares ETABS and assembled area loads and exports the three load purposes to Excel and JSON.
- [p25_boundary.py](p25_boundary.py) · [Guide](../../docs/source/components/model/p25_boundary.py.md) · Openings and embedded steel of the 25 mm plate trial.
- [shell_mesh_quality.py](shell_mesh_quality.py)
- [rigid_end_zones.py](rigid_end_zones.py)
- [etabs_comparison_preset.py](etabs_comparison_preset.py)
- [beam_weight_convention.py](beam_weight_convention.py)
- [display_ids.py](display_ids.py)
- [elastic_conversion_settings.py](elastic_conversion_settings.py)
- [elastic_wall_edges.py](elastic_wall_edges.py)
- [eq_pdelta_initial_tangent.py](eq_pdelta_initial_tangent.py)
- [id_audit.py](id_audit.py)
- [input_identity.py](input_identity.py)
- [outrigger_layout.py](outrigger_layout.py)
- [outrigger_storey_sweep.py](outrigger_storey_sweep.py) — Best outrigger storey from 3 to 23, ESM and MRSM, ULS and SLS.
- [outrigger_storey_extract.py](outrigger_storey_extract.py) — Unit responses of M0 used by the sweep.
- [wall_effective_stiffness.py](wall_effective_stiffness.py)
- [wall_sets.py](wall_sets.py)
- [analysis_sequence.py](analysis_sequence.py)
- [initial_pdelta.py](initial_pdelta.py)
- [joint_volume_ownership.py](joint_volume_ownership.py)
- [Standalone gravity, P-Delta, ESM and MRSM](../../docs/source/components/model/portable_linear.py.md) · [R90 results](../../REPORTS/STUDIES/R90/Standalone/README.md)
- [linear_domain.py](linear_domain.py) · [Live OpenSeesPy node, element and mesh checks](../../docs/source/components/model/linear_domain.py.md)
- [linear_layout_matrix.py](linear_layout_matrix.py) · [Seven-layout solver and placement review](../../docs/source/components/model/linear_layout_matrix.py.md)
- [core_trial.py](core_trial.py) · [Rebuild the isolated wall sections](../../docs/source/components/model/core_trial.py.md)
- [core_review.py](core_review.py) · [Inspect pier and header demand](../../docs/source/components/model/core_review.py.md)
- [recorder_audit.py](recorder_audit.py) · [Check member actions and separate nonlinear records](../../docs/source/components/model/recorder_audit.py.md)
- [recorder_report.py](recorder_report.py) · [Build the Excel dashboard and Word report](../../docs/source/components/model/recorder_report.py.md)
- [linear_shell_stiffness.py](linear_shell_stiffness.py)
- [p25_connector_grid.py](p25_connector_grid.py) · [Guide](../../docs/source/components/model/p25_connector_grid.py.md)
- [lintel_beam_hinge.py](lintel_beam_hinge.py) is the default-off beam-plus-shear-hinge lintel option.
- [lintel_demand_opensees.py](lintel_demand_opensees.py) derives lintel Vu from an elastic modal analysis of the converted model.
- [load_accounting.py](load_accounting.py)
- [load_and_diaphragm_audit.py](load_and_diaphragm_audit.py)
- [load_case_purpose.py](load_case_purpose.py)
- [nonlinear_preflight.py](nonlinear_preflight.py)
- [physical_weight_modifiers.py](physical_weight_modifiers.py)
- [readiness.py](readiness.py)
- [readiness_available_values.py](readiness_available_values.py)
- [readiness_dashboard.py](readiness_dashboard.py)
- [readiness_dashboard_gui.py](readiness_dashboard_gui.py)
- [readiness_gui.py](readiness_gui.py)
- [readiness_workbook.py](readiness_workbook.py)
- [reinforcement_mapping.py](reinforcement_mapping.py)
- [section_tags.py](section_tags.py)
- [single_count_self_weight.py](single_count_self_weight.py)
- [source_node_identity.py](source_node_identity.py)
- [support_case_contract.py](support_case_contract.py)
- [story_mass_operator.py](story_mass_operator.py)

> This list reflects the current checked-in Python files. Do not delete, rename or relocate an active module until its importers, GUI callbacks, saved-case readers and native regression evidence have been verified together. Source-specific guides are under `docs/source/components/model/` where available.

- [run_all_checks.py](run_all_checks.py) — Gravity, combinations, drift and P-Delta, modal, MRSM, LTHA and NLTHA in one queue.
- [r90_workflow.py](r90_workflow.py) — Links the reviewed linear results to the history runs of the ribbed-brace study.
- [headless_stage_runs.py](headless_stage_runs.py) — Modal, MRSM and LTHA without opening a form.
- [p28_transfer_beams.py](p28_transfer_beams.py) · [Guide](../../docs/source/components/model/p28_transfer_beams.py.md) · Locate transfer beams and export IFC alternatives.
- [common_sections.py](common_sections.py) — The one list of current common sections, and the check that a case uses them.
- [damper_hosts.py](damper_hosts.py) — Leaves the braces that dampers replace out of elastic models.
- [beam_axial_release.py](beam_axial_release.py) — Lets nonlinear beams lengthen under a rigid floor.
- [direct_script.py](direct_script.py) — Writes a nonlinear building run as one plain OpenSeesPy script.
- [portable_linear.py](portable_linear.py) — Standalone seismic analysis that goes inside the written OpenSeesPy scripts.
- [r90_line_beams.py](r90_line_beams.py) — Nodes and elements of the 100 coupling beams, for the check of the written scripts and of the Studio view.
- [r90_wall_mesh.py](r90_wall_mesh.py) — Compares the wall panels of the model with a separate trial mesh.
