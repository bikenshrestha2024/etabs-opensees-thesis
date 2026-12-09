# Launchers

Start the workbench with [01_MAIN_GUI.py](../01_MAIN_GUI.py). The [program index](../docs/programs/00_PROGRAM_INDEX.md) lists every numbered launcher and its guide.

The workbench writes its startup log to `09_SOFTWARE_DIAGNOSTICS/STARTUP_LOGS` inside the running checkout or copied runtime. If writing the log fails, the launcher reports the path and error on stderr and preserves an already-started child's nonzero status. [Workbench startup diagnostics](../docs/programs/01_MAIN_GUI.md#startup-diagnostics)

From the repository root, run `python tools/run_workflow.py --list` to list stable workflow IDs and current paths. Use `python tools/run_workflow.py MODULE` with a stable ID, a current filename, or a supported filename from the [historical rename map](../docs/00_WORK_ORDER_RENAME_MAP.md).

Options after `MODULE` belong to the selected launcher. Use `python tools/run_workflow.py audit_export_folders -- "-project with spaces"` when a relative export-folder name starts with a hyphen. The selected launcher keeps its usual output and exit status. [Dispatcher guide](../docs/source/tools/run_workflow.py.md)

## Save a launcher log and receipt

Pass `--output-root` **before** the workflow ID to record the command in a fresh diagnostics run. For example, this records the folder audit under the selected export.

```text
python tools/run_workflow.py --output-root "<export-root>" audit_export_folders "<export-root>"
```

The dispatcher prints the path to `01_LOGS/Launcher.log` before it starts the launcher. Python console output reaches that log as the launcher writes it, so you can follow progress during the run. `02_RESULTS/Launcher_Receipt.json` records the selected launcher, process outcome, and child exit code when one is available. Both files live under `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/LAUNCHER_DISPATCH/<run-id>/`.

If the launcher returns a nonzero code and writing diagnostics also fails, the dispatcher returns the launcher’s code and prints the write error on stderr. When a POSIX signal terminates the child, the dispatcher returns `128 + signal number`. The managed receipt records `SIGNALED` and the negative subprocess status in `child_exit_code`. Supply a nonempty export path when recording is requested.

If recording fails before the child starts, the dispatcher reports the run path and error on stderr and saves a `START_FAILED` receipt in the reserved run when it can. A log-close error after the child exits keeps the child’s recorded outcome and marks the diagnostics run `FAILED`.

The second export path in the example is the child’s input. Each module still chooses where it writes its own reports and analysis results. The dispatcher records process outcomes, and solver status comes from the module’s evidence. Keep console logs local when they contain project paths or other private data. [Output folders and audits](../docs/OUTPUT_FOLDER_STANDARD.md)

For analysis prerequisites, see the [engineering dependency map](../docs/review/00_CANONICAL_RUN_ORDER_AND_NAMING.md).
