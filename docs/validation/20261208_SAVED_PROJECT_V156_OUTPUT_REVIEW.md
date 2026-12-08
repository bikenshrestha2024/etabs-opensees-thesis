# Saved Project V156 output review

`Saved_Project_V156` is a preserved project snapshot. The checkout reviewed at `e0d895d9` had 504 tracked files under the saved project and no native ETABS EDB. Its legacy results include `Case_Review_V142`, `Design_Checks_V135`, and `ETABS_Comparison_V148`. The stage audit found zero current stage manifests. Use the legacy files to inspect what was saved at the time. Current model provenance and numerical acceptance require separate evidence.

The 26 associated workbooks are under [`excel/historical/Saved_Project_V156`](../../excel/historical/Saved_Project_V156/). Their Git blobs match the originals before centralization in `8b3b782f`. All 26 XLSX ZIPs passed their archive integrity checks and opened in OpenPyXL. Of the 21 tracked processing sidecars in the snapshot, 18 point to files still beside them and three correspond to workbooks in the centralized archive. These file checks do not recalculate workbook formulas or verify the native ETABS model.

Both root launchers in the snapshot invoke the bundled V118 runtime. `RUN_LATEST_V142.py` points it at the archive as the project folder, and `RUN_EXPORTED_PROJECT_GUI.py` preselects the archive as its output. The active nonlinear readiness test identifies that bundled runtime as stale. Keep the snapshot for evidence and use the [current launcher and source-matched export](../programs/00_PROGRAM_INDEX.md) for new analyses.

## Inspect and publish

From the repository root, run:

```text
python tools/audit_stage_output_migration.py Saved_Project_V156
python tools/audit_stage_output_migration.py Saved_Project_V156 --write --output-root <existing-writable-folder>
```

The first command reads the folder without writing. The second requires an owner outside `Saved_Project_V156` and creates a fresh run under `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/STAGE_OUTPUT_MIGRATION_AUDIT/`. It writes `Stage_Output_Audit.json` in `02_RESULTS` and `Stage_Output_Audit.xlsx` in `03_EXCEL`. The source scope is `HISTORICAL_SAVED_PROJECT_V156` in both reports. The manifest records `PREFLIGHT_ONLY_NO_SOLVER_RUN` with engineering acceptance `NOT_VERIFIED`.

Current managed case writers refuse destinations under the reserved directory name `Saved_Project_V156`. Archived launchers retain their original behavior. The audit neither executes those launchers nor changes the archive. Keep the generated audit results local because the JSON records the selected absolute source path. [Uniform output standard](../OUTPUT_FOLDER_STANDARD.md)
