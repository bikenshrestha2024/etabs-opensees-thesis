# transient_runtime.py — source documentation

**Python source:** [components/shared/transient_runtime.py](../../../../components/shared/transient_runtime.py)
**Git baseline content SHA:** 8cf48f360c378d72ed6e6c042ae7d3d15596895d
**Subsystem:** Solver, logging and response numerical utilities
**Priority:** P1 — verify with unit/integration tests

## Responsibilities and contracts
Part of the shared implementation subsystem. Check the exact classes/functions, argument names, return structures and imported callers in the linked source before altering its interface. This guide documents engineering verification obligations, not an already-completed API test.

## Source, inputs, units
Document original ETABS export path/SHA, declared kN-m-s model units, stress conversion, local axes, accepted coordinate/section mapping and any third-party scientific input. Do not substitute nominal reinforcement, material grade or a literature benchmark for tested project data.

## Outputs and failure conditions
Capture source commit SHA, model/ground-motion fingerprint, ULS/SLS, record orientation, completed physical duration, solver diagnostics, exception traceback and linked reports. Mark failed or truncated runs and do not include them in thesis rankings.

## Research and standards
Relevant register IDs: See subject-specific source citations. Consult [research reference register](../../../00_RESEARCH_REFERENCES.md). These identify potentially applicable publications, not proof of parameter calibration or test reproduction.

## Regression acceptance
Review source syntax and imports, create a focused unit test, then run an isolated OpenSeesPy component or ETABS-comparison benchmark where applicable. For full-building NLTHA require all [thesis acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md).

[Module documentation index](../../00_SOURCE_GUIDE_INDEX.md)

## 2026-11-30 — common post-start numerical history gate
The standard LTHA and NLTHA runners retain their positive-time accepted rows, without fabricating a zero-time response. Before publishing completed metadata or summaries, the shared gate independently checks the actual starting clock, all finite consistent response channels, strictly increasing accepted times, integration step bound (including legitimate adaptive subdivisions and final remainders), and agreement between the last recorded time, solver clock and requested endpoint. Linear steps also check committed clock progression and finite rows before recording. The per-case summary exposes `history_completion_gate`. Failure follows the existing incomplete-case path. This is numerical bookkeeping only: no solver, damping, loads, source models or native engineering acceptance changes.

The common history completion message also binds both standard runner logs to the verified history gate and respects declared diagnostic truncation. This prevents a deliberately shortened linear trial from sending a misleading `[OK]` message to the batch ledger.


## 2026-12-01 — stream model identity hashing in history metadata

Both standard LTHA and NLTHA call `history_metadata` at case start, on completion, and on an incomplete/failure path. The function still hashes every exact byte of the current assembled model JSON on each publication, but uses the standard-library `hashlib.file_digest` (Python 3.11+, project runtime 3.12) over a binary stream instead of allocating the whole file. Missing payload still produces null; read errors propagate; no cache, normalization, skipped byte or changed metadata schema. The accepted-history CSV and source model are not written by this function. A digest is file identity only and does not prove source or solver equivalence. Concurrent file changes are not made atomic by this change.

Controlled local benchmark: Python 3.13.5 Linux, 67,108,869-byte synthetic payload made of 64 repeated 1 MiB blocks (each truncated repetition of the bytes of `{"node":123,"mass":1.23456789012345,"coords":[0.0,1.5,2.0]}\\n`) followed by CRLF plus UTF-8 BOM. Seven alternating samples, warm filesystem, median: original 67.431417 ms, streaming 49.437885 ms (1.364x). Python tracemalloc peak: 67,113,407 bytes original and 267,345 bytes streaming (99.60% reduction). Exact SHA-256 matched: `52875fd8b22ab761c3f9db011755a350cf138f9922f4bf254eae5a8104e5cd86`. This measures hashing only, not a native solver or full workflow.

Regression in `tests/test_history_batch_completion_gate_v7.py`: null digest for missing payload; exact hashes for empty, multi-block and changed bytes; forbid whole-file reads; unchanged history CSV and payload; preserved metadata fields and statuses. All six previously untagged public symbols now carry uniform reference-tagged docstrings; remove only their resolved entries from the frozen citation exception list. No integration step, accepted history sample, physics, convergence bound or acceptance flag altered.

## 2026-12-05 — streaming post-start verification

`verify_post_start_history` accepts existing sequences and single-pass iterators, recording the first timestamp and count as rows are validated rather than indexing or sizing the input afterwards. Empty iterators fail explicitly. The returned report, existing tolerance, channel checks, increment constraints and completion status remain unchanged for valid list input. Module 32 reuses this owner for independent saved CSV history verification, avoiding a duplicate clock policy and a complete in-memory history copy. Regression: `tests/test_history_run_output_contract.py`. No measured runtime improvement or native convergence claim.
# Diagnostic workload

The workload JSON reports requested steps for the selected trial duration and full-record step counts for each orientation. The motion digitization interval and NBC integration bounds control both counts. Adaptive nonlinear retries and substeps are additional.

