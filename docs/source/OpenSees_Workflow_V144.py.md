V144 numbered workflow navigation now uses canonical program names. It searches top-level and nested model/state result candidates but NEVER treats file existence as solver completion, model equivalence or NBC acceptance. This is read-only, manually refreshed directory discovery. See tests/test_import01_audit_and_workflow.py for synthetic regression. Full native Windows search and source hash validation remain pending.

## 2026-11-15 canonical workflow candidate discovery

`workflow_status` now searches **stage-owned** `02_GRAVITY`, `03_ESM`, `04_MODAL`, `05_MRSM`, `06_LINEAR_TIME_HISTORY`, `07_NONLINEAR_TIME_HISTORY` trees and the preserved legacy `OpenSees_Analysis_Results` in parallel; it does not falsely infer absence because only the older legacy tree was searched. Stage source/inputs are read at the selected export root and `01_ETABS_EXPORT` categorized mirrors. Processing sidecars are not analysis files, and a file named Summary remains **CANDIDATE_FILE_FOUND_VALIDATION_REQUIRED**, not completed or conforming. The GUI Export inventory action writes immutable unique run reports under `01_ETABS_EXPORT/00_MANIFEST/INPUT_READINESS`, not another root-level `Available_Inputs_And_Steps_V144.json`. Existing root reports are not moved or deleted.

Unit regression: `tests/test_export_workflow_roles.py` and `tests/test_import01_audit_and_workflow.py`. This does not establish full motion duration, model SHA identity, source mass equivalence or native ETABS/OpenSees validation.

The record-pair checklist displays the same NBC gravity constant as the transient runtime. In a metre-based model, Acc(g) uses 9.81 m/s² per g once. Input already in m/s² uses 1. The numerical motion scale is a separate, dimensionless input. An inventory records the review instructions and leaves checklist approval to the reviewer.


## 2026-11-23 — direct available values in workflow inventory

`inventory(folder)` includes `direct_available_values` from `components.model.readiness_available_values.collect_available_project_values` when the current nonlinear model builder exists. The data are read only from the selected local export and installed, cited PEER specimen cards. Incomplete source values remain missing and the snapshot explicitly states `UNAPPROVED`. Existing steps and GUIDE remain intact; no source-input, approval, material or FSAM field is changed.


## 2026-11-23 — Evidence-aware status in the 1–9 GUI

The original `workflow_status()` remains a **filename discovery API**, returning nine candidate/no-file pairs unchanged for compatibility. The GUI uses `workflow_evidence_status()` to distinguish source-only and review-snapshot ESM files from canonical stage solver results. For a candidate under a true `<stage>/RUNS/<state>/<case>/<run-id>/02_RESULTS/` directory, it inspects `CASE_MANIFEST.json` through the central `inspect_case_manifest` and checks the full recorded model SHA against the selected current `OpenSees_Complete_Model_Data_V118.json`. Missing model source, changed SHA, malformed/misfiled manifest, or non-completed solver status are explicitly distinguished and remain unverified.

Even a matching model SHA and `COMPLETED_SOLVER_ONLY` status produce only **MANIFEST COMPLETED - NUMERICAL EVIDENCE UNVERIFIED**, not native structural equivalence or full physical record completion. A file under `REVIEW_SNAPSHOTS` is a review artifact, not a solved ESM analysis. Historical legacy results remain visible with no false approval. Non-discovery means **no file discovered in searched locations**, not proof no run exists. Linear TH remains optional for NLTHA. Synthetic tests: `tests/test_workflow_evidence_status.py`. No engineering models, recorded support fixes, or source EDB changed.

The current export's assembled-model SHA is streamed once per refresh. Candidate inspection prefers a matching completed manifest over stale, malformed or unverified candidates. A manifest with only a script SHA is reported as unverified for the assembled model. Stage 14 summaries are found directly in the canonical results directory, and the Stage 38 status file appears in the research diagnostic row.

When a recognized result is unavailable, the workbench can show the recorded status from a validated stage manifest under `RUNS`. A model SHA match is required for a current-model status. A script-only run shows its recorded state as unverified for the assembled model. Stage 16 uses the history provenance marker to keep its run status separate from Stage 38. A recorded running status does not establish that the process is still active.

## 2026-12-04 — Registry-driven launcher index

The evidence review still has nine rows, with the original engineering evidence mapping. The separate read-only launcher-index tab renders all current registry paths grouped by phase; its displayed range derives from the registry size. It is navigation help, not a new analysis or automatic run-all sequence. Retired names are resolved by `tools/run_workflow.py`. Text rendering and evidence routes are covered by solver-free regression tests; native Windows/Spyder visual verification remains pending.


## 2026-12-04 — selection-bound snapshot replay on the registry baseline

