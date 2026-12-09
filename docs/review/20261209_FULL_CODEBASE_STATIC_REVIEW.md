# 2026-12-09 — Whole-code-base static review (SOFTWARE_ONLY, no code changed)

Scope: 1,035 tracked Python files (about 203,500 lines): components 276, tools 96, tests 515, other 148; `archive/`, `Saved_Project_V156/`, `Verification_V144/` and `Worked_Example_V135/` excluded from the line counts. Method: compile and AST scans of every file, size and duplicate analysis, and test-reference mapping; no linter could be installed in the session (pip install was refused), so the checks are my own AST scripts. **This is a defect-class and structure review, not a line-by-line read of 203,500 lines.** Line-by-line passes remain per-folder tasks (prompts 02 and 04). Native ETABS/OpenSees: not run.

## Results
| Check | Result |
|---|---|
| Syntax | 0 syntax errors in 1,035 files |
| `eval`/`exec` | 62 sites outside tests: the 65-ish root `_V###` facade shims (`exec(compile(...))`, classified in the 2026-12-09 versioned-pairs decision). No other use found |
| `os.system`/`popen`, `shell=True`, `pickle`/`marshal` loads | none |
| Bare `except:` and mutable default arguments | none |
| `except Exception: pass` | 24 sites in 8 files (14 in `components/ui/application.py`). Reviewed: best-effort cleanup (ETABS close, `ops.wipe()`, theme, log-file write) and tolerant parsing of ETABS return values. None guards a numerical result. Kept; a debug log line at the three ETABS cleanup sites would help |
| Hard-coded Windows paths | 15 files, all launcher defaults under `D:\Thesis Opensees` |
| Gravity constant | `components/nbc105/constants.py` holds 9.81 (NBC 105:2025 p. 7); 9.80665 appears only in diagnostics for unit conversion (`g` to m/s²), tests and notes that mark it superseded. No production use as the project g |
| TODO/FIXME markers | none |
| Identical function bodies in different files | 6: `code_basis.py` vs `legacy_code_basis.py` (`mass_source_factor`, `esm_spectral_shape_factor`; intentional, pinned by `tests/test_nbc105_clause04_parity.py`) and 4 in the two Verification Studio scripts (the ALL_IN_ONE copy duplicates the multi-file copy) |
| Size | 4 files over 2,000 lines (`verified_source_values.py` 5,732; `ui/application.py` 4,082; `gravity/gui_and_reports.py` 2,917; `equivalent_static/calculation_and_gui.py` 2,550); 15 over 1,000; 29 functions of 250 lines or more (largest `ui/application.py::convert_model` 1,037, `building_exploratory._run` 918, `model/assembly.py::prepare_complete_export` 754) |
| Modules no test names | 9 of 276 `components` files: `aw_reconciliation`, `inputs/etabs_periods`, `inputs/pair_selection`, `model/load_accounting`, `shared/legacy_solver_stack`, `ui/history_results`, `ui/nltha_batch_gui`, `validation/material_benchmarks`, `validation/sfi_worker`. Most are reached through a root facade or the GUI; two have a test only via the shim name (`etabs_periods`, `legacy_solver_stack`) |
| Import boundary | OpenSeesPy and ETABS COM imports are lazy (see `20261209_COMPONENTS_IMPORT_BOUNDARY_REVIEW.md`) |
| Snapshot tree | `Saved_Project_V156/` is 91 MB, 504 tracked files, a diverged copy of the runtime (earlier review found 36 files differing); not part of the active tree |

## Recommendations (none applied)
1. Add direct tests for the 9 modules above, starting with `model/load_accounting` and `inputs/pair_selection`.
2. Split the longest functions (`convert_model`, `building_exploratory._run`, `prepare_complete_export`) only with characterization tests first; these are on the conversion path and a refactor needs native comparison.
3. Merge the two Verification Studio scripts or generate one from the other.
4. Decide the fate of `Saved_Project_V156/` (archive or regenerate); do not edit it in place.
5. Add debug logging to the silent ETABS-cleanup handlers.
6. Run a real linter (ruff or pyflakes) in CI or locally; my unused-import heuristic is not reliable enough to list names.

## Not covered
Line-by-line logic of the solver, converter and NBC modules; numerical correctness; unit consistency across modules; runtime behaviour. Verdicts: software scan done; numerical, native and engineering not assessed.
