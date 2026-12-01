# grade_cards.py — source documentation

**Python source:** [components/validation/grade_cards.py](../../../../components/validation/grade_cards.py)
**Git baseline content SHA:** 4300b5762b6e55502e416ce58b75ec6d3a6f3f76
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


## Grade curve publication

The grade-card launcher creates a fresh `GradeCurve_*` directory. The native
coupon worker stages its CSV, PNG and XLSX using the common report publisher.
It reopens the workbook before publication and publishes `card.json` last,
with `artifact_sha256` values for the three companions. A staging failure
publishes none of those files. A filesystem failure during the final moves can
leave companions without the completion card. Existing result files are
refused before solving. The GUI input, process log, playback path, worksheet
names, units, chart and conversion formulas keep their existing formats.
[Calibration references and output guide](../../../../Calibration_References_V152/READ_FIRST.md)
## 2026-12-01 — docstring and citation pass

Added docstrings to 7 previously undocumented definitions and verified [REF] tags to 3 public symbols (`card`, `launch`, `simulate`).
Documentation only; behaviour unchanged (AST identical with docstrings stripped).
Limitation: The grade label is metadata; curves follow supplied parameters and calibration is not established.
