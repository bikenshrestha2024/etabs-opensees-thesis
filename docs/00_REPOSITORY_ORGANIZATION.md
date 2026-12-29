# 00 — Work-order naming and repository organization

## Applied
The [current program index](programs/00_PROGRAM_INDEX.md) lists the consecutively numbered root entry points and their guides. The registry maps retired filenames to their live owners. Use `python tools/run_workflow.py OLD_FILENAME.py` for historical commands. Original displaced source blobs are retained in the [2026-12-04 migration archive](../archive/launchers/20261204_numbering_baseline/README.md).

Root launchers own entry-point arguments and GUI startup. The shared
[workflow registry](source/components/shared/workflow_registry.py.md) owns
display order, stable IDs and alias resolution. Engineering implementations
live under `components/` and `src/`; some root facades retain stable import
names. `tools/` contains dispatch, audits and research utilities, `tests/`
contains regression fixtures, `docs/` contains the guides and acceptance
register, and `archive/launchers/` preserves historical source copies. The
physical-model and source-data rules are documented under `engineering/rules/`.

## Repository root review

The root has 37 numbered launchers. Use [`00_READ_FIRST_RUN_ORDER.md`](../00_READ_FIRST_RUN_ORDER.md) for the active route and [`START_HERE.md`](../START_HERE.md) for the saved V138 notes. The startup launcher writes local logs to `09_SOFTWARE_DIAGNOSTICS/STARTUP_LOGS` under its runtime before a project export is selected. The two historical logs remain under `Startup_Logs/`. [Main GUI guide](programs/01_MAIN_GUI.md)

