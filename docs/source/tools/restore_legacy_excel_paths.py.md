# restore_legacy_excel_paths.py

Read-only planning by default: `python tools/restore_legacy_excel_paths.py`.
Add `--restore` only when reproducing an old saved snapshot that expects
workbooks at their former paths. It checks every legacy destination and the
catalogued source SHA256 before creating any files. Catalog sources live
under `excel/`. Legacy destinations are relative to the checkout and use
distinct, unlinked paths outside `excel/`.

Each new copy is staged beside its destination, checked against the catalog,
and published with exclusive creation. An existing independent copy with
the same SHA256 returns `ALREADY_IDENTICAL`. A different copy or an alias to
the source raises an error. The result remains a JSON list with
`legacy_path` and `status` per entry.

If an I/O error interrupts publication, rerunning the command rechecks any
completed copies and attempts the remaining ones. A file system must
support the exclusive publication operation. Compatibility copies are local
artifacts and the authoritative workbooks live in `excel/`.

To check the catalog and available workbook bytes without testing the historical
destinations, use the [Excel catalog audit](audit_excel_catalog.py.md).
