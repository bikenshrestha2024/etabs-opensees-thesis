# gui_and_reports.py — source documentation

**Python source:** [components/modal/gui_and_reports.py](../../../../components/modal/gui_and_reports.py)
**Git baseline content SHA:** 7abb5e4d8b606507639b71149478bdf9fc5d8799
**Subsystem:** Modal analysis and numerical damping
**Priority:** P1 — verify with unit/integration tests

## Responsibilities and contracts
Part of the modal implementation subsystem. Check the exact classes/functions, argument names, return structures and imported callers in the linked source before altering its interface. This guide documents engineering verification obligations, not an already-completed API test.

## Source, inputs, units
Document original ETABS export path/SHA, declared kN-m-s model units, stress conversion, local axes, accepted coordinate/section mapping and any third-party scientific input. Do not substitute nominal reinforcement, material grade or a literature benchmark for tested project data.

## Outputs and failure conditions
Capture source commit SHA, model/ground-motion fingerprint, ULS/SLS, record orientation, completed physical duration, solver diagnostics, exception traceback and linked reports. Mark failed or truncated runs and do not include them in thesis rankings.

## Research and standards
Relevant register IDs: R10. Consult [research reference register](../../../00_RESEARCH_REFERENCES.md). These identify potentially applicable publications, not proof of parameter calibration or test reproduction.

## Regression acceptance
Review source syntax and imports, create a focused unit test, then run an isolated OpenSeesPy component or ETABS-comparison benchmark where applicable. For full-building NLTHA require all [thesis acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md).

[Module documentation index](../../00_SOURCE_GUIDE_INDEX.md)


## Modal GUI process cancellation (2026-11-04)

The shared `panel` already has a **Stop selected batch** control; avoid duplicating it. In the worker, after `proc.wait()`, check the saved cancellation flag **before** reading any generated modal JSON or interpreting a nonzero exit code. Label an operator cancellation `CANCELLED` and skip queued ULS/SLS states; clear the process pointer in `finally`. `components.shared.case_status.modal_exit_status` is tested by `tests/verify_modal_cancel_status.py`. This is UI lifecycle integrity, not an eigenvalue validation or proof that an external executable terminated without child processes.


## 2026-11-15 verified context contract source review

NBC 105 modal child runner source and original input workbook import previously derived helper/project root using Path(__file__).parent, dependent on direct-module vs root exec facade context. Source-aware root used for both. Mode selection, actual original workbook, Ritz/eigen etc remain unchanged; native ETABS/OpenSees equivalence not verified.

Scope of tests: synthetic direct-module import, exec-root facade, exported-runtime facade path consistency in `tests/test_facade_runtime_context.py`. No native ETABS/OpenSees, source workbook or full engineering model was executed in these path-only regressions.

## 2026-11-22 — modal Rayleigh periods are external GUI inputs

The modal dialog variables tr_x and tr_y are externally supplied reference periods that the GUI passes to nbc105_period_estimate. The eigenvalue/mass audit DOES NOT perform a new NBC §5.1.1 Wi-Fi-di Rayleigh analysis, nor does it independently verify the provenance of an entered period. The generated runner now records EXTERNAL_GUI_INPUT_NOT_COMPUTED_BY_MODAL_SOLVER, exports modal_model_basis_audit, and prints [MODAL MODEL BASIS] so the 76 source restraint IDs, 32 physical foundations, mesh transfer and active stiffness basis cannot be conflated.

The workbook NBC Summary now distinguishes source-based model restraint count, stiffness policy, Rayleigh input origin, successful numerical mass coverage, and native physical engineering acceptance. Source model is not modified. This fixes misleading reporting but does NOT repair the known original 768.045-kN pointwise ETABS-elastic reaction residual.

## 2026-11-22 — foundation and seismic-mass operator controls

