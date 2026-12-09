# Central compatibility launcher

Run `python tools/run_workflow.py --list` to see the stable IDs and current registered paths. Use `python tools/run_workflow.py gravity` or `python tools/run_workflow.py 03_GRAVITY.py` to dispatch to the registered current owner with the same Python interpreter and original working directory. Arguments after the ID are forwarded unmodified; the child exit status is returned. Unknown IDs, ambiguous bare numbers and nonregular targets are rejected. No solver is executed by listing the registry. This compatibility CLI resolves retired filenames to the current canonical launcher. It is not an import alias; imported code must use the actual current owner.

The historical startup names `01_START_ETABS_TO_OPENSEES.py` and `RUN_ETABS_TO_OPENSEES.py` dispatch to `01_MAIN_GUI.py`. See the [complete migration guide](../../00_WORK_ORDER_RENAME_MAP.md).

A `--` after the module is passed to the child command. For example,
`python tools/run_workflow.py audit_export_folders -- "-project with spaces"`
lets the folder audit treat the hyphen-prefixed path as a positional argument.
A `--` before the module is parsed by the dispatcher.

## Managed launch diagnostics

Use `--output-root EXPORT` before the module to record a launch under an existing local export. The dispatcher reserves a standard `LAUNCHER_DISPATCH` run, starts Python with `-u` so progress reaches `01_LOGS/Launcher.log` as it is written, and publishes `02_RESULTS/Launcher_Receipt.json` afterward. Child input, working directory and argument handling stay with the launcher. The receipt stores the registered launcher name and process outcome. Child arguments are forwarded to the launcher, while the console log may contain values the child prints.

A recorded dispatch preserves a nonzero child exit code even if a receipt or manifest write also fails. Both plain and managed dispatch translate a POSIX signal termination to `128 + signal number` for the calling shell. The managed receipt records `SIGNALED` with Python’s original negative status in `child_exit_code`, and the case manifest records `FAILED` with the signal number. A launch that succeeds and then encounters a recording error returns `1`. A process start failure returns `1`, and an interrupted dispatcher returns `130`. Diagnostics write errors appear on stderr, and partial console output stays in the run. An empty export path is rejected before launch. Use the child’s own reports to check solver status and engineering results. [Launcher commands](../../../launchers/README.md#save-a-launcher-log-and-receipt)

After the run folder is reserved, a failure writing `RUNNING`, opening the log, or starting the child takes the same finalization path. The dispatcher attempts to write a `START_FAILED` receipt and a `FAILED` case manifest. `console_log` is `null` if the dispatcher could not create it. If closing the log fails after a child status was captured, the receipt preserves that status and records the log error, and the case manifest records `FAILED`.
