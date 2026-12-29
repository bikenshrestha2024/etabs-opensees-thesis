# assembly.py — source-model assembly and E-SFI node orientation

The [pinned CHS trial](../../../validation/20261228_TAPER17/BraceBasis/README.md) uses the configuration and frame tag `CHS_IS800_PIN_V1`. The builder checks pin geometry, section and steel properties for linear and nonlinear branches. Separate ETABS stiffness overrides cannot modify a tagged trial. Buckling installation must precede gravity.

Only the [inner jamb research build](core_trial.py.md) maps coordinates after subdivision and before frame intersection, self-weight, mass and load integration. The parent slab audit uses the same mapped coordinates. All other assemblies retain their original mesh.

The V trial uses actual lower beam nodes before mass and weight assembly. The existing inverted V uses the upper beam. See [geometry verification](outrigger_layout.py.md).

The opt-in [chevron trial](outrigger_layout.py.md) runs immediately after meshing. Final leg connectivity, local axes, section properties and length enter offsets, equivalent loads, self-weight, seismic mass and the solver. The source topology remains the X reference. The conversion report records every relocated head in `inverted_v_steel`.

For a [fixed opening sensitivity](wall_effective_stiffness.py.md), only the identified elastic headers use separate section keys. Search stage logs for `[HEADER SHELL E TRIAL]` to verify the limit state, object count and multiplier. The existing linear and nonlinear defaults are unchanged.

For a derived elastic layout, the assembly resolves the [wall-edge plan](elastic_wall_edges.py.md)
after identity verification and before attaching elastic links. The nonlinear
wall formulation has separate geometry and material requirements.

**Implementation:** [assembly.py](../../../../components/model/assembly.py), notably `_wall_panel_nodes`, `_mesh_areas` and `build_complete_model`.

`build_complete_model` writes the generated solver element map to `element_map_output` when the caller supplies one. Stage 38 directs it to the orientation result folder. Other callers still receive `OpenSees_Complete_Element_Map_V118.json` in the existing model folder.

Each registered opening member uses one analysis representation. Shell mode assembles the spandrel panels. Coupling-beam mode skips those source panels, assembles the beam segments, shear hinge and connection elements, and checks for a pre-existing area entry before writing the hinge mapping. The source spandrel ID remains available for geometry and demand traceability. [Coupling-beam source guide](lintel_beam_hinge.py.md)

The verified wall-edge gravity route continues to use thin floor elements in the elastic ULS physical-32 full-gravity build with preload disabled. It returns the assembled applied load from the current profile. Source edge constraints and their solve are owned by [the gravity route](../gravity/native_edges.py.md).

The [linear foundation solver](../nbc105/linear_foundation_combinations.py.md)
requests `first_order=True` with unloaded elastic assembly to support linear
superposition. Frame transformations are linear in that build.

- **Source:** actual ETABS export geometry, family tags, material/section records, wall quads and opening mesh, kg/kN-m-s consistency.
- **Geometry contract:** wall quad must be bottom-first; i→j wall width horizontal; i→l storey height vertical upward; 4 counterclockwise corners, normal and nondegenerate area. Correct source *node topology* is essential; no automatic triangulation/reconstruction of nonparallelogram wall openings.
- **Numerical element:** `ops.element('E_SFI_MVLEM_3D',tag,*nodes,m,'-thick',...,'-width',...,'-mat',...,'-Density',0.)`. Width uses actual i–j distance in metres; do not use diagonal or storey-height length. Mass is assigned separately to nodes and must be audited against ETABS source.
- **Material warning:** Current research constructor still assigns nominal unconfined frame and PEER/M30 wall benchmark values. It does NOT implement validated boundary/web project material cards; the thesis intent is now correctly blocked at source input, not an auto-approval.

**Native evidence needed:** project ETABS model and openings schedule, verified frame/wall reinforcement and confinement, source gravity/mass, individual FSAM cyclic wall element and full 3D core. Do not repair a nonfinite value by silently inventing stiffness or altering source geometry. [P0 review](../../../review/01_WALL_GEOMETRY_MATERIALS_FIRST_STEP.md).

Source: [OpenSees E-SFI 3D](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/E_SFI_MVLEM_3D.html); [NBC 105:2025](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf) §§9.3.1–9.3.3.

