# irregularity_review.py — source documentation

**Python source:** [components/validation/irregularity_review.py](../../../../components/validation/irregularity_review.py)
**Git baseline content SHA:** 55023915cfb9b1d55aaf123e0f72a0c53943d899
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


## 2026-11-15 verified context contract source review

Irregularity response checker original workbook import and subprocess launch project root previously derived Path(__file__).parent (direct import sees components/validation, facade sees repository root). Source-aware project root fixes both without changing story force/mass formulas; do not claim source model validated.

Scope of tests: synthetic direct-module import, exec-root facade, exported-runtime facade path consistency in `tests/test_facade_runtime_context.py`. No native ETABS/OpenSees, source workbook or full engineering model was executed in these path-only regressions.

2026-11-30: Centered irregularity response explicitly selects SEISMIC_SOURCE, checks the assembled load report, and sums reactions at verified actual solver supports. Existing diagnostic force profile and thresholds are unchanged; native parity remains pending.

## 2026-12-01 — docstring and citation pass

Added docstrings to 12 previously undocumented definitions and verified [REF] tags to 5 public symbols (`launch`, `plan_checks`, `plan_figure`, `run_model_review`, `show_plans`).
Documentation only; behaviour unchanged (AST identical with docstrings stripped).
Limitation: The review is a numerical screen needing OpenSeesPy; clause labels are those recorded in the check rows and were not re-checked against the official NBC text.

## Shape of the reference load

`load_shape` returns the exponent k of the reference load. With a saved period it follows NBC 105:2025 §6.3 (printed p. 39): k = 1 up to T = 0.5 s, k = 2 from T = 2.5 s, linear between. Without a saved period it uses a straight line, k = 1. The program prints the choice, and the response table holds `load_exponent_k` and `load_period_s`. Storey stiffness depends on the shape of the load, so compare ratios within one table.
