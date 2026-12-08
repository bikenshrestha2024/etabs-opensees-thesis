# V150 material validation archive audit

Run the audit from the repository root. Supply an existing writable folder to publish a fresh managed evidence copy.

```sh
python tools/audit_material_validation_archive.py
python tools/audit_material_validation_archive.py --output-root /path/to/output-owner
```

The first command prints JSON. The second prints the new case path. Select that path or its `02_RESULTS` folder in Module 10 to reopen the evidence. [Materials workbench guide](../../programs/06_MATERIAL_DEVICE_VALIDATION.md)

The audit compares the aggregate report with the duplicate JSON log, wall report and original SFI worker record. It checks nine numerical histories, the wall validation matrix and five PNGs. The report includes the SHA-256 and size of each copied source file. An inconsistent or unreadable archive stops publication. The hashes identify the audited bytes, and the original archive stays at its historical path. [Archived records](../../../Verification_V150/README.md)

The saved E-SFI and Lu smoke tests record 10 and 41 history rows. Original SFI records `FAILED` during gravity with code `-3` even though its native process exited `0`. The regression log records 59 historical passes. A successful audit uses `PREFLIGHT_ONLY_NO_SOLVER_RUN` and engineering acceptance `NOT_VERIFIED`. Whole-building response and experimental qualification still require their own evidence. [Historical release review](../../../archive/previous_versions/REVIEW/REVIEW_V150.md)