## Near-coincident lines during wall refinement

Adjacent generated lines sometimes resolve to the same nodes at the
assembler's eight-decimal coordinate precision. The mesher omits a
strip when both corresponding edges collapse to the same node pairs
and the nominal separation is at most 20 nm. It reports a source-area
and node-tag error for a partially collapsed cell. Authored node IDs and
the source-coordinate identity checks still apply. The retained floor
shells continue to meet the existing wall edge nodes.

The [Export 5 Kobe workflow](../../../validation/20261218_EXPORT5_KOBE_NLTHA_WORKFLOW.md)
records why this mattered in the source-matched mesh sensitivity.

2026-11-10 publication: runtime workbook packaging delegates to
`copy_project_workbooks` in the canonical inputs module. New exports receive
only the three small calculator/scaling workbooks under excel/source and a
verified private source registry where available. Large ETABS tables remain
referenced. No model assembly, stiffness or solver equations changed.


## 2026-11-15 verified context contract source review

Direct-import prepare_complete_export previously defaulted runtime_dir to components/model instead of actual project/runtime root; original root facade happened to work. Modal input populate(gui,Path(__file__).parent,folder) likewise depended on facade. Both now use _runtime_repo_root. Do not touch __file__ strings inside generated model/GUI scripts; those belong to generated-runtime context. No geometry or element physics changes.

Scope of tests: synthetic direct-module import, exec-root facade, exported-runtime facade path consistency in `tests/test_facade_runtime_context.py`. No native ETABS/OpenSees, source workbook or full engineering model was executed in these path-only regressions.


## 2026-11-15 exact integer mesh-grid contract

`_mesh_areas(..., floor_subdivisions=...)` now rejects floats, booleans, missing or malformed values **before meshing**. The source/assembly contract preserves exact integral subdivisions 2–16 (including exact decimal strings such as `"8"`); it must never silently convert an input like `8.9` to `8`. Unlike the comparative 4/8/16 study, this general source mesher is intentionally not restricted to 4/8/16. Source ETABS geometry, model parameters, stiffness, gravity/mass factors and wall topology remain unmodified. Synthetic `tests/test_model_mesh_case_workflow.py` checks the early failure and accepted 2/4/8/16 cases; actual wall/shell gravity convergence and ETABS parity still require native model evidence.


## 2026-11-15 — ETABS 6-DOF release provenance for 112 pinned-brace candidates
The V118 complete export report now includes `hinged_brace_release_review` with ETABS frame unique object ID, topology preview tag, *actual* assembled frame segment integer tags, physical source section/category and raw ETABS `GetReleases` arrays. This is an additional audit schema: existing warnings remain and constitutive formulations are unchanged. No bracket from a source BRACE to CO/BT/CT is assumed, and no edited device calibration is accepted. The elastic `elasticBeamColumn`, exploratory `corotTruss + Steel01`, and reviewed nonlinear blocking behavior are intentionally distinguished, with native engineering acceptance unresolved. Source-only contract regression is in `tests/test_area_folder_and_hinged_brace_review.py`; review case document in `REVIEW_MAIN/00_MODEL/20261115_AREA_HINGED_BRACE_AND_MESH_EVIDENCE.md`.


## 2026-11-15 researcher-adopted pin-ended diagonal assumption

The researcher has approved **retaining the existing ETABS pin-ended steel diagonal outrigger-brace assumption provisionally** while progressing source comparison and exploratory studies. This is **not** acceptance of the 112 members as physically verified pins, nor a blanket hinge for chord, belt, core/panel-zone, cap-truss or peripheral-column connections. The decision record [DB-OUT-2026-11-15-01](../../../../REVIEW_MAIN/00_MODEL/20261115_PROVISIONAL_HINGED_OUTRIGGER_BRACE_DESIGN_BASIS.md) grounds this modeling choice in the CTBUH outrigger guide §§2.2/2.8 and Jin Mao §3.5 example, Gunda & Anthugari (2022), and general truss/FEM mechanics (Shrikhande); these sources **do not** explicitly calibrate this ETABS member-end release pattern. Existing `GetReleases` parsing, elastic beam rotational releases and exploratory axial truss remain unchanged. The reviewed nonlinear `hinged_brace` rejection remains in force pending source connections, native benchmark, nonlinear buckling/connection and device calibration.


