# NLTHA step-by-step verification and validation register, 2026-12-02

**What this is.** One register for the 12 steps of the NLTHA path. For each step it names the modules, the tests that cover them, the NBC 105:2025 clauses, the indexed literature, what was verified, what is open and the next verification step. It extends `docs/00_NLTHA_SIX_STAGE_EXECUTION_GUIDE.md`, `docs/NLTHA_READINESS_REFERENCE_MAP_20261128.md` and `docs/validation/DAMPED_OUTRIGGER_NLTHA_GAP_REGISTER.md`; it does not replace them.

**Gate level.** Every step is at `SOURCE_CHECKED`: the code was read and unit-tested. No step has `NUMERICALLY_CONVERGED` evidence from a completed, step-refined building run, `ETABS_OPENSEES_MATCHED`, `EXPERIMENT_VALIDATED` or `CODE_ACCEPTED`. Exploratory container diagnostics of 2026-12-02 (gravity, modal, two to four transient steps) are recorded in `docs/validation/20261202_NLTHA_CONTAINER_RUN_EVIDENCE.json` and do not promote any gate. Gate names are not merged; a passing solver run is not engineering acceptance. Verification (equations solved correctly) and validation (right physics) are kept apart, following the ASME V&V framing indexed as L039 and L044.

**Regenerate.** `python tools/build_nltha_vv_register.py` (add `--run` to re-run each step's tests and refresh the run evidence).

## Summary

| Step | Title | Gates | Highest gate | Blocker | Tests |
|---|---|---|---|---|---|
| S01 | Source model hand-off and provenance | G00, G01 | SOURCE_CHECKED | WINDOWS_RUN | 3 |
| S02 | Gravity state and seismic mass | G02 | SOURCE_CHECKED | USER_DATA | 5 |
| S03 | Modal periods and mass participation | G03 | SOURCE_CHECKED | WINDOWS_RUN | 4 |
| S04 | Frame concrete, reinforcement and confinement | G04 | SOURCE_CHECKED | USER_DECISION | 7 |
| S05 | Shear walls and core | G05 | SOURCE_CHECKED | WINDOWS_RUN | 11 |
| S06 | Dampers: FVD and BRB | G06 | SOURCE_CHECKED | USER_DECISION | 10 |
| S07 | Damping model | G07 | SOURCE_CHECKED | WINDOWS_RUN | 4 |
| S08 | Ground motions: selection, scaling and input | G07 | SOURCE_CHECKED | USER_DATA | 9 |
| S09 | Transient integration and full-record completion | G07 | SOURCE_CHECKED | WINDOWS_RUN | 9 |
| S10 | Response recording and performance outputs | G08 | SOURCE_CHECKED | USER_DECISION | 9 |
| S11 | Outrigger variants M0-M6 | G09 | SOURCE_CHECKED | WINDOWS_RUN | 3 |
| S12 | Acceptance and thesis-quality gate | G10 | SOURCE_CHECKED | USER_DECISION | 5 |

**Next-action split.** Needs a Windows OpenSeesPy run: S01, S03, S05, S07, S09, S11. Needs private data from you: S02, S08. Needs a decision from you: S04, S06, S10, S12.

## Last recorded test run

Commit `6c15072e`, Python 3.13.18, OpenSeesPy 3.8.0.0, recorded 2026-12-02T05:18:03Z. This is a container run of the mapped unit tests. It is verification of the code, not a building result.

| Step | Passed | Failed | Skipped | Result |
|---|---|---|---|---|
| S01 | 20 | 0 | 1 | PASS |
| S02 | 32 | 0 | 0 | PASS |
| S03 | 21 | 0 | 0 | PASS |
| S04 | 40 | 0 | 0 | PASS |
| S05 | 42 | 0 | 0 | PASS |
| S06 | 62 | 0 | 0 | PASS |
| S07 | 23 | 0 | 1 | PASS |
| S08 | 65 | 0 | 0 | PASS |
| S09 | 57 | 0 | 4 | PASS |
| S10 | 31 | 0 | 1 | PASS |
| S11 | 28 | 0 | 0 | PASS |
| S12 | 50 | 0 | 0 | PASS |

**Skipped tests.** optional module 'tkinter' is not available. Skipped tests are not passes; run them where the missing module exists (the Windows Spyder environment).

## Exploratory container observations (not gate evidence)

Source: `docs/validation/20261202_NLTHA_CONTAINER_RUN_EVIDENCE.json`; runbook: `docs/validation/20261202_FULL_NLTHA_RUN_RUNBOOK_AND_EVIDENCE.md`. Model: rebuild from the saved export with assembler default policies, not the VERIFIED_CLEAR_BEAM model.

- **S02:** the mass gate refused the saved export (built with the superseded standard-gravity value) and the official rebuild fixed it; gravity preload converged with total reaction balance only. Per-joint 32-support comparison not done.
- **S03:** native initial modal ran and reached 90 % mass in both directions. No ETABS period comparison.
- **S05:** two steps with nonlinear E-SFI-MVLEM-3D walls, X-only, were accepted with finite wall output. The documented X-only first-step failure is not resolved.
- **S09:** about 14.6 s per step measured, so one full Kobe orientation costs about 33 h at dt 0.005 s here; no full record finished. See the runbook.

## S01 Source model hand-off and provenance

- **Gates:** G00, G01. **Clauses:** NBC105-2025 9.3.1.1; 9.3.1.6.
- **Highest gate in repo:** `SOURCE_CHECKED`. **Blocker:** `WINDOWS_RUN`.
- **Modules:** `components/nonlinear_time_history/source_model_handoff.py`, `components/nonlinear_time_history/direct_existing_model.py`, `components/model/source_node_identity.py`
- **Tests:** `tests/test_nltha_source_handoff_binding.py`, `tests/test_direct_existing_nltha_20261122.py`, `tests/test_postconversion_handoff_20261123.py`
- **Verified (container):** Hand-off binds the source export hash, folder and model basis; tests cover the binding and the post-conversion hand-off.
- **Open:**
  - Native topology equivalence at the 32 supports plus 44 shear-wall mesh points is NOT_VERIFIED in the supplied logs.
  - Original ETABS export hash must be recorded for each run (G00).
- **Next verification step:** Run the readiness topology review on Windows against the V118 export and record the source SHA256.
- **Literature:**
  - L040, Carlos Garcia; Nathanael Rea; advisor Kristijan Kolozvari, *CEO: Convert ETABS to OpenSees - A Tool for Nonlinear Analysis of Reinforced Concrete Structures Subjected to Earthquakes*, DOI none recorded. Use: Need for an independent check of an ETABS-to-OpenSees converter; not equivalence of this converter.
  - L028, Frank McKenna, *OpenSees: A Framework for Earthquake Engineering Simulation*, DOI 10.1109/MCSE.2011.66. Use: OpenSees framework the solver model is built on.
  - L039, L. E. Schwer, *Verification and validation in computational solid mechanics and the ASME Standards Committee*, DOI 10.2495/FSI050111. Use: Verification versus validation framing.

## S02 Gravity state and seismic mass

- **Gates:** G02. **Clauses:** NBC105-2025 5.2 Table 5-1; 9.3.1.2; 9.3.1.3.
- **Highest gate in repo:** `SOURCE_CHECKED`. **Blocker:** `USER_DATA`.
- **Modules:** `components/model/load_accounting.py`, `components/model/story_mass_operator.py`, `components/model/load_case_purpose.py`, `components/model/initial_pdelta.py`, `components/model/eq_pdelta_initial_tangent.py`
- **Tests:** `tests/test_gravity_native_equivalence_preflight.py`, `tests/test_gravity_transient_handoff.py`, `tests/test_storey_mass_convention.py`, `tests/test_gravity_full_source_reactions.py`, `tests/verify_primary_32_support_reactions.py`
- **Verified (container):** Full gravity (1.0D + 1.0L) and the Table 5-1 seismic weight are kept as separate cases; the gravity-to-transient hand-off is tested.
- **Open:**
  - Total gravity closes, but the per-joint reaction difference at the 32 supports (3041.266 kN gross-shell and 768.045 kN ETABS-elastic) is unresolved and not conflated.
  - Native acceptance is not claimed from total reaction balance.
- **Next verification step:** Compare per-joint reactions at the 32 physical supports between ETABS and the native model.
- **Literature:**
  - L046, PEER Tall Buildings Initiative, *Guidelines for Performance-Based Seismic Design of Tall Buildings Version 2.03*, DOI none recorded. Use: Gravity first, then dynamic analysis, is standard NLTHA practice.
  - L039, L. E. Schwer, *Verification and validation in computational solid mechanics and the ASME Standards Committee*, DOI 10.2495/FSI050111. Use: Verification versus validation framing.

## S03 Modal periods and mass participation

- **Gates:** G03. **Clauses:** NBC105-2025 5.x; 9.3.2.2; 9.3.2.4.
- **Highest gate in repo:** `SOURCE_CHECKED`. **Blocker:** `WINDOWS_RUN`.
- **Modules:** `components/nbc105/clause_05_dynamic_characteristics.py`, `components/model/analysis_basis.py`
- **Tests:** `tests/verify_nbc105_periods.py`, `tests/test_modal_mode_count_contract.py`, `tests/test_nbc105_followup_modal_mass.py`, `tests/verify_initial_nonlinear_period_audit.py`
- **Verified (container):** Period formulas, mode-count contract and mass-participation arithmetic are tested.
- **Open:**
  - User-supplied logs report 40 modes with 91.73 % (X) and 91.30 % (Y) mass participation; these were not re-run here.
  - ETABS period comparison for the native model is open.
- **Next verification step:** Record the native-versus-ETABS period table with the eigen residual.
- **Literature:**
  - L046, PEER Tall Buildings Initiative, *Guidelines for Performance-Based Seismic Design of Tall Buildings Version 2.03*, DOI none recorded. Use: Period inputs for record scaling and step size.

## S04 Frame concrete, reinforcement and confinement

- **Gates:** G04. **Clauses:** NBC105-2025 9.3.1.1; 9.3.3.2; Annex A 4.2.2; Annex A 4.3.
- **Highest gate in repo:** `SOURCE_CHECKED`. **Blocker:** `USER_DECISION`.
- **Modules:** `components/nonlinear_time_history/research_building_materials.py`, `components/nonlinear_time_history/literature_materials.py`, `components/nonlinear_time_history/material_source_sets.py`, `components/nonlinear_time_history/source_purity.py`, `components/nonlinear_time_history/material_draft.py`, `components/nonlinear_time_history/wall_material_review.py`, `components/sections/column_confinement_option.py`, `components/sections/mander_confinement.py`, `components/nbc105/annex_a_rc_detailing.py`
- **Tests:** `tests/test_source_purity.py`, `tests/test_mander_confinement.py`, `tests/test_column_confinement_option.py`, `tests/test_literature_confinement_register.py`, `tests/test_nbc105_annex_a_column_confinement.py`, `tests/test_steel02_coupon_source_integrity.py`, `tests/test_steel02_carreno_reference.py`
- **Verified (container):** Mander values agree with hand arithmetic; the confined core is a switch (default UNCONFINED); both cases are tabulated.
- **Open:**
  - Real column reinforcement is not available; templates fail the Annex A 4.2.2 longitudinal-ratio minimum.
  - Confined case rests on assumed code-minimum detailing (CODE_MINIMUM_DETAILING_ASSUMED_NOT_PROJECT_VERIFIED).
  - Choice of thesis baseline (unconfined or confined) is open.
- **Next verification step:** Run both confinement cases on Windows and report them side by side; replace the assumption with the approved reinforcement register when available.
- **Literature:**
  - L031, J. B. Mander; M. J. N. Priestley; R. Park, *Theoretical stress-strain model for confined concrete*, DOI 10.1061/(ASCE)0733-9445(1988)114:8(1804). Use: Mander confined-concrete stress-strain model (f'cc, eps_cc, eps_cu); not part of NBC 105.
  - L032, J. B. Mander; M. J. N. Priestley; R. Park, *Observed stress-strain behavior of confined concrete*, DOI 10.1061/(ASCE)0733-9445(1988)114:8(1827). Use: Companion experimental observations for the Mander model.
  - L003, Matías Birrell; Rodrigo Astroza; Rodrigo Carreño; José I. Restrepo; Gerardo Araya-Letelier, *Bayesian parameter and joint probability distribution estimation for a hysteretic constitutive model of reinforcing steel*, DOI 10.1016/j.strusafe.2020.102062. Use: Calibration of a hysteretic reinforcing-steel model.
  - L005, Matías Birrell; Rodrigo Astroza; José I. Restrepo; Koorosh Loftizadeh; Rodrigo Carreño; Ramiro Bazáez; Francisco Hernández, *Bayesian inference for calibration and validation of uniaxial reinforcing steel models*, DOI 10.1016/j.engstruct.2021.112386. Use: Calibration and validation of uniaxial reinforcing-steel models.
  - L061, Karthik, M. M.; Mander, J. B., *Stress-Block Parameters for Unconfined and Confined Concrete Based on a Unified Stress-Strain Model*, DOI 10.1061/(ASCE)ST.1943-541X.0000294. Use: Karthik and Mander stress-block parameters for unconfined and confined concrete (Table 1 defaults); read 2026-12-02.
  - L065, S. Popovics, *A numerical approach to the complete stress-strain curve of concrete*, DOI 10.1016/0008-8846(73)90096-3. Use: Popovics stress-strain curve, the basis of the Concrete04 curve; read 2026-12-02.
  - L074, B. D. Scott; R. Park; M. J. N. Priestley, *Stress-strain behavior of concrete confined by overlapping hoops at low and high strain rates*, DOI 10.14359/10875. Use: Modified Kent-Park confinement for overlapping hoops (K, Zm); read 2026-12-02.
  - L075, Murat Saatcioglu; Salim R. Razvi, *Strength and Ductility of Confined Concrete*, DOI 10.1061/(ASCE)0733-9445(1992)118:6(1590). Use: Saatcioglu and Razvi confinement strength and ductility (k1, eps85); read 2026-12-02.
  - L086, Pacheco J.; de Brito J.; Chastre C.; Evangelista L., *Scatter of Constitutive Models of the Mechanical Properties of Concrete: Comparison of Major International Codes*, DOI 10.3151/jact.17.102. Use: EC2, Model Code 2010 and 2017 EC2-draft concrete relations compared for fctm and Ec consistency (register only; no code citation).
  - L087, Ruiz G.; De La Rosa A.; Poveda E.; Zanon R.; Schaefer M.; Wolf S., *Compressive behavior of steel-fiber reinforced concrete in Annex L of new Eurocode 2*, DOI 10.33586/hya.2022.3092. Use: prEN 1992-1-1:2022 plain-concrete relations for eps_c1, eps_cu1 (register only; no code citation; SFRC part not used).

## S05 Shear walls and core

- **Gates:** G05. **Clauses:** NBC105-2025 9.3.1.1.
- **Highest gate in repo:** `SOURCE_CHECKED`. **Blocker:** `WINDOWS_RUN`.
- **Modules:** `components/nonlinear_time_history/wall_topology.py`, `components/nonlinear_time_history/wall_boundary_mapping.py`, `components/nonlinear_time_history/wall_diagnostics.py`, `components/nonlinear_time_history/one_storey_wall_probe.py`, `components/nonlinear_time_history/coupling_beam_probe.py`, `components/nonlinear_time_history/coupled_wall_history.py`, `components/nonlinear_time_history/core_wall_history.py`, `components/nonlinear_time_history/paper_specimen_sources.py`, `components/model/shell_mesh_quality.py`
- **Tests:** `tests/verify_wall_openings.py`, `tests/verify_wall_geometry_preflight.py`, `tests/verify_one_storey_wall_probe.py`, `tests/verify_peer_b3_materials.py`, `tests/verify_project_wall_material_gate.py`, `tests/test_peer_direct_literature_fsam_transfer_20261122.py`, `tests/verify_wall_base_restraints.py`, `tests/test_wall_boundary_mapping.py`, `tests/test_coupling_beam_probe_20261213.py`, `tests/test_coupled_wall_history.py`, `tests/test_core_wall_history.py`
- **Verified (container):** Geometry and opening screens, wall base restraints and PEER specimen transfer are tested; explicit source-bound wall boundary mapping and a native mixed-FSAM small static panel test are implemented and tested.
- **Open:**
  - X-direction first-step failure at 0.005 s (wall AREA:354/482 localised) is unresolved.
  - The W42 separate beam transfers slab load in an isolated static comparison. Project hinge calibration, wall boundary details and whole-building adoption remain open.
- **Next verification step:** Generate the local wall inventory, review actual boundary intervals and run the mapped panel/building; reproduce the published specimen and diagnose ZERO, X, Y and XY separately.
- **Literature:**
  - L006, Kristijan Kolozvari; Kutay Orakcal; John Wallace, *Shear-Flexure Interaction Modeling for Reinforced Concrete Structural Walls and Columns under Reversed Cyclic Loading*, DOI none recorded. Use: FSAM formulation for RC walls and columns.
  - L007, Kristijan Kolozvari; Carlos N. López; Leonardo M. Massone, *Efficient three-dimensional shear-flexure interaction model for reinforced concrete walls*, DOI 10.1016/j.engstruct.2023.116700. Use: E-SFI-MVLEM-3D formulation.
  - L036, Carlos N. López; Leonardo M. Massone; Kristijan Kolozvari, *Validation of an efficient shear-flexure interaction model for planar reinforced concrete walls*, DOI 10.1016/j.engstruct.2021.113590. Use: FSAM validation for planar walls.
  - L047, Kristijan Kolozvari; Kamiar Kalbasi; Kutay Orakcal; John Wallace, *Three-dimensional shear-flexure interaction model for analysis of non-planar reinforced concrete walls*, DOI 10.1016/j.jobe.2021.102946. Use: FSAM extension to non-planar walls.
  - L043, Kristijan Kolozvari; Kutay Orakcal; John W. Wallace, *New OpenSees models for simulating nonlinear flexural and coupled shear-flexural behavior of RC walls and columns*, DOI 10.1016/j.compstruc.2017.10.010. Use: OpenSees wall models for coupled shear-flexure behaviour.
  - L009, Joshua Stokley; Laura N. Lowes, *Evaluation and Calibration of an OpenSees Layered Shell Element Model for Simulating the Earthquake Response of Flexure-Controlled Reinforced Concrete Walls*, DOI 10.55461/AMQF4907. Use: Layered-shell wall model evaluation.
  - L008, Xiaodong Ji; Lei Sun; Shuo Wang; Kristijan Kolozvari, *Seismic behavior and modeling of T-shaped reinforced concrete walls under high axial force ratios*, DOI 10.1002/eqe.4060. Use: T-shaped RC walls under high axial force ratio: axial-load sensitivity; not a calibration of this core.
  - L014, Xiaodong Ji; Xiaowei Cheng; Mengchao Xu, *Coupled axial tension-shear behavior of reinforced concrete walls*, DOI 10.1016/j.engstruct.2018.04.015. Use: Six low-aspect-ratio walls under axial tension and cyclic shear (ji2018.* register values); not this building's walls.
  - L189, Kyoungyeon Lee, *Seismic Response of Eighteen-story Core Wall Building with Force-limiting Connections and Low-damage Coupling Beams*, DOI none recorded. Use: Lee 2022, Sec. 2.6: separate coupling-beam shear hinge and static slab-strip sensitivity.
  - L094, Kristijan Kolozvari; Kamiar Kalbasi; Kutay Orakcal; Leonardo M. Massone; John W. Wallace, *Shear-flexure-interaction models for planar and flanged reinforced concrete walls*, DOI 10.1007/s10518-019-00658-5. Use: SFI-MVLEM calibration inputs (Section 5.2: FSAM eta, alpha, SteelMPF a2, Concrete02 tension); a different element family from L036.

## S06 Dampers: FVD and BRB

- **Gates:** G06. **Clauses:** NBC105-2025 9.3.1.1; 9.3.1.5.
- **Highest gate in repo:** `SOURCE_CHECKED`. **Blocker:** `USER_DECISION`.
- **Modules:** `components/sections/devices.py`, `components/sections/fvd_nonlinear_resize.py`, `components/nonlinear_time_history/device_recording.py`, `components/sections/fvd_placement.py`, `components/sections/taylor_workbook.py`, `components/nonlinear_time_history/taylor_case.py`, `components/nonlinear_time_history/damped_nltha_input_register.py`, `components/nonlinear_time_history/steel02_carreno_reference.py`
- **Tests:** `tests/test_taylor_case.py`, `tests/test_taylor_workbook.py`, `tests/test_native_device_laws_20261201.py`, `tests/test_brb_cumulative_ductility_hysteresis.py`, `tests/test_device_literature_diagnostics.py`, `tests/test_literature_device_register.py`, `tests/verify_device_recording.py`, `tests/verify_device_parameter_finiteness.py`, `tests/verify_fvd_measured_data_calibration_inputs.py`, `tests/test_fvd_prescribed_time_grid.py`
- **Verified (container):** Native OpenSeesPy checks: FVD terminal velocity follows P = Cd v^alpha, the Cd unit conversion gives the same physical force, BRB first-yield force and hardening slope match Fy*A and b*E0, and the BRB cumulative-ductility function is tested; the literature register lists the values and their limits.
- **Open:**
  - Repo FVD C = 700 kN (s/mm)^0.3 is unsupported by the published Table 4 set.
  - BRB a1-a4, b and fy are unsourced in the repo; the published Steel02 set is a frame-study model, not a fit to tested braces.
  - Mapping from k_db,NL to the ViscousDamper K is undecided; no device qualification data.
- **Next verification step:** Decide which published device set to adopt and the K mapping, then run a native single-device cycle test against it.
- **Literature:**
  - L010, Şenol Korkmaz; Murat Serdar Kirçil, *A Procedure for the Estimation of the Supplemental Damping for Design and Retrofit of RC Buildings with FVDs*, DOI 10.3390/buildings16040711. Use: FVD sizing and the Table 4 device set (C, alpha, k_db,NL).
  - L012, Héctor Guerrero Bobadilla; Rodrigo E. Alva Bañuelos; Luis Iván Velasco Enriquez; Amador Terán Gilmore; Danny Arroyo Espinoza; Javer Humberto Vargas Ortiz; Edgar Tapia Hernández, *Cumulative ductility and fatigue life of Buckling-Restrained Braces under severe seismic loading conditions: An experimental study*, DOI 10.1016/j.soildyn.2025.109700. Use: BRB cumulative ductility (Eq. 5) and a Steel02 set from a frame study.
  - L054, Mario Aguaguiña; Ying Zhou; Yun Zhou, *Loading protocols for qualification testing of BRBs considering global performance requirements*, DOI 10.1016/j.engstruct.2019.03.094. Use: BRB qualification loading protocols; per-specimen Steel02 values are not tabulated.
  - L055, Mario Aguaguiña; Ying Zhou; Yun Zhou, *Data supporting the development of loading protocols for seismic qualification of BRBs considering global performance requirements*, DOI 10.1016/j.dib.2019.104803. Use: Data article for the BRB protocol study.
  - L030, Behzad Rouhani; Reza Aghayari; Seyed Amin Mousavi, *Fluid viscous dampers in tackle-damper configuration: An experimental study*, DOI 10.1016/j.engstruct.2024.118927. Use: FVD in a tackle configuration (connection stiffness).
  - L035, Anil K. Chopra; Frank McKenna, *Modeling viscous damping in nonlinear response history analysis of buildings for earthquake excitation*, DOI 10.1002/eqe.2622. Use: Viscous damping modelling in nonlinear response history analysis.
  - L056, Pao-Chun Lin; Toru Takeuchi; Ryota Matsui, *Seismic performance evaluation of single damped-outrigger system incorporating buckling-restrained braces*, DOI 10.1002/eqe.3072. Use: Damped outrigger with BRB, performance evaluation.
  - L053, Patxi Uriz; Stephen A. Mahin, *Toward Earthquake-Resistant Design of Concentrically Braced Steel-Frame Structures*, DOI none recorded. Use: BRB fatigue and concentrically braced frame design.
  - L013, Yongsheng Cao; Yun Zhou; Jiro Takagi; Ke Jiang; Xuesong Deng; Xiaojun Fang, *Experimental and numerical study of buckling-restrained braces configured with out-of-plane eccentricity under cyclic loading*, DOI 10.1007/s11803-024-2282-4. Use: BRB out-of-plane eccentricity: series stiffness, yield force, restraining ratio and CPD (cao2024.* register values).
  - L092, Akcelyan S., Lignos D.G., Hikino T., *Adaptive numerical method algorithms for nonlinear viscous and bilinear oil damper models subjected to dynamic loading*, DOI 10.1016/j.soildyn.2018.06.021. Use: Tested FVD stiffness and Maxwell-model guidance (Akcelyan et al. 2018); does not contain the OpenSees example set.
  - L029, Ali Naseri; Mohsen Amini; Hasan Haji Kazemi, *Seismic responses evaluation of tall tubular structures using viscous dampers in outriggers under far fault excitations*, DOI 10.1007/s41062-024-01574-7. Use: FVD location study in tall tubular structures under far-field motions.
  - L057, Yue Yang; Xin Zhao; Weixing Shi; Jiayue Li, *Optimal Design of Mega-Frame Core Wall Structures Equipped with Viscous Damped Outriggers for Human Comfort Performance under Wind Loading*, DOI 10.1155/2021/6673682. Use: Damped-outrigger optimisation with viscous dampers; the 700 kN/(mm/s)^0.3 value is a product limit, not a seismic calibration.

## S07 Damping model

- **Gates:** G07. **Clauses:** NBC105-2025 8.1.1.5; 9.3.1.5.
- **Highest gate in repo:** `SOURCE_CHECKED`. **Blocker:** `WINDOWS_RUN`.
- **Modules:** `components/nonlinear_time_history/damping_regions.py`, `components/model/analysis_basis.py`
- **Tests:** `tests/verify_damping_regions.py`, `tests/test_rayleigh_mass_audit.py`, `tests/test_rayleigh_direct_clause5_routing.py`, `tests/test_nltha_literature_benchmarks_20261202.py`
- **Verified (container):** Rayleigh coefficients and ratios match Chopra hand calculations (equal to zeta at both reference modes, lower between, higher outside); the 5 % linear cap is enforced; device stiffness damping is removed from device elements.
- **Open:**
  - Reference-mode periods are project inputs, not computed by the modal step in the supplied logs.
  - Whether to use initial or committed stiffness for the nonlinear damping term is a documented modelling choice, not validated.
- **Next verification step:** Record the reference periods taken from the native modal result and report the resulting damping ratio over the first modes.
- **Literature:**
  - L035, Anil K. Chopra; Frank McKenna, *Modeling viscous damping in nonlinear response history analysis of buildings for earthquake excitation*, DOI 10.1002/eqe.2622. Use: Rayleigh and other damping models in nonlinear response history analysis.
  - L045, Finley A. Charney, *Unintended Consequences of Modeling Damping in Structures*, DOI 10.1061/(ASCE)0733-9445(2008)134:4(581). Use: Unintended consequences of damping models: avoid double counting.
  - L046, PEER Tall Buildings Initiative, *Guidelines for Performance-Based Seismic Design of Tall Buildings Version 2.03*, DOI none recorded. Use: Damping guidance for tall-building analysis.

## S08 Ground motions: selection, scaling and input

- **Gates:** G07. **Clauses:** NBC105-2025 9.3.2.1; 9.3.2.2; 9.3.2.3; 9.3.2.4; 9.3.3.
- **Highest gate in repo:** `SOURCE_CHECKED`. **Blocker:** `USER_DATA`.
- **Modules:** `components/nonlinear_time_history/ground_acceleration.py`, `components/nonlinear_time_history/seismomatch_audit.py`, `components/nonlinear_time_history/nbc105_horizontal_input.py`, `components/nonlinear_time_history/nbc105_2025_audit.py`, `components/nonlinear_time_history/soil_c_nltha_suite.py`, `components/nonlinear_time_history/soil_c_physics_preflight.py`, `components/nbc105/clause_09_nonlinear_analysis.py`, `components/nbc105/clause_04_seismic_hazard.py`
- **Tests:** `tests/verify_nltha_ground_acceleration.py`, `tests/verify_seismomatch_audit.py`, `tests/verify_matched_records_no_rescale.py`, `tests/test_nbc105_followup_ground_motions.py`, `tests/verify_soil_c_nltha_suite.py`, `tests/verify_soil_c_physics_preflight.py`, `tests/test_nbc105_clauses_02_03_06_10.py`, `tests/test_record_parser_at2_integrity.py`, `tests/test_nltha_literature_benchmarks_20261202.py`
- **Verified (container):** Clause 9.3.2 rules (time step, target period range, 0.33-3 scale limit, pair rule, run count) match hand arithmetic; the already-matched records are used as supplied without re-scaling.
- **Open:**
  - Pair rule is a project interpretation: the code text scales both components by the lower factor, the repo discards a pair if either independent factor is outside 0.33-3. Needs supervisor confirmation before a pair is reported as discarded by NBC.
  - Original SeismoMatch scale logs and spectrum fit evidence are not verified.
  - NBC 105:2025 Table 4-1 (Soils A-C), Table 5-1 and Table 6-1 re-read is still open.
- **Next verification step:** Obtain the SeismoMatch logs and record the spectrum fit error over the 9.3.2.2 period range for each pair.
- **Literature:**
  - L046, PEER Tall Buildings Initiative, *Guidelines for Performance-Based Seismic Design of Tall Buildings Version 2.03*, DOI none recorded. Use: Record selection and scaling practice for tall-building NLTHA.

## S09 Transient integration and full-record completion

- **Gates:** G07. **Clauses:** NBC105-2025 9.3.2.3; 9.3.2.4.
- **Highest gate in repo:** `SOURCE_CHECKED`. **Blocker:** `WINDOWS_RUN`.
- **Modules:** `components/nonlinear_time_history/building_exploratory.py`, `components/nonlinear_time_history/runner_and_gui.py`, `components/nonlinear_time_history/equilibrated_sparse.py`, `components/nonlinear_time_history/batch_execution.py`, `components/nonlinear_time_history/first_step_transition.py`, `components/nonlinear_time_history/full_record_gate.py`, `components/nonlinear_time_history/failure_evidence.py`, `components/nonlinear_time_history/soil_c_run_matrix.py`, `components/nonlinear_time_history/headless_run_tab.py`
- **Tests:** `tests/test_first_step_transition.py`, `tests/test_nltha_step_clock_contract_20261122.py`, `tests/test_equilibrated_sparse.py`, `tests/verify_full_record_gate.py`, `tests/verify_failure_evidence.py`, `tests/verify_soil_c_run_matrix.py`, `tests/test_integrated_research_nltha_upgrade.py`, `tests/verify_soil_c_case_completion.py`, `tests/test_headless_run_tab.py`
- **Verified (container):** The step clock, first-step transition, full-record completion gate and failure evidence are tested; the 112-config run matrix is generated, never executed here.
- **Open:**
  - All 224 nonlinear histories are not run; no full-record paired result exists.
  - First-step X-wall failure unresolved (see S05).
  - A 0.5 s trial cannot show code compliance.
- **Next verification step:** Run one paired record at full duration on Windows with dt refinement, preserving logs, and record the completion gate output. Use tools/run_nltha_headless.py preflight, plan and run as in docs/validation/20261202_FULL_NLTHA_RUN_RUNBOOK_AND_EVIDENCE.md.
- **Literature:**
  - L028, Frank McKenna, *OpenSees: A Framework for Earthquake Engineering Simulation*, DOI 10.1109/MCSE.2011.66. Use: OpenSees transient analysis framework.
  - L046, PEER Tall Buildings Initiative, *Guidelines for Performance-Based Seismic Design of Tall Buildings Version 2.03*, DOI none recorded. Use: Accepted-state and convergence expectations for NLTHA.

## S10 Response recording and performance outputs

- **Gates:** G08. **Clauses:** NBC105-2025 9.3.3; 9.3.3.1; 5.5.3; 9.3.3.2.
- **Highest gate in repo:** `SOURCE_CHECKED`. **Blocker:** `USER_DECISION`.
- **Modules:** `components/nonlinear_time_history/energy_balance.py`, `components/nonlinear_time_history/member_energy.py`, `components/nonlinear_time_history/component_response.py`, `components/nonlinear_time_history/pilot_recording.py`, `components/nbc105/acceptance.py`
- **Tests:** `tests/test_energy_history_running_peak.py`, `tests/test_history_edge_drift_keys.py`, `tests/test_linear_drift_extrema.py`, `tests/test_nbc105_followup_drift_bases.py`, `tests/test_nbc105_engineering_acceptance.py`, `tests/test_recorder_field_union.py`, `tests/verify_response_recorders.py`, `tests/test_nltha_component_response.py`, `tests/test_damped_pilot_recording.py`
- **Verified (container):** Energy balance closes in the test models. Drift extrema and accepted component channels are tested, and the 0.100 s Kobe pilot recorded both orientations.
- **Open:**
  - No reviewed member or component acceptance limits; the drift screen is not acceptance.
  - The paired 0.100 s pilot does not supply a full-record reference or a verified core/storey common cut.
- **Next verification step:** Agree the performance outputs and limits with the supervisor before any run is interpreted.
- **Literature:**
  - L046, PEER Tall Buildings Initiative, *Guidelines for Performance-Based Seismic Design of Tall Buildings Version 2.03*, DOI none recorded. Use: Performance quantities and acceptance practice for tall buildings.
  - L035, Anil K. Chopra; Frank McKenna, *Modeling viscous damping in nonlinear response history analysis of buildings for earthquake excitation*, DOI 10.1002/eqe.2622. Use: Energy accounting with viscous damping.

## S11 Outrigger variants M0-M6

- **Gates:** G09. **Clauses:** NBC105-2025 9.3.3.
- **Highest gate in repo:** `SOURCE_CHECKED`. **Blocker:** `WINDOWS_RUN`.
- **Modules:** `components/nonlinear_time_history/variant_comparison.py`, `components/nonlinear_time_history/lot_comparison.py`, `components/nonlinear_time_history/soil_c_run_matrix.py`
- **Tests:** `tests/verify_variant_comparison.py`, `tests/test_nltha_lot_comparison.py`, `tests/verify_soil_c_run_matrix.py`
- **Verified (container):** The comparison requires complete matched cases. The conventional/FVD/BRB reader flags differing replacement locations and compares signed response envelopes.
- **Open:**
  - The seven M0-M6 response sets do not exist; devices must be calibrated first (S06).
- **Next verification step:** Produce matched case summaries for M0-M6 with identical geometry, mass, motion and settings invariants.
- **Literature:**
  - L001, Rob J. Smith; Michael R. Willford, *The damped outrigger concept for tall buildings*, DOI 10.1002/tal.413. Use: Damped outrigger concept.
  - L033, Y. Chen; D. M. McFarland; Z. Wang; B. F. Spencer Jr.; L. A. Bergman, *Analysis of tall buildings with damped outriggers*, DOI 10.1061/(ASCE)ST.1943-541X.0000247. Use: Analysis of tall buildings with damped outriggers.
  - L034, Lili Xing; Paolo Gardoni; Ying Zhou; Mario Aguaguiña, *Optimal outrigger locations and damping parameters for single-outrigger systems considering earthquake and wind excitations*, DOI 10.1016/j.engstruct.2021.112868. Use: Outrigger location and damping parameters.
  - L020, S. Dehghani; L. Tobber, *Influence of seismic force reduction factors for wall and outrigger systems on the seismic performance of high-rise outrigger structures*, DOI 10.1016/j.istruc.2025.110897. Use: Force reduction factors for wall and outrigger systems.
  - L056, Pao-Chun Lin; Toru Takeuchi; Ryota Matsui, *Seismic performance evaluation of single damped-outrigger system incorporating buckling-restrained braces*, DOI 10.1002/eqe.3072. Use: Single damped outrigger with BRB, performance evaluation.
  - L017, Faisal Nissar Malik; Chinmoy Kolay, *Optimal parameters for tall buildings with a single viscously damped outrigger considering earthquake and wind loads*, DOI 10.1002/tal.2003. Use: Optimal parameters for a single viscously damped outrigger.
  - L058, Ritik Saxena; S. P. Singh; M. Abdul Akbar, *Determination of optimum design parameters of non-linear damped outrigger system for high-rise buildings*, DOI 10.1007/s42107-022-00507-y. Use: Optimum parameters of non-linear damped outriggers: parameter and placement sensitivity.
  - L095, Connie I. Chen; Jack P. Moehle, *Outrigger Action in Tall Core-Wall Buildings with Flat-Plate Framing*, DOI 10.14359/51740250. Use: Outrigger action with flat-plate framing: effective slab width and stiffness; read in full 2026-12-02.

## S12 Acceptance and thesis-quality gate

- **Gates:** G10. **Clauses:** NBC105-2025 9.3.3.2.
- **Highest gate in repo:** `SOURCE_CHECKED`. **Blocker:** `USER_DECISION`.
- **Modules:** `components/nonlinear_time_history/thesis_quality.py`, `components/model/readiness.py`, `components/model/readiness_dashboard.py`
- **Tests:** `tests/verify_thesis_nltha_quality.py`, `tests/test_nltha_readiness_binding.py`, `tests/test_nltha_readiness_no_placeholder_approval_20261122.py`, `tests/verify_readiness_dashboard.py`, `tests/test_readiness_status_summary.py`
- **Verified (container):** The quality gate and readiness binding refuse auto-discovered placeholders as checked evidence and refuse saving approval with unreviewed nonlinear parameters.
- **Open:**
  - Independent review of member and performance acceptance limits.
  - No step is above SOURCE_CHECKED, so CODE_ACCEPTED cannot be claimed.
- **Next verification step:** After S01-S11 have recorded native runs, have the supervisor review the limits and the full register.
- **Literature:**
  - L038, Enrico Nobile, *Verification and Validation (V&V)*, DOI none recorded. Use: Verification and validation definitions.
  - L039, L. E. Schwer, *Verification and validation in computational solid mechanics and the ASME Standards Committee*, DOI 10.2495/FSI050111. Use: V&V in computational solid mechanics.
  - L044, L. E. Schwer, *An Overview of the ASME Guide for Verification and Validation in Computational Solid Mechanics*, DOI none recorded. Use: Overview of the ASME V&V guide.

## Modules deliberately not mapped

- `depth650_cache.py`: Checks whether a saved modal demand belongs to the same model before a run is counted as a small one. It adds no analysis.
- `depth650_sections.py`: Gives the Depth650_4000 bar schedule to the confined fibre sections. The solver checks of the other steps apply to it.
- `pilot_control.py`: Pauses and resumes a live run between accepted steps and saves its state. It adds no analysis and no acceptance.
- `replay_prefix.py`: Accepted-step reconstruction for an exploratory coupling pilot. The comparison does not qualify the nonlinear structure or its material state.
- `reduced_fvd_reference.py`: Independent coupled Ritz-Maxwell screening reference; not used by the production building NLTHA solver.
- `damped_outrigger.py`: Research runs of M0 to M6 with reviewed outrigger FVD legs. Short trials only; not production NLTHA evidence.
- `wall_coupling_checks.py`: Screens wall piers and coupling beams after research runs. Short trials only; not production NLTHA evidence.
- `full_recorders.py`: Records member envelopes and storey forces of research runs. Checked on a small frame and short trials only.
- `member_histories.py`: Saves member responses of research runs for hysteresis loops. It changes no result.
- `damper_response.py`: Reads force, stroke, speed and energy of the dampers of one finished run for the form and the reports. It changes no result.
- `layout_effects.py`: Compares finished runs of M0 to M6 with the same earthquake, seconds and bars. It reads saved files and changes no result.
- `member_loops.py`: Reads the recorded loop of one member of a finished run for the form and the report. It changes no result.
- `member_states.py`: Counts nonlinear and confined members and compares saved strains with yield. A screen, not acceptance.
- `buckling_braces.py`: Gives the steel outrigger and belt braces compression buckling. Checked on one brace and short trials only.
- `step_performance.py`: Time and iterations of every accepted step. It reads the solver and changes no result.
- `rejected_steps.py`: Lists the joint and members behind each rejected solver attempt. Evidence only; it changes no result.
- `pardiso_system.py`: Solves the same linear equations as UmfPack on several cores. The model, step and convergence test stay in OpenSees.
- `concretecm_correction.py`: Corrects two programming errors in the OpenSees wall concrete, in memory. Checked against a build of the corrected source.
- `peak_window.py`: Picks the seconds around the largest ground acceleration for a sizing trial. The trial is no full record of 9.3.2.
- `wall_steel_plates.py`: Steel plates in the middle of the concrete walls, one thickness for every analysis. Shear by ANSI/AISC 341-22 Eq. H6-1. Not acceptance.
- `aci_wall_shear.py`: Wall shear of nonlinear runs against ACI 318-25 Appendix A in SI units. The mean of the records decides; not acceptance.
- `active_timing.py`: Reads the solved time and speed of a running analysis for the form. It changes no run. Not acceptance.
- `composite_shear.py`: Reads saved pier forces and compares the shear of concrete and steel plate. A screen, not acceptance.
- `record_demands.py`: Compares members of research runs with their design limits over all records. A screen, not acceptance.
- `set_report.py`: Puts the published pages of one earthquake side by side with the linear checks. It adds no analysis and no acceptance.
- `run_page.py`: Writes the published page of one finished run from its saved results. It adds no analysis and no acceptance.
- `member_windows.py`: Finds when each member type is loaded most, on modes that lose stiffness. It gives no design force and no acceptance.
- `member_windows_report.py`: Chooses the seconds of the short trials and writes their tables. It adds no acceptance.
- `window_study.py`: Places the short trials on the linear modes. It gives no member force and no acceptance.
- `bar_pack.py`: Rearranges a verified bar pack for the result tables. It chooses no bar and changes no run.
- `joint_shear.py`: Compares the shear of beam-column joints in saved runs with their strength. A screen, not acceptance.
- `run_health.py`: Reads saved runs and says where they stand. It adds no analysis and no acceptance.
- `designed_reinforcement.py`: Puts calculated bars into the nonlinear sections. Checked on one column section and short trials only.
- `result_book.py`: Draws saved results of research runs. It adds no analysis and no acceptance.
- `material_states.py`: Follows cover, core and bar strains of research runs. A strain comparison, not acceptance.
- `report_tables.py`: Arranges saved results of research runs in tables. It adds no analysis and no acceptance.
- `report_figures.py`: Draws saved results of research runs. It adds no analysis and no acceptance.
- `run_report.py`: Writes the Excel and Word report of a research run. It adds no analysis and no acceptance.
- `outrigger_rom.py`: Independent reduced-order screening of dampers. The building NLTHA solver does not use this model.
- `literature_demo.py`: Educational RC portal demo from published parameters; not part of the building NLTHA path.
- `taylor_native_research.py`: Standalone Taylor FVD trial for a short response-history interval. It provides solver evidence for the linked research case only.
- `taylor_uls_pilot.py`: Full-record comparison of an elastic building and active nonlinear Taylor FVDs. The pilot is outside the nonlinear structural design evidence.

## Source limits

- The literature columns come from `LITERATURE/MASTER_LITERATURE_INDEX.csv`; roles are paraphrased and say what a source supports, not what it proves for this building.
- Several indexed PDFs were not available in full to every session; see `LITERATURE/DEVICES_BRB_OUTRIGGER_CATALOG_20261202.md` for what was actually read.
- User-supplied logs cited above (modal participation, gravity) were not re-run here.
