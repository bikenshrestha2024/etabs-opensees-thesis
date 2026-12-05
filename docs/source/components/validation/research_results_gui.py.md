# research_results_gui.py — source documentation

**Python source:** [components/validation/research_results_gui.py](../../../../components/validation/research_results_gui.py)
**Git baseline content SHA:** 3fd89a39aff04d45d7c4d0e66bbbab01825d2866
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


## 2026-12-05 — canonical component runner and result ownership

Pinned main `b27b8dc68b771fec6485dc1574fcc33568c8eaf1`. Inspected complete root launcher (da95c51c56a9ff2bbe14b54f86ddcea7c576e0aa), viewer (6e3fc8692045c7d6c366694be6834a9a34f5b062), baseline driver (7fcbb077f0562a6b610c869c632efbc6d43db7e9), portable instructions and modelling basis, current parameter-study output path and portable copy identity, all eight bundled card protocol/measured path fields, selected GUI callers and related library exporter. In a complete checkout the driver used cwd=Research_Components and silently loaded the older bundled implementation (95bf31e9f08fcbaf232df9c5cfe7e7e8345c39e1) instead of canonical components/validation/parameter_studies.py (c280b5e630b88bf15a4976e5bfaed1ebdfeb7e2a). The complete-checkout marker is the canonical 14 launcher; missing canonical owner fails rather than silently using a stale implementation. Standalone portable directory behavior is retained. Cards remain unchanged; a newly rejected card or native failure must be investigated, not bypassed. All eight per-model exit codes are retained; batch exit 2 on any failed child. Optional --output requires a new directory; default names include microseconds. GUI starts an isolated process with an exact fresh result path and exclusive sibling log, polls on the Tk thread, and loads that exact summary even on a nonzero exit. It no longer guesses the latest run after execution or overwrites the shared GUI_Run.log. Closing the GUI does not imply cancellation of the child; logs remain local. Older bundled implementation/results remain untouched. Local copied runner real subprocess tests using synthetic modules: owner RED 1 failed/1 passed, GREEN 2 passed; failed-child RED 1 failed GREEN 1 passed; explicit output RED 1 failed GREEN 1 passed. Actual-function repository regressions added; complete GUI interaction and native eight-card run NOT_VERIFIED. Corrupt report/CSV recovery, bounded historic log reads and latest() ordering remain open; no native speedup claimed. No physical or scientific parameter changes.