## 2026-11-17 — completed elastic brace IDs and assembly progress

Per-member elastic messages are now emitted after successful model-data
assembly using the actual `solver_element_tags` already recorded by the frame
segment loop. The pre-assembly identity string is retained for unsupported
release errors only. Completed members record
`elastic_status=ASSEMBLED_SOURCE_END_RELEASES`; they no longer claim their tags
are pending or conflate elastic source releases with nonlinear hinges.
The separate reviewed nonlinear warning and
`BLOCKED_UNVERIFIED_CONNECTION_AND_BRACE` status remain: neither source
releases nor a successful elastic export calibrates connection behavior,
compression buckling or cyclic fracture. No constitutive equations changed.

`prepare_complete_export(..., progress=None)` accepts an optional single-string
callback alongside existing stdout logging. Phase starts/completions and frame
heartbeats can reach a GUI queue without redirecting process-wide stdout.
Runtime packaging and mapping-workbook generation also report their stage.
Callbacks run synchronously in the caller's worker thread and must be quick;
they must not touch Tk widgets directly. Existing callers need no changes.

The synthetic complete-export fixture in
`tests/test_area_folder_and_hinged_brace_review.py` checks a source brace split
into two assigned tags, raw release preservation, completed elastic messages,
nonlinear blocking and phase callbacks. This is solver-free assembly evidence,
not a native element or project calibration test.


## 2026-11-17 — keep wall and floor restraint propagation independent

`_resolve_refined_wall_supports` applied the opt-in confirmed WALL propagation
policy to every area polygon, including floor edges. It now ignores explicit
non-wall categories and horizontal polygons. Unclassified legacy vertical wall
quads remain compatible. Source-only supports and the explicit source-confirmation
requirement are unchanged; this correction does not enable propagation or alter
existing saved models. Synthetic tests in `tests/verify_wall_base_restraints.py`
check a restrained floor edge receives no added nodes, while a confirmed vertical
wall edge still does. Exact ETABS analysis-node restraints and source hashes must
be verified independently; a screenshot of a setting is not a per-object source
manifest or a native equivalence result.

## 2026-11-21 story-weight ledger follows the §5.2 mid-height rule

The story ledger (`NBC105_ESM_Story_Weights_Assembled_V118.csv`) now assigns each active node's weight with `storey_index_for_elevation` ([clause 5 module](../nbc105/clause_05_dynamic_characteristics.py.md)): weight below the mid-height between adjacent floors goes to the lower floor, otherwise to the upper floor. Nodes at or below the first floor stay with floor 1; nodes at or above the roof go to the roof. Total weight is unchanged; per-storey Wi change, so exports must be re-assembled. Weight-to-mass conversion and its inverse use the shared `GRAVITY_M_S2` (9.81 m/s^2, USER_DECISION 2026-11-21; NBC 105:2025 prints 9.81, see the [constants guide](../nbc105/constants.py.md) and the [compliance matrix](../../../nbc105/clause_05_dynamic_characteristics_matrix.md)); the numeric value is unchanged.

## 2026-11-22 — source-point identity fail-closed preflight

Before assembling a conforming shell grid, `_mesh_areas` now calls `components.model.source_node_identity.unique_coordinate_lookup` rather than a last-write-wins `{XYZ: tag}` comprehension. Two distinct ETABS source point tags at the same rounded XYZ are **ambiguous**: they may represent independent, released or constrained joints. Previously the later tag silently overwrote the earlier one, which could change a generated shell corner/frame split's mechanical node identity. The converter now rejects this input with both conflicting tags and coordinates; source-verified joint topology and MP/edge constraint relationship must be supplied before meshing. Normal unique source nodes are unchanged; no loads, supports, stiffness or solver reactions were adjusted. Synthetic coverage is in `tests/test_source_node_identity_conversion.py`. The source 32-support + 44 wall-mesh distinction and the existing 768-kN elastic gravity residual remain separately unresolved at native level. [Complete current acceptance audit](../../../../REVIEW_MAIN/02_MODEL/20261122_NATIVE_ETABS_OPENSEES_CONVERSION_AUDIT.md).

## 2026-11-23 — stop the unbound V116 template overriding V134 draft