Modal GUI now offers the shared `PHYSICAL_32`, `SOURCE_76`, `WALL_BASE_97` case selector and `SOURCE_DISTRIBUTED` vs optional `STORY_LUMPED_NBC` dynamic mass operator. Generated modal runner freezes settings to avoid reused GUI state changing a previous run, then validates model builder's returned actual support tags and `support_case_evidence` to detect an old copied runtime. These settings affect actual modal eigenphysics; historical periods, mass participation, Rayleigh external input and native ETABS validation remain separate.


## 2026-11-24 — compact Modal run bound to model script fingerprint

`prepare_canonical_modal_run` now checks that the selected builder is an existing `.py` file, SHA-256 hashes the script contents once, and passes that checksum as **`source_script_sha256`** to the shared `create_case_run`. It saves the exact same checksum in `00_INPUT_SOURCE/MODAL_INPUT_PROVENANCE.json`. A long `ULS_Floor_3_...` case label is compacted to at most 48 characters beneath `04_MODAL/RUNS/<ULS|SLS>/<case-id>/<unique-run-id>`; subsequent script source changes select a distinct new parent without moving previously created runs. No EDB name or `latest` fallback becomes an artificial script fingerprint. For a short label, original name remains unchanged.

**Provenance status:** `model_script_sha256` identifies a source code file, NOT the assembled-model SHA, original EDB SHA, stiffness state, reinforcement/material calibration or a numerically equivalent ETABS model. `assembled_model_sha256` and `source_edb_sha256` remain `null` when native evidence is unavailable. Saved Modal result consumers still use the established state-specific result and manifest paths; old long cases remain discoverable. This is only filesystem/source-identity verification. `tests/test_modal_script_case_provenance_20261124.py` and `tests/test_modal_canonical_output_v2.py` cover the new and existing reader behavior.
## Re-exporting modal evidence

New modal runs use `04_MODAL/RUNS/<state>/<UTC-ID>`. Their archived ZIP and latest state locator live under `04_MODAL/07_EXPORT_ZIP`. A verified archive is reused when the same run's evidence has unchanged content. Changed evidence creates a new revision. Legacy runs and their saved case-local archive paths remain readable. The archive includes each identical presentation artifact once, and the solver data remains in `02_RESULTS`.

Compact runs and earlier runs with a case manifest in `04_MODAL/RUNS` require a valid manifest for the selected state with `COMPLETED_SOLVER_ONLY` status. The exporter checks that the archived manifest and result match the exact bytes it reviewed. A failed check leaves the latest locator on its previous package. [Shared case manifest contract](../inputs/output_contract.py.md)

## 2026-12-03 — canonical file fingerprinting

The generated modal runner imports the shared SHA-256 helper after inserting the actual repository root into sys.path. Modal model-data, configuration and source-script fingerprints continue to use exact bytes, in the original order and at the original validation points. No model script, modal solver settings or output status changes. Hashing never caches path contents; SHA-256 remains the digest of exact bytes. No new timing measurement is claimed. Fresh CI and native execution remain required. See `engineering/agent_edits/2026-12-03/modal-model-history-provenance.json`.

## 2026-12-06 — completed modal case identity

The modal worker checks the assembled data and configuration hashes before and after solving. The canonical case links those hashes and the actual assembly-code fingerprint to the original builder script. It records the ETABS EDB hash when the connectivity export and project manifest identify the same EDB and its current bytes match the manifest. The case retains its solver-only status and its original compact run ID.

## Completed result checksum

Before marking a canonical run complete, the worker checks the saved `02_RESULTS/NBC105_Modal_V111.json` against the result it used for the report and records its exact byte hash as `modal_result_sha256` in the case manifest. The shared reader checks the digest on the bytes it parses for the viewer, period references, ETABS comparison, and review ZIP. Older manifests without this field remain readable under their existing checks. If a completed result changes, keep the saved files for investigation and rerun Modal to produce a fresh result before exporting again. A rejected export preserves the earlier ZIP and locator. The checksum establishes result-file identity. Native modal equivalence still requires matched ETABS evidence. [Modal engineering review](../../../../REVIEW_MAIN/03_MODAL/REVIEW.md)
