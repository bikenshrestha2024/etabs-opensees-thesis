"""Integrated NLTHA step-by-step verification and validation register.

[REF docs/00_THESIS_ACCEPTANCE_GATES.md G00-G10] gates; [REF AGENTS.md] gate vocabulary.
[REF ASME V&V 10-2006 as summarised in LITERATURE L039, L044] verification (solving the
equations right) is kept apart from validation (the right equations for the physics).

One declarative table (STEPS) lists the 12 NLTHA steps. For each step: the modules that
implement it, the tests that cover it, the NBC 105:2025 clauses, the indexed literature
(title, authors, DOI come from LITERATURE/MASTER_LITERATURE_INDEX.csv, not from memory),
the highest gate the repository can show, what was verified, what is open, and the next
verification step. Nothing here promotes a gate. Highest gate is SOURCE_CHECKED for every
step because no native building run, ETABS match, experiment reproduction or code
acceptance exists in this repository.

Usage:
  python tools/build_nltha_vv_register.py            # write register (md + json)
  python tools/build_nltha_vv_register.py --run      # also run each step's tests and
                                                       record docs/validation/..._RUN_EVIDENCE.json
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "validation"
REGISTER_JSON = OUT / "20261202_NLTHA_VV_REGISTER.json"
REGISTER_MD = OUT / "20261202_NLTHA_VV_REGISTER.md"
EVIDENCE_JSON = OUT / "20261202_NLTHA_VV_RUN_EVIDENCE.json"
INDEX_CSV = ROOT / "LITERATURE" / "MASTER_LITERATURE_INDEX.csv"
NLTHA_DIR = ROOT / "components" / "nonlinear_time_history"

GATE_VOCABULARY = ("SOURCE_CHECKED", "NUMERICALLY_CONVERGED", "ETABS_OPENSEES_MATCHED",
                   "EXPERIMENT_VALIDATED", "CODE_ACCEPTED")
BLOCKERS = ("NONE", "USER_DATA", "WINDOWS_RUN", "USER_DECISION")
NT = "components/nonlinear_time_history/"
MD = "components/model/"
NB = "components/nbc105/"
SE = "components/sections/"

# modules in components/nonlinear_time_history that no step claims, with the reason
UNMAPPED = {
    "depth650_cache.py": "Checks whether a saved modal demand belongs to the same model before a run is counted as a small one. It adds no analysis.",
    "depth650_sections.py": "Gives the Depth650_4000 bar schedule to the confined fibre sections. The solver checks of the other steps apply to it.",
    "pilot_control.py": "Pauses and resumes a live run between accepted steps and saves its state. It adds no analysis and no acceptance.",
    "replay_prefix.py": "Accepted-step reconstruction for an exploratory coupling pilot. The comparison does not qualify the nonlinear structure or its material state.",
    "reduced_fvd_reference.py": "Independent coupled Ritz-Maxwell screening reference; not used by the production building NLTHA solver.",
    "damped_outrigger.py": "Research runs of M0 to M6 with reviewed outrigger FVD legs. Short trials only; not production NLTHA evidence.",
    "wall_coupling_checks.py": "Screens wall piers and coupling beams after research runs. Short trials only; not production NLTHA evidence.",
    "full_recorders.py": "Records member envelopes and storey forces of research runs. Checked on a small frame and short trials only.",
    "member_histories.py": "Saves member responses of research runs for hysteresis loops. It changes no result.",
    "damper_response.py": "Reads force, stroke, speed and energy of the dampers of one finished run for the form and the reports. It changes no result.",
    "layout_effects.py": "Compares finished runs of M0 to M6 with the same earthquake, seconds and bars. It reads saved files and changes no result.",
    "member_loops.py": "Reads the recorded loop of one member of a finished run for the form and the report. It changes no result.",
    "member_states.py": "Counts nonlinear and confined members and compares saved strains with yield. A screen, not acceptance.",
    "buckling_braces.py": "Gives the steel outrigger and belt braces compression buckling. Checked on one brace and short trials only.",
    "step_performance.py": "Time and iterations of every accepted step. It reads the solver and changes no result.",
    "rejected_steps.py": "Lists the joint and members behind each rejected solver attempt. Evidence only; it changes no result.",
    "pardiso_system.py": "Solves the same linear equations as UmfPack on several cores. The model, step and convergence test stay in OpenSees.",
    "concretecm_correction.py": "Corrects two programming errors in the OpenSees wall concrete, in memory. Checked against a build of the corrected source.",
    "peak_window.py": "Picks the seconds around the largest ground acceleration for a sizing trial. The trial is no full record of 9.3.2.",
    "wall_steel_plates.py": "Steel plates in the middle of the concrete walls, one thickness for every analysis. Shear by ANSI/AISC 341-22 Eq. H6-1. Not acceptance.",
    "aci_wall_shear.py": "Wall shear of nonlinear runs against ACI 318-25 Appendix A in SI units. The mean of the records decides; not acceptance.",
    "active_timing.py": "Reads the solved time and speed of a running analysis for the form. It changes no run. Not acceptance.",
    "composite_shear.py": "Reads saved pier forces and compares the shear of concrete and steel plate. A screen, not acceptance.",
    "record_demands.py": "Compares members of research runs with their design limits over all records. A screen, not acceptance.",
    "set_report.py": "Puts the published pages of one earthquake side by side with the linear checks. It adds no analysis and no acceptance.",
    "run_page.py": "Writes the published page of one finished run from its saved results. It adds no analysis and no acceptance.",
    "member_windows.py": "Finds when each member type is loaded most, on modes that lose stiffness. It gives no design force and no acceptance.",
    "member_windows_report.py": "Chooses the seconds of the short trials and writes their tables. It adds no acceptance.",
    "window_study.py": "Places the short trials on the linear modes. It gives no member force and no acceptance.",
    "bar_pack.py": "Rearranges a verified bar pack for the result tables. It chooses no bar and changes no run.",
    "joint_shear.py": "Compares the shear of beam-column joints in saved runs with their strength. A screen, not acceptance.",
    "run_health.py": "Reads saved runs and says where they stand. It adds no analysis and no acceptance.",
    "designed_reinforcement.py": "Puts calculated bars into the nonlinear sections. Checked on one column section and short trials only.",
    "result_book.py": "Draws saved results of research runs. It adds no analysis and no acceptance.",
    "material_states.py": "Follows cover, core and bar strains of research runs. A strain comparison, not acceptance.",
    "report_tables.py": "Arranges saved results of research runs in tables. It adds no analysis and no acceptance.",
    "report_figures.py": "Draws saved results of research runs. It adds no analysis and no acceptance.",
    "run_report.py": "Writes the Excel and Word report of a research run. It adds no analysis and no acceptance.",
    "outrigger_rom.py": "Independent reduced-order screening of dampers. The building NLTHA solver does not use this model.",
    "literature_demo.py": "Educational RC portal demo from published parameters; not part of the building NLTHA path.",
    "taylor_native_research.py": "Standalone Taylor FVD trial for a short response-history interval. It provides solver evidence for the linked research case only.",
    "taylor_uls_pilot.py": "Full-record comparison of an elastic building and active nonlinear Taylor FVDs. The pilot is outside the nonlinear structural design evidence.",
}

STEPS = [
    dict(id="S01", title="Source model hand-off and provenance", gates=["G00", "G01"],
         clauses=["NBC105-2025 9.3.1.1", "9.3.1.6"],
         modules=[NT + "source_model_handoff.py", NT + "direct_existing_model.py", MD + "source_node_identity.py"],
         tests=["tests/test_nltha_source_handoff_binding.py", "tests/test_direct_existing_nltha_20261122.py",
                "tests/test_postconversion_handoff_20261123.py"],
         literature={"L040": "Need for an independent check of an ETABS-to-OpenSees converter; not equivalence of this converter.",
                     "L028": "OpenSees framework the solver model is built on.",
                     "L039": "Verification versus validation framing."},
         verified="Hand-off binds the source export hash, folder and model basis; tests cover the binding and the post-conversion hand-off.",
         open_items=["Native topology equivalence at the 32 supports plus 44 shear-wall mesh points is NOT_VERIFIED in the supplied logs.",
                     "Original ETABS export hash must be recorded for each run (G00)."],
         next_step="Run the readiness topology review on Windows against the V118 export and record the source SHA256.",
         blocker="WINDOWS_RUN"),
    dict(id="S02", title="Gravity state and seismic mass", gates=["G02"],
         clauses=["NBC105-2025 5.2 Table 5-1", "9.3.1.2", "9.3.1.3"],
         modules=[MD + "load_accounting.py", MD + "story_mass_operator.py", MD + "load_case_purpose.py",
                  MD + "initial_pdelta.py", MD + "eq_pdelta_initial_tangent.py"],
         tests=["tests/test_gravity_native_equivalence_preflight.py", "tests/test_gravity_transient_handoff.py",
                "tests/test_storey_mass_convention.py", "tests/test_gravity_full_source_reactions.py",
                "tests/verify_primary_32_support_reactions.py"],
         literature={"L046": "Gravity first, then dynamic analysis, is standard NLTHA practice.",
                     "L039": "Verification versus validation framing."},
         verified="Full gravity (1.0D + 1.0L) and the Table 5-1 seismic weight are kept as separate cases; the gravity-to-transient hand-off is tested.",
         open_items=["Total gravity closes, but the per-joint reaction difference at the 32 supports (3041.266 kN gross-shell and 768.045 kN ETABS-elastic) is unresolved and not conflated.",
                     "Native acceptance is not claimed from total reaction balance."],
         next_step="Compare per-joint reactions at the 32 physical supports between ETABS and the native model.",
         blocker="USER_DATA"),
    dict(id="S03", title="Modal periods and mass participation", gates=["G03"],
         clauses=["NBC105-2025 5.x", "9.3.2.2", "9.3.2.4"],
         modules=[NB + "clause_05_dynamic_characteristics.py", MD + "analysis_basis.py"],
         tests=["tests/verify_nbc105_periods.py", "tests/test_modal_mode_count_contract.py",
                "tests/test_nbc105_followup_modal_mass.py", "tests/verify_initial_nonlinear_period_audit.py"],
         literature={"L046": "Period inputs for record scaling and step size."},
         verified="Period formulas, mode-count contract and mass-participation arithmetic are tested.",
         open_items=["User-supplied logs report 40 modes with 91.73 % (X) and 91.30 % (Y) mass participation; these were not re-run here.",
                     "ETABS period comparison for the native model is open."],
         next_step="Record the native-versus-ETABS period table with the eigen residual.",
         blocker="WINDOWS_RUN"),
    dict(id="S04", title="Frame concrete, reinforcement and confinement", gates=["G04"],
         clauses=["NBC105-2025 9.3.1.1", "9.3.3.2", "Annex A 4.2.2", "Annex A 4.3"],
         modules=[NT + "research_building_materials.py", NT + "literature_materials.py", NT + "material_source_sets.py", NT + "source_purity.py",
                  NT + "material_draft.py", NT + "wall_material_review.py",
                  SE + "column_confinement_option.py", SE + "mander_confinement.py",
                  NB + "annex_a_rc_detailing.py"],
         tests=["tests/test_source_purity.py", "tests/test_mander_confinement.py", "tests/test_column_confinement_option.py",
                "tests/test_literature_confinement_register.py", "tests/test_nbc105_annex_a_column_confinement.py",
                "tests/test_steel02_coupon_source_integrity.py", "tests/test_steel02_carreno_reference.py"],
         literature={"L031": "Mander confined-concrete stress-strain model (f'cc, eps_cc, eps_cu); not part of NBC 105.",
                     "L032": "Companion experimental observations for the Mander model.",
                     "L003": "Calibration of a hysteretic reinforcing-steel model.",
                     "L005": "Calibration and validation of uniaxial reinforcing-steel models.",
                     "L061": "Karthik and Mander stress-block parameters for unconfined and confined concrete (Table 1 defaults); read 2026-12-02.",
                     "L065": "Popovics stress-strain curve, the basis of the Concrete04 curve; read 2026-12-02.",
                     "L074": "Modified Kent-Park confinement for overlapping hoops (K, Zm); read 2026-12-02.",
                     "L075": "Saatcioglu and Razvi confinement strength and ductility (k1, eps85); read 2026-12-02.",
                     "L086": "EC2, Model Code 2010 and 2017 EC2-draft concrete relations compared for fctm and Ec consistency (register only; no code citation).",
                     "L087": "prEN 1992-1-1:2022 plain-concrete relations for eps_c1, eps_cu1 (register only; no code citation; SFRC part not used)."},
         verified="Mander values agree with hand arithmetic; the confined core is a switch (default UNCONFINED); both cases are tabulated.",
         open_items=["Real column reinforcement is not available; templates fail the Annex A 4.2.2 longitudinal-ratio minimum.",
                     "Confined case rests on assumed code-minimum detailing (CODE_MINIMUM_DETAILING_ASSUMED_NOT_PROJECT_VERIFIED).",
                     "Choice of thesis baseline (unconfined or confined) is open."],
         next_step="Run both confinement cases on Windows and report them side by side; replace the assumption with the approved reinforcement register when available.",
         blocker="USER_DECISION"),
    dict(id="S05", title="Shear walls and core", gates=["G05"],
         clauses=["NBC105-2025 9.3.1.1"],
         modules=[NT + "wall_topology.py", NT + "wall_boundary_mapping.py", NT + "wall_diagnostics.py", NT + "one_storey_wall_probe.py",
                  NT + "coupling_beam_probe.py", NT + "coupled_wall_history.py", NT + "core_wall_history.py",
                  NT + "paper_specimen_sources.py", MD + "shell_mesh_quality.py"],
         tests=["tests/verify_wall_openings.py", "tests/verify_wall_geometry_preflight.py",
                "tests/verify_one_storey_wall_probe.py", "tests/verify_peer_b3_materials.py",
                "tests/verify_project_wall_material_gate.py", "tests/test_peer_direct_literature_fsam_transfer_20261122.py",
                "tests/verify_wall_base_restraints.py", "tests/test_wall_boundary_mapping.py",
                "tests/test_coupling_beam_probe_20261213.py", "tests/test_coupled_wall_history.py", "tests/test_core_wall_history.py"],
         literature={"L006": "FSAM formulation for RC walls and columns.",
                     "L007": "E-SFI-MVLEM-3D formulation.",
                     "L036": "FSAM validation for planar walls.",
                     "L047": "FSAM extension to non-planar walls.",
                     "L043": "OpenSees wall models for coupled shear-flexure behaviour.",
                     "L009": "Layered-shell wall model evaluation.",
                     "L008": "T-shaped RC walls under high axial force ratio: axial-load sensitivity; not a calibration of this core.",
                     "L014": "Six low-aspect-ratio walls under axial tension and cyclic shear (ji2018.* register values); not this building's walls.",
                     "L189": "Lee 2022, Sec. 2.6: separate coupling-beam shear hinge and static slab-strip sensitivity.",
                     "L094": "SFI-MVLEM calibration inputs (Section 5.2: FSAM eta, alpha, SteelMPF a2, Concrete02 tension); a different element family from L036."},
         verified="Geometry and opening screens, wall base restraints and PEER specimen transfer are tested; explicit source-bound wall boundary mapping and a native mixed-FSAM small static panel test are implemented and tested.",
         open_items=["X-direction first-step failure at 0.005 s (wall AREA:354/482 localised) is unresolved.",
                     "The W42 separate beam transfers slab load in an isolated static comparison. Project hinge calibration, wall boundary details and whole-building adoption remain open."],
         next_step="Generate the local wall inventory, review actual boundary intervals and run the mapped panel/building; reproduce the published specimen and diagnose ZERO, X, Y and XY separately.",
         blocker="WINDOWS_RUN"),
    dict(id="S06", title="Dampers: FVD and BRB", gates=["G06"],
         clauses=["NBC105-2025 9.3.1.1", "9.3.1.5"],
         modules=[SE + "devices.py", SE + "fvd_nonlinear_resize.py", NT + "device_recording.py",
                  SE + "fvd_placement.py", SE + "taylor_workbook.py", NT + "taylor_case.py",
                  NT + "damped_nltha_input_register.py", NT + "steel02_carreno_reference.py"],
         tests=["tests/test_taylor_case.py", "tests/test_taylor_workbook.py",
                "tests/test_native_device_laws_20261201.py", "tests/test_brb_cumulative_ductility_hysteresis.py",
                "tests/test_device_literature_diagnostics.py", "tests/test_literature_device_register.py",
                "tests/verify_device_recording.py", "tests/verify_device_parameter_finiteness.py",
                "tests/verify_fvd_measured_data_calibration_inputs.py", "tests/test_fvd_prescribed_time_grid.py"],
         literature={"L010": "FVD sizing and the Table 4 device set (C, alpha, k_db,NL).",
                     "L012": "BRB cumulative ductility (Eq. 5) and a Steel02 set from a frame study.",
                     "L054": "BRB qualification loading protocols; per-specimen Steel02 values are not tabulated.",
                     "L055": "Data article for the BRB protocol study.",
                     "L030": "FVD in a tackle configuration (connection stiffness).",
                     "L035": "Viscous damping modelling in nonlinear response history analysis.",
                     "L056": "Damped outrigger with BRB, performance evaluation.",
                     "L053": "BRB fatigue and concentrically braced frame design.",
                     "L013": "BRB out-of-plane eccentricity: series stiffness, yield force, restraining ratio and CPD (cao2024.* register values).",
                     "L092": "Tested FVD stiffness and Maxwell-model guidance (Akcelyan et al. 2018); does not contain the OpenSees example set.",
                     "L029": "FVD location study in tall tubular structures under far-field motions.",
                     "L057": "Damped-outrigger optimisation with viscous dampers; the 700 kN/(mm/s)^0.3 value is a product limit, not a seismic calibration."},
         verified="Native OpenSeesPy checks: FVD terminal velocity follows P = Cd v^alpha, the Cd unit conversion gives the same physical force, BRB first-yield force and hardening slope match Fy*A and b*E0, and the BRB cumulative-ductility function is tested; the literature register lists the values and their limits.",
         open_items=["Repo FVD C = 700 kN (s/mm)^0.3 is unsupported by the published Table 4 set.",
                     "BRB a1-a4, b and fy are unsourced in the repo; the published Steel02 set is a frame-study model, not a fit to tested braces.",
                     "Mapping from k_db,NL to the ViscousDamper K is undecided; no device qualification data."],
         next_step="Decide which published device set to adopt and the K mapping, then run a native single-device cycle test against it.",
         blocker="USER_DECISION"),
    dict(id="S07", title="Damping model", gates=["G07"],
         clauses=["NBC105-2025 8.1.1.5", "9.3.1.5"],
         modules=[NT + "damping_regions.py", MD + "analysis_basis.py"],
         tests=["tests/verify_damping_regions.py", "tests/test_rayleigh_mass_audit.py",
                "tests/test_rayleigh_direct_clause5_routing.py", "tests/test_nltha_literature_benchmarks_20261202.py"],
         literature={"L035": "Rayleigh and other damping models in nonlinear response history analysis.",
                     "L045": "Unintended consequences of damping models: avoid double counting.",
                     "L046": "Damping guidance for tall-building analysis."},
         verified="Rayleigh coefficients and ratios match Chopra hand calculations (equal to zeta at both reference modes, lower between, higher outside); the 5 % linear cap is enforced; device stiffness damping is removed from device elements.",
         open_items=["Reference-mode periods are project inputs, not computed by the modal step in the supplied logs.",
                     "Whether to use initial or committed stiffness for the nonlinear damping term is a documented modelling choice, not validated."],
         next_step="Record the reference periods taken from the native modal result and report the resulting damping ratio over the first modes.",
         blocker="WINDOWS_RUN"),
    dict(id="S08", title="Ground motions: selection, scaling and input", gates=["G07"],
         clauses=["NBC105-2025 9.3.2.1", "9.3.2.2", "9.3.2.3", "9.3.2.4", "9.3.3"],
         modules=[NT + "ground_acceleration.py", NT + "seismomatch_audit.py", NT + "nbc105_horizontal_input.py",
                  NT + "nbc105_2025_audit.py", NT + "soil_c_nltha_suite.py", NT + "soil_c_physics_preflight.py",
                  NB + "clause_09_nonlinear_analysis.py", NB + "clause_04_seismic_hazard.py"],
         tests=["tests/verify_nltha_ground_acceleration.py", "tests/verify_seismomatch_audit.py",
                "tests/verify_matched_records_no_rescale.py", "tests/test_nbc105_followup_ground_motions.py",
                "tests/verify_soil_c_nltha_suite.py", "tests/verify_soil_c_physics_preflight.py",
                "tests/test_nbc105_clauses_02_03_06_10.py", "tests/test_record_parser_at2_integrity.py",
                "tests/test_nltha_literature_benchmarks_20261202.py"],
         literature={"L046": "Record selection and scaling practice for tall-building NLTHA."},
         verified="Clause 9.3.2 rules (time step, target period range, 0.33-3 scale limit, pair rule, run count) match hand arithmetic; the already-matched records are used as supplied without re-scaling.",
         open_items=["Pair rule is a project interpretation: the code text scales both components by the lower factor, the repo discards a pair if either independent factor is outside 0.33-3. Needs supervisor confirmation before a pair is reported as discarded by NBC.",
                     "Original SeismoMatch scale logs and spectrum fit evidence are not verified.",
                     "NBC 105:2025 Table 4-1 (Soils A-C), Table 5-1 and Table 6-1 re-read is still open."],
         next_step="Obtain the SeismoMatch logs and record the spectrum fit error over the 9.3.2.2 period range for each pair.",
         blocker="USER_DATA"),
    dict(id="S09", title="Transient integration and full-record completion", gates=["G07"],
         clauses=["NBC105-2025 9.3.2.3", "9.3.2.4"],
         modules=[NT + "building_exploratory.py", NT + "runner_and_gui.py", NT + "equilibrated_sparse.py",
                  NT + "batch_execution.py",
                  NT + "first_step_transition.py", NT + "full_record_gate.py", NT + "failure_evidence.py",
                  NT + "soil_c_run_matrix.py", NT + "headless_run_tab.py"],
         tests=["tests/test_first_step_transition.py", "tests/test_nltha_step_clock_contract_20261122.py",
                "tests/test_equilibrated_sparse.py",
                "tests/verify_full_record_gate.py", "tests/verify_failure_evidence.py",
                "tests/verify_soil_c_run_matrix.py", "tests/test_integrated_research_nltha_upgrade.py",
                "tests/verify_soil_c_case_completion.py", "tests/test_headless_run_tab.py"],
         literature={"L028": "OpenSees transient analysis framework.",
                     "L046": "Accepted-state and convergence expectations for NLTHA."},
         verified="The step clock, first-step transition, full-record completion gate and failure evidence are tested; the 112-config run matrix is generated, never executed here.",
         open_items=["All 224 nonlinear histories are not run; no full-record paired result exists.",
                     "First-step X-wall failure unresolved (see S05).",
                     "A 0.5 s trial cannot show code compliance."],
         next_step="Run one paired record at full duration on Windows with dt refinement, preserving logs, and record the completion gate output. Use tools/run_nltha_headless.py preflight, plan and run as in docs/validation/20261202_FULL_NLTHA_RUN_RUNBOOK_AND_EVIDENCE.md.",
         blocker="WINDOWS_RUN"),
    dict(id="S10", title="Response recording and performance outputs", gates=["G08"],
         clauses=["NBC105-2025 9.3.3", "9.3.3.1", "5.5.3", "9.3.3.2"],
         modules=[NT + "energy_balance.py", NT + "member_energy.py", NT + "component_response.py", NT + "pilot_recording.py",
                  NB + "acceptance.py"],
         tests=["tests/test_energy_history_running_peak.py", "tests/test_history_edge_drift_keys.py",
                "tests/test_linear_drift_extrema.py", "tests/test_nbc105_followup_drift_bases.py",
                "tests/test_nbc105_engineering_acceptance.py", "tests/test_recorder_field_union.py",
                "tests/verify_response_recorders.py", "tests/test_nltha_component_response.py",
                "tests/test_damped_pilot_recording.py"],
         literature={"L046": "Performance quantities and acceptance practice for tall buildings.",
                     "L035": "Energy accounting with viscous damping."},
         verified="Energy balance closes in the test models. Drift extrema and accepted component channels are tested, and the 0.100 s Kobe pilot recorded both orientations.",
         open_items=["No reviewed member or component acceptance limits; the drift screen is not acceptance.",
                     "The paired 0.100 s pilot does not supply a full-record reference or a verified core/storey common cut."],
         next_step="Agree the performance outputs and limits with the supervisor before any run is interpreted.",
         blocker="USER_DECISION"),
    dict(id="S11", title="Outrigger variants M0-M6", gates=["G09"],
         clauses=["NBC105-2025 9.3.3"],
         modules=[NT + "variant_comparison.py", NT + "lot_comparison.py", NT + "soil_c_run_matrix.py"],
         tests=["tests/verify_variant_comparison.py", "tests/test_nltha_lot_comparison.py", "tests/verify_soil_c_run_matrix.py"],
         literature={"L001": "Damped outrigger concept.",
                     "L033": "Analysis of tall buildings with damped outriggers.",
                     "L034": "Outrigger location and damping parameters.",
                     "L020": "Force reduction factors for wall and outrigger systems.",
                     "L056": "Single damped outrigger with BRB, performance evaluation.",
                     "L017": "Optimal parameters for a single viscously damped outrigger.",
                     "L058": "Optimum parameters of non-linear damped outriggers: parameter and placement sensitivity.",
                     "L095": "Outrigger action with flat-plate framing: effective slab width and stiffness; read in full 2026-12-02."},
         verified="The comparison requires complete matched cases. The conventional/FVD/BRB reader flags differing replacement locations and compares signed response envelopes.",
         open_items=["The seven M0-M6 response sets do not exist; devices must be calibrated first (S06)."],
         next_step="Produce matched case summaries for M0-M6 with identical geometry, mass, motion and settings invariants.",
         blocker="WINDOWS_RUN"),
    dict(id="S12", title="Acceptance and thesis-quality gate", gates=["G10"],
         clauses=["NBC105-2025 9.3.3.2"],
         modules=[NT + "thesis_quality.py", MD + "readiness.py", MD + "readiness_dashboard.py"],
         tests=["tests/verify_thesis_nltha_quality.py", "tests/test_nltha_readiness_binding.py",
                "tests/test_nltha_readiness_no_placeholder_approval_20261122.py",
                "tests/verify_readiness_dashboard.py", "tests/test_readiness_status_summary.py"],
         literature={"L038": "Verification and validation definitions.",
                     "L039": "V&V in computational solid mechanics.",
                     "L044": "Overview of the ASME V&V guide."},
         verified="The quality gate and readiness binding refuse auto-discovered placeholders as checked evidence and refuse saving approval with unreviewed nonlinear parameters.",
         open_items=["Independent review of member and performance acceptance limits.",
                     "No step is above SOURCE_CHECKED, so CODE_ACCEPTED cannot be claimed."],
         next_step="After S01-S11 have recorded native runs, have the supervisor review the limits and the full register.",
         blocker="USER_DECISION"),
]


def _literature() -> dict:
    with INDEX_CSV.open(encoding="utf-8", newline="") as handle:
        return {r["ID"]: r for r in csv.DictReader(handle)}


def build() -> dict:
    lit = _literature()
    steps = []
    for s in STEPS:
        entry = {k: s[k] for k in ("id", "title", "gates", "clauses", "modules", "tests", "verified",
                                   "open_items", "next_step", "blocker")}
        entry["highest_gate_in_repo"] = "SOURCE_CHECKED"
        entry["literature"] = [
            {"id": lid, "role": role, "title": lit[lid]["Title"], "authors": lit[lid]["Authors"],
             "doi": lit[lid]["DOI"] or "none recorded"} for lid, role in s["literature"].items()]
        steps.append(entry)
    return {"purpose": "Step-by-step NLTHA verification and validation register; no gate is promoted.",
            "gate_vocabulary": list(GATE_VOCABULARY), "unmapped_modules": UNMAPPED, "steps": steps}


def _status_counts(steps) -> dict:
    out = {b: [] for b in BLOCKERS}
    for s in steps:
        out[s["blocker"]].append(s["id"])
    return out


def _markdown(data: dict, evidence: dict | None) -> str:
    out = ["# NLTHA step-by-step verification and validation register, 2026-12-02", "",
           "**What this is.** One register for the 12 steps of the NLTHA path. For each step it names the modules, the tests that cover them, "
           "the NBC 105:2025 clauses, the indexed literature, what was verified, what is open and the next verification step. "
           "It extends `docs/00_NLTHA_SIX_STAGE_EXECUTION_GUIDE.md`, `docs/NLTHA_READINESS_REFERENCE_MAP_20261128.md` and "
           "`docs/validation/DAMPED_OUTRIGGER_NLTHA_GAP_REGISTER.md`; it does not replace them.", "",
           "**Gate level.** Every step is at `SOURCE_CHECKED`: the code was read and unit-tested. No step has `NUMERICALLY_CONVERGED` evidence "
           "from a completed, step-refined building run, `ETABS_OPENSEES_MATCHED`, `EXPERIMENT_VALIDATED` or `CODE_ACCEPTED`. "
           "Exploratory container diagnostics of 2026-12-02 (gravity, modal, two to four transient steps) are recorded in "
           "`docs/validation/20261202_NLTHA_CONTAINER_RUN_EVIDENCE.json` and do not promote any gate. "
           "Gate names are not merged; a passing solver run is not engineering acceptance. Verification (equations solved correctly) "
           "and validation (right physics) are kept apart, following the ASME V&V framing indexed as L039 and L044.", "",
           "**Regenerate.** `python tools/build_nltha_vv_register.py` (add `--run` to re-run each step's tests and refresh the run evidence).", "",
           "## Summary", "", "| Step | Title | Gates | Highest gate | Blocker | Tests |", "|---|---|---|---|---|---|"]
    for s in data["steps"]:
        out.append(f"| {s['id']} | {s['title']} | {', '.join(s['gates'])} | {s['highest_gate_in_repo']} | {s['blocker']} | {len(s['tests'])} |")
    counts = _status_counts(data["steps"])
    out += ["", "**Next-action split.** Needs a Windows OpenSeesPy run: " + ", ".join(counts["WINDOWS_RUN"]) +
            ". Needs private data from you: " + ", ".join(counts["USER_DATA"]) +
            ". Needs a decision from you: " + ", ".join(counts["USER_DECISION"]) + ".", ""]
    if evidence:
        out += ["## Last recorded test run", "",
                f"Commit `{evidence['commit']}`, Python {evidence['python']}, OpenSeesPy {evidence['openseespy']}, recorded {evidence['recorded_utc']}. "
                "This is a container run of the mapped unit tests. It is verification of the code, not a building result.", "",
                "| Step | Passed | Failed | Skipped | Result |", "|---|---|---|---|---|"]
        for sid, r in evidence["steps"].items():
            out.append(f"| {sid} | {r['passed']} | {r['failed']} | {r['skipped']} | {r['result']} |")
        skips = evidence.get("skip_reasons") or []
        out += ["", "**Skipped tests.** " + ("; ".join(skips) + ". Skipped tests are not passes; run them where the missing module exists (the Windows Spyder environment)." if skips else "None."), ""]
    out += ["## Exploratory container observations (not gate evidence)", "",
            "Source: `docs/validation/20261202_NLTHA_CONTAINER_RUN_EVIDENCE.json`; runbook: `docs/validation/20261202_FULL_NLTHA_RUN_RUNBOOK_AND_EVIDENCE.md`. "
            "Model: rebuild from the saved export with assembler default policies, not the VERIFIED_CLEAR_BEAM model.", "",
            "- **S02:** the mass gate refused the saved export (built with the superseded standard-gravity value) and the official rebuild fixed it; gravity preload converged with total reaction balance only. Per-joint 32-support comparison not done.",
            "- **S03:** native initial modal ran and reached 90 % mass in both directions. No ETABS period comparison.",
            "- **S05:** two steps with nonlinear E-SFI-MVLEM-3D walls, X-only, were accepted with finite wall output. The documented X-only first-step failure is not resolved.",
            "- **S09:** about 14.6 s per step measured, so one full Kobe orientation costs about 33 h at dt 0.005 s here; no full record finished. See the runbook.", ""]
    for s in data["steps"]:
        out += [f"## {s['id']} {s['title']}", "",
                f"- **Gates:** {', '.join(s['gates'])}. **Clauses:** {'; '.join(s['clauses'])}.",
                f"- **Highest gate in repo:** `{s['highest_gate_in_repo']}`. **Blocker:** `{s['blocker']}`.",
                "- **Modules:** " + ", ".join(f"`{m}`" for m in s["modules"]),
                "- **Tests:** " + ", ".join(f"`{t}`" for t in s["tests"]),
                f"- **Verified (container):** {s['verified']}",
                "- **Open:**"]
        out += [f"  - {o}" for o in s["open_items"]]
        out += [f"- **Next verification step:** {s['next_step']}", "- **Literature:**"]
        for l in s["literature"]:
            out.append(f"  - {l['id']}, {l['authors']}, *{l['title']}*, DOI {l['doi']}. Use: {l['role']}")
        out.append("")
    out += ["## Modules deliberately not mapped", ""]
    out += [f"- `{k}`: {v}" for k, v in data["unmapped_modules"].items()]
    out += ["", "## Source limits", "",
            "- The literature columns come from `LITERATURE/MASTER_LITERATURE_INDEX.csv`; roles are paraphrased and say what a source supports, not what it proves for this building.",
            "- Several indexed PDFs were not available in full to every session; see `LITERATURE/DEVICES_BRB_OUTRIGGER_CATALOG_20261202.md` for what was actually read.",
            "- User-supplied logs cited above (modal participation, gravity) were not re-run here."]
    return "\n".join(out) + "\n"


def _run_evidence(data: dict) -> dict:
    import platform
    try:
        import openseespy.opensees as ops  # noqa: F401
        ops_version = "importable"
        import importlib.metadata as md
        ops_version = md.version("openseespy")
    except Exception:  # pragma: no cover
        ops_version = "not importable"
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    from datetime import datetime, timezone
    res = {}
    skip_reasons: set = set()
    for s in data["steps"]:
        proc = subprocess.run([sys.executable, "-m", "pytest", "-q", "-rs", "-p", "no:cacheprovider", *s["tests"]],
                              cwd=ROOT, capture_output=True, text=True)
        text = proc.stdout + proc.stderr
        counts = {k: 0 for k in ("passed", "failed", "skipped")}
        # OpenSeesPy prints "Process 0 Terminating" after pytest's summary, so the last line
        # is not reliable: take the last line that looks like a pytest summary.
        summaries = [ln for ln in text.splitlines() if re.search(r"\d+ (passed|failed|skipped).* in [\d.]+s", ln)]
        for num, word in re.findall(r"(\d+) (passed|failed|skipped)", summaries[-1] if summaries else ""):
            counts[word] = int(num)
        skip_reasons.update(re.sub(r"^SKIPPED \[\d+\] \S+: ", "", ln).strip()
                            for ln in text.splitlines() if ln.startswith("SKIPPED"))
        counts["result"] = "PASS" if (proc.returncode == 0 and counts["failed"] == 0 and counts["passed"] > 0) else "FAIL"
        res[s["id"]] = counts
    return {"commit": commit, "python": platform.python_version(), "openseespy": ops_version,
            "recorded_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "scope": "Container unit tests of the mapped modules; not a native building run.",
            "skip_reasons": sorted(skip_reasons), "steps": res}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="store_true")
    args = ap.parse_args()
    data = build()
    OUT.mkdir(parents=True, exist_ok=True)
    if args.run:
        EVIDENCE_JSON.write_text(json.dumps(_run_evidence(data), indent=2, sort_keys=True) + "\n", encoding="utf-8")
    evidence = json.loads(EVIDENCE_JSON.read_text(encoding="utf-8")) if EVIDENCE_JSON.exists() else None
    REGISTER_JSON.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    REGISTER_MD.write_text(_markdown(data, evidence), encoding="utf-8")
    print(json.dumps({"steps": len(data["steps"]), "evidence": bool(evidence)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
