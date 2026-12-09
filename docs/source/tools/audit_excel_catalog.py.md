# Audit the published Excel catalog

The [catalog audit](../../../tools/audit_excel_catalog.py) reads `WORKBOOK_CATALOG.json`, `SOURCE_REGISTRY.json`, and the local `excel/` tree. It checks catalog paths, workbook sizes and SHA-256 values, and checks that each registered workbook role points to its matching catalog entry. The audit records the identity declared by an LFS pointer separately from verification of materialized workbook bytes.

```text
python tools/audit_excel_catalog.py [--repo CHECKOUT] [--validate-files] [--output-root EXPORT]
```

`--repo` selects a checkout or download with an `excel/` directory. JSON on stdout is the default. With `--output-root`, an existing local export owns a fresh `EXCEL_CATALOG_AUDIT` run under `09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/`. The command writes the Excel index to `03_EXCEL` using openpyxl and publishes the JSON in `02_RESULTS` afterward. The case manifest records `PREFLIGHT_ONLY_NO_SOLVER_RUN` after report publication. Workbook findings remain in the reports.

`--validate-files` checks the ZIP container and streams stored workbook and worksheet XML for XLSX/XLSM payloads through the [shared workbook inspector](audit_output_storage.py.md). The JSON includes formula counts, missing caches and cached errors for each inspected worksheet. LFS pointers carry no worksheet information. The audit reads saved values and preserves all workbook bytes.

Exit `0` indicates that all workbook bytes were verified and the requested checks found no errors. Exit `1` indicates a catalog, registry, payload, format or publication issue. Exit `2` indicates that matching LFS pointers still need their payloads. The report carries `engineering_acceptance=NOT_VERIFIED`. [Excel catalog and LFS instructions](../../../excel/README.md) · [Common output folders](../../OUTPUT_FOLDER_STANDARD.md)