The nonlinear model role of `autoselect_inputs` previously set the V134 draft but then unconditionally preferred the existence of `OpenSees_Model_Readiness_V116.json`, which for an uncompleted export is the placeholder template. The selection now calls `components.model.readiness.select_model_bound_readiness`, prefers a valid model-specific draft, falls back only to a current model/SHA-bound legacy manifest, and otherwise clears the GUI field. Other role discovery is unchanged. This does not change checklist approvals or run a solver. Tested by `tests/test_readiness_model_selection_20261123.py`.


2026-11-26: `autoselect_inputs` validates manifest role paths and optional story/weight/readiness references as local relative files of the selected export before changing GUI fields. Missing story files clear old GUI references rather than retaining another case's paths. This is a selector-only change, not structural assembly or engineering acceptance. Tests cover external/traversal paths and missing auxiliary files.

## 2026-11-21: opt-in wall mesh limit `wall_max_cell_size_m` and shell mesh audit

**Finding.** `_mesh_areas` refines floors with `floor_subdivisions`. Walls only receive the coplanar coordinate lines: horizontal lines come from slab subdivision points on the wall plane, and vertical (height) lines come only from storey and opening levels. Wall cell heights are therefore 1.5, 2.3 or 3.8 m in MESH_04, MESH_08 and MESH_16 alike. ETABS meshes the walls at 1 m (`Analysis - Wall Mesh Settings`).

**Option.** `OpenSees_Complete_Model_Config_V118.json` key `wall_max_cell_size_m`. Absent or `None` gives the historical mesh. The key is never written as a default, so existing configs, their SHA and the model data stay identical. Checked: on the user's MESH_04/08/16 topology the default mesh digest is identical before and after this change. A positive float, for example `1.0`, runs `_seed_wall_refinement_lines` before meshing:

- **Height:** one global set of wall elevations (all wall horizontal lines, each gap split uniformly to the limit or less) is applied to any wall that has a taller cell. The points go on both vertical panel edges, so walls meeting at a corner share every level. As a side effect, the historical 2.3 m corner T-junctions are removed.
- **Width:** wall intervals longer than the limit are split uniformly. The points go on the top and bottom edges of every coplanar wall panel at every storey, so the floor planes receive the same lines. New floor-edge grid points are fed back so that walls on other slab edges share them. The loop stops when no new point appears.
- **Safeguards:** a limit larger than every wall cell is a no-op. Node tags are allocated by the unchanged mesher. Frame segments are cut at the new wall nodes by the existing exact cut (`1e-7` m). Under `EDGE_PROPAGATE_CONFIRMED`, every new base node on a source wall edge is restrained. `SOURCE_ONLY` still adds none. Cell areas are exact sub-areas, so self-weight, the area-load ledger, the slab and joint-volume audits, the mass ledger and the §5.2 mid-height ledger keep their totals. `active_horizontal_seismic_weight_kN` excludes fixed-node mass and therefore changes slightly when base cells become shorter.

**Audit.** `shell_mesh_quality_audit` (see [shell_mesh_quality.py](shell_mesh_quality.py.md)) is always written to the export report and `MESH_BUILD_STATUS.json`. It is a diagnostic only.

**Measured on the user's topology, mesher only (no solver).** With `wall_max_cell_size_m=1.0`:

- MESH_04: wall cells 3,400 → 10,650, wall edges ≤ 1.0 m, max wall aspect 23 → 7.7.
- MESH_08: max wall aspect 46 → 15.3.
- MESH_16: max wall aspect 92 → 30.7.

The remaining high ratios come from historical narrow widths (0.1/0.05/0.025 m), not from height. Hanging nodes fall from 1,250 to 1,100. The 1,100 are pre-existing wall nodes (opening lines) on slab edges that the slabs do not share; the option does not change them. A MESH_04 full `prepare_complete_export` run gives the same totals with and without the option: total downward load 286,419.7582 kN in both, and total seismic weight 286,419.7582 kN in both. Frame segments go from 3,862 to 4,062. Base supports stay at 76 (`SOURCE_ONLY`).

**GUI.** No GUI widget exists for comparable config keys (`wall_base_restraint_policy` and others are edited in the config JSON). Set the key in the JSON of a copied export root. Tests: `tests/test_wall_mesh_refinement_option.py`. Native OpenSees gravity/modal comparison with ETABS is PENDING.

