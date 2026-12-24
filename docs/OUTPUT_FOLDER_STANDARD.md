# Uniform output-folder standard

[REF docs/source/components/inputs/output_contract.py.md]

Managed analysis and diagnostics runs write to a unique directory created by `components.inputs.output_contract.create_case_run`. Use this guide to find results and choose an audit for a run, export or historical snapshot.

## Run tree

```
<export>/<stage folder>/RUNS/<state>/<case>/<UTC stamp>_<hash>/
    00_INPUT_SOURCE/    inputs, config, scripts used; CASE_MANIFEST.json
    01_LOGS/            run and solver logs
    02_RESULTS/         JSON and CSV results
    03_EXCEL/           workbooks
    04_FIGURES/         figures
    05_COMPARISONS/     comparisons (for example ETABS vs OpenSees)
    06_REVIEW/          review and acceptance notes
    07_EXPORT_ZIP/      zip archive of the run
```

`CASE_RUN` uses the tree above and a run ID of `YYYYmmddTHHMMSS_ffffffZ_<8 hex>`. `STATE_RUN` uses `RUNS/<state>/<run-id>` with a run ID of `YYYYmmddTHHMMSSZ_<8 hex>` and keeps the case identity in `00_INPUT_SOURCE/CASE_MANIFEST.json`. Modal, MRSM, LTHA and NLTHA use `STATE_RUN` for new contract-aware runs. Modal puts `07_EXPORT_ZIP` at the stage root. The timestamp is UTC and the suffix is random. Each call creates a unique directory. Stage, state and case names use Windows-portable path segments. Run entries are the declared subfolders and must be real directories.

Both layouts can coexist. Export audits inspect each run once at its contract depth and report missing manifests at the run's expected input path.

## Find saved artifacts

| Looking for | Where to look |
|---|---|
| Run identity, source hashes and solver status | `00_INPUT_SOURCE/CASE_MANIFEST.json` in the selected run |
| Machine-readable summaries and time histories | `02_RESULTS` in the selected run |
| Every Excel, Word, PDF and table report in one place | `REPORTS` beside the cases, see [reports folder](source/components/validation/report_folder.py.md) |
| Workbooks and plots | `03_EXCEL` and `04_FIGURES` in the selected run |
| A locally published review ZIP | `07_EXPORT_ZIP` under its source owner. Compact Modal runs share `04_MODAL/07_EXPORT_ZIP` |

Use the [program index](programs/00_PROGRAM_INDEX.md) for each module's saved-result viewer and the [review ZIP routing table](architecture/20261122_CANONICAL_REVIEW_ZIP_ROUTING.md#writer-contract) for stage-specific ZIP locations.

## Choose an audit

Run these commands from the repository root. Use the directory containing `00_INPUT_SOURCE` for `<run-dir>`, the project export root for `<export>` and an existing writable directory for `<owner>`.

| Scope | Command | Result |
|---|---|---|
| One managed run | `python tools/audit_output_layout.py "<run-dir>" --json` | JSON on stdout. Exit `0` for a conforming layout or `1` when the layout or manifest has findings. |
| One project export | `python tools/audit_uniform_output_structure.py --export-root "<export>"` | JSON on stdout covering stage paths, manifests and loose artifacts. Exit `1` when `issues` contains findings. |
| Stage and case inventory | `python tools/audit_stage_output_migration.py "<export>"` | Prints stage presence, run counts and recorded solver statuses. Add `--write --output-root "<owner>"` for a managed JSON in `02_RESULTS` and Excel workbook in `03_EXCEL`. |
| All-module inventory | `python tools/RUN_FULL_OUTPUT_MIGRATION_AUDIT.py --export-root "<export>"` | Publishes a source-only diagnostics run. Open `02_RESULTS/00_SUMMARY.json` in the reported `audit_run`. Exit `2` flags outstanding review or inventory findings. |

