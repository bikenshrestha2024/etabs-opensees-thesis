# Source model handoff — original OpenSees export and literature sections

The staged element map is an optional source input. Stage 38 writes the rebuilt solver map into the orientation result folder, used by first-step diagnostics, so it does not replace the staged input or add a new file to the source receipt. Legacy runs may have an unbound solver map inside `isolated_model`. Module 33 treats that file as an output and still requires the three original source receipts to match the staged inputs.

**Source:** [source_model_handoff.py](../../../../components/nonlinear_time_history/source_model_handoff.py). **Owner:** existing-model NLTHA inputs, SHA provenance, physical-support recorder identity. **User data:** original ETABS-derived JSONs remain on the user's local drive; no private files committed.

## `stage_existing_model_sources(source, destination)`

Before writing anything, checks all six mandatory V118 source files including `OpenSees_Element_Connectivity.json`. Then copies exact source bytes into one isolated run model folder and returns SHA256 for each. Refuses to overwrite an existing staged file whose bytes differ. Optional source story masters, overrides, element maps are carried by the same source set. This repairs the missing topology file in the prior exploratory nonlinear run when `assembly.py` calls `select_support_case(... PHYSICAL_32)`. Source EDB/model data are not mutated.

## `solver_reaction_support_tags(model_report, support_case)`

Derives foundation recorder node IDs from the actual returned `build_complete_model` report, never the static `data['supports']` export of 76 mixed records. Calls the shared `require_runtime_support_case` so `PHYSICAL_32` enforces the precise 32 user-confirmed foundation tags; 44 mesh points are not independent ground supports. The returned tag count reflects the **solved** local OpenSees support set. Matching IDs is not proof of source ETABS shell/MPC reaction equivalence.

## `literature_section_inventory(data, config)`

Source section names, counts, wall concrete class and wall thickness come from the actual local model. Solver section tags and current illustrative RC fiber cards come from `components.sections.definitions`. Unmapped frame sections or inconsistent wall property dimensions fail, rather than silently mapping all to one nominal card. Returns `RESEARCH_TEMPLATE_UNCALIBRATED` for incomplete actual material/rebar/FSAM mappings. Reference R01: PEER 2015/12 ConcreteCM/SteelMPF/FSAM specimen formulation; R02: E-SFI-MVLEM-3D 2023 doi:10.1016/j.engstruct.2023.116700. These are formulation sources only. Original source concrete M45 vs illustrative fiber concrete M35 is a documented unresolved transfer, not a verified material conversion.

**Tests:** `tests/test_direct_existing_nltha_20261122.py` stages exact topology bytes, rejects missing topology/mapping, verifies geometry counts, uses active 32 supports even when raw export has 76 and rejects mismatched solver support case. No live ETABS/OpenSees solver is represented by these unit tests.


## 2026-11-23 — Shared physical-support tag recovery

The public `solver_reaction_support_tags` import remains available
under this NLTHA source-handoff module, but now delegates to the single
shared owner in `components.model.support_case_contract`. This keeps
existing NLTHA callers stable while preventing MRSM and NLTHA from
independently interpreting the 76-point raw export as a support set.
The shared owner checks actual builder tags for the selected 32/76/97
case, duplicates and malformed IDs. All native force, gravity,
wall-MPC and nonlinear acceptance gates remain unchanged.

## 2026-11-29 — complete source-set binding

Stage 38 preflight previously hashed four of six mandatory model source files, and the engine bound only the primary model-data digest when staging. An optional override, story master or element map left in a previously used destination could survive even when absent from the selected source. Capture every required and present optional source hash via one shared helper, recheck the set after preflight reads, pass the complete fingerprint map to the existing staging function, and reject changed sets or unselected optional files before copying. Preserve exact-copy reuse when all selected bytes match; never delete or modify historical evidence. Actual local Python replay of the retrieved staging functions with temporary files: three stale-file assertion failures and ten unexpected-keyword errors before adding the binding API; all three test methods passed after (0.024 s); both versions compiled. The new production test also checks removal of an optional source and helper equality, which are pending CI. Direct preflight and engine integration reviewed by source, not locally executed. The check is not an atomic filesystem transaction or native solver verification. No material, load, support or solver changes. Other external registered source files and source mutation after staging remain separate.

## 2026-11-29 — selected staged source link isolation

Follow-up on PR #277 head `1387a47a059cb971f842af9924a35444fcd92c3d`. Selected required/optional destination symlinks could pass the matching-hash test if pointing to original sources, or cause copy2 to create a file outside the run folder if dangling. Reject selected destination symlinks before any copying. Preserve regular-file reuse and source hashes. Real temporary-file replay of copied pinned staging functions on Linux Python 3.13.5: two methods, four failing link subcases before (0.025 s), two methods passed after (0.020 s); compilation passed. Windows symlink privileges may require skipping the link test. Preexisting-link guard only, not atomic against races, hardlinks or ancestor redirection. No numerical or physical changes, native execution or independent review. Full repository CI pending.

## 2026-11-29 — shared streaming digest owner

`source_sha256` remains import-compatible as an alias of `components.inputs.project_output_layout.sha256_file`. Both previously read identical 1 MiB chunks; file bytes, missing-file exceptions and all source-set/copy/link checks remain unchanged. Tests exercise binary data, a chunk-boundary input, all selected staged source bytes and alias identity. Local function-excerpt replay passed; full CI and native validation remain separate.

## Missing-file report (2026-12-10)

`missing_source_files(source)` lists every absent required file; `required_source_files` raises one `FileNotFoundError` that names
all of them with the count and says they come from a fresh Windows ETABS conversion. Before this, the first missing file stopped the
check and the next one appeared only after a rerun. Nothing is created or edited. [REF source_model_handoff]

## Taylor scenarios and model review

When present, Taylor_FVD_Input.xlsx and Taylor_FVD_Review.json travel with the active override file. Copy and verify the exact bytes before rebuilding. Recompute layout from the source inputs. See the [workflow](../nonlinear_time_history/taylor_case.py.md).

## Sections of a size study

`section_overrides` in the model configuration names the new section of a member, for example `Beam 480*1000` in place of `Beam 600*800`. The inventory lists it with `resized_from` and without a template. Its beam and column fibres come from the [reinforcement design](designed_reinforcement.py.md), and a square tube brace takes its own area and inertia in [buckling braces](buckling_braces.py.md). The model builder stops when such a member has neither. A steel brace with a tube of its own, for example `400*400*16 SHS`, is listed with `tube_m`, the width and wall that follow from its area and stiffness in the model. A name that does not agree with them within 1%, or a brace without hinged ends, stops the run.

## Per-span sections

The current direct study checks each of the 750 span identities against the width, depth, area and frame override map. A locally deepened beam receives a designed-section requirement. The original beam template supplies no bar coordinates for this section.
