# 2026-12-09 — Versioned root pairs: import graph and decision (static, no code change)

Base: `c52716f` (main). SOFTWARE_ONLY. Method: AST scan of all 1,266 tracked `.py` files (0 parse errors) plus a string scan for path references. Raw rows: `20261209_VERSIONED_PAIRS_IMPORT_GRAPH.csv` (columns: module, kind = static import or string reference, importer). `Saved_Project_V156/` rows are an archived runtime copy.

## Result
| Module | Static importers | String refs | Shape |
|---|---|---|---|
| `OpenSees_Analysis_Stack_V110` | 11 (incl. 4 in `components/`) | 2 | 8-line exec shim of `components/gravity/solver_stack.py` (820 lines) |
| `OpenSees_Analysis_Stack_V108` | 1 (`tests/verify_v133.py`) | 2 | 8-line exec shim of `components/shared/legacy_solver_stack.py` (4 lines), which re-exports V110 |
| `NBC105_Analysis_Settings_V109` | 7 (incl. 2 in `components/`) | 0 | 8-line exec shim of `components/equivalent_static/code_basis.py` (465 lines) |
| `NBC105_Analysis_Settings_V108` | 0 | 2 | 8-line exec shim of `components/equivalent_static/legacy_code_basis.py` (393 lines) |

## Decisions (proposed, not executed)
1. **Stack pair: no migration needed.** V108 already forwards to V110, and `tests/verify_v133.py` asserts the functions are identical (`assertIs`). Canonical = V110. Keep V108 as is.
2. **Settings pair: two real implementations, not an alias.** Public constants shared by both are equal (16 compared; only `MODULE_VERSION` and the shim's source path differ). V109 adds `soil_type_from_vs30`, `soil_type_from_n_spt` and `_importance_record`, and routes base shear through a helper. No functions were compared by behavior yet. Canonical for new code = V109; V108 stays until a regression test shows identical results on the shared functions.
3. **V108 is part of the generated-script contract, not dead code.** `components/ui/application.py` (lines 1084, 1086, 1243, 1254, 1255, 1286) emits `from NBC105_Analysis_Settings_V108 import ...` and `from OpenSees_Analysis_Stack_V108 import ...` into exported runtime scripts and copies those files beside the output. Removing or renaming V108 would break previously exported model scripts. Any change must update the generator and the copies in one PR.
4. **Residual risk.** All four shims load their target with `exec(compile(...), globals())`, so the target is not a normal import (no module identity, tracebacks show the shim). Replacing `exec` with a real import is a behavior change and needs a PR with tests; not done here.

## Open items
- Add a regression test comparing V108 and V109 on shared callables (`drift_limit_ratio` usage, base shear, load-factor tables) before any decision to retire V108 (needs your approval).
- 61 other versioned root modules still need the same graph (65 versioned in total; 4 done).

## Verdicts
Software: unchanged (no code touched). Numerical: constants compared only; behavior not compared. Native: not run. Engineering acceptance: unchanged.

## Update 2026-12-19: settings pair executed
Open item 1 is done. The behaviour comparison over 1255 calls on the shared callables found every result identical for T1 > 0. The only difference: V108 accepted T1 ≤ 0; V109 rejects it. `components/equivalent_static/legacy_code_basis.py` is now an alias that re-exports `code_basis.py`. The root shim and the generator are unchanged, so previously exported scripts still import `NBC105_Analysis_Settings_V108`. See [the validation note](../validation/20261219_PHASE3_CODE_BASIS_ALIAS/README.md).
