# 00 — Work-order naming and repository organization

## Applied
Canonical root entry points are listed in the [current program index](programs/00_PROGRAM_INDEX.md). The 34 launcher files have continuous numbers 01–34. The registry maps retired filenames to their live owners; use `python tools/run_workflow.py OLD_FILENAME.py` for historical commands. Each launcher has a linked guide. Original displaced source blobs are retained in the [2026-12-04 migration archive](../archive/launchers/20261204_numbering_baseline/README.md).

Root launchers own entry-point arguments and GUI startup. The shared
[workflow registry](source/components/shared/workflow_registry.py.md) owns
display order, stable IDs and alias resolution. Engineering implementations
live under `components/` and `src/`; some root facades retain stable import
names. `tools/` contains dispatch, audits and research utilities, `tests/`
contains regression fixtures, `docs/` contains the guides and acceptance
register, and `archive/launchers/` preserves historical source copies. The
physical-model and source-data rules are documented under `engineering/rules/`.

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
- `requirements-ci.txt`: numpy, openpyxl, matplotlib, pytest, openseespy (pins copied from `nltha-quality.yml` and `native-rayleigh-regression.yml`), plus unpinned shapely and scipy (no workflow pins them; `components/shared/eigen_solver.py` imports scipy).
- `conftest.py`: a test or test module whose failure is exactly `ModuleNotFoundError` for `tkinter`, `plotly`, or the ETABS COM modules (`comtypes`, `win32com`, `pythoncom`, `pywintypes`) is reported as SKIPPED with the module name. Assertion failures and any other exception, including ImportError for other modules, still fail. Set `THESIS_STRICT_OPTIONAL_IMPORTS=1` on a full Windows/Spyder environment to turn the conversion off. A skip is not a pass: GUI, plotly and native ETABS behavior stay PENDING until run on Windows.
- `.github/workflows/tests.yml`: Ubuntu, Python 3.12, `pip install -r requirements-ci.txt`, `python -m pytest -q -ra`; triggers on pull requests and pushes to `main` that touch code, tests or these files, plus manual dispatch. It uses `fetch-depth: 0` because `tests/verify_review_ledger.py` reads historical commits with `git ls-tree`. Existing workflows (including the failure counting in `repository-integrity.yml`) are not modified.

## Output-folder standard

- [OUTPUT_FOLDER_STANDARD.md](OUTPUT_FOLDER_STANDARD.md): the run tree, status vocabulary and findings locations. `python tools/audit_output_layout.py RUN_DIR [--json]` checks one run read-only ([guide](source/tools/audit_output_layout.py.md)). A layout pass is not engineering acceptance; four ad hoc producers are listed there and not migrated.

## Literature-to-code map and damped-outrigger gap register

- [LITERATURE_CODE_MAP.md](validation/LITERATURE_CODE_MAP.md) (+ [CSV](validation/LITERATURE_CODE_MAP.csv)): generated by `python tools/audit_literature_code_map.py`; maps R01-R13 and every `MASTER_LITERATURE_INDEX.csv` entry to the `components/`, `src/` and `tests/` files that cite it by R-ID, `[REF]` tag or DOI, or marks it `UNIMPLEMENTED`. Deterministic, metadata-only (no PDF is read). `python tools/audit_literature_code_map.py --check` reports a stale map; regenerate after changing citations. A citation is provenance, not validation.
- [DAMPED_OUTRIGGER_NLTHA_GAP_REGISTER.md](validation/DAMPED_OUTRIGGER_NLTHA_GAP_REGISTER.md): hand-reviewed per-component record of what the code implements, which reference supports it, missing project evidence, evidence tier and next verification step. No component is `PROJECT_VERIFIED`. Update it by hand when code or evidence changes.

## NBC 105:2025 clause package

- [NBC 105:2025 clause register and procedure to add a clause](nbc105/README.md): `components/nbc105/` modules, per-clause matrices under `docs/nbc105/`, naming convention and printed-page offset.
- [Project declarations](nbc105/PROJECT_DECLARATIONS.md) (USER_DECLARED 2026-11-21: no basement, wall grouping, gravity constant) and [wall grouping (Aw) method](nbc105/WALL_GROUPING_AW_METHOD.md).
