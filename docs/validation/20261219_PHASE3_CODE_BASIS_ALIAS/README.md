# Phase 3, step 1: legacy_code_basis becomes an alias of code_basis

Date 2026-12-19. Branch `claude/sweet-johnson-1k4z6x`, base `6c21df6`. Status: `SOURCE_CHECKED` (code de-duplication). No NBC value, load factor, mass, mesh or support changed.

## What changed
- `components/equivalent_static/legacy_code_basis.py` (V108) had its own copy of the NBC 105:2025 ESM code basis. It is now an alias that re-exports every public name of `components/equivalent_static/code_basis.py` (V109). One implementation remains.
- The root shim `NBC105_Analysis_Settings_V108.py` and the script generator in `components/ui/application.py` are unchanged, so exported model scripts that import `NBC105_Analysis_Settings_V108` keep working.
- `components/ui/nbc105_settings_panel.py` imports `code_basis` directly.

## Evidence
- **Comparison.** `compare_v108_v109.py` loads the old V108 file from commit `6c21df6` and calls both modules with the same inputs. Output: `COMPARISON_V108_VS_V109.json`.
  - 1255 calls covered soil A–E, periods −0.1 to 6 s, ULS/SLS/invalid labels, 1–7 storeys, every §3.2.1 eligibility branch, every Table 3-1 component alias, and live/mass factor names.
  - For T1 > 0, every result is identical. Floats are compared with relative tolerance 1e-12; V109 only adds report keys.
  - The only difference is T1 ≤ 0: 2 `esm_period_exponent` calls and 168 `calculate_esm` calls (all T1 = 0). V108 accepted them (k = 1); V109 raises ValueError. A fundamental period must be positive, so the stricter V109 behaviour is kept.
- **Tests.**
  - `tests/test_nbc105_clause04_parity.py::SoilClassifierParity::test_legacy_module_is_an_alias_of_code_basis` checks that every public name is the same object.
  - `::ExportedScriptContractTests` executes the root V108 shim and checks every name the generator imports.
  - The literal-location test no longer lists the legacy file, because it no longer holds the `0.20` literal.

## Earlier decision
[docs/review/20261209_VERSIONED_PAIRS_DECISION.md](../../review/20261209_VERSIONED_PAIRS_DECISION.md), open item 1: retire the V108 copy only after a behaviour comparison. Done here.