Replays the focused changes from [PR #431](https://github.com/bikenshrestha2024/etabs-opensees-thesis/pull/431) onto the numbering closeout baseline, preserving the registry-driven navigation. The shared lexical export-path guard checks known inputs and candidates, known JSON inputs must be objects, and a single advisory snapshot carries all nine displayed rows. Strict finite JSON is serialized before exclusive report creation. Selection edits clear stale displays and cancelling Browse preserves selection. This is synchronous, not a transaction across active files, and does not establish model or solver acceptance. Tests: `tests/test_workflow_evidence_status.py`. No runtime benchmark or native GUI check performed in this replay.


## 2026-12-04 — Module 02 follow-up dependency review

Following merged [PR #437](https://github.com/bikenshrestha2024/etabs-opensees-thesis/pull/437), inspected the complete `readiness_available_values.py` collector, the compatibility wrapper `OpenSees_Readiness_GUI_V134.py`, the workflow registry, and the called `available_evidence`, `inspect_case_manifest`, `export_root_for` and file hashing implementations (called sections, not complete transitive modules). Duplicate selected-material hashing is addressed in [the owner guide](components/model/readiness_available_values.py.md), including a bounded operation-level measurement. Remaining review items: advisory GUI scans are synchronous; capped legacy/modal discovery needs explicit completeness treatment; downstream path resolution needs lexical-link and junction review; concurrent writes are not transactional. Native source identity and physical acceptance remain NOT_VERIFIED.


## 2026-12-04 — bounded background inventory and extended dependency inspection

The Module 02 workbench uses a single daemon scanner with one pending request and one result slot. Only the Tk event loop applies results; changing selection invalidates the generation immediately, intermediate pending selections coalesce, and closing the window signals worker shutdown. An already running read is not forcibly cancelled. Export writes exactly the displayed snapshot (disabled until a current scan succeeds); refresh explicitly for newer evidence. JSON serialization occurs in the scanner, not the GUI thread. The source files remain untouched.

Full source read in this iteration: `components/model/readiness_gui.py` (471 lines), `components/inputs/output_contract.py` (554), `components/inputs/output_layout.py` (317), `components/inputs/project_output_layout.py` (204), including sections inspected earlier. Further transitive dependencies, including production draft binding, project workbook discovery, literature source selection and native call paths, are not fully reviewed. Existing broad shared writers are not modified in this patch. Identified follow-ups: non-modal hint discovery limits; linked-path handling in advisory hints and manifest reader; concurrent draft/report changes; legacy output routing. These are not engineering verification.

Regression: bounded worker request coalescing and error recovery in `tests/test_workflow_evidence_status.py`. Native Windows/Tk responsiveness and full-inventory elapsed/memory benchmarks remain pending.


### Reproducible whole-inventory benchmark

The headless CI job separately executes `RUN_READINESS_BENCHMARK=1 python -m pytest -q -s tests/test_workflow_evidence_status.py -k synthetic_readiness_benchmark`. It uses synthetic 1,057 nodes, 750 frames, 2,900 shells, 25 diaphragms, 24 modal result candidates and an 8 MiB material file; no native project data. It compares actual historical owner functions from baseline `f2891404a9483fd986c8f273c4216cee8aa54b8f` against the current functions with seven alternating paired timings, checks complete output equality except two additive zero/empty diagnostics, and measures Python allocation peaks separately via tracemalloc. Includes snapshot, unique JSON report write, readback and cleanup. Reports a machine-readable `READINESS_BENCHMARK_JSON` log line. CI is not a wall-clock performance threshold; no timing result is asserted before the job executes. This is not a native ETABS/OpenSees run or process RSS measurement.

### Excel workbook

The Excel export captures the current display generation and writes the four
workflow tabs on a worker thread. The launcher sheet uses the workflow registry.
The available-values sheet uses JSON pointers and numbered text parts. Status
and provenance come from the captured snapshot, including the advisory
`NOT_VERIFIED` engineering acceptance field. The workbook is published to the
manifest folder after the write completes.

**Studio workbench** passes the current folder field to Module 37. The
workbench resolves the selected assembly and provides the two named Studio
editions and the numbered analysis controls.
[Module 37 source guide](components/ui/opensees_studio_module.py.md)

### Invalid export JSON

If an inventory input cannot be decoded or parsed, the background scan reports the input path and parser diagnostic. Check that the identified file belongs to the selected export and that its generating process finished before refreshing. The scan publishes an inventory only after it can read the required present inputs. Regression coverage is in `tests/test_workflow_evidence_status.py`.

Both run layouts participate in workflow status. The inventory checks `RUNS/<state>/<run ID>` and the older `RUNS/<state>/<case>/<run ID>`, then validates the case manifest before considering model identity and execution status.

Evidence check 8 recognizes a source-matched Stage 38 result with two independently checked short histories and displays the shared diagnostic endpoint. The result remains under research evidence. Evidence check 9 continues to represent the reviewed nonlinear workflow.
