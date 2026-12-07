# 04 — Python development, automation and GUI

Use Windows Python 3.12, Spyder and the project’s conda-forge environment. Keep `components/` importable for existing launchers and generated runtime scripts. Check `sys.executable`, the project root and source identity before launching downloaded scripts.

Run the module-boundary audit from the repository root.

```powershell
python tools/audit_module_boundaries.py --project "D:/Thesis/PrivateExport"
```

Each invocation writes a new run under `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/PYTHON_MODULE_BOUNDARY_AUDIT/` in the selected export. The run contains a case manifest and the JSON, Excel-readable CSV and read-first summary in `02_RESULTS`. For standalone or CI reports, use `--out` with a fresh directory. The audit records engineering acceptance as `NOT_VERIFIED`. [Module-boundary audit guide](../docs/source/tools/audit_module_boundaries.py.md)

[Active repository inventory](../docs/source/tools/audit_active_repository.py.md) · [Existing tests](../tests/) · [Current work-order index](../docs/programs/00_PROGRAM_INDEX.md) · [Python guide](../engineering/topics/PYTHON.md) · [Folder review and findings](../engineering/agent_edits/2026-12-07/04-python-audit-output.json)
