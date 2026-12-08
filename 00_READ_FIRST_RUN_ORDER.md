# Start here - ETABS to OpenSeesPy research workflow

Run **`01_MAIN_GUI.py`** from the complete checkout. Historical names may be dispatched with `python tools/run_workflow.py OLD_FILENAME.py`.
For individual tools, use the [current launcher index](docs/programs/00_PROGRAM_INDEX.md).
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
5. Diagnose isolated nonlinear cases before full paired histories (`25`–`29`).
6. Interpret only completed, qualified cases (`30`–`34`).
   The matrix generator plans cases; the dashboard reports evidence presence.
   Neither executes or certifies a full earthquake suite.

Use [35 — Verification Studio](docs/programs/35_VERIFICATION_STUDIO.md) for independent component benchmarks and [36 — Ground-motion provenance](docs/programs/36_GROUND_MOTION_PROVENANCE.md) for an optional check of private original and matched waveform files.

For the current Storey 3/25 run and its open checks, follow the [thesis workflow and evidence index](docs/00_THESIS_DELIVERY_INDEX.md). The [acceptance register](docs/00_THESIS_ACCEPTANCE_GATES.md) retains the earlier first-step wall investigation and the open project qualification requirements.

[First Windows test](docs/00_TEST_MAIN_AFTER_MERGE.md) ·
[Historical rename map](docs/00_WORK_ORDER_RENAME_MAP.md) ·
[Review ledger](docs/review/ledger/README.md)

[All Excel workbooks](excel/README.md)
