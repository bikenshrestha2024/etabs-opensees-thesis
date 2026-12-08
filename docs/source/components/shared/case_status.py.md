# case_status.py — source documentation

**Python source:** [components/shared/case_status.py](../../../../components/shared/case_status.py)
**Git baseline content SHA:** c5721395c6663c6a0246fa43245b3e1cc40972ab
**Subsystem:** Solver, logging and response numerical utilities
**Priority:** P1 — verify with unit/integration tests

## Responsibilities and contracts
Part of the shared implementation subsystem. Check the exact classes/functions, argument names, return structures and imported callers in the linked source before altering its interface. This guide documents engineering verification obligations, not an already-completed API test.

## Source, inputs, units
Document original ETABS export path/SHA, declared kN-m-s model units, stress conversion, local axes, accepted coordinate/section mapping and any third-party scientific input. Do not substitute nominal reinforcement, material grade or a literature benchmark for tested project data.

## Outputs and failure conditions
Capture source commit SHA, model/ground-motion fingerprint, ULS/SLS, record orientation, completed physical duration, solver diagnostics, exception traceback and linked reports. Mark failed or truncated runs and do not include them in thesis rankings.

### V151 interruption review

`finish_pending()` stages the interrupted rows while holding the ledger lock and publishes a single JSON snapshot through the shared output writer. It updates the in-memory rows after publication succeeds. A failed replacement leaves the previous file and in-memory states available for retry. A second interruption notification has no pending work to publish. The published rows retain the case, status, stage and elapsed seconds. The monotonic start value is local process state and stays in memory. Existing Modal, MRSM and time-history status filenames remain usable.

The archived V151 harness targets `outputs/OpenSees_NBC105_V151` and `work/tmp151` and includes three Tk construction checks. That release runtime was unavailable. The current ledger regression covers interrupted and completed rows and a failed replacement. The analogous current Concrete01 coupon generated 721 rows with the historical harness inputs and the workbook reopened with its conversion formula and chart. This is a component smoke check. [Archived harness](../../../../Verification_V151/test_v151.py) · [Historical V151 notes](../../../../archive/previous_versions/HISTORICAL_NOTES/RESEARCH_DIAGNOSTICS/REVIEW_V151.md)

## Research and standards
Relevant register IDs: See subject-specific source citations. Consult [research reference register](../../../00_RESEARCH_REFERENCES.md). These identify potentially applicable publications, not proof of parameter calibration or test reproduction.

## Regression acceptance
Review source syntax and imports, create a focused unit test, then run an isolated OpenSeesPy component or ETABS-comparison benchmark where applicable. For full-building NLTHA require all [thesis acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md).

[Module documentation index](../../00_SOURCE_GUIDE_INDEX.md)


### Modal worker exit states

`modal_exit_status(cancelled, exit_code)` returns `CANCELLED` if the GUI stop flag was set, even when process termination yields a nonzero operating-system exit code; otherwise `FAILED` for nonzero or `COMPLETED` for zero. `CaseLedger.finish_pending` marks queued work `NOT COMPLETED`. Test `tests/verify_modal_cancel_status.py` is solver-free.


## 2026-11-14 V7 batch completion gate

`history_batch_exit_gate(ledger, exit_code, cancelled=False)` is the shared fail-closed LTHA/NLTHA GUI completion policy:

- **COMPLETED_SOLVER_ONLY** requires a zero child-process return code AND a structured `[OK] <case>:` entry for **every** requested record/orientation in `Time_History_Case_Status_V151.json`.
- **INCOMPLETE** is returned for missing/queued/in-progress/failed/truncated individual records even if Python exits 0.
- **FAILED** is returned for nonzero natural process exits; **INTERRUPTED** for deliberate operator cancellation.
- This only verifies structured solver-run accounting, **not full physical record duration, convergence at every accepted state, ETABS equivalence or NBC compliance**. Detailed output/time vectors, force transfer and end-of-record checks remain native evidence gates.
- Both linear and nonlinear GUI wrappers now use this gate for their summary log, `CASE_MANIFEST.json` solver status, and whether to auto-open/combine the saved results. Original solver source/motions and existing runs are unchanged.

CI regression: `tests/test_history_batch_completion_gate_v7.py`.


## 2026-11-23 — Optional source-provenance in shared CaseLedger

`CaseLedger(path, ids, provenance={...})` accepts an optional dictionary of
source/run identifiers, and `set_provenance(**fields)` atomically updates
the same current-run ledger. Existing LTHA/NLTHA callers without metadata
retain their original JSON format, log statuses and completion behavior.
The new MRSM caller records source model JSON SHA, stiffness state, selected
configuration digest and created unique run directory.

**A `COMPLETED` case row is a process/log status, not numeric or structural
equivalence evidence.** Consuming modules must independently reopen matching
numeric results and original source-identity records. Historical ledgers
without provenance remain readable but do not certify current-source cases.
Synthetic regression: `tests/test_mrsm_reopen_source_gate.py` plus
`tests/test_history_batch_completion_gate_v7.py`.


The Stop control records cancellation before or after the solver child attaches. A child that attaches to a cancelled batch is terminated. New history batches clear the previous cancellation state.


## 2026-12-01 — status-line rules recorded in the docstrings

`update_history_case(ledger, line, current_case)` recognises only the structured `[START]`, `[PROGRESS]`, `[TRUNCATED]` and `[OK]` stdout lines and ignores a line naming a case that is not in the ledger. `[START]` and `[PROGRESS]` return the running case key; `[TRUNCATED]` and `[OK]` return `None`. A later `[OK]` never overwrites a `TRUNCATED`, `FAILED` or `NOT COMPLETED` row. `panel(parent)` returns the shared holder dict (`ledger`, `process`, `cancelled`) and refreshes its table every 1000 ms; its elapsed column is wall-clock time. Documentation only; behaviour unchanged.

## 2026-12-02 — ordinary stdout status-parser fast path

The shared LTHA/NLTHA worker status parser rejects ordinary built-in string lines by their literal prefix before running four anchored regular-expression searches. Only the four existing prefixes can enter status parsing. All existing regex validation, status transitions, time/progress formatting, ledger writes and return values remain unchanged. Non-string inputs and string subclasses retain the original regex behavior. This does not suppress log text, reduce recorded channels, change native integration or change completion criteria.

Benchmark: copied baseline and patched parser functions in CPython 3.13.5 on Linux x86_64; synthetic stdout, seed 1928, 100,000 lines per workload, nine alternating warm timing pairs, in-memory ledger (no disk or GUI). Median elapsed (before → after): ordinary only 36.467 → 8.999 ms; 1% sampled status-like lines 40.618 → 10.117 ms; 10% status-like 45.742 → 18.960 ms; status-like only 87.533 → 85.890 ms. Status-like fixtures also contain malformed/unknown cases and empty lines. One timing outlier is retained in the raw evidence; do not infer native solver speedup. Memory not measured. Exact return sequences, ledger dictionaries and write-event sequences matched in 100 seeded 150-line replays and all four benchmark workloads. Three non-string error cases matched. The new no-regex regression failed on the copied baseline and passed on the copied patched function. Full production tests and real Windows GUI timings are pending CI; no native acceptance claim. See [agent edit record](../../../../engineering/agent_edits/2026-12-02/history-status-prefix.json).
