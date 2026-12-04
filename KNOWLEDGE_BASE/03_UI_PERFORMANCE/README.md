# GUI and transient performance / accuracy

## Readiness dashboard — implemented 2026-11-12

**When:** project selection and Refresh evidence. **Why:** hashing numerous evidence files on Tk's main thread can block clicks/scroll. **How:** a daemon worker performs the existing `audit()` without any Tk calls; a 100-ms Tk poll applies results. A monotonically increasing request ID discards stale results if another project/model was selected. **Where:** `components/model/readiness_dashboard_gui.py`. **Who:** UI maintainer verifies non-blocking Tk behavior; structural reviewer remains responsible for signoff.

**Data correctness:** the audit now caches each evidence SHA-256 **only within the current audit**, eliminating repeated reads for evidence reused across categories; each subsequent refresh recomputes hashes. Source paths, result status and reviewer signoff have not been relaxed.

**Feedback:** progress text while scanning; export is rejected while no complete report exists; failures name the problem. Existing relative outputs remain unchanged.

**Limitations:** this improves dashboard responsiveness, **not** the native OpenSees solve rate. A real Windows/Tk UI test and large project stress benchmark remain pending. File SHA snapshots can still change on disk during reading: don't edit model/evidence while preparing signed results.

## Linear and nonlinear solver performance — research gate

Keep fixed model/record SHA and identical dt for A/B performance comparisons. Distinguish:
- model/gravity building and eigen calculation;
- `ops.analyze(1, dt)` native transient time;
- `ops.reactions()`, node sampling and CSV recording time;
- GUI log append/time, export/plot time and total wall clock.

Old Kobe evidence: XY finished approximately 8,040 s, YX incomplete in supplied screenshot, 37,776 equations, ~0.5 steps/s. The currently committed factorOnce and vector-reaction options are opt-in experiments, **not** verified general speedups.

An elastic model assumption must be physically verified before `Linear -factorOnce` is enabled. A nonlinear or changing-tangent model requires a suitable native algorithm and valid damping/integration scheme. Never reduce integration duration or required output points merely to claim performance.

## UI consistency policy

All analysis modules should eventually expose scroll, copy full log, ZIP export, stop/cancel child process, stage and full-record status, immutable file manifest, exact run path and troubleshooting entry point. Each change needs GUI regression plus real Windows test; do not replace stable controls wholesale.

**Refresh backpressure:** The dashboard uses **one background audit worker per window** rather than a thread per Refresh click. Rapid project/model changes are coalesced; stale reports never overwrite newer selections. The worker exits after window destruction.

## Repository-wide performance and documentation standard — 2026-12-01

Apply to active production owners and tests. Retain archived evidence unchanged.

| Stage | Profile separately | Safe candidates |
| --- | --- | --- |
| Startup / readiness | imports, reads, GUI latency | lazy imports, request-local reuse, worker backpressure |
| ETABS / Excel | COM calls, rows, parsing, serialization | bulk retrieval, read-only streaming, exact identity indexes |
| Assembly | topology, mesh, load mapping, mass, reports | invariant lookup reuse, preserve source identity and sum order |
| Gravity / ESM / modal / MRSM | preparation, native solve, recovery, reporting | reuse immutable verified inputs; preserve independent cases, full modes and checks |
| LTH / NLTHA | assembly, preload, eigen, native step, recovery, recording | profile native and Python overhead separately; retain required states, retries and channels |
| Postprocessing / M0–M6 | parsing, reduction, output, memory | exact streaming, indexed joins, bounded workers and isolated solver domains |

**Precision contract:** No reduced floating-point precision, geometry, mesh, duration, integration resolution, modal coverage, output channels or validation. Do not alter tolerances, solver algorithms, stiffness, damping, supports or loads for performance-only edits. Preserve 32 supports + 44 transfer points, full gravity including roof live, separate NBC Table 5-1 seismic mass, P-Delta and ULS/SLS. Preserve accumulation order; otherwise independently quantify numerical differences and obtain approval. Never reuse nonlinear state as another case.

**Benchmark record:** before/after Git SHA, model/input hashes, case, environment, solver version, hardware, configuration, warm/cold cache, repeat count, median elapsed, peak process memory (or explicitly labelled Python allocation peak), output equivalence, tests and open native gates. No timing-dependent CI assertions. No extrapolation from microbenchmark to whole workflow.