The stage and case inventory also accepts `Saved_Project_V156`. For that snapshot, publishing requires a separate writable owner. The project export audit supports an optional `--output` JSON path. For the all-module audit's optional SHA-256 duplicate and file-format checks, see the [output ownership and migration policy](architecture/UNIFORM_OUTPUT_STRUCTURE_20261122.md#2026-11-26--complete-local-inventory-and-optional-deep-format-audit).

These audits report filesystem and manifest evidence. Solver and engineering status are recorded separately in the run manifest.

## Status vocabulary

`CASE_MANIFEST.json` (schema `ETABS_OPENSEES_OUTPUT_CASE_V1`) records `solver_status`, one of `output_contract.STATUSES`:
`CREATED`, `RUNNING`, `COMPLETED_SOLVER_ONLY`, `FAILED`, `INTERRUPTED`, `INCOMPLETE`, `VERIFIED_ETABS_EQUIVALENCE`, `PREFLIGHT_ONLY_NO_SOLVER_RUN`, and `EXPLORATORY_TRUNCATED_TRIAL_ONLY`. Module 31 uses the last two states for a source preflight and a verified short XY/YX trial, respectively. [Managed NLTHA status](source/components/nonlinear_time_history/direct_existing_model.py.md)
`structural_acceptance` is `NOT_VERIFIED` until a human engineering review sets `VERIFIED_BY_ENGINEERING_REVIEW`. A solver status, and a layout audit PASS (`LAYOUT_ONLY_NOT_ENGINEERING_ACCEPTANCE`), are never engineering acceptance. `VERIFIED_ETABS_EQUIVALENCE` in a manifest is itself reported as `MANUAL_ENGINEERING_CERTIFICATION_REQUIRED`.

Shared status updates check that the manifest still has the inspected SHA-256
before editing it and again before replacing it. If either check detects a
change, the later manifest stays in place. Shared JSON and CSV writers reject
linked destinations, including detectable Windows junctions. The digest checks
do not lock the file against other processes. [Publication contract](source/components/inputs/output_contract.py.md)

## Where else things go

