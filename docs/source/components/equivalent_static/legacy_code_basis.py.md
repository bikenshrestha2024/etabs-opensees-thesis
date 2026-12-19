# legacy_code_basis.py — source documentation

**Python source:** [components/equivalent_static/legacy_code_basis.py](../../../../components/equivalent_static/legacy_code_basis.py)
**Git baseline content SHA:** b28c44d2e0f35376d69e41c47c0d78f7621be20a
**Subsystem:** NBC 105 equivalent-static analysis
**Priority:** P1 — verify with unit/integration tests

## Status (Phase 3, 2026-12-19): alias, no implementation
This file now re-exports every public name of [code_basis.py](../../../../components/equivalent_static/code_basis.py) (V109), the single ESM code-basis implementation. It holds no function of its own. Make every change in `code_basis.py`.

- **Why the name stays.** `components/ui/application.py` writes `from NBC105_Analysis_Settings_V108 import ...` into exported model scripts and copies the root shim beside them ([versioned-pairs decision](../../../review/20261209_VERSIONED_PAIRS_DECISION.md), decision 3). Test `tests/test_nbc105_clause04_parity.py::ExportedScriptContractTests` checks that the shim still gives every name the generator imports.
- **Behaviour evidence.** Before the change, the old copy and `code_basis` were compared over 1255 calls on the shared functions (`calculate_esm`, `esm_eligibility`, `esm_period_exponent`, `esm_spectral_shape_factor`, `flexural_stiffness_modifier`, `live_load_factor`, `mass_source_factor`). Inputs covered soil A–E, periods 0–6 s, ULS/SLS, 1–7 storeys and every eligibility branch. Every result for T1 > 0 was identical; `code_basis` only adds report keys. The one difference: the old copy accepted T1 ≤ 0 (k = 1); `code_basis` raises ValueError, because a fundamental period must be positive. Report: [docs/validation/20261219_PHASE3_CODE_BASIS_ALIAS](../../../validation/20261219_PHASE3_CODE_BASIS_ALIAS/README.md).
- **Old implementation.** The last commit with the separate V108 code is `6c21df6`, kept in git history.
- **Settings review.** `components/ui/nbc105_settings_panel.py` now imports `code_basis` directly, so its "Source basis implementation" row shows the real file.

## Responsibilities and contracts
Part of the equivalent_static implementation subsystem. Check the exact classes/functions, argument names, return structures and imported callers in the linked source before altering its interface. This guide documents engineering verification obligations, not an already-completed API test.

## Source, inputs, units
Document original ETABS export path/SHA, declared kN-m-s model units, stress conversion, local axes, accepted coordinate/section mapping and any third-party scientific input. Do not substitute nominal reinforcement, material grade or a literature benchmark for tested project data.

## Outputs and failure conditions
Capture source commit SHA, model/ground-motion fingerprint, ULS/SLS, record orientation, completed physical duration, solver diagnostics, exception traceback and linked reports. Mark failed or truncated runs and do not include them in thesis rankings.

## Research and standards
Relevant register IDs: R10. Consult [research reference register](../../../00_RESEARCH_REFERENCES.md). These identify potentially applicable publications, not proof of parameter calibration or test reproduction.

## Regression acceptance
Review source syntax and imports, create a focused unit test, then run an isolated OpenSeesPy component or ETABS-comparison benchmark where applicable. For full-building NLTHA require all [thesis acceptance gates](../../../00_THESIS_ACCEPTANCE_GATES.md).

**Single-source NBC factors (2026-12-19).** The NBC 105:2025 factors this module uses (Table 5-1 seismic weight, §3.6 lambda, §3.6.2 orthogonal 0.3, Table 3-1 and the §3.6.1 combination coefficients and S multipliers, as applicable) are imported from [components/nbc105/constants.py](../../../../components/nbc105/constants.py) instead of being typed here; public names, keys and values are unchanged. Printed-page locators: [CODE_VALUE_LOCATORS.csv](../../../../engineering/registry/CODE_VALUE_LOCATORS.csv).

[Module documentation index](../../00_SOURCE_GUIDE_INDEX.md)