## 2026-11-21: opt-in `rigid_end_zones` hook

`prepare_complete_export` reads the config block `rigid_end_zones` just before `compile_settings`. When it is absent or `enabled: false`, nothing changes. When it is enabled, [rigid_end_zones.py](rigid_end_zones.py.md) resolves the ETABS end length offsets (assignment workbook or EDB metadata) and writes them as `end_offsets_m` into every `elastic_etabs_comparison` state. The export report gets a `rigid_end_zones` audit. The block without a non-empty `elastic_etabs_comparison` raises. Loads, masses and self-weight are unchanged (solved: 311,367.3139 kN in every step of the [run finding §8](../../../validation/run_findings/GRAVITY_SUPPORT_REACTIONS_AND_RAYLEIGH_20261121.md)). Named preset: [etabs_comparison_preset.py](etabs_comparison_preset.py.md).

## 2026-11-21: opt-in `storey_mass_allocation_convention`

The storey ledger keeps the §5.2 mid-height rule by default. When the key is absent, the payload, ledger CSV and report are byte-identical (checked on the MESH_04 clear-beam export: model data, ledger and config SHA-256 equal before and after). With `ETABS_BASE_ROW` or `ETABS_BASE_ROW_LINEAR_SPLIT` ([storey_mass_convention.py](../modal/storey_mass_convention.py.md)):

- the ledger rows use `storey_shares`, and their `input_note` names the convention;
- the base-row weight goes to `story_ledger_base_row_excluded_weight_kN` in the report;
- the single-ledger check is floors + base row = active nodal weight;
- the model data records `storey_mass_allocation_convention`, so the Rayleigh mass audit uses the same rule.

Nodal masses, gravity loads and the eigen mass matrix do not change.

## 2026-11-27 — explicit layered-shell elastic comparison

The native-patch-qualified layered elastic candidate is selected only through the state-specific elastic compiler. It is registered with six unique nD material tags per section in the fresh elastic domain and keeps the original physical shell thickness and independently assigned nodal mass. The report and runtime expose `ETABS_ELASTIC_LAYERED_SHELL_CANDIDATE`. This candidate is diagnostic and cannot enter the nonlinear constructor. See [elastic settings](elastic_conversion_settings.py.md).

## 2026-11-27 — force-based elastic rigid-zone candidate

The opt-in compiler selects a forceBeamColumn with elastic shear section, source PDelta joint offsets and unchanged physical joint topology. No additional MPC nodes or loads/masses. The shared registration helper is exercised by a native Tcl adapter; the historic Timoshenko joint-offset guard remains unchanged. See [elastic comparison settings](elastic_conversion_settings.py.md). Distinct model/modal stiffness basis, including combined layered-shell and rigid-zone variant. Full building and CSI PDelta equivalence require matching source evidence.

## Explicit seismic load-purpose guard (2026-11-30)
SEISMIC_SOURCE validates serialized pattern loads and nodal masses before construction and returns the audit in MODEL_REPORT. No stiffness or support changes. Refresh saved runtime exports and correct explicitly reviewed source categories if the guard blocks execution.

Generated standalone gravity entry defaults to GRAVITY_1.0D_1.0L; generated linear/nonlinear entries default to SEISMIC_SOURCE. Explicit diagnostic environment selections remain possible, while production callers independently bind their intended profile. Full-gravity classification uses the same category names as the seismic audit before falling back to native pattern typing.

## ESM unfactored source columns (2026-11-30)
Validate each contributing pattern using the canonical source-category classifier and independent configured mass factor before publishing assembled model data; use the verified category to select the ESM ledger column. No column is inferred from the coefficient. Conflicts block the combined export and require review of the original assignments and factor configuration. Raw source loads and the full gravity benchmark remain unchanged.

## 2026-12-01 — exact storey allocation reuse

The export story ledger captures elevations once and uses bounded operation-local [lookup factories](../modal/storey_mass_convention.py.md). Preserve default direct subtraction, alternative fractional multiplication, source order, per-pattern classification, support exclusions and 1e-7 percent total reconciliation. Only repeated classification is avoided. Refresh stale exports after scoped source fingerprint changes. No native benchmark or EDB equivalence is established.

## Publishing model data and storey files

