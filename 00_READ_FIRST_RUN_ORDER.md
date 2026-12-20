# Start here - ETABS to OpenSeesPy research workflow

Run **`01_MAIN_GUI.py`** from the complete checkout. Historical names may be dispatched with `python tools/run_workflow.py OLD_FILENAME.py`.
For individual tools, use the [current launcher index](docs/programs/00_PROGRAM_INDEX.md).
For a full NLTHA run, use the [NLTHA workflow hub](docs/00_NLTHA_WORKFLOW_HUB.md); the unreviewed 2026-12-11 review package is archived at [archive/review_packages/20261211_TO_BE_REVIEWED](archive/review_packages/20261211_TO_BE_REVIEWED/README.md).
Keep the package intact, including `components/`, runtime facades and source guides.

The [engineering dependency map](docs/review/00_CANONICAL_RUN_ORDER_AND_NAMING.md)
explains the evidence needed at each stage. Launcher numbers are navigation IDs,
not a mandatory run-all sequence. Linear time history is a useful cross-check;
it is not a prerequisite analysis whose results must be loaded before NLTHA.

1. Establish source/model identity and review inputs (`01`–`05`).
2. Configure and benchmark sections, materials and devices (`06`–`15`).
3. Verify gravity load paths, restraints and P-Delta basis (`16`, `17`, `25`).
   For an unfactored gravity comparison use **1.0D + 1.0L**, including assigned
   roof live. Seismic preload and seismic mass factors have separate purposes;
   inspect the actual configuration, occupancy and applicable NBC provisions.
4. Review modal/damping evidence and linear cross-checks (`18`–`24`, `29`).
5. Trace and diagnose isolated nonlinear cases (`25`–`27`), then check the
   reviewed model and Soil C inputs (`28`, `29`).
6. Plan the run matrix (`30`) or run a source-matched pair (`31`). Check the
   accepted response before assessing performance (`32`) or comparing cases
   (`33`). Use the evidence dashboard (`34`) to inspect saved evidence status.

New startup logs are kept in `09_SOFTWARE_DIAGNOSTICS/STARTUP_LOGS` under the running checkout or copied runtime. Analysis runs are owned by the selected export case. Set explicit destinations for standalone derived reports and see
the [output folder standard](docs/OUTPUT_FOLDER_STANDARD.md) for their owners.
Use a fresh filename when repeating a failure trace (`25`) or comparison (`33`).

Use [35 — Verification Studio](docs/programs/35_VERIFICATION_STUDIO.md) for independent component benchmarks and [36 — Ground-motion provenance](docs/programs/36_GROUND_MOTION_PROVENANCE.md) for an optional check of private original and matched waveform files.

Open as a separate [37 — OpenSees Studio](docs/programs/OPENSEES_STUDIO.md) module to inspect the saved assembly and use the linked analysis windows for that export.

For the current Storey 3/25 run and its open checks, follow the [thesis workflow and evidence index](docs/00_THESIS_DELIVERY_INDEX.md). The [acceptance register](docs/00_THESIS_ACCEPTANCE_GATES.md) retains the earlier first-step wall investigation and the open project qualification requirements.

[First Windows test](docs/00_TEST_MAIN_AFTER_MERGE.md) ·
[Historical rename map](docs/00_WORK_ORDER_RENAME_MAP.md) ·
[Review ledger](docs/review/ledger/README.md)

[All Excel workbooks](excel/README.md)