**Uniform comments and docstrings:** imperative one-line summary; as applicable add Purpose, Args, Returns, Raises, Units, Assumptions, References, Validation and Limitations. Four-space indentation, readable PEP 8 names, consistent English. Comments explain why, units, sign conventions, data ownership and invariants, not obvious syntax. Preserve public APIs and existing source guides. Do not assert unexecuted tests or unverified calibration.

**Uniform citations:** retain existing `[REF ...]` convention and canonical research-register IDs. Engineering equations cite verified author/year, clause/equation/table/printed page or specimen, official URL or DOI in source guide, and applicability limits. Source contracts cite repository-relative path and symbol. Project evidence cites model/case ID and digest, not private paths. Software optimization cites owner guide and regression evidence, not unrelated literature. Never invent missing metadata or reinterpret a citation as calibration. Maintain one canonical scientific source register and existing IDs.

**Acceptance:** record owner/callers, deterministic tests, measured scope, changed files, native checks and unresolved engineering gates. Separate implementation, regression, native execution and physical acceptance. No sensitive data upload.


## 2026-12-01 — remaining citation and performance acceptance inventory

Snapshot from the frozen exception list at base `86bf235e9cb75fe7957eff7eefd593120a7f0044`, after the three proposed MRSM report docstring resolutions: 388 outstanding legacy reference-tag exceptions. These counts are a review queue, not a count of unreviewed lines or proof that every tagged reference is scientifically correct. The active source owners and their archived runtime snapshots remain separate.

| Owner area | Remaining legacy reference-tag exceptions |
| --- | ---: |
| validation | 111 |
| nonlinear_time_history | 69 |
| sections | 39 |
| model | 37 |
| ui | 37 |
| equivalent_static | 26 |
| inputs | 25 |
| gravity | 15 |
| response_spectrum | 14 |
| shared | 8 |
| modal | 4 |
| linear_time_history | 3 |

**Completion gates still open:** same-model native Windows ETABS extraction, gravity source/mesh/rigid-zone force reconciliation, native modal and MRSM generalized mass, complete LTH/NLTHA accepted histories, M0–M6 matrix and same-input total-time comparisons. The historical 768.045-kN gravity residual remains unresolved. The software CI suite cannot replace these measurements. Treat operation-level benchmarks separately; do not multiply their speedups or represent a report-only change as an eigensolver acceleration. Use existing per-stage timing logs and one source/case-bound ledger for native comparisons. Review all remaining citation exceptions against the actual source before removal. This snapshot does not assert complete repository-wide optimization.


## 2026-12-01 — V135 inventory and citation ratchet follow-up

After the 388-exception snapshot above, the proposed design-check patch resolves the ten reference-tag exceptions in `components/validation/design_checks.py`, leaving 378 (validation owner: 101). See its source guide for the exact 2,092-member inventory replay; all measured records matched. This is an operation-only benchmark, not a whole-analysis speedup or physical certification. Existing native completion gates remain open.


## 2026-12-01 — action vector and mapping lookup follow-up

At base `09811dbed069a86f8b89c25beec708b188e029c8` the exception count is 378; this proposed change resolves nine section mapping references, leaving 369 (sections owner: 30). Two isolated exact-output performance comparisons are documented in the [V135 design-check guide](../../docs/source/components/validation/design_checks.py.md) and [mapping guide](../../docs/source/components/sections/mapping_audit.py.md). No solver time or native model equivalence claim. Native execution, all-module total-time comparisons and remaining citation review remain open.


## 2026-12-04 — reference-tag ratchet closed
The enforced ratchet file `tests/data/ref_tag_baseline.json` held 291 untagged public symbols at base `9efc5b9a` and is now empty; see [REF_TAG_CONVENTION.md](../../docs/REF_TAG_CONVENTION.md) for the counts and the 17 placeholders that still need a source. The 388, 378 and 369 figures in the entries above are the same enforced ratchet file at earlier commits (391 entries at `86bf235e`, 378 at `09811dbe`, 291 at `9efc5b9a`); they were counts of this tracker, not a separate list. This is a documentation and provenance change only: no executable code, tolerance or solver setting changed, and no performance claim is made.
