# response_checks.py — source documentation

**Python source:** [components/validation/response_checks.py](../../../../components/validation/response_checks.py)
**Git baseline content SHA:** 3d16a9ea9a8415d28294c513dedf9595d6379fbb
**Subsystem:** Code criteria, benchmark comparison and experimental evidence
**Priority:** P1 — verify with unit/integration tests

## Responsibilities and contracts
Part of the validation implementation subsystem. Check the exact classes/functions, argument names, return structures and imported callers in the linked source before altering its interface. This guide documents engineering verification obligations, not an already-completed API test.

## Source, inputs, units
Document original ETABS export path/SHA, declared kN-m-s model units, stress conversion, local axes, accepted coordinate/section mapping and any third-party scientific input. Do not substitute nominal reinforcement, material grade or a literature benchmark for tested project data.

## Outputs and failure conditions
Capture source commit SHA, model/ground-motion fingerprint, ULS/SLS, record orientation, completed physical duration, solver diagnostics, exception traceback and linked reports. Mark failed or truncated runs and do not include them in thesis rankings.

## Research and standards
Relevant register IDs: R01 R04 R05 R10 R12 R13. Consult [research reference register](../../../00_RESEARCH_REFERENCES.md). These identify potentially applicable publications, not proof of parameter calibration or test reproduction.

## Regression acceptance
Review source syntax and imports, create a focused unit test, then run an isolated OpenSeesPy component or ETABS-comparison benchmark where applicable. For full-building NLTHA require all [thesis acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md).

[Module documentation index](../../00_SOURCE_GUIDE_INDEX.md)


## 2026-12-01 — invariant floor-edge history channels and offsets

The floor-edge history check now prepares displacement/rotation channel strings and the fixed perpendicular offsets once per edge, outside the accepted-history traversal. Original sign multiplication order, upper-minus-lower subtraction, absolute value, storey-height division, base zero, missing-rotation default, first-maximum tie order and output schema remain unchanged. Geometry is the stable source JSON mapping; no cross-run caching, tolerance changes, source editing, drift-screen change or native acceptance assertion. Invalid geometry may be detected before scanning the history rather than during its first row.

Executed local Python 3.13.5 comparison of manually transcribed old and new edge-peak kernels: 5,000 accepted rows, 25 storeys, four edges per storey, 500,000 row/edge evaluations per timing run. Five alternating timing pairs: median 476.888 → 193.310 ms (2.467×). Exact serialized critical time/ratio pairs on every run; 200 additional seeded cases preserved the same critical row object and exact float.hex() output, including missing rotation and signed zero. Peak memory not measured. This is isolated synthetic response-reporting timing, not total LTHA/NLTHA speed or native model evidence. Raw timings and fixture specification: `engineering/agent_edits/2026-12-01/floor-edge-drift-keys.json`. Production regression: `tests/test_history_edge_drift_keys.py`; CI pending at creation.
