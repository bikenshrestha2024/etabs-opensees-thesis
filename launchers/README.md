# Launchers

Start the workbench with [01_MAIN_GUI.py](../01_MAIN_GUI.py). The [program index](../docs/programs/00_PROGRAM_INDEX.md) lists every numbered launcher and its guide.

From the repository root, run `python tools/run_workflow.py --list` to list stable workflow IDs and current paths. Use `python tools/run_workflow.py MODULE` with a stable ID, a current filename, or a supported filename from the [historical rename map](../docs/00_WORK_ORDER_RENAME_MAP.md).

Options after `MODULE` belong to the selected launcher. Use `python tools/run_workflow.py audit_export_folders -- "-project with spaces"` when a relative export-folder name starts with a hyphen. The selected launcher keeps its usual output and exit status. [Dispatcher guide](../docs/source/tools/run_workflow.py.md)

For analysis prerequisites, see the [engineering dependency map](../docs/review/00_CANONICAL_RUN_ORDER_AND_NAMING.md).
