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
