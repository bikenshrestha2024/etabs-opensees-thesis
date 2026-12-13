# readiness_gui.py — source documentation

**Python source:** [components/model/readiness_gui.py](../../../../components/model/readiness_gui.py)
**Git baseline content SHA:** 780d4cdcbf9e304eab1c28f63bad9907f2fc7a21
**Subsystem:** ETABS geometry/mass/constraint and model assembly
**Priority:** P1 — verify with unit/integration tests

## Responsibilities and contracts
Part of the model implementation subsystem. Check the exact classes/functions, argument names, return structures and imported callers in the linked source before altering its interface. This guide documents engineering verification obligations, not an already-completed API test.

## Source, inputs, units
Document original ETABS export path/SHA, declared kN-m-s model units, stress conversion, local axes, accepted coordinate/section mapping and any third-party scientific input. Do not substitute nominal reinforcement, material grade or a literature benchmark for tested project data.

## Outputs and failure conditions
Capture source commit SHA, model/ground-motion fingerprint, ULS/SLS, record orientation, completed physical duration, solver diagnostics, exception traceback and linked reports. Mark failed or truncated runs and do not include them in thesis rankings.

## Research and standards
Relevant register IDs: R01 R02 R10 R12. Consult [research reference register](../../../00_RESEARCH_REFERENCES.md). These identify potentially applicable publications, not proof of parameter calibration or test reproduction.

## Regression acceptance
Review source syntax and imports, create a focused unit test, then run an isolated OpenSeesPy component or ETABS-comparison benchmark where applicable. For full-building NLTHA require all [thesis acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md).

[Module documentation index](../../00_SOURCE_GUIDE_INDEX.md)


## 2026-11-12 research-vs-production material qualification

The native full-building NLTHA gate checks the model's `OpenSees_Complete_Model_Config_V118.json` for `nonlinear_parameters_reviewed`, `nonlinear_materials_file`, `nonlinear_wall_fsam_tags` and independent qualification evidence. The exploratory builder assigns a PEER-based `Research_Material_Assignment_V161.json` dynamically under a **different copied** analysis model. Its presence is not the same as a reviewed production material file and cannot sign off the original configuration.

The readiness window says `PRODUCTION MODEL ... NOT CONFIGURED` rather than generically implying no literature materials have been implemented. It offers **Create isolated PEER 2015/12 material/FSAM draft (not approval)**. The action creates a new dated copy under the analysis outputs, writes `Research_Wall_Materials.py` and `Research_Wall_Parameters.json` with full source provenance, leaves `nonlinear_parameters_reviewed=false`, does not alter the ETABS EDB or production export and explicitly warns that historical assumed two-curtain 20-mm/200-mm reinforcement is not project-reinforcement evidence.

## 2026-11-23 — evidence suggestions, reviewer metadata and local index

`available_evidence(model_script)` continues returning historical GUI hint text; `with_metadata=True` additionally provides structured source paths for local indexing. `evidence_inventory(model_script)` creates a read-only per-check source inventory with the exact builder SHA, serialized source-model SHA (when available), each candidate file SHA/size and, for saved modal files, source-model identity label. `MATCHING_SERIALIZED_MODEL` is only a source JSON hash match, **not** model equivalence, nonlinear material validation or an engineering PASS. The index always states approved_for_nltha=false. Exporting this report uses a user-chosen local path; no connector or web upload is performed.

The editor separates read-only `AVAILABLE FOR REVIEW` suggestions from independent reviewer-cited references. `review_metadata_problems` checks an explicitly ticked item for a non-placeholder reference, named reviewer and actual ISO date. Review metadata is saved in `review_metadata` in the model-bound JSON, but the review flags are never inferred from filenames/metadata and the 16 physical checks remain user decisions. Unchecked items do not require reviewer metadata. The existing backend's source binding and actual materials/FSAM requirements are unchanged.


## 2026-11-23 — load selected actual source values without repeated typing

The readiness window now has **Load existing project + PEER research values (no manual re-entry)**. This displays an immutable candidate snapshot with selected model source SHA, current model-config load/mass/slab values, actual exported wall property thicknesses, eligible saved gravity/modal summaries, matching modal result provenance, and PEER 2015/12 ConcreteCM/SteelMPF/web-FSAM parameters. A separate **Use these available values in UNAPPROVED draft** action stores the snapshot in the existing model-bound draft; it preserves all human checks/review metadata and does not edit the production model/config, fill absent rebar schedules, set `nonlinear_parameters_reviewed`, approve checks or start a solver. Reference: [readiness_available_values.py.md](readiness_available_values.py.md).

## Window layout (2026-11-28)

The readiness window now opens with status chips (checks confirmed, evidence references, material file, wall FSAM tags, parameter review, approval), computed by the pure helper `readiness_status_summary`; green, amber and red reflect the values on screen and the model config, and a USER_DECLARED parameter review shows amber ("declared, trial only"). Buttons sit in three panels: 1 Evidence, 2 Material model, 3 Review and approval. Each of the 16 checks uses three compact rows (checkbox, evidence found, your reference with reviewer and date). Button labels were shortened; behaviour is unchanged and nothing is approved by the layout. The Tk layout could not be rendered in the build environment (no tkinter), so it has been compiled and its logic unit-tested only.

## 2026-11-29 — exploratory discovery hint is not reviewer evidence

`available_evidence` generates `AVAILABLE FOR REVIEW ONLY:` for exploratory material assignments, but `_is_reviewed_evidence_reference` previously excluded only `AVAILABLE FOR REVIEW:`. The validator now rejects both prefixes (including case/whitespace normalization already present). This applies to status counts, manual saving and bulk review, not just the hint display. The isolated copied helper regression reproduced 1 failure / 1 pass before the change and 2 passes after it. The existing review-metadata test module now includes both cases. No material model, support, gravity, seismic weight or approval prerequisites changed. Native Tk/ETABS and full-record solver validation were not executed.


## 2026-12-04 — canonical modal discovery cap removed

The read-only modal hints now include all discovered canonical ULS/SLS result paths rather than only the first 30 sorted paths per state. The direct-values collector independently rejects ambiguous or incomplete evidence. Other non-modal legacy hint limits and full path review are still outstanding.

## Canonical signed P–Delta evidence

The readiness inventory includes the root signed elastic result `OpenSees_IS16700_Initial_PDelta_Results.json`. It uses the time-history evidence checker to compare the saved input fingerprint with the selected model, configuration, static inputs and saved runtime. A matching elastic fingerprint supports review of the static diagnostics. Transfer to the nonlinear history remains an independent verification item.
