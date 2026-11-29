# material_catalog.py — source documentation

**Python source:** [components/validation/material_catalog.py](../../../../components/validation/material_catalog.py)
**Git baseline content SHA:** 4bf27d83eeff5a7b61e73d97d9ca7c7b40cf88d1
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

## 2026-11-29 — Stage 04 worker recovery

The literature catalog's native-run worker previously let subprocess launch and run-log write exceptions escape before scheduling the UI completion callback. This left the busy flag true and the Run button disabled. Catch the worker exception, retain its type/message and output path, and schedule the existing window's failure-state update on the UI thread; reenable the Run button and give an explicit retry instruction. The existing process exit path and selected-card/native command are unchanged. Local test-first replay of the exact nested run callback (controlled UI/worker boundary, actual subprocess launch and log I/O): missing interpreter and directory-as-log reproduced stuck Running state; ordinary nonzero exit recovered. After the correction all three cases restored the Run controls, reported FAILED and had no escaped exception; extracted callback compilation passed. Production regression pending CI. This is not a native solver or rendered Windows GUI test. Other remaining GUI lifecycle issues (window closed during execution, thread startup failure, display failure) are outside this patch.
