# NLTHA readiness: reference map for the 16 checks (2026-11-28)

Purpose: tie every check in the readiness window (`READINESS_CHECK_KEYS`) to the governing clause of NBC 105:2025 and to the uploaded literature already indexed in this repository, and state what each source does and does not support. A source supplies a formulation, a clause or a specimen. It does not approve this model. Approval stays a human decision recorded in the manifest (see [NLTHA_READINESS_WORKFLOW.md](NLTHA_READINESS_WORKFLOW.md)).

## What was read for this note, and what was not

| Source | Status in this session |
|---|---|
| NBC 105:2025, official PDF supplied by the user (138 pages) | Read directly. Clause numbers and requirements below were checked against its text. |
| Papers U01–U15 and R01–R13 | Not re-read. The original PDFs are private copies that are not in the repository and were not attached to this session. They are cited only at the level the repository's own records give: [UPLOAD_CANONICAL_INDEX_20261114.csv](../LITERATURE/UPLOAD_CANONICAL_INDEX_20261114.csv), [UPLOADED_PDF_TO_ENGINEERING_GATES_20261114.md](../LITERATURE/UPLOADED_PDF_TO_ENGINEERING_GATES_20261114.md) and [00_RESEARCH_REFERENCES.md](00_RESEARCH_REFERENCES.md). Verification levels there are mostly SOURCE_HEADER_READ. |

Citation policy: paraphrase, at most one short quotation per source, no copying of tables or figures.

## NBC 105:2025 requirements for nonlinear time history (verified against the PDF)

| Clause | Requirement (paraphrased) |
|---|---|
| 9.3 | Direct numerical integration of ground-motion acceleration histories. |
| 9.3.1.1 | Three-dimensional model; includes post-elastic hysteretic behaviour, significant yield, strength and stiffness degradation and pinching; at least a bilinear element law. |
| 9.3.1.2 and 5.2 | Gravity loads follow clause 5.2 (Table 5-1 factors on live load); see the separate full 1.0D + 1.0L benchmark in the project contract. |
| 9.3.1.3 | P-Delta effects included. |
| 9.3.1.4 | Inherent torsion from centre-of-mass and centre-of-rigidity offset included. |
| 9.3.1.5 | Hysteretic energy dissipation of elements is part of the damping treatment. |
| 9.3.1.6 | Basements: model extends to the foundation and motion is applied there. |
| 9.3.2.1 | Torsionally sensitive 3D structure: at least three pairs of orthogonal motions. |
| 9.3.2.2 | Target spectrum is the elastic site spectrum divided by the ULS overstrength factor; match between Tn and the square root of Rμ times T1; scale factors between 0.33 and 3; for pairs the lower factor scales both components. |
| 9.3.2.3 | Apply at supports; orthogonal principal axes; two analyses per pair with directions interchanged. |
| 9.3.2.4 | Time step no larger than the record step and no larger than the smallest of T1/100, Tn and 0.01 s. |
| 9.3.3 | Fewer than seven records: maximum; seven or more: average. |
| 9.3.3.1 and 5.5.3 | Inter-story drift limits 0.025 (ULS) and 0.006 (SLS); 5.5.3 asks for effective stiffness properties from clause 3.4. The cross-reference from 9.3.3.1 points to a different section (printed text), so cite 5.5.3 for the limits. |
| 9.3.3.2 | Inelastic deformation demands within limits of the material standards. |
| 8.1.1.5 | For the elastic case, linear viscous damping not above 5%. |

## The 16 checks

"Evidence state" is taken only from files the user supplied on 2026-11-28 (modal and MRSM logs, the readiness window screenshots, the config). It is a pointer for the reviewer, not a sign-off.

