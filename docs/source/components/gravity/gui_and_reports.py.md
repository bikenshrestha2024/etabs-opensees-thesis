# gui_and_reports.py — source documentation

**Python source:** [components/gravity/gui_and_reports.py](../../../../components/gravity/gui_and_reports.py)

**Verified wall-edge gravity.** The run control automatically resolves the complete set of project-owned mesh archives and its native ETABS reference. The files must match the selected project source. The saved result selector shares one workspace, model and load profile across the reaction field, plots, output folder and direct ETABS comparison. The automatic view prefers the first available verified mesh for physical-32 full gravity. The builder view identifies the stiffness basis of each saved run. [Native gravity workflow](native_edges.py.md)

**Analysis Excel lots.** The incremental picker validates workbook roles and worksheet ownership in a background worker. Its analysis-only read calls the existing SQLite reference importer with the chosen workbooks, independently of beam parts. The verified owner of `Joint Reactions` supplies the offline reaction comparison. [Excel source selection](../inputs/etabs_excel_selection.py.md)
**Git baseline content SHA:** 05de2fb0d5a91641fb4ea9ddb5ef7e0edb45d4b3
**Subsystem:** Gravity-load and support equilibration
**Priority:** P1 — verify with unit/integration tests

## Responsibilities and contracts
Part of the gravity implementation subsystem. Check the exact classes/functions, argument names, return structures and imported callers in the linked source before altering its interface. This guide documents engineering verification obligations, not an already-completed API test.

## Source, inputs, units
Document original ETABS export path/SHA, declared kN-m-s model units, stress conversion, local axes, accepted coordinate/section mapping and any third-party scientific input. Do not substitute nominal reinforcement, material grade or a literature benchmark for tested project data.

## Outputs and failure conditions
The selected output root contains `Gravity_Case_Reaction_Index.json` and
`Gravity_Output_Index.txt`. `_selected_result_path` verifies the selected model,
load profile and support condition before PDF export, direct ETABS comparison or
manual evidence packaging. Nested diagnostic and batch results are consumed at
their actual paths. Missing or stale cases produce an explicit message instead of
substituting another condition.

Run controls occupy the first action row, with the selected profile and support
strategy visible; report/comparison tools occupy the second row. Both run buttons
are disabled during a run. `GRAVITY_CASE_START`, `GRAVITY_CASE_COMPLETED` and
`DUAL_GRAVITY_DONE` distinguish solver completion, source-load reconciliation and
ETABS validation status. Dialog line breaks use actual newlines.

Capture source commit SHA, model/ground-motion fingerprint, ULS/SLS, record orientation, completed physical duration, solver diagnostics, exception traceback and linked reports. Mark failed or truncated runs and do not include them in thesis rankings.

## Research and standards
Relevant register IDs: R10. Consult [research reference register](../../../00_RESEARCH_REFERENCES.md). These identify potentially applicable publications, not proof of parameter calibration or test reproduction.

## Regression acceptance
Review source syntax and imports, create a focused unit test, then run an isolated OpenSeesPy component or ETABS-comparison benchmark where applicable. For full-building NLTHA require all [thesis acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md).

[Module documentation index](../../00_SOURCE_GUIDE_INDEX.md)

## 2026-11-12 verified support-case default and labels