`prepare_complete_export` reconciles the storey-weight ledger before writing the model JSON and the two storey CSVs. If reconciliation fails, the complete-export report captures the error and traceback with `elastic_assembled` set to `false`. The failed manifest omits the previous storey files from selection by setting their references to `null`. The preceding model JSON and storey CSVs stay available on disk, and generated analysis entries stop at the blocked report. Correct the source export or mass allocation and rerun assembly to publish a new set at the existing paths.

## Coupling beams and portable exports

The [lintel plan](lintel_beam_hinge.py.md) owns the object register shared by both conversion options. Portable runtimes copy that register and the recorded ETABS envelope. A converted build reports `lintel_basis` and `lintel_hinge_tags` by source object. The [demand analysis](lintel_demand_opensees.py.md) uses those tags directly. The default keeps the shell panels.

## Elastic lintel candidate (default off)

`lintel_elastic_candidate_factors()` reads `OPENSEES_LINTEL_ELASTIC_FACTOR` (a factor in (0, 1], for example 0.15, the full-scale effective bending stiffness of L112, Naish et al. 2013). When set, the 100 ETABS wall objects listed in `engineering/model_candidates/lintel_wall_objects.json` (the 1.5 m tall pieces above openings, bays W21, W22, W37, W42) are built as `ShellMITC4` with an `ElasticMembranePlateSection` whose E is multiplied by the factor, instead of `E_SFI_MVLEM_3D` panels. Nodes, mass and weight paths are unchanged. This is a model-hypothesis test only: there is no nonlinear coupling-beam capacity, and lintel ln/h = 1.33 is outside the range tested in L112. It is not ETABS equivalence and not an acceptance model.

## Taylor scenarios and model review

Portable exports include the hash-matched empty Taylor template. Nonlinear builds recheck staged scenarios and report device K, Cd and alpha by tag. A conditional Annex A review uses the loaded map and research material basis. Hinge checks use a separate demand record. See the [workflow](../nonlinear_time_history/taylor_case.py.md).

## Storey 17 W42 research substitution

Only the exploratory full-wall profile accepts `diagnostic_w42=true`. Leave both global lintel options and the wall boundary transfer off. The builder checks the source geometry, adjacent piers and slab edges, original supports and diaphragm membership. It skips the two AREA:831 E-SFI panels while reserving their tags. Other source elements retain their tags. The runtime element map and `W42_Elements.json` describe the replacement. The source inventory remains unchanged for traceability.

[Beam transfer assumptions and validation](../nonlinear_time_history/coupling_beam_probe.py.md)

## Research comparison of thin slabs with nonlinear walls

Use `thin_floor_audit` only for a separate unloaded nonlinear research build with `LITERATURE_BUILDING_NL_V161`. Pass the bytes of the reviewed area assignment CSV for the same parent export. The calling workflow must check the parent model identity. A matching property inventory alone cannot prove provenance. The default assembly and the gravity comparison retain their prior choices.

