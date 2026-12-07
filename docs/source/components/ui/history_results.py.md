# history_results.py — source documentation

**Python source:** [components/ui/history_results.py](../../../../components/ui/history_results.py)
**Git baseline content SHA:** 345fb909369df8ce84f777006d14b8a0915c224b
**Subsystem:** Modern GUI and data display
**Priority:** P1 — verify with unit/integration tests

## Responsibilities and contracts
Part of the ui implementation subsystem. Check the exact classes/functions, argument names, return structures and imported callers in the linked source before altering its interface. This guide documents engineering verification obligations, not an already-completed API test.

## Source, inputs, units
Document original ETABS export path/SHA, declared kN-m-s model units, stress conversion, local axes, accepted coordinate/section mapping and any third-party scientific input. Do not substitute nominal reinforcement, material grade or a literature benchmark for tested project data.

## Outputs and failure conditions
Capture source commit SHA, model/ground-motion fingerprint, ULS/SLS, record orientation, completed physical duration, solver diagnostics, exception traceback and linked reports. Mark failed or truncated runs and do not include them in thesis rankings.

**Open saved Excel** resolves the workbook from the selected summary's module and revision. For example, `02_RESULTS/NBC105_Linear_Time_History_Summary_V115.json` selects `03_EXCEL/NBC105_Linear_Time_History_V115.xlsx` in the same run. A new linear summary must show successful publication and the workbook must match its recorded SHA-256 before opening. If the workbook is absent from `03_EXCEL`, the button checks for an exact match beside the summary. For nonlinear and historical summaries without publication metadata, the original exact-name lookup applies. [Shared history review functions](history_review_tools.py.md)

## Research and standards
Relevant register IDs: See module's underlying computational dependencies. Consult [research reference register](../../../00_RESEARCH_REFERENCES.md). These identify potentially applicable publications, not proof of parameter calibration or test reproduction.

## Regression acceptance
Review source syntax and imports, create a focused unit test, then run an isolated OpenSeesPy component or ETABS-comparison benchmark where applicable. For full-building NLTHA require all [thesis acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md).

[Module documentation index](../../00_SOURCE_GUIDE_INDEX.md)
