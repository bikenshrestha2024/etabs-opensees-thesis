# literature_demo_gui.py — source documentation

**Python source:** [components/ui/literature_demo_gui.py](../../../../components/ui/literature_demo_gui.py)
**Git baseline content SHA:** af7c9b522b012a45c73c5bb927a0c81922bcd477
**Subsystem:** Modern GUI and data display
**Priority:** P1 — verify with unit/integration tests

## Responsibilities and contracts
Part of the ui implementation subsystem. Check the exact classes/functions, argument names, return structures and imported callers in the linked source before altering its interface. This guide documents engineering verification obligations, not an already-completed API test.

## Source, inputs, units
Document original ETABS export path/SHA, declared kN-m-s model units, stress conversion, local axes, accepted coordinate/section mapping and any third-party scientific input. Do not substitute nominal reinforcement, material grade or a literature benchmark for tested project data.

## Outputs and failure conditions
Capture source commit SHA, model/ground-motion fingerprint, ULS/SLS, record orientation, completed physical duration, solver diagnostics, exception traceback and linked reports. Mark failed or truncated runs and do not include them in thesis rankings.

## Research and standards
Relevant register IDs: See module's underlying computational dependencies. Consult [research reference register](../../../00_RESEARCH_REFERENCES.md). These identify potentially applicable publications, not proof of parameter calibration or test reproduction.

## Regression acceptance
Review source syntax and imports, create a focused unit test, then run an isolated OpenSeesPy component or ETABS-comparison benchmark where applicable. For full-building NLTHA require all [thesis acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md).

[Module documentation index](../../00_SOURCE_GUIDE_INDEX.md)


## 2026-11-15 verified context contract source review

Literature demonstration GUI root now computed using actual component source location rather than facade-dependent __file__; sibling root benchmark file and launcher lookup match direct import or root facade. Not a native RC calibration.

Scope of tests: synthetic direct-module import, exec-root facade, exported-runtime facade path consistency in `tests/test_facade_runtime_context.py`. No native ETABS/OpenSees, source workbook or full engineering model was executed in these path-only regressions.


## 2026-12-05 — fresh isolated demo runs

Each GUI launch validates finite positive controls, allocates a unique child directory in the selected output root, and captures the exact directory and selection in the worker completion message. Completion cannot accidentally open a different folder typed while running. Saved graph action uses the most recent successful run for the unchanged selection, or the explicitly selected folder otherwise. Existing files and historical material cards preserved by the run path; the separately invoked card-export action, saved graph validation, close/cancel lifecycle and full Tk verification remain open. GUI change source-reviewed, not exercised in local mock callback regression. Native model/EDB/workbook unavailable. [Numerical owner](../nonlinear_time_history/literature_demo.py.md).

## Managed portal output

The subprocess receives the selected owner and returns the exact run path
after publication. The open and saved-graph actions use that path while the
owner selection is unchanged. For older exports, select the saved folder.
The PEER wall card export has its own folder picker. [Module 15 guide](../../../programs/09_LITERATURE_COMPONENT_DEMO.md)