- Workbench startup logs and their advisory pointer live under `09_SOFTWARE_DIAGNOSTICS/STARTUP_LOGS` in the running checkout or runtime. These session diagnostics apply before a project case is selected. [Startup diagnostics](programs/01_MAIN_GUI.md#startup-diagnostics)
- A compatibility launcher invoked with `--output-root` records its process in `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/LAUNCHER_DISPATCH/`. The operator can find the console log in `01_LOGS` and the process receipt in `02_RESULTS`. Module reports stay with their selected owner. [Launcher diagnostics](../launchers/README.md#save-a-launcher-log-and-receipt)
- Saved modal comparison PNGs publish on request under `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/MODAL_COMPARISON/`, with the source digests and missing states recorded beside the figure. [Modal comparison output](programs/11_MODAL_ULS_SLS.md#export-a-saved-comparison)
- Standalone wall diagnostics publish under `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/WALL_VALIDATION/` with separate logs, results and figures. [Wall validation output](programs/07_WALL_VALIDATION.md#managed-wall-diagnostics)
- Headless exploratory NLTHA with `--output-root` publishes a managed run under `09_SOFTWARE_DIAGNOSTICS/RUNS/<state>/HEADLESS_NLTHA/`. The wrapper receipt and the exploratory orientation output trees are in `02_RESULTS`. [Headless run configurations](../engineering/run_configs/README.md#output-and-run-identity)
- The offline EQX/EQY P-Delta matrix with `--output-root` publishes under `08_ETABS_COMPARISONS/RUNS/AS_CONFIGURED/EQ_PDELTA_MATRIX/`. The input index, matrix JSON, Excel workbook and per-case evidence use their standard folders. [Four-case example](../examples/README.md)
- The local Excel catalog audit can publish under `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/EXCEL_CATALOG_AUDIT/`. Catalog findings and LFS payload status appear in `02_RESULTS`, with an Excel index in `03_EXCEL`. [Excel catalog verification](../excel/README.md#verify-the-local-workbook-catalog)
- The isolated literature portal uses `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/LITERATURE_PORTAL/`. Its profile, progress log, both histories, figures and final comparison are published in their standard folders. Saved flat portal exports remain readable. [Bundled benchmark and outputs](../benchmarks/README.md)
- The standalone elastic cantilever benchmark uses `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/STANDALONE_ELASTIC_BENCHMARK/` with `--output-root`. The model and case manifest are in `00_INPUT_SOURCE`, and the numerical results and axial comparison are in `02_RESULTS`. [Standalone benchmark output](source/tools/run_standalone_benchmark.py.md#managed-output)
- Selected studies from the expanded material tabs publish under `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/MATERIAL_STUDY_<model>/`, with the input card, worker log, reports, workbook and figure in their standard folders. [Material study output](programs/06_MATERIAL_DEVICE_VALIDATION_EXPANDED.md)
- Findings derived from a run: `docs/validation/run_findings/<STAGE>_<RUNID>.md` and `.json` (repository side; the run folder keeps the raw outputs).
- Agent edit evidence: `engineering/agent_edits/` (model label UNKNOWN when not available).

## Producer status

The one-run audit checks the top-level folders and manifest. Artifact routing and saved-result reopening are verified by the corresponding producer and reader tests.

The following call sites can write through a caller-supplied directory. The calling workflow determines whether that directory already belongs to a managed run. Review the caller and saved-output readers before changing where these files land. [Current static writer and reader inventory](review/20261209_ROOT_FOLDER_REVIEW.md#current-main-recheck)

| Module | Output layout |
|---|---|
| `components/nonlinear_time_history/building_exploratory.py` | The native runner writes XY/YX under the directory passed by its caller. Module 31 supplies its managed `02_RESULTS` by default when the transfer root is selected. The exploration module also has a separate managed diagnostic path. |
| `components/nonlinear_time_history/literature_demo.py` | Module 15 and CLI `--output-root` use the managed portal case. The standalone `--out` option writes the flat format. |
| `components/nonlinear_time_history/full_record_gate.py` | The helper writes one gate JSON in the orientation folder it receives from the runner. |
| `components/nonlinear_time_history/energy_balance.py` | The recorder writes its CSV and summary under the directory its caller supplies. |

Managed LTHA publishes its standard workbook in `03_EXCEL` and its overview and X-only roof histories in `04_FIGURES`. CSV histories and summaries are in `02_RESULTS`. With a manually selected output directory, Module 24 still writes a standalone `LTH_<limit state>_<scope>_<stamp>` folder. The review ZIP reads both formats. [Module 24 guide](programs/14_LINEAR_TIME_HISTORY.md)

The export audits report legacy tree presence and loose artifacts. Historical files remain at their recorded paths so existing readers can still find them.

The repository's `archive/` stores preserved launchers and release records. The shared case creator refuses new run output inside it. Use a separate export or diagnostics owner when generating a new report from archived evidence. [Repository archive index](../archive/README.md)

`Saved_Project_V156` is a named historical snapshot. The shared case creator refuses new runs inside it, and the stage migration audit can publish its JSON and Excel reports under a separately selected owner. [Saved-project evidence and audit instructions](validation/20261208_SAVED_PROJECT_V156_OUTPUT_REVIEW.md)

The V143 MRSM reference audit uses a fresh `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/MRSM_REFERENCE_ARCHIVE/` case for optional publication. Its report records archival checksums and its figure is a verified byte copy. [Historical MRSM audit](source/tools/audit_mrsm_reference_archive.py.md)

The V144 exploratory gravity audit publishes its optional JSON report in a fresh `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/EXPLORATORY_GRAVITY_ARCHIVE/` case. It identifies the archived ULS and SLS checkpoints separately. [Historical gravity audit](source/tools/audit_exploratory_gravity_archive.py.md)

The V150 material validation audit can publish a fresh `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/MATERIAL_VALIDATION_ARCHIVE/` case. Native logs go to `01_LOGS`, reports and tables to `02_RESULTS`, plots to `04_FIGURES`, and review records to `06_REVIEW`. [V150 archive audit](source/tools/audit_material_validation_archive.py.md)

The V159 material profile audit can publish a fresh `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/MATERIAL_PROFILE_ARCHIVE/` case. It reunites byte copies of centralized workbooks with their case histories and keeps the archived worker status separate from the audit findings. [V159 archive audit](source/tools/audit_material_profile_archive.py.md)

The V160 sparse modal audit can publish a fresh `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/SPARSE_MODAL_ARCHIVE/` case. It retains the native and regression logs, targeted checks and migrated release note in their standard folders. [V160 archive audit](source/tools/audit_sparse_modal_archive.py.md)

The Lu wall archive audit can publish a fresh `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/LU_WALL_ARCHIVE/` case. It preserves the original partial CSV, report, matrix and figure, and records their status in a separate audit report. [Lu wall archive audit](source/tools/audit_lu_wall_archive.py.md)

The short wall results audit can publish a fresh `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/WALL_RESULTS_ARCHIVE/` case. The viewer can reopen the original report from the managed case root or `02_RESULTS`. [Wall results archive audit](source/tools/audit_wall_results_archive.py.md)

The V132 worked example audit publishes a fresh `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/WORKED_EXAMPLE_V132_ARCHIVE/` case. Choose a verified index or copies of the release evidence. The index records workbook locations, processing warnings and the scope of the synthetic time-history summary. [V132 archive audit](source/tools/audit_worked_example_archive.py.md)

The V133 worked example audit publishes a verified index or copies under `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/WORKED_EXAMPLE_V133_ARCHIVE/`. History CSVs keep their recorder metadata beside them and use one `02_RESULTS` subfolder per synthetic configuration. [V133 archive audit](source/tools/audit_synthetic_worked_example_archive.py.md)

The V134 worked example audit uses `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/WORKED_EXAMPLE_V134_ARCHIVE/` for the verified index or copies. It collects both MRSM workbooks, preserves the irregularity tables, and groups the Loma Prieta summary and input audit under `Preliminary_Linear_Summary`. [V134 archive audit](source/tools/audit_v134_worked_example_archive.py.md)

The V135 design-check archive audit uses `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/WORKED_EXAMPLE_V135_ARCHIVE/`. The index preserves the archived incomplete status. A full copy places header-only criteria templates in `00_INPUT_SOURCE` and keeps the derived reports in `02_RESULTS` and `03_EXCEL`. [V135 archive audit](source/tools/audit_v135_worked_example_archive.py.md)

The V137 literature audit publishes a verified index or copies under `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/WORKED_EXAMPLE_V137_ARCHIVE/`. It keeps both portal histories together for the existing viewer and identifies the wall capability and time-step sensitivity evidence in the index. [V137 archive audit](source/tools/audit_v137_worked_example_archive.py.md)

The V138 audit publishes a verified index or copies under `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/WORKED_EXAMPLE_V138_ARCHIVE/`. It keeps the startup snapshots and their relative model links together in `02_RESULTS` and preserves the building wall and isolated probe outcomes in the audit. [V138 archive audit](source/tools/audit_v138_worked_example_archive.py.md)

The V141 slab load-path audit publishes a verified index or copies under `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/WORKED_EXAMPLE_V141_ARCHIVE/`. It reunites the catalogued workbook with its benchmark, gravity summary, mesh figure and validation note. The index records the sheet differences and stored live-load factors. [V141 archive audit](source/tools/audit_v141_worked_example_archive.py.md)

## Canonical `07_EXPORT_ZIP` owner (2026-11-22)

New local review ZIPs use the owning `07_EXPORT_ZIP` destination. Compact Modal runs use the stage folder's ZIP destination. Historical Modal runs use their case-local destination. Gravity, mesh diagnostics, ESM, MRSM, LTHA, NLTHA and independent native checks follow their existing stage or run publication contracts. See the [cross-module migration and security contract](architecture/20261122_CANONICAL_REVIEW_ZIP_ROUTING.md).
