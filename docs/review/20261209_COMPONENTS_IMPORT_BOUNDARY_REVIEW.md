# 2026-12-09 — `components/` import-boundary review (static, SOFTWARE_ONLY)

Method: AST scan of every `components/**/*.py` for `openseespy`/`opensees` and `comtypes`/`win32com`/`clr` imports, plus a Linux import smoke test. No code changed.

| Boundary | Result |
|---|---|
| OpenSeesPy | 17 files in 9 sub-packages import it; **all imports are inside functions (lazy)**, none at module top level. Importing the package on a machine without `openseespy` does not fail. |
| ETABS COM (`comtypes`) | 9 files import it; every import is inside a function (lazy). |
| Files touching both solvers | Only `components/ui/application.py` (GUI shell that also emits the generated runtime scripts). |
| Linux import smoke test | `model.assembly`, `validation.etabs_comparison`, `inputs.etabs_periods`, `equivalent_static.etabs_linked_excel` import cleanly. `ui.application` fails only on missing `tkinter` (a Linux-container limit, not a defect). |
| Layering | ETABS adapters sit in `inputs/` and `validation/` plus two ESM files; solver code sits in `model/`, `nonlinear_time_history/`, `validation/`. `nbc105/`, `sections/` and `shared/` import neither. |

Observations (no action taken): (1) the lazy-import pattern is what lets the 3041/768 kN gravity tooling and tests run software-only; keep it. (2) ETABS COM code is spread over 9 files in 4 sub-packages; a future `components/etabs_adapter/` facade would be a refactor, not a fix, and needs approval. (3) The 3 test files that fail collection here need `openseespy` themselves; they could be guarded with `pytest.importorskip` (small, optional PR).

Verdicts: software PASS for import hygiene; numerical, native and engineering not assessed. Native: not run.