The trial requires complete, unique successful GetSlab assignments for conventional [slabs](https://docs.csiamerica.com/help-files/etabs-api-2016/html/a07e63d9-332c-32d7-bc53-5c2220fba3b0.htm) of [ShellThin type](https://docs.csiamerica.com/help-files/etabs-api-2016/html/c8540b72-d6e2-dfbe-d2cf-19033517cd4f.htm). Each child must match its parent property name, thickness and material. The builder verifies native element type and ordered connectivity. Discard the whole trial on failure.

For floors only, [ShellDKGQ](https://opensees.github.io/OpenSeesDocumentation/user/manual/model/elements/ShellDKGQ.html) supplies small-deformation thin-plate bending and membrane action. The [elastic membrane plate section](https://openseespydoc.readthedocs.io/en/latest/src/elasticMembranePlateSection.html) takes the physical depth in m, E in kN/m², Poisson ratio and zero section density because mass is already assigned. The optional plate stiffness ratio preserves gross membrane stiffness. Use the project-adopted conventional slab flexural factors of 0.25 for ULS and 0.35 for SLS from IS 16700:2023 Table 5, supplementary to the [project code matrix](../../../../KNOWLEDGE_BASE/06_COORDINATED_RUNBOOK/NBC105_GOVERNING_CODE_MATRIX.md). Nonlinear wall layers receive neither factor. NBC 105:2025 governs seismic analysis. The full gravity reference uses 1D + 1L. Seismic weight remains a separate NBC §5.2 Table 5-1 calculation.

The section does not represent slab yielding, transverse shear deformation, punching or large-displacement plate behavior. Check deflection and vertical modes on a simply supported square, then refine the actual slab panels and compare reactions at columns, wall lines and beam ends. Check contact, opening and support inventories and element forces before using transient outputs. In-plane diaphragm constraints are independent of this switch. A rigid diaphragm can suppress the deformations needed to estimate collector demand. Review a compatible semi-rigid case at transfer levels where relevant, following [NIST GCR 17-917-46v1 §3.6.4](https://nvlpubs.nist.gov/nistpubs/gcr/2017/NIST.GCR.17-917-46v1.pdf#page=58).

## Regular floor and wall mesh

The opt-in setting `regular_grid_m` contains the X pitch, Y pitch and maximum vertical spacing in metres. For instance, `[0.5, 1.0, 0.8]` gives a single rectangular slab lattice, 0.5 m along X walls and 1 m along Y walls. Source elevation breaks split the vertical spans before subdivision. This keeps opening heads aligned with return walls. These are model choices and require convergence checks.

Use an independent export with compatible axis-aligned panels and source joints on the global lattice. Generation rejects conflicting `wall_max_cell_size_m` settings, skew panels and incompatible coordinates. It never moves joints, deletes legacy points or changes restraints. Review obsolete construction points and null lines separately before deriving a new source. Preserve physical anchors and the load ledger. Compare the floor joint tags with beam endpoints, wall tops and the vertical rows at each corner. Recompute mass, gravity, modal response, hinge demand, wall confinement and response histories for the regenerated assembly.

The [diaphragm audit](load_and_diaphragm_audit.py.md) precedes the native build. A regular rigid model also checks the list of constrained nodes returned by OpenSees. The [coupling-beam switch](lintel_beam_hinge.py.md) supports a complete 4 × 2 header. The [Taylor binding](../sections/fvd_placement.py.md) resolves the new solver tags from the source geometry. The [GUI review](../ui/opensees_studio_module.py.md) reports the grid from the saved assembly. Leave the option absent for historical source-panel subdivision.

### Verification findings

The regular mesh trial produced matching slab, beam and wall stations across the layout family. A single-storey load test recovered the vertical load at the supports. Replacing the complete 4 × 2 header preserved the interior attachment points and produced one shear hinge per opening. Verify each new grid independently. Redistributing nodal mass changes the free mass and torsional inertia even when the gross mass is conserved.

The separate five-second isolated-core trials reached their solver targets. They used a different domain and cannot establish full-building convergence or validate a rigid floor assumption. Keep their records separate from full-duration histories and use the assembly fingerprint when linking results.

**Single-source NBC factors (2026-12-19).** The NBC 105:2025 factors this module uses (Table 5-1 seismic weight, §3.6 lambda, §3.6.2 orthogonal 0.3 and Table 3-1, as applicable) are imported from [components/nbc105/constants.py](../../../../components/nbc105/constants.py) instead of being typed here; public names, keys and values are unchanged. Printed-page locators: [CODE_VALUE_LOCATORS.csv](../../../../engineering/registry/CODE_VALUE_LOCATORS.csv).


**Elastic gravity preload (2026-12-22).** An elastic build without a research profile solves its gravity preload with
`ELASTIC_SOLVER` in `ELASTIC_STEPS` steps ([solver_stack.py](../gravity/solver_stack.py.md)); nonlinear builds keep Newton
with 20 steps. The export report also names the NBC 105:2025 Table 3-1 wall basis when it is not `GROSS`.

## Device hook and code packaging

`build_complete_model(before_preload=...)` calls the hook after loads and before gravity, which lets supplemental links start undeformed. `package_runtime` copies the active code into an export and is shared by assembly and [case code updates](case_runtime.py.md).

## Coupling beams with wall edges

With an elastic wall-edge plan, skipped lintel shells still advance the element tag and the planned edge nodes are reserved for the hinge builder. Before this change the two options stopped with a colliding node tag.

## Damped layouts

`build_complete_model(..., damper_hosts="AUTO")` leaves out the steel braces that the dampers of a damped layout replace. Element tags of the other members do not change. The build report lists them under `damper_hosts`. See [damper hosts](damper_hosts.py.md).

The element map is replaced in one step, and only when its content changed. Other stages copy and hash this file, so a partly written map stopped them.

## Beams under a rigid floor

Nonlinear beams get their integration points from [the axial release](beam_axial_release.py.md). `beam_axial_release.axial_ratio()` gives the share of the axial stiffness that stays. A share of 1 builds the beams as before, held by the rigid floor. Columns are never released.

## Recorder audit and stiffness review

The elastic compatibility sensitivity applies a factor to the torsion constant at element assembly. The source properties stay unchanged. Search each log for `[BEAM J TRIAL]`. See [the selection rules](wall_effective_stiffness.py.md).

## Exported-size control and coupling check

Retain native ETABS tube A, I22, I33 and J together. Reject non-positive native properties. The inverted-V layout replaces coordinates and connectivity while preserving the exported 350 × 350 × 16 tube properties. The fallback sharp-corner formula is only for sections without a native record.

## R90 study

See the [retained rib and damper schedule](../sections/retained_fvd.py.md) for the 90 × 14 mm geometry, linear rerun, separate reduced sizing and input checks.

## 2026-12-25: beam elements above the doors in linear builds

`build` asks `coupling_beam_basis` of the [coupling beam module](lintel_beam_hinge.py.md). A layout of the size study replaces its 200 wall panels above the doors with 100 coupling beams made of beam elements, in elastic mode too. Research shell options that need the panels stop with a message. See the [validation note](../../../validation/20261225_COUPLING_BEAMS_AS_BEAM_ELEMENTS.md).

## Steel plates in the walls

The exported wall panels keep the plate thickness in `steel_plate_m`. The weight of a panel counts the steel in place of the concrete that it replaces. The elastic model gets one elastic plate element for each panel, the nonlinear model one that yields. A nonlinear run stops if the plates of the bar design are not those of the model. See the guide of the [wall plates](../nonlinear_time_history/wall_steel_plates.py.md).

## Uniform square column trial

The opt-in flag `uniform_frame_trial.use_column_faces` is restricted to the reviewed clear-length weight path. The native beam evidence is checked first. A copy of the weight intervals uses half of the new square column width at each connected end. Non-column ends must retain a zero offset. Source metadata, stiffness offsets, structural connectivity and the default weight path stay unchanged. This assumes axis-aligned beams and a uniform column size. The [700 mm study](../../../validation/20261227_UNIFORM700/README.md) checks 1,250 column ends and 250 wall ends. Run `python -m pytest tests/verify_beam_weight_convention.py` before repeating the trial.

## Level800 connection mass

The optional connection_weights schedule supplies positive nodal loads in kN. Each entry is keyed by component type, source and node. Layout, schedule totals, node tags and unit gravity and mass factors are checked before assembly. The direct study subtracts the displaced concrete for embedded steel. A receiver and a plate stud group may share a node. The entries add dead weight through the existing Self Weight path. They add no stiffness or strength. See the [component ledger](../../../validation/20261227_WIDTH_REVIEW/Level800/Build/Components.csv).

The receiver side box is 2.910 m above the lower level. The crosshead is 2.455 m above it. An upper reference offset of 1.345 m cannot be used as either elevation. The 750 mm comparison uses the same receiver masses and has a separate study folder.

## Beam 800 × 1,050 mm with 4.00 m storeys

The receiver inventory checks the beam depth, storey height and top elevation before assigning mass. The direct beam work point remains the load path. See the [evidence and limitations](../../../validation/20261227_BEAM800X1050_STOREY4000/README.md).

## Current floor schedule

Use the actual width and depth at each span and the cumulative storey heights when constructing the floor and wall meshes.

The nonlinear hinge builder receives the explicit OPENSEES_LINTEL_DEMAND_JSON path from the runner. The current study requires model-bound OpenSees object demands. An elastic build receives no hinge demand.

## Tapered trial wall audit

Before calculating member weights, call wall_steel_plates.validate_schedule on the actual mesh. Reject holes, stray objects, wrong storey gauges and overlap with coupling headers. P36 remains a uniform archived case. The Preview50 trial requests a separate CHS basis and a complete object map.