**Revised gravity diagnostic GUI default (at author's explicit request): `32 nonzero-reaction nodes (diagnostic)`**; underlying solver mode is `ETABS_NONZERO_REACTION_DIAGNOSTIC`. This is NOT an equivalent ETABS analysis-mesh representation; the separate modal/MRSM/TH production baseline continues using exported `ETABS_SOURCE_SUPPORTS` with 76 source-point restraints until native ETABS auto-mesh and interpolation constraints are independently matched. The 32-node menu is now `32 nonzero-reaction nodes (diagnostic)` (`ETABS_NONZERO_REACTION_DIAGNOSTIC`); it **releases 44 originally restrained source-export wall-base nodes**, even if the exported ETABS gravity case shows zero reactions there. The 97-node option is labeled `97 wall-base idealization (sensitivity)` (`CONTINUOUS_WALL_BASE_FIXED`) and **adds 21 new fixed wall-base mesh nodes**, not assumed source EDB restraints. Previously saved display labels and all stable solver IDs remain backward compatible.

This GUI change does not change a source EDB, exported mesh, support stiffness, physical load or an old solver run. For a new analysis, it changes the selected **boundary-condition case** by default to the one closest to the exported source restraint DOFs; native ETABS actual analysis meshing and DOF propagation still require confirmation. The 32/76/97 source review and original data are recorded in [20261112_32_76_97_SUPPORT_AND_LOAD_PATH_REVIEW.md](../../../../REVIEW_MAIN/01_GRAVITY/20261112_32_76_97_SUPPORT_AND_LOAD_PATH_REVIEW.md).

**Validation:** `sum(Rz) = applied` for each completed run only demonstrates internal gravity equilibrium. It does not demonstrate that all support reactions are individually comparable. For the uploaded 2026-11-12 reference solve the 44 formerly restrained nodes carry 104,463.013534 kN in the 76 case and the new 21 fixed nodes carry 30,032.220953 kN in the 97 case. These are not negligible reaction transfers.

## 2026-11-12 mesh-node mechanics correction

The initial 76-node gravity GUI default was too definitive because actual ETABS wall auto-mesh may propagate source restraints and may enforce multi-master edge interpolation. Conversely, the user's 32 original reaction-bearing nodes are not necessarily a complete mesh boundary-value problem. **32 is only the requested default screening case in this GUI**, not a source-validated substitute for all modes. See [mesh support + slab load-path validation](../../../../REVIEW_MAIN/01_GRAVITY/20261112_MESH_SUPPORT_AND_SLAB_TRANSFER_VALIDATION.md). No source node, beam, shell or restraint data is deleted.
\n## 2026-11-12 — Gravity GUI hierarchy and readable process status\n\n**What:** user-facing gravity actions are grouped into three action tabs: Review saved results, Verify ETABS and load path, Reports and evidence. The original callbacks remain in place. Duplicate support-reaction selection has one home in the Matplotlib plots toolbar.\n\n**Why:** previous multi-row controls repeated similar comparisons and crowded buttons at 100%/125% DPI; the log had no explicit scrollbars. **How:** use a nested ttk.Notebook for action grouping; a text-and-color process-only state with blue RUNNING, green FINISHED, red BLOCKED and neutral IDLE; add both vertical and horizontal ttk.Scrollbar to the existing Text log, with full-copy, jump-start and jump-latest controls.\n\n**When:** any gravity run, export or review; **Where:** `components/gravity/gui_and_reports.py`; **Which:** all saved 32/76/97 cases, source EDB/export paths and current output index stay unchanged; **Who:** UI maintainer tests callbacks and desktop scrolling, structural reviewer checks physical analysis gates.\n\n**Testing:** `python -m unittest discover -s tests -p 'test_gravity_gui_action_layout.py' -v` plus repository CI. Actual Windows/Tk high-DPI visual test remains **PENDING**. A green FINISHED status is merely exporter/solver process completion, **not** code or ETABS load-path acceptance. [Detailed engineering interpretation](../../../../REVIEW_MAIN/01_GRAVITY/20261112_GRAVITY_GUI_AND_LOAD_PATH_EVIDENCE_REVIEW.md).\n
**Additional process states:** `MISMATCH` uses the same red warning as `BLOCKED`, `CANCELLED` amber and neutral `IDLE` grey. All states include words to retain accessibility and distinguish process success from engineering acceptance. Tests in `test_gravity_gui_action_layout.py` cover each mapping.



## 2026-11-15 clear-beam rebuild tool location

The optional clear-beam rebuild GUI previously inferred its Python script search root from `Path(__file__).parents[2]`, which is wrong when this component is exec-loaded via `OpenSees_Gravity_GUI_V110.py`. `_runtime_repo_root()` now resolves the actual `components/gravity/gui_and_reports.py` source through `_component_source` if a facade is active, preserving the existing exported-runtime and downloaded-repository fallbacks when no live `tools/REBUILD_VERIFIED_CLEAR_BEAM_MODEL.py` is present. No source EDB, output result or gravity load quantity was changed by this correction.
# Gravity and NBC handoff

The launcher shows the selected export for Gravity and NBC. Gravity chooses the workspace from the selected model and preserves verified saved cases from the earlier shared layout. Rebuild actions can use the original export recorded by a saved canonical rebuild. The elastic comparison picker opens at the repository's available review JSON folder or the selected export and still requires explicitly reviewed settings.

The saved comparison plots use the minimum nodal vertical displacement at each storey, with separate markers. Legacy exports without storey metadata show mesh levels. This plot represents an elevation envelope, so adjacent points can come from different nodes.

2026-11-26: generated gravity runner snapshots the registry's model-input fingerprint list before model build and rechecks after reaction recovery; any detected input change during the solve blocks success publication. The shared registry validates the recorded digest(s) for both single and dual support-case runs. No load, restraint, solver or stiffness equations changed.

2026-11-26 — Rebuild selection: the explicit automatic elastic rebuild action uses the existing state-specific diagnostic JSON (the documented repository ULS diagnostic is a ULS-only fallback). Custom JSON remains a separate action; the selected state must be present. Original export staged/registered assignment evidence is reused for rebuilt models. Candidate workbooks must contain all eight native assignment sheets before the subprocess starts; the actual beam crosswalk still decides verification. Missing evidence opens one workbook picker in the selected source/EDB/table folder rather than the JSON documentation directory. Changing original export clears prior GUI workbook selections. No physical settings or support scenario is changed by this dialog routing.

2026-11-26 — An explicit Rebuild + run selected gravity case action invokes the existing immutable elastic rebuild and then the standard gravity solver, retaining source, support and load-coverage checks. Primary workbook-derived 32-node comparison distinguishes global and pointwise mismatch; the UI warns even with balanced total FZ when the pointwise numerical screen fails. Native equivalence remains unaccepted.

## 2026-11-27 — independent six-DOF solved interface resultants

After the existing full-gravity load ledger reconciliation, the export recovers all six interface components from saved global element end forces using the canonical load-path module. Two Excel tabs show cuts and original source object contributions, and the separate JSON is included in the existing gravity evidence bundle. Requires complete source connectivity and all six support reaction components; old incomplete results must be rerun. No source EDB or solver inputs are changed. See [load path formulas](load_path_formulas.py.md) for signs, axes, coordinate origin and limitations.


### Combined reference workflow

Multi-select retains complementary analysis and separate beam files. Build combined reference invokes the canonical importer in a worker and writes a private SOURCE_ONLY run with log and verified index. Case status remains INCOMPLETE for native acceptance. The independent beam consolidation action confirms the exact selected gravity case and reports excluded rows. No native solver is invoked.
## Elapsed operation time

The gravity worker measures the native process and reads its outcome before recording completion. The same log includes per-scenario solver time, the verified wall-edge batch, source-load reconciliation, and direct native ETABS comparison. Workbook and figure export retain their separate timing. A nonzero exit or unavailable solver result records failure.

## 2026-12-21 — gravity response files linked for Studio

Before a gravity result is linked for OpenSees Studio, `runner_source.gravity_result_files` adds the member- and shell-action files
that `Gravity_Result_V110.json` lists in `response_files`.