The organizer (`03`) and folder audit (`04`) resolve the same export owner before writing their indexes. The Stage 38 launcher (`31`) uses the selected export for managed runs. The failed-element trace (`25`) and M0–M6 comparison (`33`) publish complete JSON to a new destination while keeping their existing default filenames. The three-lot comparison also requires a new destination. [Trace guide](programs/20_TRACE_FAILED_ELEMENT.md) · [Comparison guide](programs/27_M0_M6_OUTRIGGER_COMPARISON.md) · [Stage 38 output structure](programs/38_DIRECT_EXISTING_MODEL_NLTHA.md#output-structure-per-run)

Root facade imports and historical files retain their paths. A later folder review can trace dependencies before moving any of those files. [Folder and result ownership](OUTPUT_FOLDER_STANDARD.md) · [Root verification record](../engineering/agent_edits/2026-12-08/root-report-publication-audit.json)

## Stable names required
Internal `components/` modules must keep importable module names and their data filenames until dependency graph and regression audit. Experimental records, archived reports and binary outputs are not executable programs and should not be mechanically renamed by run sequence, as that could invalidate paths or provenance.

## Deferred priorities
1. Scan static and dynamic imports, file references and Windows path dependencies.
2. Address first-step nonlinear failure around element 110280; diagnose causality, not just failed tag.
3. Repair RSA source versus runtime import path discrepancy and verify gravity/mass/constraint reconciliation.
4. Add automated launcher smoke tests, native solver benchmarks, complete nonlinear history gates and cancellable solver process.
5. Move historical root reports to versioned archives only after references and provenance checks.

Renaming did not change solver algorithms or validate numerical output.

[Rename map](00_WORK_ORDER_RENAME_MAP.md) · [Program index](programs/00_PROGRAM_INDEX.md)

[NLTHA readiness workflow](NLTHA_READINESS_WORKFLOW.md): template, bound draft, research material draft, human approval, pending items.

## Notation and naming contract

- Launcher `NN_`: a display number, not a permanent engineering ID or execution counter. Stable semantic IDs are defined in the workflow registry. Use the current index.
- Evidence stage `00`-`09`: an engineering dependency category in the canonical map.
- Gate `G00`-`G10`: acceptance conditions in the thesis acceptance register.
- `Vnnn`: a historical release/source identifier; it does not establish current compatibility.
- `ULS` / `SLS`: retain explicit limit state in run metadata and result names.
- `XY` / `YX`: simultaneous horizontal component assignments, not signed force cases.
- `E0` / `Eplus` / `Eminus`: centered / positive / negative accidental eccentricity;
  retain the method-specific sign convention and perpendicular breadth in metadata.
- Gravity profile and seismic mass factors are separate fields. A full 1.0D+1.0L
  gravity comparison is not automatically a seismic preload.

Do not bulk rename importable modules, evidence artifacts or legacy aliases.
Add new behavior to its owning `components/` package. Consolidate duplicate
implementations only after comparing callers, input/output contracts and tests.

## Headless pytest suite and CI requirements

- `pytest.ini`: `testpaths = tests`, `python_files = test_*.py verify_*.py`, `pythonpath = .`. Plain `python -m pytest -q` from the repository root collects both `test_*.py` and `verify_*.py` (no `PYTHONPATH` needed). Passing explicit file paths still works as before, so existing workflows with file lists are unchanged.
- `requirements-ci.txt`: numpy, openpyxl, matplotlib, pytest, openseespy (pins copied from `nltha-quality.yml` and `native-rayleigh-regression.yml`), plus unpinned shapely and scipy (no workflow pins them; `components/shared/eigen_solver.py` imports scipy). It also pins XlsxWriter, psutil, numba, threadpoolctl and pandas, because modules or tests import them. Add a package here in the same change that first imports it. Otherwise the test files that need it do not load and the check stops before any test runs.
- `conftest.py`: a test or test module whose failure is exactly `ModuleNotFoundError` for `tkinter`, `plotly`, or the ETABS COM modules (`comtypes`, `win32com`, `pythoncom`, `pywintypes`) is reported as SKIPPED with the module name. Assertion failures and any other exception, including ImportError for other modules, still fail. Set `THESIS_STRICT_OPTIONAL_IMPORTS=1` on a full Windows/Spyder environment to turn the conversion off. A skip is not a pass: GUI, plotly and native ETABS behavior stay PENDING until run on Windows.
- `.github/workflows/tests.yml`: Ubuntu, Python 3.12, `pip install -r requirements-ci.txt`, `python -m pytest -q -ra`; triggers on pull requests and pushes to `main` that touch code, tests or these files, plus manual dispatch. It uses `fetch-depth: 0` because `tests/verify_review_ledger.py` reads historical commits with `git ls-tree`. Existing workflows (including the failure counting in `repository-integrity.yml`) are not modified.

## Output-folder standard

- Use the [output-folder standard](OUTPUT_FOLDER_STANDARD.md) to find artifacts, check run status and identify producers that use caller-owned paths. Its [audit commands](OUTPUT_FOLDER_STANDARD.md#choose-an-audit) cover single runs, project exports, stage inventories and all-module inventories.

## Literature-to-code map and damped-outrigger gap register

- [LITERATURE_CODE_MAP.md](validation/LITERATURE_CODE_MAP.md) (+ [CSV](validation/LITERATURE_CODE_MAP.csv)): generated by `python tools/audit_literature_code_map.py`; maps R01-R13 and every `MASTER_LITERATURE_INDEX.csv` entry to the `components/`, `src/` and `tests/` files that cite it by R-ID, `[REF]` tag or DOI, or marks it `UNIMPLEMENTED`. Deterministic, metadata-only (no PDF is read). `python tools/audit_literature_code_map.py --check` reports a stale map; regenerate after changing citations. A citation is provenance, not validation.
- [DAMPED_OUTRIGGER_NLTHA_GAP_REGISTER.md](validation/DAMPED_OUTRIGGER_NLTHA_GAP_REGISTER.md): hand-reviewed per-component record of what the code implements, which reference supports it, missing project evidence, evidence tier and next verification step. No component is `PROJECT_VERIFIED`. Update it by hand when code or evidence changes.

## NBC 105:2025 clause package

- [NBC 105:2025 clause register and procedure to add a clause](nbc105/README.md): `components/nbc105/` modules, per-clause matrices under `docs/nbc105/`, naming convention and printed-page offset.
- [Project declarations](nbc105/PROJECT_DECLARATIONS.md) (USER_DECLARED 2026-11-21: no basement, wall grouping, gravity constant) and [wall grouping (Aw) method](nbc105/WALL_GROUPING_AW_METHOD.md).
