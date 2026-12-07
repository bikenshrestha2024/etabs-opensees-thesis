# Central compatibility launcher

Run `python tools/run_workflow.py --list` to see the stable IDs and current registered paths. Use `python tools/run_workflow.py gravity` or `python tools/run_workflow.py 03_GRAVITY.py` to dispatch to the registered current owner with the same Python interpreter and original working directory. Arguments after the ID are forwarded unmodified; the child exit status is returned. Unknown IDs, ambiguous bare numbers and nonregular targets are rejected. No solver is executed by listing the registry. This compatibility CLI resolves retired filenames to the current canonical launcher. It is not an import alias; imported code must use the actual current owner.

The historical startup names `01_START_ETABS_TO_OPENSEES.py` and `RUN_ETABS_TO_OPENSEES.py` dispatch to `01_MAIN_GUI.py`. See the [complete migration guide](../../00_WORK_ORDER_RENAME_MAP.md).

A `--` after the module is passed to the child command. For example,
`python tools/run_workflow.py audit_export_folders -- "-project with spaces"`
lets the folder audit treat the hyphen-prefixed path as a positional argument.
A `--` before the module is parsed by the dispatcher.
