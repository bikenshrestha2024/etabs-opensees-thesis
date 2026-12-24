# Excel workbooks

For a private inventory of the evidence currently on your machine, use the [thesis delivery workbook](../docs/source/tools/build_thesis_delivery_workbook.py.md). It links saved run statuses, record and literature registers, and local files.

The Excel and Word reports of the thesis runs are in [REPORTS](../REPORTS/README.md).

All 69 distributed Excel workbooks are organized here. [Browse every workbook](INDEX.md). No source workbook was
recalculated, redacted, recompressed or edited during publication.

| Folder | Contents |
|---|---|
| [`verification/damper_design/`](verification/damper_design/README.md) | [Taylor FVD sizing, paired locations and NBC 105:2025 wall review](verification/damper_design/Taylor_FVD_Design.xlsx) |
| `source/` | Original NBC calculator, ULS/SLS scaling workbooks, supplied assignment/full ETABS tables and supplied slab load-path workbook |
| `verification/20261110_primary32/` | Newly generated gravity and ETABS reaction-comparison reports; numerical evidence, not structural acceptance |
| `historical/` | Existing example, calibration, saved-runtime and research workbooks, preserving their previous relative folder hierarchy |

`WORKBOOK_CATALOG.json` records every current path, former path, size and
SHA256. `SOURCE_REGISTRY.json` binds approved source roles to the exact source
EDB hash and workbook hash, without publishing machine-specific paths.
Machine-specific overrides remain in ignored `project_sources.private.json`.

## Verify the local workbook catalog

Run the audit from the repository. It checks the catalog against the files in
`excel/` and reconciles the registered source roles with the catalog hashes.

```text
python tools/audit_excel_catalog.py
python tools/audit_excel_catalog.py --validate-files --output-root "<existing-export-root>"
```

The first command prints JSON. The second adds read-only XLSX/XLSM integrity
and saved formula-cache checks and publishes a fresh run under
`09_SOFTWARE_DIAGNOSTICS/RUNS/SOURCE_ONLY/EXCEL_CATALOG_AUDIT/<run-id>/`.
Open `02_RESULTS/Workbook_Catalog_Audit.json` or, with openpyxl installed,
the report in `03_EXCEL/Workbook_Catalog_Audit.xlsx`. Managed publication
requires openpyxl and an export outside the audited `excel/` tree.

| Exit code | Audit result |
| --- | --- |
| `0` | All workbook payloads match the catalog and requested checks passed. |
| `1` | An entry, payload, registry role or requested file check needs review. |
| `2` | One or more catalogued Git LFS pointers match their expected identities and still need the workbook payload. |

The report lists repeated catalog hashes so historical and source paths remain
traceable. Formula-cache counts describe the values saved in the workbook.
Formula correctness, EDB matching and engineering acceptance require independent
review. When a workflow requires recalculated values, keep the recalculated
copy and its provenance separate from the catalogued original. [Catalog audit guide](../docs/source/tools/audit_excel_catalog.py.md)

## Obtain the full ETABS workbook

The full ETABS export is 530,969,448 bytes and is stored byte-for-byte through
Git LFS. After cloning, run:

```text
git lfs install
git lfs pull
python 01_MAIN_GUI.py
```

A GitHub ZIP download can contain an LFS pointer instead of the workbook.
The **main ETABS conversion GUI now checks the source workbook automatically**:
in a true Git checkout with Git LFS installed it runs a targeted `git lfs pull`
and independently verifies the workbook SHA256. In a GitHub ZIP without
Git metadata, or when Git LFS fails, it opens a file selector for the
**original unmodified Excel workbook**, validates its SHA256 against the
EDB-bound source registry, and saves the chosen path to the private
`<export>/project_sources.private.json` (never to tracked registry JSON).
A missing, changed, cancelled or mismatched source blocks conversion; the
GUI never treats a pointer as a legitimate XLSX. Manual Git commands are
optional. Use `01_MAIN_GUI.py` to open the canonical workbench.
[GitHub's ordinary file limit](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github)
requires LFS for a file this large.

## Restore earlier workbook paths

Historical source snapshots retain their original path strings and frozen
review ledgers. New active code uses this folder. If an old snapshot needs
its previous workbook layout, first inspect the non-destructive plan:

```text
python tools/restore_legacy_excel_paths.py
python tools/restore_legacy_excel_paths.py --restore
```

The restore command checks every catalogued historical path and its SHA256
before creating copies. It verifies each staged workbook before publishing it
at its historical path and preserves an existing byte-identical copy. If an
I/O failure interrupts a restore, rerun the command to resume from the copies
already verified. CSV recorder datasets stay with their analysis data.

See the [publication decision record](../docs/review/EXCEL_AND_LAUNCHER_PUBLICATION_DECISIONS.md)
and the [ordered launchers](../launchers/README.md).