| Check key | Governing clause | Literature indexed in the repo | What the literature supports | Evidence state (2026-11-28 supplied files) |
|---|---|---|---|---|
| etabs_topology_and_story_mapping_reviewed | 9.3.1.1 (3D model) | U03, U09 (verification and validation), U04 (ETABS-to-OpenSees workflow) | The need for independent verification of a converter. Not equivalence of this converter. | Source geometry and story files exist for review. |
| wall_opening_and_coupling_beam_mesh_reviewed | 9.3.1.1 | U14, U13 (3D wall models), R12 (coupled walls with openings), R13 | Modelling approaches for walls and coupled walls. Not this building's opening mesh. | Area audit file exists; mesh review is open. |
| wall_nonlinear_materials_and_reinforcement_cited_calibrated | 9.3.1.1 | U12 (PEER 2015/12 App. B.3), U08, U14 | A published specimen card (ConcreteCM, SteelMPF, FSAM web values) as a research transfer. | Config had no material file, no FSAM tags, parameters not reviewed. The PEER draft and the in-place apply button supply a trial transfer only. |
| frame_concrete_and_rebar_materials_reviewed | 9.3.1.1, 9.3.3.2 | R01 transfer limits; material evidence policy in 00_RESEARCH_REFERENCES.md | Nominal values are not measured data. | Open. |
| slab_and_diaphragm_idealization_compatible | 9.3.1.1 | U05, U15 (shell elements) | Shell element formulation benchmarks only. | Config and diaphragm audit exist; compatibility review is open. |
| area_and_frame_gravity_loads_reconciled_to_etabs | 9.3.1.2, 5.2 | none beyond the NBC | Load accounting is a code and model matter. | Total gravity closes to 0.0003 kN; per-support redistribution up to 768.045 kN (6.41%) is unexplained. Native self-weight option is not verified. |
| seismic_mass_reconciled_to_etabs_by_storey | 5.2, Table 5-1 | none beyond the NBC | Seismic weight is D plus 0.3 L for this occupancy (roof live nil). | Preload factors D 1.0, L 0.3, roof L 0.0 match Table 5-1; ETABS storey-by-storey reconciliation is open. |
| support_conditions_and_foundation_assumptions_reviewed | 9.3.2.3, 9.3.1.6 | U03, U09 | Verification practice. | 32 physical supports plus 44 mesh points; native edge and constraint transfer is NOT_VERIFIED in every log. |
| is16700_initial_pdelta_plus_minus_cases_completed | 9.3.1.3 | project-required supplemental source (IS 16700), not part of NBC | Supplemental only; NBC 105:2025 governs. | No signed P-Delta cases among the supplied files. |
| p_delta_and_gravity_preload_completed | 9.3.1.2, 9.3.1.3 | U11 (PEER TBI) | Gravity first, then dynamic analysis, is standard practice. | Gravity preload passed in the modal and MRSM logs (20 steps, equilibrium error about 6e-12%). Solver pass is not engineering acceptance. |
| modal_periods_modes_and_mass_participation_reviewed | 9.3.2.2, 9.3.2.4 | U10, U11 | Period inputs for scaling and step size. | 40 modes; mass participation 91.73% (X) and 91.30% (Y); mass-coverage pass reported with native model unverified. |
| brace_fvd_brb_case_matches_selected_scenario | 9.3.1.1 | R05, R06 (FVD), R07, R08 (BRB) | Device behaviour in their own tests. No data for this model's devices. | Scenario selection needs review. |
| device_properties_cited_calibrated_or_devices_disabled | 9.3.1.1 | R05–R08; PEER 2015/12 has no device data | A device needs its own citation, or must be disabled. | Open; disable devices for a wall-only trial. |
| rayleigh_damping_and_device_damping_not_double_counted | 9.3.1.5, 8.1.1.5 | U10 (Charney 2008) | Damping models can have unintended effects; do not double count. | Rayleigh periods came from GUI inputs, not computed by the modal solver. |
| single_element_and_wall_benchmark_checks_passed | 9.3.1.1 | U12, U08, U13, U14 | Specimen benchmarks the wall model can be checked against. | Open. |
| record_pair_units_scales_and_nbc_limits_reviewed | 9.3.2.1 to 9.3.2.4 | project record set (eight Soil C pairs per AGENTS.md) | The code limits above. | Pending. A 0.5 s Kobe trial covers none of the 0.33 to 3 scale, 7-record or full-duration requirements. |

## A 0.5 s Kobe trial: what it can and cannot show

It can show that the model builds, takes the gravity state, and integrates without numerical failure for the first 0.5 s. It cannot show NBC 105:2025 compliance: clauses 9.3.2.1 (record count), 9.3.2.2 (scaling) and 9.3.3 (evaluation) need the full record set. Label it a numerical trial, not calibration.

## Related documents

[00_NBC105_2025_NONLINEAR_RESEARCH_IMPLEMENTATION.md](00_NBC105_2025_NONLINEAR_RESEARCH_IMPLEMENTATION.md), [NLTHA_READINESS_WORKFLOW.md](NLTHA_READINESS_WORKFLOW.md), [00_RESEARCH_REFERENCES.md](00_RESEARCH_REFERENCES.md), [../LITERATURE/Codes_Standards/V125_ASSEMBLY_WARNING_REFERENCES_20261128.md](../LITERATURE/Codes_Standards/V125_ASSEMBLY_WARNING_REFERENCES_20261128.md).

See also the step-by-step register [validation/20261202_NLTHA_VV_REGISTER.md](validation/20261202_NLTHA_VV_REGISTER.md).
