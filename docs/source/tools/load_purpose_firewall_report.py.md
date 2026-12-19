# tools/load_purpose_firewall_report.py — source guide

**What:** writes the Excel workbook, Word report and PNG charts for the load-purpose firewall audit, and optionally a local-only Word document of cropped code-page excerpts.

**When:** run through `tools/audit_load_purpose_firewall.py --report-dir`.

**Why:** the author must verify values by eye against tables and figures, with code, edition, clause, table, printed page and PDF page for each value.

**How:** presentation only; it formats the audit dictionary and the locator CSV. Optional libraries (openpyxl, python-docx, matplotlib, pdfplumber) are imported lazily. Excerpt crops use `crop_anchor` and `crop_height_pt` from the registry and are written under `PRIVATE_LOCAL_ONLY/`, which must not be committed (the standards are copyrighted and the source PDFs carry a personal download watermark).

**Where:** source `tools/load_purpose_firewall_report.py`; no separate test (exercised by the audit test and by the generated evidence).

**Limitations:** charts show static scan results only. A crop that misses its anchor is skipped silently, so compare the crop count with the number of distinct anchors.
