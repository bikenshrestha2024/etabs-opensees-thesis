# literature_demo.py — source documentation

**Python source:** [components/nonlinear_time_history/literature_demo.py](../../../../components/nonlinear_time_history/literature_demo.py)
**Git baseline content SHA:** 94c676be7046007999cbff9adabe9601b38a102d
**Subsystem:** Nonlinear transient model and research constitutive laws
**Priority:** P1 — verify with unit/integration tests

## Responsibilities and contracts
Part of the nonlinear_time_history implementation subsystem. Check the exact classes/functions, argument names, return structures and imported callers in the linked source before altering its interface. This guide documents engineering verification obligations, not an already-completed API test.

## Source, inputs, units
Document original ETABS export path/SHA, declared kN-m-s model units, stress conversion, local axes, accepted coordinate/section mapping and any third-party scientific input. Do not substitute nominal reinforcement, material grade or a literature benchmark for tested project data.

## Outputs and failure conditions
Capture source commit SHA, model/ground-motion fingerprint, ULS/SLS, record orientation, completed physical duration, solver diagnostics, exception traceback and linked reports. Mark failed or truncated runs and do not include them in thesis rankings.

## Research and standards
Relevant register IDs: R01 R02 R03 R04 R05 R06. Consult [research reference register](../../../00_RESEARCH_REFERENCES.md). These identify potentially applicable publications, not proof of parameter calibration or test reproduction.

## Regression acceptance
Review source syntax and imports, create a focused unit test, then run an isolated OpenSeesPy component or ETABS-comparison benchmark where applicable. For full-building NLTHA require all [thesis acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md).

[Module documentation index](../../00_SOURCE_GUIDE_INDEX.md)

A completed teaching history requires finite recorded responses, a strictly advancing native clock that reaches each prescribed step time, and coverage through the record endpoint. The existing alternate solver algorithm is used only when a failed increment leaves the native clock at the previously accepted time. After a successful model build the demo clears the isolated native domain on return or error. A clock or response failure prevents writing a completed case history and summary.

The suite stages its figures, run log, and comparison JSON and publishes the
comparison JSON last. Completed case histories and summaries remain available
for diagnosis if final publication fails. The saved-history loader requires all
suite artifacts for folders carrying the run marker. It also supports older
history-only exports. [Bundled benchmark](../../../../benchmarks/README.md)

Module 15 and CLI `--output-root` use the managed diagnostics case. The
manifest records the source script digest and `COMPLETED_SOLVER_ONLY` after the
case histories and summaries, figures, log and final comparison publish.
Failure and interruption retain the log with the exception traceback. The
viewer gates managed cases on the manifest and expected artifacts. The legacy
`--out` option keeps the flat format in a separate fresh folder. Both routes
protect the bundled benchmark input directory. [Output standard](../../../OUTPUT_FOLDER_STANDARD.md)


## 2026-12-05 — exact motion snapshot, record preflight and response grid reuse

Pinned main `e84831a57f91445b2992377100c2381297db1782`. Complete launcher blob 0811d92c7901448973ac5d08bf1a6ce03afab3c5, both V137 demo facades, full numerical demo blob 1988aec223a02522601b18c09b163b047e524abb, GUI owner 3862ee31c633e547fe681b2a19cdde18aa56a98c and literature-material owner c8281230162337cb6f895bef5a7baaba802fa623 inspected. Also examined bundled AT2 header, output-contract helpers, facade tests and relevant main GUI routes. No new literature transcription or model-parameter change. The existing OpenSees Example 3.1 / RCFrameEarthquake profile remains an isolated teaching example, not the ETABS building.

Reject fewer than two samples, nonpositive/nonfinite record dt, nonfinite duration and samples, and nonnumeric body tokens rather than silently discarding them. AT2 whitespace-separated samples and Fortran D/d exponents supported; bundled 1559-sample header verified by new CI test. Finite positive integration dt required before native build; existing modal dt bound unchanged. One read-only array snapshot and SHA-256 shared by both comparison cases (additive source_record_sha256 in summaries), no record rematching, trimming or changed unit scale. Use exactly the old np.arange(len(acc))*record_dt grid once per case instead of per response sample; unchanged interpolation and multiplication order. Existing completed or partial suite artifacts and exclusive marker forbid reuse; lexical linked-directory preflight uses existing helper. This is cooperative ownership, not a filesystem transaction or protection from adversarial concurrent replacement. Direct single() callers are not a suite reservation. Failure partial histories, solver-state cleanup, native acceleration/time-state checks, and independent experimental verification remain open.

Local copied motion/single/run_suite code with synthetic native build and plotting boundary: initial RED 12 failed/1 passed; GREEN 13 passed; source mutation RED 1 failed; GREEN combined 14 passed. Actual solver unavailable; actual-repository tests added (including bundled record) and CI pending. Python compilation of copied test/implementation passed. Synthetic microbenchmark (Python 3.13.5, NumPy, 1559 seeded samples, 12465 query points, seven alternating repetitions, exact list equality): median 46.183178 ms -> 11.161383 ms (4.1378x); traced peak Python allocation 442504 -> 417433 bytes in separate runs. No native solve or full workflow speedup inferred. Historical profile and all native physics unchanged.


### First candidate CI correction

PR #461 initial head `eceb9c6add7cd258753cf9c21aa290ba799bd079`: six workflows passed; headless pytest reported 3806 passed, 2 failed (bundled AT2 footer and stale generated use-map). The bundled file's exact final line is *** End Data ***; allow only that terminal marker followed by whitespace, not arbitrary tokens or data after it. Local copied parser footer RED 1 failed/3 passed, GREEN combined demo/viewer 26 passed, compilation passed. Independently replayed original versus corrected token extraction over the full connector-returned bundled record: 1559 values, exact equality. Corrected affected generated Markdown module coverage row using the generator's newline/tag/internal-reference counting rule (175 lines, 8 tags, 1 internal; scientific source count remains 7, CSV unchanged). Full generator check and corrected candidate CI pending. No new native evidence.
