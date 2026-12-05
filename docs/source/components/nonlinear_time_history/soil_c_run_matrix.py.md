# soil_c_run_matrix.py — per-file source documentation

**Source:** [soil_c_run_matrix.py](../../../../components/nonlinear_time_history/soil_c_run_matrix.py)

**Purpose:** Create a deterministic **config-only** table of M0–M6 × ULS/SLS × eight Soil C matched pairs; 112 configs each with simultaneous XY/YX requested => **224 analysis slots**. This module has no OpenSees imports and NEVER runs a transient analysis.

**Input schema:** `models_json` maps M0..M6 to existing, user-reviewed model export directories; `matched_dir` supplies 16 previously matched `Acc(g)` waveforms with SHA values in the repo register; `output_dir` is a new location; `dt_s` must be positive and <=.005s but is NOT certified from modal results.

**Core functions:** `resolve_sources` computes local waveform hashes and matches A/B to the register; `create_configs` preserves structural variant/state/event isolation, safe no-overwrite defaults, literal `scale=1.0`, and source-review blockers.

**Output:** `00_SOIL_C_M0_M6_RUN_MATRIX.csv`, `00_SOIL_C_RESEARCH_RUN_MATRIX.json`, 112 `configs/M#/state/event.json` documents, with independent output paths. The proposed structural analysis stage remains `RESEARCH_DIAGNOSTIC`.

**NBC source:** [NBC 105:2025 §9.3.2](https://giwmscdnone.gov.np/media/files/NBC_105_2025_Seismic%20Design%20of%20Buildings%20in%20Nepal_lqqvx6a.pdf). Do not infer original source scale factor or spectral acceptance from these configuration files.

**Tests:** [verify_soil_c_run_matrix.py](../../../../tests/verify_soil_c_run_matrix.py). See [full usage](../../../programs/36_SOIL_C_M0_M6_RUN_MATRIX.md).


## Case identity defect and regression (2026-11-04)

The existing `building_exploratory.py` result writer uses `config.get('variant_id', 'UNASSIGNED')` and `config.get('pair_id', 'UNSPECIFIED')`. The earlier run matrix emitted `earthquake_event` but omitted those two exact metadata keys. Therefore the actual M0–M6 and event identity could not be reliably traced in `Case_Summary.json`, even if a solver returned a numeric result.

**Correction:** `create_configs` now writes `variant_id=M0..M6` and `pair_id=<actual eight-pair event>` into each of the 112 configurations. The regression `tests/verify_soil_c_run_matrix.py` first asserts both case identities and exercises all 112 generated configs; the code change follows the failing-case contract. These keys also allow `tools/audit_soil_c_case_completion.py` to distinguish 224 expected XY/YX results and to reject `UNASSIGNED`/`UNSPECIFIED` summaries.

**Limitations:** This is source-traceability, not execution of the full suite or experimental validation. Existing saved configurations/results generated before this correction need to be regenerated into a new output folder and re-verified; do **not** overwrite old inputs or relabel historical outputs without their original logs.

## 2026-11-29 — SHA-scoped waveform discovery

The previous `resolve_sources` treated duplicate unrelated text files as ambiguous earthquake records. It now retains only hashes present in the source register and hashes text files through a streaming binary file handle. Duplicate **registered** bytes still fail closed, as do missing registered components. No record content, pairing, scale, model, tolerance, or approval gate changes. The three tests in the existing Stage 36 test module use temporary byte fixtures and an injected registry; they are software checks, not real waveform or native solver validation. The local isolated function reproduction yielded two passing tests and one expected error before the fix, then three passing after it. Full repository execution requires CI or a local checkout.

## 2026-12-04 scoped Stage 36 review

Baseline `c9adc174aae6a4f83534778bebf25ce49ee67024`. Complete launcher, run-matrix owner, test module and Stage 35 source-suite implementation read; existing Stage 36 guides and 2026-11-18 source-map review inspected. Relevant output guard, shared digest helper, completion-audit identifiers and GUI options inspected. Previous explicit-map path-only behavior was intentionally tightened: require real bytes matching the canonical A/B register for each supplied path. Discovery still ignores unrelated text duplicates and checks registered ambiguity, with lowercase canonical SHA comparison and the shared streaming helper. Duplicate JSON model keys, invalid directory values and unsafe output aliases fail closed. Existing output schema, order, 112 configs/224 slots, preliminary dt limit, scale 1.0, gravity conversion and engineering review flags remain unchanged. No source files are copied to GitHub.

References: [prior source-map review](../../../../REVIEW_MAIN/06_NONLINEAR_TH/20261118_SOIL_C_WAVEFORM_MAP_FAIL_CLOSED.md), [source suite](soil_c_nltha_suite.py.md), [shared hashing](../shared/file_hashing.py.md), [output contract](../inputs/output_contract.py.md), [Python JSON](https://docs.python.org/3.12/library/json.html). Software provenance checks, not new structural formulas or NBC interpretations.

Tests added for missing/changed/swapped waveform bytes, duplicate model keys, output within model export and protecting input with overwrite opt-in. Existing successful explicit-map fixture now contains temporary registered bytes. No actual Windows or native model execution; full CI pending. No measured speedup claimed. Report writes are not a transaction and concurrent source/destination modification is not guarded; use a fresh output directory and immutable local source files. Existing configurations should be regenerated into a new directory and revalidated; do not relabel historical cases.

### 2026-12-04 matrix publication follow-up

The generator rejects a symbolic-link output root before resolution and linked planned result directories. Existing derived destinations are checked for regular-file type and duplicate nonzero filesystem device/inode identities in overwrite mode. Each JSON and CSV uses the existing shared atomic writer; the exact plan fields consumed by Stage 38, record ordering, 112/224 count, scales, time steps and unresolved review flags are unchanged. This is individual file replacement, not a transaction across the full matrix. Atomic publication changes serialized JSON key order and final newline; parsed values are unchanged. Windows junction/reparse-point behavior and concurrent filesystem mutation are not independently established. Fresh output directories remain the recommended policy. Synthetic tests cover hard links, symlinks and deterministic regeneration. No numerical or native solver change, no speedup claim.

Before publishing any plan or manifest, the generator verifies that every existing parent of a plan file or planned result directory is a directory. The regression places a regular file at `configs/M6/SLS` and `results/M6/SLS` in separate fixtures and verifies that generation leaves each fixture intact.

## 2026-12-05 — existing result evidence protection (Module 30)

The run-matrix generator now rejects every planned case result directory that already contains an entry, including hidden files and existing orientation directories, before publishing any configuration or manifest. This matches the direct existing-model runner's fresh-output principle. Missing and empty result directories remain valid; `allow_existing=True` permits replacement of derived configuration files only, not association with prior results. Use a fresh matrix root for a new campaign and preserve original evidence. Existing source identity, ordering, 112 configurations/224 intended orientations, preliminary step, scale and engineering flags are unchanged. This is a pre-publication filesystem check, not a reservation or a transaction against concurrent modifications. Regression: `tests/verify_soil_c_run_matrix.py`.
