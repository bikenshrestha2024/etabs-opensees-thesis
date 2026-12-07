# Static Python module-boundary audit

The [audit CLI](../../../tools/audit_module_boundaries.py) reads the current working-tree bytes of Git-tracked Python files in `components/`, `src/`, `tools/`, `tests/`, `04_PYTHON/` and the repository root. It uses Python’s AST parser, honors Python source encoding declarations and records unavailable source files without interrupting the inventory. Domain classifications identify candidates for review. Exact SHA-256 matches establish byte identity within this snapshot. Check runtime references and scientific purpose before retiring a duplicate. The [historical inventory](../../../engineering/registry/INVENTORY_INTERPRETATION.md) retains its own baseline.

Run either command from the repository root. Use the full script path to launch from another working directory.

```powershell
python tools/audit_module_boundaries.py --project "D:/Thesis/PrivateExport"
python tools/audit_module_boundaries.py --out "D:/Thesis/Audits/module-boundaries-01"
```

`--project` accepts an existing export or a directory within one of its analysis stages. Each invocation creates a fresh `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/PYTHON_MODULE_BOUNDARY_AUDIT/<run-id>/` with `00_INPUT_SOURCE/CASE_MANIFEST.json` and these files under `02_RESULTS`.

| File | Contents |
| --- | --- |
| `MODULE_BOUNDARY_AUDIT.json` | Existing `source-boundary-audit-v1` inventory, hashes, findings and source-access or parse failures |
| `MODULE_OWNERS.csv` | Module path, domain, SHA-256, parse status, imports and top-level symbols in UTF-8 with a BOM for Excel |
| `READ_FIRST.md` | Inventory counts and static verification scope |

The CLI prints `AUDIT_REPORT_DIR` for either destination. `--out` writes the same three filenames directly under the requested path. Use fresh filenames for each standalone run. The writer rejects linked paths and existing report files and publishes the JSON index last. An I/O failure during publication can leave companion files without the JSON index. Retry in a fresh folder and retain the previous files as evidence.

The audit resolves static absolute and relative imports against the independent `src/thesis_core/` and `src/opensees_engine/` package paths. It checks exact prohibited module names and their submodules, including `from src import etabs_adapter`. It does not execute scanned files or discover dynamically resolved imports. A completed inventory exits `0` when it has no prohibited imports or source and parse failures. It exits `2` when it finds any, after writing the report. Argument and publication errors also exit `2` and print a diagnostic.

Completed project inventories retain solver status `INCOMPLETE`, with a manifest message confirming inventory publication and engineering acceptance `NOT_VERIFIED`. Native ETABS/OpenSees engineering verification has its own source and acceptance gates. Reproduce the software checks with `python -m unittest -v tests.verify_module_boundaries`. [Folder review and findings](../../../engineering/agent_edits/2026-12-07/04-python-audit-output.json)
