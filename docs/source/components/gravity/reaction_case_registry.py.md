# Solved gravity case-reaction registry

Source: `components/gravity/reaction_case_registry.py`.

For a verified wall-edge gravity model, the generated runner and the saved-case reader also fingerprint the edge equations, input manifest, export report and load conversion audit. A saved result requires a matching recorded edge-plan digest. [Native gravity workflow](native_edges.py.md)

## Purpose

Display **two separate physical quantities** in the gravity GUI:
1. `Applied downward gravity load (kN)`, independent of the number of support nodes, obtained from the current complete load-pattern and self-weight ledger (`GRAVITY_1.0D_1.0L` or `AS_CONFIGURED`). It is never overwritten by a reaction.
2. `Solved vertical support reaction (kN)`, which is the independently calculated **sum of OpenSees `nodeReaction(tag,3)` over the actually restrained nodes of a completed gravity analysis**. Its display switches with the 32, 76, or 97 node strategy, provided that case has been solved for the same model and load profile.

`checked_reaction_result` checks success, exact scenario, profile, model path, unique node count, complete finite reaction rows, nodal-versus-report reaction summation and finite total load. `register_case` records SHA256 of the selected model script and a result path in `Gravity_Case_Reaction_Index.json` under the selected output root. `current_case` re-verifies the saved run and model SHA256 each time the GUI selection changes and returns no result if missing, changed, stale or invalid. Older unindexed results are not assumed valid.

## Three support modes

* `ETABS_NONZERO_REACTION_DIAGNOSTIC` — user-confirmed 32 OpenSees nodes; this is a **diagnostic FZ-filtered assumption**, not verified native ETABS support equivalence.
* `ETABS_SOURCE_SUPPORTS` — original 76 mapped supports.
* `CONTINUOUS_WALL_BASE_FIXED` — independent 97-node continuous wall base strategy.

The same applied gravity loads are used for all three modes, assuming identical full-gravity profile and source model. The support reaction changes between modes because force distribution changes; if complete converged static gravity runs are in global equilibrium, **their summed vertical reactions should each equal their applied gravitational load within numerical tolerance**. The selection of reaction-bearing support nodes cannot be used to change mass, self-weight or applied loads.

## Safety and verification

* Never use the last run's total when switching to an unrun case; show `Not analyzed for this case`.
* Never reuse reactions from another model, gravity profile, support strategy, number of supports or modified model script.
* Show explicit equilibrium screening but never upgrade it to ETABS validation, even if total reactions agree.
* Full source-load agreement, wall-region forces, displacement, source support restraints, beam-weight conventions and wall stiffness modifiers remain separate engineering gates.
* Keep each native per-node reaction in `Gravity_Result_V110.json`; the registry only indexes its verified sum, it does not modify model data.
* The single 32-node result uses `Gravity_Reaction_Diagnostic/<timestamp>`. Both 76/97 cases retain their isolated `Gravity_Wall_Base_Comparison/<timestamp>/<mode>` output folders.

## Common output location and consumers (2026-11-09)

All three support strategies register under the output root selected in the GUI. The optional lightweight case-preview publisher now resolves both legacy `OpenSees_Analysis_Results/...` and canonical `02_GRAVITY/RUNS/...` to the owning export case before choosing `02_GRAVITY`; it must not create `02_GRAVITY` beneath an already canonical run. Standalone output directories retain their previous fallback behavior. No historical result is moved.
`Gravity_Case_Reaction_Index.json` is the machine index and
`Gravity_Output_Index.txt` is its readable companion, listing the model, support
count, actual result path and indexing time. Result files remain separate so a
diagnostic case cannot masquerade as the original-support case. Historical entries
are rechecked; an index entry alone is not a validation certificate.

PDF action export, direct ETABS comparison and the evidence ZIP button resolve
the selected model/profile/support condition through `current_case`. They must not
assume `Gravity_Result_V110.json` sits in the parent output directory, nor silently
pick the most recently modified case. Unindexed older results require a new run.

Regression: `tests.test_gravity_organized_case_index_v172` covers both historical and canonical preview routing without nested stage folders; `tests.verify_gravity_case_reaction_registry` covers the nested 32-node
case, all three indexed locations, stale inputs and profile isolation.

## Sources

* [OpenSeesPy reactions command](https://openseespydoc.readthedocs.io/en/latest/src/reactions.html)
* [OpenSeesPy nodeReaction](https://openseespydoc.readthedocs.io/en/latest/src/nodeReaction.html)
* [Gravity reaction filter policy](../../../review/GRAVITY_REACTION_FILTER_DIAGNOSTIC.md)

Changes authored by ChatGPT GPT-6; do not infer provenance for historical commits.


## 2026-11-15 saved result byte identity

`register_case()` validates the JSON it read and records `result_sha256` from those **same verified bytes**, checking the file again before writing the registry. `current_case()` requires that immutable result fingerprint and independently rechecks the stored source file when it loads each candidate. A redistribution between two support nodes that leaves the total support FZ and applied load unchanged now **invalidates** the previously registered case. Legacy entries without a result hash are not silently accepted and must be re-registered using the existing verified solver result; the original result is never mutated. This protects local evidence identity, not 32/76/97 support physics or ETABS equivalence. Tests: `tests/verify_gravity_case_reaction_registry.py`, including a compensating-reaction modification and a missing-SHA legacy record.


## 2026-11-22 — exact unavailable-case explanations

`current_case_diagnostic()` is a read-only, strictly source-hashed lookup
for the 32/76/97 saved-case index. It reports:

- `SOLVED_VERIFIED_INDEX`: exact model path, model/input SHA256, result
  SHA256, support count/tags, gravity profile and summed reaction agree.
- `NO_CASE_INDEX` / `CASE_NOT_INDEXED`: the selected workspace or case
  lacks a registered result. Only these states indicate no discoverable run
  through the selected index.
- `MODEL_SHA_CHANGED`, `MODEL_INPUTS_CHANGED`,
  `DIFFERENT_MODEL_PATH`: historical case exists but does **not** belong to
  the currently selected model inputs. This is **not** "never analyzed".
- `RESULT_FILE_MISSING`, `LEGACY_DIGEST_NOT_INDEXED`,
  `SAVED_RESULT_HASH_CHANGED`, `SAVED_CASE_VALIDATION_BLOCKED`: a
  prior case entry is unusable; no result is invented or shown as verified.

The Gravity GUI's support selector, saved-case loader and three-case
comparison now communicate these reasons. A run's ETABS source workbook
and its index destination are pinned at launch instead of being read from
GUI variables after the user switches model or output folders. Both
single-case and 76/97 batch indexes use the actual immutable run owner.

This fixes misleading/mislocated case discovery, **not** the physical
ETABS/OpenSees reaction-distribution difference. Any `SOLVED` result is
still explicitly not approved for native ETABS pointwise equivalence.


2026-11-26: new generated gravity solvers record model script and the same model data/config/source metadata/connectivity SHA256 mapping used by the reaction registry before executing and recheck that mapping before publishing success. The registry checks a supplied solver-recorded script SHA and full input mapping against the currently selected builder before indexing or redisplay. Legacy results remain readable with explicitly weaker `solver_input_provenance` (script-only or absent solver input hash); never infer solve-time input identity from registration-time hashing alone. This is an input-byte identity check, not complete runtime dependency closure or physical equivalence.
