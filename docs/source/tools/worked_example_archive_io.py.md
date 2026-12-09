# Worked example release verification and publication

The shared I/O for the V132 and V133 audits checks `MANIFEST_V167.json`. It accepts release-equivalent LF or CRLF for text and requires exact bytes for binary evidence. Each entry records the release identity and the exact checkout identity. The recorded checkout digest is checked again before reading an artifact for the audit or after writing a copy. Processing records preserve their original status and report byte count discrepancies separately.

Managed publication uses the existing output case contract. It writes to a fresh case owned by the selected directory, verifies the copies, and publishes the report atomically. A failed copy records `FAILED`. The report is a historical evidence index with a source-only case status. [V132 audit](audit_worked_example_archive.py.md) · [V133 audit](audit_synthetic_worked_example_archive.py.md) · [Output standard](../../OUTPUT_FOLDER_STANDARD.md)
